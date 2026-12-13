"""CLI runner for the marketing campaign orchestrator agent."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

CODE_DIR = Path(__file__).resolve().parent
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

from agent import solve_case
from config import CACHE_DIR, DATASET_DIR, MEDIA_CACHE_PATH, REPO_ROOT, TRACES_DIR, get_settings
from llm_client import LLMClient
from schemas import CaseOutput, write_output_csv
from tools.media_inspector import load_media_cache


def _load_cases(input_csv: Path, filter_cases: set[str] | None) -> list[str]:
    with open(input_csv, "r", encoding="utf-8") as f:
        ids = [r["case_id"] for r in csv.DictReader(f)]
    if filter_cases is not None:
        ids = [cid for cid in ids if cid in filter_cases]
    return ids


def _load_resumed_case(case_id: str, traces_dir: Path) -> CaseOutput | None:
    trace_path = traces_dir / f"{case_id}.json"
    if not trace_path.exists():
        return None
    try:
        data = json.loads(trace_path.read_text(encoding="utf-8"))
        checks = data.get("verifier_checks") or []
        if not checks or not checks[-1].get("valid"):
            return None
        row = data["final_output"]
        return CaseOutput(
            case_id=row["case_id"],
            allocations_json=json.loads(row["allocations_json"]),
            unallocated_budget_usd=float(row["unallocated_budget_usd"]),
            decision_metrics_json=json.loads(row["decision_metrics_json"]),
            creative_recommendations_json=json.loads(row["creative_recommendations_json"]),
            comparisons_json=json.loads(row["comparisons_json"]),
            evidence_refs_json=json.loads(row["evidence_refs_json"]),
            rationale=row["rationale"],
        )
    except Exception:
        return None


def main() -> None:
    parser = argparse.ArgumentParser(description="Run marketing campaign agent.")
    parser.add_argument(
        "--input",
        type=Path,
        default=DATASET_DIR / "marketing_requests.csv",
        help="Input requests CSV path.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=REPO_ROOT / "output.csv",
        help="Output CSV path.",
    )
    parser.add_argument(
        "--cases",
        type=str,
        default=None,
        help="Optional comma-separated list of case_ids to run.",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Skip cases that already have a passing trace in code/traces/.",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=None,
        help="Override MAX_WORKERS concurrency.",
    )
    parser.add_argument(
        "--traces-dir",
        type=Path,
        default=TRACES_DIR,
        help="Directory for per-case JSON traces.",
    )
    args = parser.parse_args()

    input_csv = args.input if args.input.is_absolute() else (REPO_ROOT / args.input)
    output_csv = args.output if args.output.is_absolute() else (REPO_ROOT / args.output)
    traces_dir = args.traces_dir if args.traces_dir.is_absolute() else (REPO_ROOT / args.traces_dir)
    filter_cases = {c.strip() for c in args.cases.split(",") if c.strip()} if args.cases else None

    settings = get_settings()
    workers = args.workers if args.workers is not None else settings.max_workers
    case_ids = _load_cases(input_csv, filter_cases)
    media_cache = load_media_cache(MEDIA_CACHE_PATH)
    client = LLMClient(settings=settings)

    print(
        f"Running {len(case_ids)} cases | agent={settings.agent_provider}:{settings.agent_model} "
        f"| vlm={settings.vlm_provider}:{settings.vlm_model} | workers={workers} | cached_media={len(media_cache)}"
    )

    results_by_id: dict[str, CaseOutput] = {}
    pending_ids: list[str] = []

    for cid in case_ids:
        if args.resume:
            resumed = _load_resumed_case(cid, traces_dir)
            if resumed is not None:
                results_by_id[cid] = resumed
                continue
        pending_ids.append(cid)

    if results_by_id:
        print(f"Resumed {len(results_by_id)} already-valid cases from {traces_dir}.")

    failures: list[tuple[str, str]] = []

    def _run_one(cid: str) -> tuple[str, CaseOutput, dict]:
        out, trace = solve_case(
            cid,
            requests_csv_path=input_csv,
            llm_client=client,
            settings=settings,
            media_cache=media_cache,
            traces_dir=traces_dir,
        )
        return cid, out, trace

    if workers <= 1 or len(pending_ids) <= 1:
        for idx, cid in enumerate(pending_ids, 1):
            try:
                _, out, trace = _run_one(cid)
                results_by_id[cid] = out
                v_ok = trace["verifier_checks"][-1]["valid"] if trace["verifier_checks"] else False
                print(
                    f"[{idx}/{len(pending_ids)}] {cid}: valid={v_ok} retries={trace['retries']} "
                    f"tokens={trace['token_usage']['total_tokens']} latency={trace['latency_sec']}s"
                )
            except Exception as exc:
                failures.append((cid, f"{type(exc).__name__}: {exc}"))
                print(f"[{idx}/{len(pending_ids)}] {cid}: FAILED ({type(exc).__name__}: {exc})")
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = {pool.submit(_run_one, cid): cid for cid in pending_ids}
            done_cnt = 0
            for fut in as_completed(futs):
                done_cnt += 1
                cid = futs[fut]
                try:
                    _, out, trace = fut.result()
                    results_by_id[cid] = out
                    v_ok = trace["verifier_checks"][-1]["valid"] if trace["verifier_checks"] else False
                    print(
                        f"[{done_cnt}/{len(pending_ids)}] {cid}: valid={v_ok} retries={trace['retries']} "
                        f"tokens={trace['token_usage']['total_tokens']} latency={trace['latency_sec']}s"
                    )
                except Exception as exc:
                    failures.append((cid, f"{type(exc).__name__}: {exc}"))
                    print(f"[{done_cnt}/{len(pending_ids)}] {cid}: FAILED ({type(exc).__name__}: {exc})")

    ordered_outputs = [results_by_id[cid] for cid in case_ids if cid in results_by_id]
    write_output_csv(ordered_outputs, output_csv)

    ledger_path = CACHE_DIR / "usage_ledger.jsonl"
    client.ledger.export_jsonl(ledger_path)
    summary = client.ledger.summary()

    print(f"\nWrote {len(ordered_outputs)}/{len(case_ids)} rows to {output_csv}.")
    print("Usage summary:", json.dumps(summary, ensure_ascii=False))
    if failures:
        print("Failures:", failures)
        sys.exit(1)


if __name__ == "__main__":
    main()
