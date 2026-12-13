"""Benchmark scorecard comparing agent predictions against dataset/sample_output.csv."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

CODE_DIR = Path(__file__).resolve().parent
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

from config import DATASET_DIR, REPO_ROOT, TRACES_DIR
from tools.db_tools import get_case_brief_and_scopes, get_performance_and_tests
from tools.math_tools import validate_case_output


def _load_csv_map(path: Path) -> dict[str, dict[str, str]]:
    with open(path, "r", encoding="utf-8") as f:
        return {r["case_id"]: r for r in csv.DictReader(f)}


def _alloc_set(row: dict[str, str]) -> dict[tuple[str, str], float]:
    items = json.loads(row["allocations_json"])
    out: dict[tuple[str, str], float] = {}
    for a in items:
        key = (a["ad_variant_id"], a["scope"]["scope_id"])
        out[key] = out.get(key, 0.0) + float(a["allocation_usd"])
    return out


def _num_close(a: Any, b: Any, tol: float = 0.05) -> bool:
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    return abs(float(a) - float(b)) <= tol


def run_benchmark(
    pred_csv: Path,
    gold_csv: Path,
    requests_csv: Path,
    traces_dir: Path,
) -> dict[str, Any]:
    gold = _load_csv_map(gold_csv)
    pred = _load_csv_map(pred_csv)

    total = len(gold)
    present = 0
    valid_count = 0
    alloc_exact = 0
    alloc_set_match = 0
    unalloc_exact = 0

    dm_gold_pairs = 0
    dm_covered_pairs = 0
    dm_prim_exact = 0
    dm_sec_exact = 0
    dm_count_exact = 0

    comp_analyzed_match = 0
    comp_proposed_match = 0
    comp_fits_budget_total = 0
    comp_fits_budget_match = 0
    comp_fits_deadline_total = 0
    comp_fits_deadline_match = 0

    crea_presence_match = 0
    crea_ad_match = 0

    failure_cats: Counter[str] = Counter()
    mismatches: list[dict[str, Any]] = []

    total_tokens = 0
    total_cost = 0.0
    total_latency = 0.0
    trace_count = 0

    for cid, g in gold.items():
        if cid not in pred:
            failure_cats["missing_prediction"] += 1
            mismatches.append({"case_id": cid, "diffs": ["missing from predictions CSV"]})
            continue
        present += 1
        p = pred[cid]
        diffs: list[str] = []

        # Validator check (trace or live re-check)
        tr_path = traces_dir / f"{cid}.json"
        is_valid = False
        if tr_path.exists():
            tr = json.loads(tr_path.read_text(encoding="utf-8"))
            trace_count += 1
            tu = tr.get("token_usage") or {}
            total_tokens += int(tu.get("total_tokens", 0))
            total_cost += float(tu.get("estimated_cost_usd", 0.0))
            total_latency += float(tr.get("latency_sec", 0.0))
            vcs = tr.get("verifier_checks") or []
            is_valid = bool(vcs and vcs[-1].get("valid"))
        else:
            ctx = get_case_brief_and_scopes(cid, requests_csv)
            perf = get_performance_and_tests(cid, ctx["request"]["as_of"])
            p_dict = {
                "case_id": p["case_id"],
                "allocations_json": json.loads(p["allocations_json"]),
                "unallocated_budget_usd": float(p["unallocated_budget_usd"]),
                "decision_metrics_json": json.loads(p["decision_metrics_json"]),
                "creative_recommendations_json": json.loads(p["creative_recommendations_json"]),
                "comparisons_json": json.loads(p["comparisons_json"]),
                "evidence_refs_json": json.loads(p["evidence_refs_json"]),
                "rationale": p["rationale"],
            }
            is_valid = validate_case_output(p_dict, ctx, perf)["valid"]

        if is_valid:
            valid_count += 1
        else:
            failure_cats["validator_failed"] += 1
            diffs.append("validator=False")

        # Allocations & Unallocated
        ga = _alloc_set(g)
        pa = _alloc_set(p)
        if set(ga.keys()) == set(pa.keys()):
            alloc_set_match += 1
            if all(_num_close(ga[k], pa[k], tol=0.01) for k in ga):
                alloc_exact += 1
            else:
                failure_cats["allocation_amount_mismatch"] += 1
                diffs.append(f"alloc_usd pred={pa} vs gold={ga}")
        else:
            failure_cats["allocation_target_mismatch"] += 1
            diffs.append(f"alloc pred={pa} vs gold={ga}")

        gu = float(g["unallocated_budget_usd"])
        pu = float(p["unallocated_budget_usd"])
        if _num_close(gu, pu, tol=0.01):
            unalloc_exact += 1
        else:
            failure_cats["unallocated_mismatch"] += 1
            diffs.append(f"unalloc pred={pu} vs gold={gu}")

        # Decision Metrics
        gm = {(m["scope"]["scope_id"], m["ad_variant_id"]): m for m in json.loads(g["decision_metrics_json"])}
        pm = {(m["scope"]["scope_id"], m["ad_variant_id"]): m for m in json.loads(p["decision_metrics_json"])}
        if len(gm) == len(pm):
            dm_count_exact += 1
        dm_gold_pairs += len(gm)
        case_dm_issues = 0
        for k, gv in gm.items():
            pv = pm.get(k)
            if pv is None:
                case_dm_issues += 1
                continue
            dm_covered_pairs += 1
            p_ok = _num_close(pv["primary"]["value"], gv["primary"]["value"], tol=0.05) and (
                pv["primary"]["status"] == gv["primary"]["status"]
            )
            s_ok = (
                _num_close(pv["secondary"]["value"], gv["secondary"]["value"], tol=0.05)
                and pv["secondary"]["status"] == gv["secondary"]["status"]
                and pv["secondary"]["meets_limit"] == gv["secondary"]["meets_limit"]
            )
            if p_ok:
                dm_prim_exact += 1
            if s_ok:
                dm_sec_exact += 1
            if not (p_ok and s_ok):
                case_dm_issues += 1
        if case_dm_issues > 0:
            failure_cats["decision_metrics_mismatch"] += 1
            diffs.append(f"dm_issues={case_dm_issues}/{len(gm)} (pred_n={len(pm)}, gold_n={len(gm)})")

        # Comparisons
        gc = json.loads(g["comparisons_json"])
        pc = json.loads(p["comparisons_json"])
        g_an = sorted([c["comparison_id"] for c in gc if c.get("status") == "analyzed" and c.get("comparison_id")])
        p_an = sorted([c["comparison_id"] for c in pc if c.get("status") == "analyzed" and c.get("comparison_id")])
        if g_an == p_an:
            comp_analyzed_match += 1
        else:
            failure_cats["comparisons_analyzed_mismatch"] += 1
            diffs.append(f"comp_analyzed pred={p_an} vs gold={g_an}")

        g_pr = [c for c in gc if c.get("status") == "proposed"]
        p_pr = [c for c in pc if c.get("status") == "proposed"]
        if len(g_pr) == len(p_pr):
            comp_proposed_match += 1
        else:
            failure_cats["comparisons_proposed_mismatch"] += 1
            diffs.append(f"comp_proposed pred_n={len(p_pr)} vs gold_n={len(g_pr)}")

        for gc_item in g_pr:
            if "fits_budget" in gc_item:
                comp_fits_budget_total += 1
                if p_pr and p_pr[0].get("fits_budget") == gc_item.get("fits_budget"):
                    comp_fits_budget_match += 1
                else:
                    failure_cats["fits_budget_mismatch"] += 1
                    diffs.append(f"fits_budget pred={p_pr[0].get('fits_budget') if p_pr else None} vs gold={gc_item.get('fits_budget')}")
            if "fits_deadline" in gc_item:
                comp_fits_deadline_total += 1
                if p_pr and p_pr[0].get("fits_deadline") == gc_item.get("fits_deadline"):
                    comp_fits_deadline_match += 1
                else:
                    failure_cats["fits_deadline_mismatch"] += 1

        # Creative recommendations
        gcr = json.loads(g["creative_recommendations_json"])
        pcr = json.loads(p["creative_recommendations_json"])
        if bool(gcr) == bool(pcr):
            crea_presence_match += 1
            g_ads = {x.get("ad_variant_id") for x in gcr}
            p_ads = {x.get("ad_variant_id") for x in pcr}
            if not gcr or (g_ads & p_ads) or g_ads == p_ads:
                crea_ad_match += 1
            else:
                failure_cats["creative_ad_mismatch"] += 1
                diffs.append(f"creative_ads pred={sorted(str(x) for x in p_ads)} vs gold={sorted(str(x) for x in g_ads)}")
        else:
            failure_cats["creative_presence_mismatch"] += 1
            diffs.append(f"creative_presence pred_n={len(pcr)} vs gold_n={len(gcr)}")

        if diffs:
            mismatches.append({"case_id": cid, "diffs": diffs})

    return {
        "total_gold_cases": total,
        "present_cases": present,
        "validator_pass": valid_count,
        "alloc_exact": alloc_exact,
        "alloc_set_match": alloc_set_match,
        "unalloc_exact": unalloc_exact,
        "dm_count_exact": dm_count_exact,
        "dm_gold_pairs": dm_gold_pairs,
        "dm_covered_pairs": dm_covered_pairs,
        "dm_prim_exact": dm_prim_exact,
        "dm_sec_exact": dm_sec_exact,
        "comp_analyzed_match": comp_analyzed_match,
        "comp_proposed_match": comp_proposed_match,
        "comp_fits_budget_match": comp_fits_budget_match,
        "comp_fits_budget_total": comp_fits_budget_total,
        "comp_fits_deadline_match": comp_fits_deadline_match,
        "comp_fits_deadline_total": comp_fits_deadline_total,
        "crea_presence_match": crea_presence_match,
        "crea_ad_match": crea_ad_match,
        "failure_categories": dict(failure_cats.most_common()),
        "mismatches": mismatches,
        "trace_stats": {
            "traces_found": trace_count,
            "total_tokens": total_tokens,
            "total_cost_usd": round(total_cost, 6),
            "sum_case_latency_sec": round(total_latency, 2),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Score predictions CSV against dataset/sample_output.csv.")
    parser.add_argument("--pred", type=Path, default=CODE_DIR / "cache" / "sample_v1_output.csv")
    parser.add_argument("--gold", type=Path, default=DATASET_DIR / "sample_output.csv")
    parser.add_argument("--requests", type=Path, default=DATASET_DIR / "sample_marketing_requests.csv")
    parser.add_argument("--traces", type=Path, default=TRACES_DIR)
    args = parser.parse_args()

    pred_csv = args.pred if args.pred.is_absolute() else (REPO_ROOT / args.pred)
    gold_csv = args.gold if args.gold.is_absolute() else (REPO_ROOT / args.gold)
    req_csv = args.requests if args.requests.is_absolute() else (REPO_ROOT / args.requests)
    traces_dir = args.traces if args.traces.is_absolute() else (REPO_ROOT / args.traces)

    rep = run_benchmark(pred_csv, gold_csv, req_csv, traces_dir)
    n = rep["total_gold_cases"]
    gp = max(rep["dm_gold_pairs"], 1)

    print("=== V1 SAMPLE BENCHMARK SCORECARD ===")
    print(f"Cases Present:        {rep['present_cases']}/{n}")
    print(f"Validator Pass Rate:  {rep['validator_pass']}/{n} ({rep['validator_pass']/n*100:.1f}%)")
    print(f"Allocations Exact:    {rep['alloc_exact']}/{n} ({rep['alloc_exact']/n*100:.1f}%)")
    print(f"Alloc Target Set:     {rep['alloc_set_match']}/{n} ({rep['alloc_set_match']/n*100:.1f}%)")
    print(f"Unallocated Exact:    {rep['unalloc_exact']}/{n} ({rep['unalloc_exact']/n*100:.1f}%)")
    print(f"DM Pair Coverage:     {rep['dm_covered_pairs']}/{gp} ({rep['dm_covered_pairs']/gp*100:.1f}%) | Exact Count: {rep['dm_count_exact']}/{n}")
    print(f"DM Primary Exact:     {rep['dm_prim_exact']}/{gp} ({rep['dm_prim_exact']/gp*100:.1f}%)")
    print(f"DM Secondary Exact:   {rep['dm_sec_exact']}/{gp} ({rep['dm_sec_exact']/gp*100:.1f}%)")
    print(f"Comparisons Analyzed: {rep['comp_analyzed_match']}/{n} ({rep['comp_analyzed_match']/n*100:.1f}%)")
    print(f"Comparisons Proposed: {rep['comp_proposed_match']}/{n} ({rep['comp_proposed_match']/n*100:.1f}%)")
    if rep["comp_fits_budget_total"]:
        print(f"Test fits_budget:     {rep['comp_fits_budget_match']}/{rep['comp_fits_budget_total']}")
    if rep["comp_fits_deadline_total"]:
        print(f"Test fits_deadline:   {rep['comp_fits_deadline_match']}/{rep['comp_fits_deadline_total']}")
    print(f"Creative Presence:    {rep['crea_presence_match']}/{n} ({rep['crea_presence_match']/n*100:.1f}%) | Ad Match: {rep['crea_ad_match']}/{n}")
    print(f"Trace Usage:          {rep['trace_stats']}")
    print(f"\nTop Failure Categories: {rep['failure_categories']}")
    print(f"\nMismatched Cases ({len(rep['mismatches'])}):")
    for m in rep["mismatches"]:
        print(f"  - {m['case_id']}: {' | '.join(m['diffs'])}")


if __name__ == "__main__":
    main()
