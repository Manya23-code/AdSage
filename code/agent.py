"""Hybrid tool-using campaign agent orchestrator with Verified Evidence Ledger and self-repair."""

from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any

from config import DATASET_DIR, MEDIA_CACHE_PATH, TRACES_DIR, Settings, get_settings
from llm_client import LLMClient
from prompts import REPAIR_PROMPT_TEMPLATE, SYSTEM_PROMPT
from schemas import CaseOutput
from tools.db_tools import get_campaign_ads, get_case_brief_and_scopes, get_performance_and_tests
from tools.math_tools import (
    compute_ad_metrics,
    compute_block_projection,
    compute_test_feasibility,
    infer_output_requirements,
    validate_case_output,
)
from tools.media_inspector import inspect_media, load_media_cache


def _extract_json_object(text: str) -> dict[str, Any]:
    """Parse the first complete JSON object from LLM text, handling fences, trailing data, and trailing commas."""
    cleaned = text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, flags=re.DOTALL | re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    cleaned = re.sub(r",\s*([}\]])", r"\1", cleaned)
    decoder = json.JSONDecoder()

    def _try_raw_decode(src: str) -> dict[str, Any] | None:
        idx = 0
        while True:
            pos = src.find("{", idx)
            if pos == -1:
                return None
            try:
                obj, _ = decoder.raw_decode(src, pos)
                if isinstance(obj, dict):
                    return obj
            except json.JSONDecodeError:
                pass
            idx = pos + 1

    parsed = _try_raw_decode(cleaned)
    if parsed is not None:
        return parsed

    cleaned_ctrl = re.sub(r"[\x00-\x1f]+", " ", cleaned)
    parsed = _try_raw_decode(cleaned_ctrl)
    if parsed is not None:
        return parsed

    start = cleaned_ctrl.find("{")
    end = cleaned_ctrl.rfind("}")
    snippet = cleaned_ctrl[start : end + 1] if (start != -1 and end > start) else cleaned_ctrl
    obj = json.loads(snippet)
    if not isinstance(obj, dict):
        raise ValueError("Top-level JSON output must be an object.")
    return obj


def _sanitize_case_dict(raw_obj: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """Strip stray extra keys from CaseOutput / nested dicts so minor LLM key typos don't crash Pydantic."""
    warnings: list[str] = []
    allowed_top = {
        "case_id", "allocations_json", "unallocated_budget_usd", "decision_metrics_json",
        "creative_recommendations_json", "comparisons_json", "evidence_refs_json", "rationale",
    }
    obj = {k: v for k, v in raw_obj.items() if k in allowed_top}
    extra_top = set(raw_obj.keys()) - allowed_top
    if extra_top:
        warnings.append(f"Stripped stray top-level keys: {sorted(extra_top)}")

    if isinstance(obj.get("decision_metrics_json"), list):
        allowed_dm = {"ad_variant_id", "scope", "primary", "secondary", "spend_usd", "qualifying_outcomes"}
        allowed_p = {"name", "value", "unit", "status"}
        allowed_s = {"name", "value", "unit", "status", "operator", "limit", "meets_limit", "numerator", "denominator"}
        cleaned_dm = []
        for idx, item in enumerate(obj["decision_metrics_json"]):
            if not isinstance(item, dict):
                cleaned_dm.append(item)
                continue
            extra_dm = set(item.keys()) - allowed_dm
            if extra_dm:
                warnings.append(f"Stripped stray keys from decision_metrics_json[{idx}]: {sorted(extra_dm)}")
            d = {k: v for k, v in item.items() if k in allowed_dm}
            if isinstance(d.get("primary"), dict):
                d["primary"] = {k: v for k, v in d["primary"].items() if k in allowed_p}
            if isinstance(d.get("secondary"), dict):
                sec = {k: v for k, v in d["secondary"].items() if k in allowed_s}
                if sec.get("status") == "pending":
                    sec.pop("numerator", None)
                    sec.pop("denominator", None)
                d["secondary"] = sec
            cleaned_dm.append(d)
        obj["decision_metrics_json"] = cleaned_dm

    if isinstance(obj.get("creative_recommendations_json"), list):
        allowed_cr = {"ad_variant_id", "element", "proposed_change", "reference", "reason", "source_id"}
        obj["creative_recommendations_json"] = [
            {k: v for k, v in x.items() if k in allowed_cr} if isinstance(x, dict) else x
            for x in obj["creative_recommendations_json"]
        ]

    if isinstance(obj.get("comparisons_json"), list):
        allowed_cp = {
            "status", "comparison_id", "arms", "varied", "held_fixed", "finding", "decision_rule",
            "estimated_cost_usd", "available_for_test_usd", "fits_budget", "fits_deadline",
        }
        obj["comparisons_json"] = [
            {k: v for k, v in x.items() if k in allowed_cp} if isinstance(x, dict) else x
            for x in obj["comparisons_json"]
        ]

    return obj, warnings


def _summarize_brief(brief_text: str) -> str:
    """Keep primary metric and qualifying outcome lines compact."""
    keep: list[str] = []
    for ln in brief_text.splitlines():
        s = ln.strip()
        if s.startswith("# ") or "Primary metric" in s or "Qualifying outcome" in s:
            keep.append(s)
    if not keep:
        keep = [ln.strip() for ln in brief_text.splitlines() if ln.strip()][:8]
    return "\n".join(keep)


def _compute_effective_forward_cap(
    scope_row: dict[str, Any],
    effective_limits_by_pair: dict[tuple[str, str], dict[str, Any]],
    ad_id: str,
) -> dict[str, Any]:
    """Compute effective forward cap from scope and active ad_limit without subtracting historical spend."""
    sid = scope_row["scope_id"]
    if scope_row.get("eligible") != 1:
        return {"effective_forward_cap_usd": 0.0, "cap_note": "ineligible scope"}
    sc_cap = float(scope_row["max_spend_usd"]) if scope_row.get("max_spend_usd") is not None else None
    lim = effective_limits_by_pair.get((sid, ad_id))
    lim_cap = float(lim["max_spend_usd"]) if (lim and lim.get("max_spend_usd") is not None) else None

    caps = [c for c in (sc_cap, lim_cap) if c is not None]
    eff_cap = min(caps) if caps else None

    note = None
    if lim:
        reason_l = (lim.get("reason") or "").lower()
        flags = []
        if "no partial" in reason_l or "indivisible" in reason_l or "full block" in reason_l:
            flags.append("indivisible_block")
        if lim.get("remaining_capacity") is not None:
            flags.append(f"remaining_capacity={lim['remaining_capacity']}")
        if "contribution" in reason_l:
            flags.append("has_signed_contribution_terms")
        if flags:
            note = "; ".join(flags) + f" ({lim['limit_id']})"
    return {"effective_forward_cap_usd": eff_cap, "cap_note": note}


def _compact_precomputed_metrics(
    req: dict[str, Any],
    perf: dict[str, Any],
    ctx: dict[str, Any],
) -> list[dict[str, Any]]:
    """Pre-compute deterministic metrics per (scope_id, ad_id) across eligible case deliveries."""
    scopes_by_id = {s["scope_id"]: s for s in ctx.get("scopes", [])}
    eff_limits_by_pair = {
        (l["scope_id"], l["ad_id"]): l for l in ctx.get("latest_effective_limits", [])
    }

    by_pair: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for d in perf.get("deliveries", []):
        if d.get("source_kind") == "case_scope" and scopes_by_id.get(d["scope_id"], {}).get("eligible") == 1:
            by_pair.setdefault((d["scope_id"], d["ad_id"]), []).append(d)

    ov = float(req["outcome_value_usd"]) if req.get("outcome_value_usd") else None
    ic = float(req["incentive_cost_usd"]) if req.get("incentive_cost_usd") else 0.0
    event_name = req["success_event"]
    sec_name = req["secondary_metric"]
    sec_op = req["secondary_operator"]
    sec_lim = float(req["secondary_limit_pct"])

    summaries: list[dict[str, Any]] = []
    for (sid, aid), dels in sorted(by_pair.items()):
        spend = sum(float(d["spend_usd"]) for d in dels)
        dids = [d["delivery_id"] for d in dels]

        out_recs = [perf["outcomes_by_delivery"].get(did, {}).get(event_name) for did in dids]
        out_recs = [o for o in out_recs if o is not None]
        if not out_recs:
            q_out, out_status, out_ids = None, "unavailable", []
        elif any(o["status"] == "pending" for o in out_recs):
            q_out, out_status, out_ids = None, "pending", [o["report_id"] for o in out_recs]
        else:
            q_out, out_status, out_ids = sum(int(o["count"]) for o in out_recs), "confirmed", [o["report_id"] for o in out_recs]

        sec_recs = [perf["secondary_by_delivery"].get(did, {}).get(sec_name) for did in dids]
        sec_recs = [s for s in sec_recs if s is not None]
        if not sec_recs:
            sec_num, sec_den, sec_status, sec_ids, sec_settles = None, None, "unavailable", [], []
        elif any(s["status"] == "pending" for s in sec_recs):
            sec_num, sec_den, sec_status = None, None, "pending"
            sec_ids = [s["report_id"] for s in sec_recs]
            sec_settles = [s["settles_on"] for s in sec_recs if s.get("settles_on")]
        else:
            sec_num = sum(int(s["numerator"]) for s in sec_recs)
            sec_den = sum(int(s["denominator"]) for s in sec_recs)
            sec_status = "confirmed"
            sec_ids = [s["report_id"] for s in sec_recs]
            sec_settles = []

        cap_info = _compute_effective_forward_cap(scopes_by_id[sid], eff_limits_by_pair, aid)

        if req["objective"] == "net_value" and ov is None:
            sec_only = compute_ad_metrics(
                objective="max_confirmed_outcomes",
                spend_usd=spend,
                qualifying_outcomes=q_out,
                outcome_status=out_status,
                secondary_numerator=sec_num,
                secondary_denominator=sec_den,
                secondary_status=sec_status,
                secondary_operator=sec_op,
                secondary_limit_pct=sec_lim,
                secondary_metric_name=sec_name,
            )["secondary"]
            item = {
                "scope_id": sid,
                "ad_id": aid,
                "dids": dids,
                "historical_spend_usd": round(spend, 2),
                "effective_forward_cap_usd": cap_info["effective_forward_cap_usd"],
                "outcomes": q_out,
                "out_ids": out_ids,
                "sec_ids": sec_ids,
                "primary": {"name": "net_value", "val": None, "status": "needs_block_projection"},
                "sec": {
                    "val": sec_only["value"],
                    "status": sec_only["status"],
                    "meets": sec_only["meets_limit"],
                    **({"num": sec_num, "den": sec_den} if sec_status == "confirmed" else {}),
                },
            }
        else:
            calc = compute_ad_metrics(
                objective=req["objective"],
                spend_usd=spend,
                qualifying_outcomes=q_out,
                outcome_status=out_status,
                secondary_numerator=sec_num,
                secondary_denominator=sec_den,
                secondary_status=sec_status,
                secondary_operator=sec_op,
                secondary_limit_pct=sec_lim,
                outcome_value_usd=ov,
                incentive_cost_usd=ic,
                secondary_metric_name=sec_name,
            )
            item = {
                "scope_id": sid,
                "ad_id": aid,
                "dids": dids,
                "historical_spend_usd": calc["spend_usd"],
                "effective_forward_cap_usd": cap_info["effective_forward_cap_usd"],
                "outcomes": calc["qualifying_outcomes"],
                "out_ids": out_ids,
                "sec_ids": sec_ids,
                "primary": {"val": calc["primary"]["value"], "status": calc["primary"]["status"]},
                "sec": {
                    "val": calc["secondary"]["value"],
                    "status": calc["secondary"]["status"],
                    "meets": calc["secondary"]["meets_limit"],
                    **({"num": sec_num, "den": sec_den} if sec_status == "confirmed" else {}),
                },
            }
            if "net_value_per_dollar" in calc:
                item["ranking_helper_net_value_per_dollar"] = calc["net_value_per_dollar"]

        if cap_info["cap_note"]:
            item["cap_note"] = cap_info["cap_note"]
        if sec_settles:
            item["sec_settles_on"] = sec_settles
        summaries.append(item)
    return summaries


def build_verified_evidence_ledger(
    case_id: str,
    requests_csv_path: Path,
    media_cache: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    """Assemble ultra-compact Verified Evidence Ledger (~1.5k–3k tokens) + raw context."""
    ctx = get_case_brief_and_scopes(case_id, requests_csv_path)
    req = ctx["request"]
    as_of = req["as_of"]
    perf = get_performance_and_tests(case_id, as_of)
    ads = get_campaign_ads(req["campaign_id"])

    precomputed = _compact_precomputed_metrics(req, perf, ctx)

    obj_name = req["objective"]

    def _pair_sort_key(item: dict[str, Any]) -> tuple[int, float]:
        is_passing = 0 if (item["sec"]["meets"] is True and item["primary"]["val"] is not None) else 1
        if item["primary"]["val"] is None:
            return (2, 0.0)
        if obj_name == "cost_per_outcome":
            return (is_passing, float(item["primary"]["val"]))
        if obj_name == "net_value":
            ratio = item.get("ranking_helper_net_value_per_dollar")
            return (is_passing, -float(ratio if ratio is not None else item["primary"]["val"]))
        return (is_passing, -float(item["primary"]["val"]))

    precomputed.sort(key=_pair_sort_key)

    q_lower = (req.get("question") or "").lower()
    is_block_mode = any(
        tok in q_lower
        for tok in ("no partial blocks", "full-budget alternatives", "indivisible", "at most one complete block", "at most one full")
    )
    greedy_baseline: dict[str, Any] | None = None
    if not is_block_mode and float(req["budget_usd"]) > 0:
        rem_budget = float(req["budget_usd"])
        scopes_by_id = {s["scope_id"]: s for s in ctx["scopes"]}
        scope_rem: dict[str, float] = {
            s["scope_id"]: float(s["max_spend_usd"]) if s["max_spend_usd"] is not None else rem_budget
            for s in ctx["scopes"]
            if s["eligible"] == 1
        }
        eff_limits_by_pair = {(l["scope_id"], l["ad_id"]): l for l in ctx.get("latest_effective_limits", [])}
        scope_has_winner: dict[str, bool] = {}
        scope_ad_capped: dict[str, bool] = {}
        baseline_allocs: list[dict[str, Any]] = []
        for item in precomputed:
            if rem_budget <= 1e-6:
                break
            if item["sec"]["meets"] is not True or item["primary"]["status"] != "confirmed":
                continue
            sid = item["scope_id"]
            aid = item["ad_id"]
            if scope_has_winner.get(sid) and not scope_ad_capped.get(sid):
                continue
            s_avail = scope_rem.get(sid, 0.0)
            eff_cap = item.get("effective_forward_cap_usd")
            ad_avail = float(eff_cap) if eff_cap is not None else s_avail
            alloc = min(rem_budget, s_avail, ad_avail)
            if alloc > 1e-6:
                alloc_clean = int(alloc) if float(alloc).is_integer() else round(alloc, 2)
                baseline_allocs.append({"ad_variant_id": aid, "scope_id": sid, "allocation_usd": alloc_clean})
                rem_budget = round(rem_budget - alloc, 6)
                scope_rem[sid] = round(s_avail - alloc, 6)
                scope_has_winner[sid] = True
                lim_row = eff_limits_by_pair.get((sid, aid))
                if lim_row and lim_row.get("max_spend_usd") is not None and float(lim_row["max_spend_usd"]) < (float(scopes_by_id[sid]["max_spend_usd"]) if scopes_by_id[sid]["max_spend_usd"] is not None else 1e9):
                    scope_ad_capped[sid] = True
        greedy_baseline = {
            "mode": "standard_efficiency_greedy",
            "allocations": baseline_allocs,
            "unallocated_budget_usd": int(rem_budget) if float(rem_budget).is_integer() else round(rem_budget, 2),
        }

    # Compact scope list
    compact_scopes = [
        {
            "scope_id": s["scope_id"],
            "region": s["region"],
            "country": s["country"],
            "platform": s["platform"],
            "channel": s["channel"],
            "os": s["os"],
            "lang": s["language"],
            "audience": s["audience"],
            "eligible": s["eligible"],
            "forward_max_spend_usd": s["max_spend_usd"],
        }
        for s in ctx["scopes"]
    ]

    # Compact deliveries (only essential identifiers, funnel counts, and video segments; primary/secondary are in pair_metrics)
    compact_deliveries = []
    for d in perf["deliveries"]:
        did = d["delivery_id"]
        funnels = {
            ev: f"{f['report_id']}:{f['count']}"
            for ev, f in perf["funnel_by_delivery"].get(did, {}).items()
        }
        vsegs = [
            f"{vs['segment_report_id']}|{vs['timestamp_range']}|{vs['playbacks_at_start']}->{vs['playbacks_at_end']}|cta={vs['cta_clicks']}(per100={vs['cta_clicks_per_100_playbacks']})"
            for vs in perf["video_segments_by_delivery"].get(did, [])
        ]
        d_entry: dict[str, Any] = {
            "id": did,
            "scope": d["scope_id"],
            "ad": d["ad_id"],
            "date": d["delivery_date"],
            "impr": d["impressions"],
            "clicks": d["clicks"],
            "historical_spend_usd": d["spend_usd"],
        }
        if d.get("source_kind") != "case_scope":
            d_entry["kind"] = d["source_kind"]
            d_entry["outcomes"] = {
                ev: f"{o['report_id']}:{o['count']}({o['status']})"
                for ev, o in perf["outcomes_by_delivery"].get(did, {}).items()
            }
            d_entry["sec"] = {
                m: f"{s['report_id']}:{s['numerator']}/{s['denominator']}({s['value_pct']}%,{s['status']})"
                for m, s in perf["secondary_by_delivery"].get(did, {}).items()
            }
        if funnels:
            d_entry["funnel"] = funnels
        if vsegs:
            d_entry["vsegs"] = vsegs
        compact_deliveries.append(d_entry)

    # Compact ads: keep full details for delivered ads (+ peer ads); brief metadata for undelivered campaign ads
    seen_ad_ids = {d["ad_id"] for d in perf["deliveries"]}
    compact_ads = []
    for a in ads:
        is_relevant = (a["ad_id"] in seen_ad_ids) or (a["ad_source"] == "peer")
        ad_entry: dict[str, Any] = {
            "ad_id": a["ad_id"],
            "source": a["ad_source"],
            "brand": a["brand"],
            "cta": a["cta"],
        }
        if is_relevant:
            ad_entry["copy"] = a["ad_copy"]
            if a["media_paths"]:
                ad_entry["media"] = a["media_paths"]
                summaries = [media_cache[mp]["summary"] for mp in a["media_paths"] if mp in media_cache]
                if summaries:
                    ad_entry["vlm_summary"] = " | ".join(summaries)
                for mp in a["media_paths"]:
                    if mp in media_cache and media_cache[mp].get("timestamped_scenes"):
                        ad_entry["scenes"] = media_cache[mp]["timestamped_scenes"]
        else:
            ad_entry["copy_preview"] = (a["ad_copy"] or "")[:120]
            if a["media_paths"]:
                ad_entry["has_media"] = True
        compact_ads.append(ad_entry)

    compact_req = {k: v for k, v in req.items() if v != ""}

    req_flags = infer_output_requirements(ctx)
    ledger: dict[str, Any] = {
        "request": compact_req,
        "required_fields_guide": {
            "creative_recommendations_required": req_flags["asks_creative"],
            "proposed_test_required": req_flags["asks_proposed_test"],
            "test_pricing_keys_required": req_flags["has_test_pricing"],
            "test_deadline_key_required": req_flags["has_test_deadline"],
            "is_block_mode": is_block_mode,
        },
        "brief": _summarize_brief(ctx["campaign_brief"]["text"]),
        "exact_brief_source_id": ctx["campaign_brief"]["filename"],
        "scopes": compact_scopes,
        "pair_metrics": precomputed,
        "deliveries": compact_deliveries,
        "ads": compact_ads,
    }
    if greedy_baseline is not None:
        ledger["greedy_allocation_baseline"] = greedy_baseline
    if ctx["ad_limits"]:
        latest_eff_ids = {l["limit_id"] for l in ctx.get("latest_effective_limits", [])}
        ledger["ad_limits"] = [
            {
                "limit_id": l["limit_id"],
                "scope": l["scope_id"],
                "ad": l["ad_id"],
                "forward_max_spend_usd": l["max_spend_usd"],
                "cap": l["remaining_capacity"],
                "effective_on": l["effective_on"],
                "is_effective": l["is_effective_at_cutoff"],
                "is_latest_effective": l["limit_id"] in latest_eff_ids,
                "reason": l["reason"],
            }
            for l in ctx["ad_limits"]
        ]
    if perf["ab_tests"]:
        deliv_map = {d["delivery_id"]: d for d in perf["deliveries"]}
        ev_name = req["success_event"]
        sec_name = req["secondary_metric"]
        sec_op = req["secondary_operator"]
        sec_lim = float(req["secondary_limit_pct"])
        ov = float(req["outcome_value_usd"]) if req.get("outcome_value_usd") else None
        ic = float(req["incentive_cost_usd"]) if req.get("incentive_cost_usd") else 0.0
        enriched_tests = []
        for comp in perf["ab_tests"]:
            arms_enriched = []
            for arm in comp["arms"]:
                did = arm["delivery_id"]
                d = deliv_map.get(did, {})
                out_r = perf["outcomes_by_delivery"].get(did, {}).get(ev_name)
                sec_r = perf["secondary_by_delivery"].get(did, {}).get(sec_name)
                spend_d = float(d.get("spend_usd", 0.0)) if d else 0.0
                out_cnt = out_r["count"] if out_r else None
                out_st = out_r["status"] if out_r else "unavailable"
                sec_num = sec_r["numerator"] if sec_r else None
                sec_den = sec_r["denominator"] if sec_r else None
                sec_st = sec_r["status"] if sec_r else "unavailable"

                if req["objective"] == "net_value" and ov is None:
                    calc_arm = compute_ad_metrics(
                        objective="max_confirmed_outcomes",
                        spend_usd=spend_d,
                        qualifying_outcomes=out_cnt,
                        outcome_status=out_st,
                        secondary_numerator=sec_num,
                        secondary_denominator=sec_den,
                        secondary_status=sec_st,
                        secondary_operator=sec_op,
                        secondary_limit_pct=sec_lim,
                        secondary_metric_name=sec_name,
                    )
                    prim_val = out_cnt
                else:
                    calc_arm = compute_ad_metrics(
                        objective=req["objective"],
                        spend_usd=spend_d,
                        qualifying_outcomes=out_cnt,
                        outcome_status=out_st,
                        secondary_numerator=sec_num,
                        secondary_denominator=sec_den,
                        secondary_status=sec_st,
                        secondary_operator=sec_op,
                        secondary_limit_pct=sec_lim,
                        outcome_value_usd=ov,
                        incentive_cost_usd=ic,
                        secondary_metric_name=sec_name,
                    )
                    prim_val = calc_arm["primary"]["value"]

                meets_val = calc_arm["secondary"]["meets_limit"]
                meets_label: Any = meets_val if meets_val is not None else sec_st
                arms_enriched.append(
                    {
                        **arm,
                        "ad_id": d.get("ad_id"),
                        "scope_id": d.get("scope_id"),
                        "spend_usd": spend_d,
                        "outcomes": out_cnt,
                        "primary_val": prim_val,
                        "cost_per_outcome": round(spend_d / out_cnt, 2) if (out_cnt and out_cnt > 0) else None,
                        "sec_pct": calc_arm["secondary"]["value"],
                        "sec_num": sec_num,
                        "sec_den": sec_den,
                        "meets_secondary_limit": meets_label,
                    }
                )
            # Compute primary_rank within comparison (1 = best)
            valid_vals = [a["primary_val"] for a in arms_enriched if a["primary_val"] is not None]
            reverse_rank = req["objective"] in {"net_value", "max_confirmed_outcomes"}
            sorted_vals = sorted(valid_vals, reverse=reverse_rank)
            for a in arms_enriched:
                a["primary_rank"] = (sorted_vals.index(a["primary_val"]) + 1) if a["primary_val"] is not None else None
            enriched_tests.append({**comp, "arms": arms_enriched})
        ledger["ab_tests"] = enriched_tests

    return ledger, ctx, perf, ads


# Use standard single-type JSON Schema types (Groq/OpenAI-compatible strict function calling)
TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "name": "fetch_extra_deliveries",
        "description": "Fetch delivery, outcome, secondary, and scope records (<= as_of) for external delivery_ids mentioned in the question.",
        "parameters": {
            "type": "object",
            "properties": {
                "delivery_ids": {"type": "array", "items": {"type": "string"}}
            },
            "required": ["delivery_ids"],
        },
    },
    {
        "name": "inspect_creative_media",
        "description": "ONLY call if an ad with media is missing vlm_summary in ledger.ads (cached media are already pre-loaded in ledger.ads).",
        "parameters": {
            "type": "object",
            "properties": {"ad_id": {"type": "string"}},
            "required": ["ad_id"],
        },
    },
    {
        "name": "compute_ad_metrics",
        "description": "Compute metrics ONLY for external/synthetic deliveries not already in ledger.pair_metrics (do NOT call for pairs already in pair_metrics, and NEVER pass proposed forward budget as spend_usd).",
        "parameters": {
            "type": "object",
            "properties": {
                "objective": {"type": "string", "enum": ["cost_per_outcome", "net_value", "max_confirmed_outcomes"]},
                "spend_usd": {"type": "number"},
                "qualifying_outcomes": {"type": "integer"},
                "outcome_status": {"type": "string"},
                "secondary_numerator": {"type": "integer"},
                "secondary_denominator": {"type": "integer"},
                "secondary_status": {"type": "string"},
                "secondary_operator": {"type": "string", "enum": ["<=", ">="]},
                "secondary_limit_pct": {"type": "number"},
                "outcome_value_usd": {"type": "number"},
                "incentive_cost_usd": {"type": "number"},
                "secondary_metric_name": {"type": "string"},
            },
            "required": ["objective", "spend_usd", "qualifying_outcomes"],
        },
    },
    {
        "name": "compute_block_projection",
        "description": "Compute floor(reservation_price * hist_outcomes / hist_spend) and projected net value for fixed-price blocks.",
        "parameters": {
            "type": "object",
            "properties": {
                "reservation_price": {"type": "number"},
                "hist_outcomes": {"type": "integer"},
                "hist_spend": {"type": "number"},
                "signed_contribution_per_order": {"type": "number"},
                "incentive_cost_usd": {"type": "number"},
            },
            "required": ["reservation_price", "hist_outcomes", "hist_spend"],
        },
    },
    {
        "name": "compute_test_feasibility",
        "description": "Compute estimated_cost_usd, fits_budget, capacity check, delivery_days, result_date, and fits_deadline for a proposed test.",
        "parameters": {
            "type": "object",
            "properties": {
                "arm_cost": {"type": "number"},
                "num_arms": {"type": "integer"},
                "setup_fee": {"type": "number"},
                "available_budget": {"type": "number"},
                "start_date": {"type": "string"},
                "needed_per_arm": {"type": "integer"},
                "available_per_arm": {"type": "integer"},
                "daily_cap_per_arm": {"type": "integer"},
                "review_days": {"type": "integer"},
                "deadline_date": {"type": "string"},
            },
            "required": ["arm_cost", "num_arms", "setup_fee", "available_budget"],
        },
    },
]


def solve_case(
    case_id: str,
    *,
    requests_csv_path: Path,
    llm_client: LLMClient,
    settings: Settings | None = None,
    media_cache: dict[str, Any] | None = None,
    traces_dir: Path = TRACES_DIR,
    max_repair_retries: int = 2,
) -> tuple[CaseOutput, dict[str, Any]]:
    """Run hybrid ledger + tool-calling + self-repair loop for one case_id and save trace."""
    t0 = time.monotonic()
    cfg = settings or get_settings()
    cache = media_cache if media_cache is not None else load_media_cache(MEDIA_CACHE_PATH)

    ledger, ctx, perf, ads = build_verified_evidence_ledger(case_id, requests_csv_path, cache)
    req = ctx["request"]
    as_of = req["as_of"]
    ads_by_id = {a["ad_id"]: a for a in ads}
    active_perf = dict(perf)

    def _fetch_extra_deliveries(delivery_ids: list[str]) -> dict[str, Any]:
        extra = get_performance_and_tests(case_id, as_of, extra_delivery_ids=delivery_ids)
        existing_dids = {d["delivery_id"] for d in active_perf.get("deliveries", [])}
        for d in extra.get("deliveries", []):
            if d["delivery_id"] not in existing_dids:
                active_perf.setdefault("deliveries", []).append(d)
                existing_dids.add(d["delivery_id"])
        for k in ("outcomes_by_delivery", "funnel_by_delivery", "secondary_by_delivery", "video_segments_by_delivery"):
            active_perf.setdefault(k, {}).update(extra.get(k, {}))
        existing_sids = {s["scope_id"] for s in active_perf.get("extra_scopes", [])}
        for s in extra.get("extra_scopes", []):
            if s["scope_id"] not in existing_sids:
                active_perf.setdefault("extra_scopes", []).append(s)
        return {
            "deliveries": [d for d in extra["deliveries"] if d["delivery_id"] in set(delivery_ids) or d.get("source_kind") == "ab_test_sibling"],
            "extra_scopes": extra["extra_scopes"],
            "outcomes_by_delivery": {did: extra["outcomes_by_delivery"][did] for did in delivery_ids if did in extra["outcomes_by_delivery"]},
            "funnel_by_delivery": {did: extra["funnel_by_delivery"][did] for did in delivery_ids if did in extra["funnel_by_delivery"]},
            "secondary_by_delivery": {did: extra["secondary_by_delivery"][did] for did in delivery_ids if did in extra["secondary_by_delivery"]},
            "ab_tests": extra["ab_tests"],
            "video_segments_by_delivery": {did: extra["video_segments_by_delivery"][did] for did in delivery_ids if did in extra["video_segments_by_delivery"]},
        }

    def _inspect_creative_media(ad_id: str) -> dict[str, Any]:
        ad = ads_by_id.get(ad_id)
        if not ad:
            return {"error": f"Unknown ad_id {ad_id!r} for campaign {req['campaign_id']}"}
        if not ad["media_paths"]:
            return {"ad_id": ad_id, "media_paths": [], "note": "Text-only ad with no media files."}
        vsegs = []
        for d in active_perf.get("deliveries", []):
            if d["ad_id"] == ad_id:
                vsegs.extend(active_perf.get("video_segments_by_delivery", {}).get(d["delivery_id"], []))
        results = []
        for mp in ad["media_paths"]:
            results.append(
                inspect_media(
                    mp,
                    llm_client=llm_client,
                    settings=cfg,
                    video_segments=vsegs or None,
                    ad_copy=ad.get("ad_copy"),
                    case_id=case_id,
                )
            )
        return {"ad_id": ad_id, "media_facts": results}

    handlers = {
        "fetch_extra_deliveries": _fetch_extra_deliveries,
        "inspect_creative_media": _inspect_creative_media,
        "compute_ad_metrics": compute_ad_metrics,
        "compute_block_projection": compute_block_projection,
        "compute_test_feasibility": compute_test_feasibility,
    }

    ledger_json = json.dumps(ledger, ensure_ascii=False, separators=(",", ":"))
    user_prompt = (
        f"Return ONE compact single-line CaseOutput JSON object for {case_id}.\n"
        "pair_metrics and ledger.ads (vlm_summary) already include pre-computed metrics and cached VLM summaries—only call tools "
        "for extra_deliveries, uncached media, block projections, or test feasibility. Follow ledger.required_fields_guide.\n\n"
        f"LEDGER:\n{ledger_json}"
    )

    raw_text, tool_trace = llm_client.run_tool_loop(
        user_prompt=user_prompt,
        system_prompt=SYSTEM_PROMPT,
        tool_schemas=TOOL_SCHEMAS,
        tool_handlers=handlers,
        provider=cfg.agent_provider,
        model=cfg.agent_model,
        max_turns=8,
        case_id=case_id,
        purpose="agent_solve",
    )

    verifier_checks: list[dict[str, Any]] = []
    parsed_output: CaseOutput | None = None
    last_text = raw_text
    retries_used = 0

    for attempt in range(max_repair_retries + 1):
        errors: list[str] = []
        sanitize_warnings: list[str] = []
        try:
            raw_dict = _extract_json_object(last_text)
            candidate_dict, sanitize_warnings = _sanitize_case_dict(raw_dict)
            parsed_output = CaseOutput.model_validate(candidate_dict)
            val = validate_case_output(parsed_output.model_dump(), ctx, active_perf, campaign_ads=ads)
            all_warnings = sanitize_warnings + val.get("warnings", [])
            verifier_checks.append({"attempt": attempt, "schema_ok": True, "valid": val["valid"], "errors": val["errors"], "warnings": all_warnings})
            if val["valid"]:
                break
            errors = val["errors"]
        except Exception as exc:
            parsed_output = None
            err_msg = f"{type(exc).__name__}: {exc}"
            verifier_checks.append({"attempt": attempt, "schema_ok": False, "valid": False, "errors": [err_msg], "warnings": sanitize_warnings})
            errors = [err_msg]

        if attempt < max_repair_retries:
            retries_used += 1
            repair_prompt = REPAIR_PROMPT_TEMPLATE.format(
                errors="\n".join(f"- {e}" for e in errors),
                previous_output=last_text[:2800],
            )
            # Route repairs to groq:120b or gemini-3.5-flash-lite (JSON mode) before weak gpt-oss-20b
            est_r = llm_client._estimate_payload_tokens(
                [{"content": user_prompt + "\n\n" + repair_prompt}], SYSTEM_PROMPT, None
            )
            routes = llm_client.select_agent_routes(cfg.agent_provider, cfg.agent_model, est_r, allow_cross_provider=True)
            # Prefer gemini-3.5-flash-lite (strict JSON mode) or gpt-oss-120b over gpt-oss-20b
            repair_provider, repair_model = routes[0]
            for rp, rm in routes:
                if (rp == "gemini" and rm != "gemini-3.5-flash") or rm == "openai/gpt-oss-120b":
                    repair_provider, repair_model = rp, rm
                    break
            repair_resp = llm_client.generate(
                messages=[
                    {"role": "user", "content": user_prompt + "\n\n" + repair_prompt},
                ],
                provider=repair_provider,
                model=repair_model,
                system_prompt=SYSTEM_PROMPT,
                tools=None,
                response_mime_type="application/json",
                purpose="agent_repair",
                case_id=case_id,
            )
            last_text = repair_resp.text

    if parsed_output is None:
        raise RuntimeError(f"Failed to produce valid CaseOutput schema for {case_id}: {verifier_checks[-1]}")

    latency_sec = round(time.monotonic() - t0, 3)
    token_usage = llm_client.ledger.case_summary(case_id)

    trace_data = {
        "case_id": case_id,
        "campaign_id": req["campaign_id"],
        "as_of": as_of,
        "objective": req["objective"],
        "latency_sec": latency_sec,
        "prompt_char_len": len(user_prompt),
        "tool_calls": tool_trace,
        "verifier_checks": verifier_checks,
        "retries": retries_used,
        "token_usage": token_usage,
        "final_output": parsed_output.to_csv_row(),
    }

    traces_dir.mkdir(parents=True, exist_ok=True)
    trace_path = traces_dir / f"{case_id}.json"
    trace_path.write_text(json.dumps(trace_data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    return parsed_output, trace_data
