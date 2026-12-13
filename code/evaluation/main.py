"""Dual-layer evaluator (Deterministic SQLite Auditor + LLM-as-a-Judge) and report generator."""

from __future__ import annotations

import argparse
import csv
import json
import random
import sqlite3
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

CODE_DIR = Path(__file__).resolve().parent.parent
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

from config import DATASET_DIR, EVAL_DIR, MEDIA_CACHE_PATH, REPO_ROOT, TRACES_DIR, get_settings
from llm_client import LLMClient
from schemas import CaseOutput
from tools.db_tools import get_campaign_ads, get_case_brief_and_scopes, get_performance_and_tests
from tools.math_tools import compute_ad_metrics, validate_case_output
from tools.media_inspector import load_media_cache

JUDGE_SYSTEM_PROMPT = """You are an independent QA auditor reviewing a marketing agency AI agent's campaign plan.
Score the prediction strictly against the client request, ground-truth creative facts (ad copy + VLM Creative Fact Sheets), and A/B test records.
Return ONLY a JSON object with exact keys:
{
  "creative_grounding_score": 1-5,
  "ab_test_rigor_score": 1-5,
  "rationale_completeness_score": 1-5,
  "overall_score": 1-5,
  "pass": true or false,
  "note": "1-2 concise sentences summarizing strengths or concrete flaws."
}
Scoring guide: 5=excellent/complete, 4=good/minor wording gap, 3=partial/misses a sub-question or creative nuance, 2=material flaw/confounder error, 1=hallucinated or contradicts evidence. Set pass=true when overall_score >= 4."""


def _index_all_sqlite_dates() -> dict[str, tuple[str, str]]:
    """Map record_id -> (table_name, cutoff_date) across SQLite DBs to audit post-as_of leakage."""
    date_map: dict[str, tuple[str, str]] = {}
    specs = [
        ("ad_limits.sqlite", "ad_limits", "limit_id", "reported_on"),
        ("delivery_report.sqlite", "delivery_report", "delivery_id", "delivery_date"),
        ("outcome_reports.sqlite", "outcome_reports", "report_id", "reported_on"),
        ("secondary_reports.sqlite", "secondary_reports", "report_id", "reported_on"),
        ("video_segment_metrics.sqlite", "video_segment_metrics", "segment_report_id", "reported_on"),
    ]
    for db_name, table, id_col, date_col in specs:
        with sqlite3.connect(DATASET_DIR / db_name) as conn:
            for rid, dt in conn.execute(f'SELECT "{id_col}", "{date_col}" FROM "{table}"').fetchall():
                date_map[rid] = (table, dt)
    with sqlite3.connect(DATASET_DIR / "ab_tests.sqlite") as conn:
        for cid, dt in conn.execute("SELECT comparison_id, MIN(reported_on) FROM ab_tests GROUP BY comparison_id").fetchall():
            date_map[cid] = ("ab_tests", dt)
    return date_map


def _index_all_valid_ids() -> set[str]:
    """Collect all valid source IDs across the dataset."""
    valid: set[str] = set()
    id_specs = [
        ("case_scopes.sqlite", "case_scopes", "scope_id"),
        ("ads.sqlite", "ads", "ad_id"),
        ("ad_limits.sqlite", "ad_limits", "limit_id"),
        ("delivery_report.sqlite", "delivery_report", "delivery_id"),
        ("outcome_reports.sqlite", "outcome_reports", "report_id"),
        ("secondary_reports.sqlite", "secondary_reports", "report_id"),
        ("ab_tests.sqlite", "ab_tests", "comparison_id"),
        ("video_segment_metrics.sqlite", "video_segment_metrics", "segment_report_id"),
    ]
    for db_name, table, col in id_specs:
        with sqlite3.connect(DATASET_DIR / db_name) as conn:
            for (rid,) in conn.execute(f'SELECT DISTINCT "{col}" FROM "{table}"').fetchall():
                valid.add(rid)
    for bf in (DATASET_DIR / "campaign_briefs").glob("*.md"):
        valid.add(bf.name)
    return valid


def _audit_layer1_case(
    req_row: dict[str, str],
    pred_row: dict[str, str] | None,
    requests_csv: Path,
    record_dates: dict[str, tuple[str, str]],
    all_valid_ids: set[str],
) -> dict[str, Any]:
    """Independent deterministic SQLite audit for one case_id."""
    cid = req_row["case_id"]
    as_of = req_row["as_of"]
    if pred_row is None:
        return {
            "case_id": cid,
            "layer1_pass": False,
            "checks": {"present": False},
            "errors": ["Missing prediction row in output CSV"],
            "warnings": [],
        }

    errors: list[str] = []
    warnings: list[str] = []
    checks: dict[str, bool] = {"present": True}

    # 1. Schema + JSON parsing
    try:
        parsed_dict = {
            "case_id": pred_row["case_id"],
            "allocations_json": json.loads(pred_row["allocations_json"]),
            "unallocated_budget_usd": float(pred_row["unallocated_budget_usd"]),
            "decision_metrics_json": json.loads(pred_row["decision_metrics_json"]),
            "creative_recommendations_json": json.loads(pred_row["creative_recommendations_json"]),
            "comparisons_json": json.loads(pred_row["comparisons_json"]),
            "evidence_refs_json": json.loads(pred_row["evidence_refs_json"]),
            "rationale": pred_row["rationale"],
        }
        CaseOutput.model_validate(parsed_dict)
        checks["schema_valid"] = True
    except Exception as exc:
        checks["schema_valid"] = False
        errors.append(f"Schema/JSON error: {type(exc).__name__}: {exc}")
        return {
            "case_id": cid,
            "layer1_pass": False,
            "checks": checks,
            "errors": errors,
            "warnings": warnings,
        }

    # 2. Independent SQLite context & performance load at <= as_of
    ctx = get_case_brief_and_scopes(cid, requests_csv)
    perf = get_performance_and_tests(cid, as_of)
    ads = get_campaign_ads(req_row["campaign_id"])

    # Check any cited delivery_ids in evidence_refs_json to support extra_delivery_ids
    extra_dids = [
        ref["source_id"]
        for ref in parsed_dict["evidence_refs_json"]
        if str(ref.get("source_id", "")).startswith("delivery_")
    ]
    if extra_dids:
        perf = get_performance_and_tests(cid, as_of, extra_delivery_ids=extra_dids)

    val = validate_case_output(parsed_dict, ctx, perf, campaign_ads=ads)
    errors.extend(val["errors"])
    warnings.extend(val["warnings"])
    checks["constraints_valid"] = val["valid"]

    # 3. Post-as_of leakage & global source_id existence check
    leakage_hits: list[str] = []
    unknown_refs: list[str] = []
    local_valid = all_valid_ids | {cid, req_row["campaign_id"]}
    for ref in parsed_dict["evidence_refs_json"]:
        sid = ref.get("source_id", "")
        if sid not in local_valid:
            unknown_refs.append(sid)
        if sid in record_dates:
            tbl, rec_dt = record_dates[sid]
            if rec_dt > as_of:
                leakage_hits.append(f"{sid}({tbl}:{rec_dt}>{as_of})")
    for comp in parsed_dict["comparisons_json"]:
        comp_id = comp.get("comparison_id")
        if comp_id and comp_id in record_dates:
            tbl, rec_dt = record_dates[comp_id]
            if rec_dt > as_of:
                leakage_hits.append(f"{comp_id}({tbl}:{rec_dt}>{as_of})")

    checks["no_post_as_of_leakage"] = len(leakage_hits) == 0
    if leakage_hits:
        errors.append(f"Post-as_of leakage in citations: {leakage_hits}")

    checks["valid_source_ids"] = len(unknown_refs) == 0
    if unknown_refs:
        errors.append(f"Unknown source_ids in evidence_refs_json: {unknown_refs}")

    # 4. Independent math verification on decision_metrics_json
    deliv_by_pair: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for d in perf.get("deliveries", []):
        deliv_by_pair.setdefault((d["scope_id"], d["ad_id"]), []).append(d)

    math_mismatches: list[str] = []
    ov = float(req_row["outcome_value_usd"]) if req_row.get("outcome_value_usd") else None
    ic = float(req_row["incentive_cost_usd"]) if req_row.get("incentive_cost_usd") else 0.0
    for dm in parsed_dict["decision_metrics_json"]:
        sid = dm["scope"]["scope_id"]
        aid = dm["ad_variant_id"]
        dels = deliv_by_pair.get((sid, aid), [])
        if not dels:
            continue
        spend = sum(float(d["spend_usd"]) for d in dels)
        out_recs = [perf["outcomes_by_delivery"].get(d["delivery_id"], {}).get(req_row["success_event"]) for d in dels]
        out_recs = [o for o in out_recs if o is not None]
        if not out_recs:
            q_out, out_st = None, "unavailable"
        elif any(o["status"] == "pending" for o in out_recs):
            q_out, out_st = None, "pending"
        else:
            q_out, out_st = sum(int(o["count"]) for o in out_recs), "confirmed"

        sec_recs = [perf["secondary_by_delivery"].get(d["delivery_id"], {}).get(req_row["secondary_metric"]) for d in dels]
        sec_recs = [s for s in sec_recs if s is not None]
        if not sec_recs:
            sec_num, sec_den, sec_st = None, None, "unavailable"
        elif any(s["status"] == "pending" for s in sec_recs):
            sec_num, sec_den, sec_st = None, None, "pending"
        else:
            sec_num = sum(int(s["numerator"]) for s in sec_recs)
            sec_den = sum(int(s["denominator"]) for s in sec_recs)
            sec_st = "confirmed"

        if req_row["objective"] == "net_value" and ov is None:
            # Projected block net_value cases compute primary from signed terms
            expected_sec = compute_ad_metrics(
                objective="max_confirmed_outcomes",
                spend_usd=spend,
                qualifying_outcomes=q_out,
                outcome_status=out_st,
                secondary_numerator=sec_num,
                secondary_denominator=sec_den,
                secondary_status=sec_st,
                secondary_operator=req_row["secondary_operator"],
                secondary_limit_pct=float(req_row["secondary_limit_pct"]),
                secondary_metric_name=req_row["secondary_metric"],
            )["secondary"]
        else:
            exp = compute_ad_metrics(
                objective=req_row["objective"],
                spend_usd=spend,
                qualifying_outcomes=q_out,
                outcome_status=out_st,
                secondary_numerator=sec_num,
                secondary_denominator=sec_den,
                secondary_status=sec_st,
                secondary_operator=req_row["secondary_operator"],
                secondary_limit_pct=float(req_row["secondary_limit_pct"]),
                outcome_value_usd=ov,
                incentive_cost_usd=ic,
                secondary_metric_name=req_row["secondary_metric"],
            )
            expected_sec = exp["secondary"]
            p_pred = dm["primary"]["value"]
            p_exp = exp["primary"]["value"]
            if dm["primary"]["status"] == "confirmed" and p_exp is not None:
                if p_pred is None or abs(float(p_pred) - float(p_exp)) > 0.05:
                    math_mismatches.append(f"({aid},{sid}) primary {p_pred}!={p_exp}")

        s_pred = dm["secondary"]["value"]
        s_exp = expected_sec["value"]
        if dm["secondary"]["meets_limit"] != expected_sec["meets_limit"]:
            math_mismatches.append(f"({aid},{sid}) meets_limit {dm['secondary']['meets_limit']}!={expected_sec['meets_limit']}")
        elif s_exp is not None and (s_pred is None or abs(float(s_pred) - float(s_exp)) > 0.05):
            math_mismatches.append(f"({aid},{sid}) secondary {s_pred}!={s_exp}")

    checks["math_accurate"] = len(math_mismatches) == 0
    if math_mismatches:
        errors.append("Math mismatches: " + "; ".join(math_mismatches))

    return {
        "case_id": cid,
        "layer1_pass": len(errors) == 0,
        "checks": checks,
        "errors": errors,
        "warnings": warnings,
    }


def _judge_layer2_case(
    req_row: dict[str, str],
    pred_row: dict[str, str],
    media_cache: dict[str, Any],
    llm_client: LLMClient,
    eval_provider: str,
    eval_model: str,
    requests_csv: Path,
) -> dict[str, Any]:
    """Run Layer 2 LLM-as-a-Judge audit grounded in scopes, limits, deliveries, metrics, ab_tests, and VLM facts."""
    cid = req_row["case_id"]
    ctx = get_case_brief_and_scopes(cid, requests_csv)
    perf = get_performance_and_tests(cid, req_row["as_of"])
    ads = get_campaign_ads(req_row["campaign_id"])

    # Ground judge with compact delivery + outcome + secondary facts
    compact_deliveries = []
    for d in perf["deliveries"]:
        did = d["delivery_id"]
        outs = {ev: f"{o['report_id']}:{o['count']}({o['status']})" for ev, o in perf["outcomes_by_delivery"].get(did, {}).items()}
        secs = {m: f"{s['report_id']}:{s['numerator']}/{s['denominator']}({s['value_pct']}%,{s['status']})" for m, s in perf["secondary_by_delivery"].get(did, {}).items()}
        compact_deliveries.append({
            "delivery_id": did,
            "scope_id": d["scope_id"],
            "ad_id": d["ad_id"],
            "spend_usd": d["spend_usd"],
            "outcomes": outs,
            "secondary": secs,
            "video_segments": perf["video_segments_by_delivery"].get(did, []),
        })

    creative_facts = []
    for a in ads:
        facts = [
            {
                "media_path": mp,
                "summary": media_cache[mp].get("summary"),
                "on_screen_text": media_cache[mp].get("on_screen_text"),
                "timestamped_scenes": media_cache[mp].get("timestamped_scenes"),
            }
            for mp in a["media_paths"]
            if mp in media_cache
        ]
        creative_facts.append(
            {
                "ad_id": a["ad_id"],
                "ad_source": a["ad_source"],
                "brand": a["brand"],
                "ad_copy": a["ad_copy"],
                "cta": a["cta"],
                "vlm_facts": facts,
            }
        )

    payload = {
        "case_id": cid,
        "question": req_row["question"],
        "objective": req_row["objective"],
        "budget_usd": req_row["budget_usd"],
        "secondary_rule": f"{req_row['secondary_metric']} {req_row['secondary_operator']} {req_row['secondary_limit_pct']}%",
        "scopes": [{"scope_id": s["scope_id"], "region": s["region"], "eligible": s["eligible"], "max_spend_usd": s["max_spend_usd"]} for s in ctx["scopes"]],
        "ad_limits": [{"limit_id": l["limit_id"], "scope_id": l["scope_id"], "ad_id": l["ad_id"], "max_spend_usd": l["max_spend_usd"], "is_effective": l["is_effective_at_cutoff"], "reason": l["reason"]} for l in ctx["ad_limits"]],
        "deliveries_and_reports": compact_deliveries,
        "ab_tests": perf["ab_tests"],
        "creatives": creative_facts,
        "prediction": {
            "allocations_json": json.loads(pred_row["allocations_json"]),
            "unallocated_budget_usd": pred_row["unallocated_budget_usd"],
            "decision_metrics_json": json.loads(pred_row["decision_metrics_json"]),
            "creative_recommendations_json": json.loads(pred_row["creative_recommendations_json"]),
            "comparisons_json": json.loads(pred_row["comparisons_json"]),
            "rationale": pred_row["rationale"],
        },
    }

    t0 = time.monotonic()
    resp = llm_client.generate(
        messages=[{"role": "user", "content": json.dumps(payload, ensure_ascii=False, separators=(",", ":"))}],
        provider=eval_provider,
        model=eval_model,
        system_prompt=JUDGE_SYSTEM_PROMPT,
        tools=None,
        temperature=0.0,
        response_mime_type="application/json",
        purpose="eval_judge",
        case_id=cid,
    )
    latency = round(time.monotonic() - t0, 3)

    text = resp.text.strip()
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end != -1:
        text = text[start : end + 1]
    parsed = json.loads(text)
    return {
        "creative_grounding_score": int(parsed.get("creative_grounding_score", 0)),
        "ab_test_rigor_score": int(parsed.get("ab_test_rigor_score", 0)),
        "rationale_completeness_score": int(parsed.get("rationale_completeness_score", 0)),
        "overall_score": int(parsed.get("overall_score", 0)),
        "judge_pass": bool(parsed.get("pass", False)),
        "note": str(parsed.get("note", "")).strip(),
        "judge_model": f"{eval_provider}:{resp.model_used or eval_model}",
        "judge_latency_sec": latency,
    }


def _collect_usage_breakdown(
    traces_dir: Path,
    eval_client: LLMClient,
    num_requests: int,
) -> dict[str, Any]:
    """Aggregate token usage across VLM cache warmup (if ledger exists), Agent traces, and Evaluator."""
    by_stage_model: dict[tuple[str, str, str], dict[str, Any]] = {}

    def _add(stage: str, provider: str, model: str, calls: int, p_tok: int, c_tok: int, cost: float, lat: float = 0.0) -> None:
        key = (stage, provider, model)
        row = by_stage_model.setdefault(
            key,
            {
                "stage": stage,
                "provider": provider,
                "model": model,
                "calls": 0,
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "estimated_cost_usd": 0.0,
                "total_latency_sec": 0.0,
            },
        )
        row["calls"] += calls
        row["prompt_tokens"] += p_tok
        row["completion_tokens"] += c_tok
        row["total_tokens"] += p_tok + c_tok
        row["estimated_cost_usd"] += cost
        row["total_latency_sec"] += lat

    # 1. Agent Inference aggregated directly from traces_dir/*.json (preserves --resume across runs)
    for tp in sorted(traces_dir.glob("*.json")):
        tr = json.loads(tp.read_text(encoding="utf-8"))
        tu = tr.get("token_usage") or {}
        if tu.get("by_model"):
            for m_entry in tu["by_model"]:
                _add(
                    "Agent Inference",
                    m_entry["provider"],
                    m_entry["model"],
                    int(m_entry.get("calls", 0)),
                    int(m_entry.get("prompt_tokens", 0)),
                    int(m_entry.get("completion_tokens", 0)),
                    float(m_entry.get("estimated_cost_usd", 0.0)),
                )
        else:
            models = tu.get("models_used") or ["unknown:unknown"]
            prov, mod = models[0].split(":", 1) if ":" in models[0] else ("unknown", models[0])
            _add(
                "Agent Inference",
                prov,
                mod,
                int(tu.get("calls", 0)),
                int(tu.get("prompt_tokens", 0)),
                int(tu.get("completion_tokens", 0)),
                float(tu.get("estimated_cost_usd", 0.0)),
                float(tr.get("latency_sec", 0.0)),
            )

    # 2. VLM Media Cache Warmup from vlm_warmup_usage.jsonl and/or usage_ledger.jsonl
    seen_vlm: set[tuple[str, str, int, int]] = set()
    for ledger_file in (CODE_DIR / "cache" / "vlm_warmup_usage.jsonl", CODE_DIR / "cache" / "usage_ledger.jsonl"):
        if not ledger_file.exists():
            continue
        for line in ledger_file.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            if "vlm" in r.get("purpose", "").lower():
                sig = (r.get("timestamp", ""), r.get("model", ""), int(r["prompt_tokens"]), int(r["completion_tokens"]))
                if sig in seen_vlm:
                    continue
                seen_vlm.add(sig)
                _add(
                    "VLM Media Cache Warmup",
                    r["provider"],
                    r["model"],
                    int(r.get("calls", 1)),
                    int(r["prompt_tokens"]),
                    int(r["completion_tokens"]),
                    float(r["estimated_cost_usd"]),
                )

    # 2. Evaluator Layer 2 calls from current run
    for rec in eval_client.ledger.records():
        _add(
            "Evaluator (Layer 2 Judge)",
            rec.provider,
            rec.model,
            1,
            rec.prompt_tokens,
            rec.completion_tokens,
            rec.estimated_cost_usd,
        )

    rows = list(by_stage_model.values())
    total_calls = sum(r["calls"] for r in rows)
    total_prompt = sum(r["prompt_tokens"] for r in rows)
    total_comp = sum(r["completion_tokens"] for r in rows)
    total_tokens = sum(r["total_tokens"] for r in rows)
    total_cost = sum(r["estimated_cost_usd"] for r in rows)

    return {
        "num_requests": max(num_requests, 1),
        "rows": rows,
        "total_calls": total_calls,
        "prompt_tokens": total_prompt,
        "completion_tokens": total_comp,
        "total_tokens": total_tokens,
        "estimated_cost_usd": total_cost,
        "avg_tokens_per_request": round(total_tokens / max(num_requests, 1), 2),
        "avg_cost_per_request_usd": round(total_cost / max(num_requests, 1), 6),
    }


def _write_evaluation_md(
    path: Path,
    results: list[dict[str, Any]],
    requests_csv: Path,
    pred_csv: Path,
) -> None:
    total = len(results)
    l1_pass = sum(1 for r in results if r["layer1"]["layer1_pass"])
    l2_items = [r["layer2"] for r in results if r.get("layer2")]
    l2_pass = sum(1 for x in l2_items if x.get("judge_pass"))
    overall_pass = sum(
        1 for r in results if r["layer1"]["layer1_pass"] and (r["layer2"] is None or r["layer2"].get("judge_pass"))
    )

    fail_counts: Counter[str] = Counter()
    for r in results:
        for check_name, ok in r["layer1"]["checks"].items():
            if not ok:
                fail_counts[f"layer1:{check_name}"] += 1
        if r["layer2"] and not r["layer2"].get("judge_pass"):
            fail_counts["layer2:judge_fail"] += 1

    lines = [
        "# Evaluation Report",
        "",
        f"- **Requests:** `{requests_csv.name}` ({total} cases)",
        f"- **Predictions:** `{pred_csv.name}`",
        "",
        "## Executive Summary",
        "",
        "| Metric | Result |",
        "| --- | --- |",
        f"| Overall Pass Rate | **{overall_pass}/{total}** ({overall_pass / max(total, 1) * 100:.1f}%) |",
        f"| Layer 1 Deterministic SQLite Audit Pass | **{l1_pass}/{total}** ({l1_pass / max(total, 1) * 100:.1f}%) |",
    ]
    if l2_items:
        avg_cg = sum(x["creative_grounding_score"] for x in l2_items) / len(l2_items)
        avg_ab = sum(x["ab_test_rigor_score"] for x in l2_items) / len(l2_items)
        avg_rc = sum(x["rationale_completeness_score"] for x in l2_items) / len(l2_items)
        avg_ov = sum(x["overall_score"] for x in l2_items) / len(l2_items)
        lines.extend(
            [
                f"| Layer 2 LLM-as-a-Judge Pass ({len(l2_items)} evaluated) | **{l2_pass}/{len(l2_items)}** ({l2_pass / len(l2_items) * 100:.1f}%) |",
                f"| Avg Creative Grounding / A/B Rigor / Rationale / Overall (1–5) | `{avg_cg:.2f}` / `{avg_ab:.2f}` / `{avg_rc:.2f}` / `{avg_ov:.2f}` |",
            ]
        )

    lines.extend(["", "## Failure Taxonomy", ""])
    if fail_counts:
        lines.append("| Category | Count |")
        lines.append("| --- | ---: |")
        for k, v in fail_counts.most_common():
            lines.append(f"| `{k}` | {v} |")
    else:
        lines.append("Zero Layer 1 or Layer 2 failures observed.")

    lines.extend(
        [
            "",
            "## Per-Case Verdicts",
            "",
            "| Case ID | Overall | Layer 1 | Layer 2 | Details / Findings |",
            "| --- | --- | --- | --- | --- |",
        ]
    )
    for r in results:
        cid = r["case_id"]
        l1 = r["layer1"]
        l2 = r.get("layer2")
        l1_str = "PASS" if l1["layer1_pass"] else "FAIL"
        l2_str = (f"{l2['overall_score']}/5 ({'PASS' if l2['judge_pass'] else 'FAIL'})") if l2 else "skipped"
        ov_str = "PASS" if (l1["layer1_pass"] and (l2 is None or l2.get("judge_pass"))) else "FAIL"

        notes: list[str] = []
        if l1["errors"]:
            notes.append("L1 errors: " + "; ".join(l1["errors"]))
        elif l1["warnings"]:
            notes.append("L1 warnings: " + "; ".join(l1["warnings"]))
        else:
            notes.append("All SQLite/cap/as_of/citation checks passed.")
        if l2 and l2.get("note"):
            notes.append(f"L2: {l2['note']}")
        detail_txt = " | ".join(notes).replace("\n", " ").replace("|", "/")
        lines.append(f"| `{cid}` | **{ov_str}** | {l1_str} | {l2_str} | {detail_txt} |")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_usage_md(path: Path, usage: dict[str, Any]) -> None:
    lines = [
        "# Token Usage and Cost Report",
        "",
        f"- **Requests Evaluated:** {usage['num_requests']}",
        f"- **Total Model Calls:** {usage['total_calls']}",
        f"- **Total Input (Prompt) Tokens:** {usage['prompt_tokens']:,}",
        f"- **Total Output (Completion) Tokens:** {usage['completion_tokens']:,}",
        f"- **Total Tokens:** {usage['total_tokens']:,}",
        f"- **Average Tokens per Request:** {usage['avg_tokens_per_request']:,.2f}",
        f"- **Estimated Total Cost (USD):** ${usage['estimated_cost_usd']:.6f}",
        f"- **Estimated Cost per Request (USD):** ${usage['avg_cost_per_request_usd']:.6f}",
        "",
        "## Breakdown by Stage and Model",
        "",
        "| Stage | Provider | Model | Calls | Prompt Tokens | Completion Tokens | Total Tokens | Est. Cost (USD) |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for r in sorted(usage["rows"], key=lambda x: (x["stage"], x["provider"], x["model"])):
        lines.append(
            f"| {r['stage']} | `{r['provider']}` | `{r['model']}` | {r['calls']} | "
            f"{r['prompt_tokens']:,} | {r['completion_tokens']:,} | {r['total_tokens']:,} | ${r['estimated_cost_usd']:.6f} |"
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Dual-Layer Evaluator (SQLite Auditor + LLM-as-a-Judge).")
    parser.add_argument("--requests", type=Path, default=DATASET_DIR / "marketing_requests.csv")
    parser.add_argument("--predictions", type=Path, default=REPO_ROOT / "output.csv")
    parser.add_argument("--traces-dir", type=Path, default=TRACES_DIR)
    parser.add_argument("--eval-md", type=Path, default=EVAL_DIR / "evaluation.md")
    parser.add_argument("--usage-md", type=Path, default=EVAL_DIR / "usage_report.md")
    parser.add_argument("--judge-sample-rate", type=float, default=0.1, help="Fraction of cases for Layer 2 Judge (0..1).")
    parser.add_argument("--judge-all", action="store_true", help="Run Layer 2 Judge on 100%% of cases.")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    req_csv = args.requests if args.requests.is_absolute() else (REPO_ROOT / args.requests)
    pred_csv = args.predictions if args.predictions.is_absolute() else (REPO_ROOT / args.predictions)
    traces_dir = args.traces_dir if args.traces_dir.is_absolute() else (REPO_ROOT / args.traces_dir)
    eval_md = args.eval_md if args.eval_md.is_absolute() else (REPO_ROOT / args.eval_md)
    usage_md = args.usage_md if args.usage_md.is_absolute() else (REPO_ROOT / args.usage_md)

    with open(req_csv, "r", encoding="utf-8") as f:
        req_rows = list(csv.DictReader(f))
    with open(pred_csv, "r", encoding="utf-8") as f:
        pred_map = {r["case_id"]: r for r in csv.DictReader(f)}

    record_dates = _index_all_sqlite_dates()
    all_valid_ids = _index_all_valid_ids()
    media_cache = load_media_cache(MEDIA_CACHE_PATH)
    settings = get_settings()
    eval_client = LLMClient(settings=settings)

    rate = 1.0 if args.judge_all else max(0.0, min(1.0, args.judge_sample_rate))
    rng = random.Random(args.seed)
    judge_ids: set[str]
    if rate >= 1.0:
        judge_ids = {r["case_id"] for r in req_rows if r["case_id"] in pred_map}
    elif rate <= 0.0:
        judge_ids = set()
    else:
        avail = [r["case_id"] for r in req_rows if r["case_id"] in pred_map]
        k = max(1, int(round(len(avail) * rate))) if avail else 0
        judge_ids = set(rng.sample(avail, k))

    print(
        f"Evaluating {len(req_rows)} cases (predictions={len(pred_map)}) | "
        f"Layer 2 Judge on {len(judge_ids)} cases via {settings.eval_provider}:{settings.eval_model}"
    )

    results: list[dict[str, Any]] = []
    for idx, req in enumerate(req_rows, 1):
        cid = req["case_id"]
        prow = pred_map.get(cid)
        l1 = _audit_layer1_case(req, prow, req_csv, record_dates, all_valid_ids)
        l2 = None
        if prow is not None and cid in judge_ids:
            try:
                l2 = _judge_layer2_case(
                    req,
                    prow,
                    media_cache,
                    eval_client,
                    settings.eval_provider,
                    settings.eval_model,
                    req_csv,
                )
            except Exception as exc:
                l2 = {
                    "creative_grounding_score": 0,
                    "ab_test_rigor_score": 0,
                    "rationale_completeness_score": 0,
                    "overall_score": 0,
                    "judge_pass": False,
                    "note": f"Judge error: {type(exc).__name__}: {exc}",
                }
        results.append({"case_id": cid, "layer1": l1, "layer2": l2})

    usage = _collect_usage_breakdown(traces_dir, eval_client, len(req_rows))
    _write_evaluation_md(eval_md, results, req_csv, pred_csv)
    _write_usage_md(usage_md, usage)

    l1_pass = sum(1 for r in results if r["layer1"]["layer1_pass"])
    l2_done = [r["layer2"] for r in results if r["layer2"] is not None]
    l2_pass = sum(1 for x in l2_done if x["judge_pass"])
    print(f"Layer 1 Pass: {l1_pass}/{len(results)}")
    if l2_done:
        print(f"Layer 2 Pass: {l2_pass}/{len(l2_done)}")
    print(f"Wrote {eval_md} and {usage_md}")


if __name__ == "__main__":
    main()
