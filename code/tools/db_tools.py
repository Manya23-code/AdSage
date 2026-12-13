"""Read-only SQLite, CSV, and campaign brief tools with strict as_of cutoff enforcement."""

from __future__ import annotations

import csv
import re
import sqlite3
from pathlib import Path
from typing import Any

from config import DATASET_DIR

_BRIEF_INDEX_CACHE: dict[str, Path] | None = None


def _connect(db_name: str) -> sqlite3.Connection:
    conn = sqlite3.connect(DATASET_DIR / db_name)
    conn.row_factory = sqlite3.Row
    return conn


def _get_brief_index() -> dict[str, Path]:
    """Dynamically map campaign_id -> brief path by parsing Campaign ID from brief headers."""
    global _BRIEF_INDEX_CACHE
    if _BRIEF_INDEX_CACHE is not None:
        return _BRIEF_INDEX_CACHE

    mapping: dict[str, Path] = {}
    briefs_dir = DATASET_DIR / "campaign_briefs"
    for path in sorted(briefs_dir.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        m = re.search(r"\*\*Campaign ID\*\*\s*`([^`]+)`", text)
        if m:
            mapping[m.group(1).strip()] = path
    _BRIEF_INDEX_CACHE = mapping
    return mapping


def _load_request_row(case_id: str, requests_csv_path: str | Path | None = None) -> dict[str, str]:
    candidates: list[Path]
    if requests_csv_path is not None:
        p = Path(requests_csv_path)
        if not p.is_absolute():
            p = DATASET_DIR.parent / p
        candidates = [p]
    else:
        candidates = [
            DATASET_DIR / "marketing_requests.csv",
            DATASET_DIR / "sample_marketing_requests.csv",
        ]

    for csv_path in candidates:
        if not csv_path.exists():
            continue
        with open(csv_path, "r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if row["case_id"] == case_id:
                    return dict(row)
    raise KeyError(f"case_id {case_id!r} not found in {[str(c) for c in candidates]}")


def format_ms_range(start_ms: int, end_ms: int) -> str:
    """Format millisecond bounds as MM:SS–MM:SS using an en-dash."""
    def _fmt(ms: int) -> str:
        total_sec = int(round(ms / 1000))
        mm, ss = divmod(total_sec, 60)
        return f"{mm:02d}:{ss:02d}"

    return f"{_fmt(start_ms)}–{_fmt(end_ms)}"


def get_case_brief_and_scopes(
    case_id: str,
    requests_csv_path: str | Path | None = None,
) -> dict[str, Any]:
    """Return request row, campaign brief text, case_scopes, and ad_limits (reported_on <= as_of)."""
    request_row = _load_request_row(case_id, requests_csv_path)
    as_of = request_row["as_of"]
    campaign_id = request_row["campaign_id"]

    brief_index = _get_brief_index()
    brief_path = brief_index.get(campaign_id)
    brief_text = brief_path.read_text(encoding="utf-8") if brief_path else ""

    with _connect("case_scopes.sqlite") as conn:
        scope_rows = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM case_scopes WHERE case_id = ? ORDER BY scope_id",
                (case_id,),
            ).fetchall()
        ]

    scope_ids = [s["scope_id"] for s in scope_rows]
    ad_limits: list[dict[str, Any]] = []
    latest_effective_limits: dict[str, dict[str, Any]] = {}

    if scope_ids:
        placeholders = ",".join("?" for _ in scope_ids)
        with _connect("ad_limits.sqlite") as conn:
            limit_rows = conn.execute(
                f"""
                SELECT * FROM ad_limits
                WHERE scope_id IN ({placeholders}) AND reported_on <= ?
                ORDER BY effective_on ASC, reported_on ASC, limit_id ASC
                """,
                (*scope_ids, as_of),
            ).fetchall()
            for r in limit_rows:
                item = dict(r)
                item["is_effective_at_cutoff"] = item["effective_on"] <= as_of
                ad_limits.append(item)
                if item["is_effective_at_cutoff"]:
                    key = f"{item['scope_id']}|{item['ad_id']}"
                    latest_effective_limits[key] = item

    return {
        "request": request_row,
        "campaign_brief": {
            "campaign_id": campaign_id,
            "filename": brief_path.name if brief_path else None,
            "text": brief_text,
        },
        "scopes": scope_rows,
        "ad_limits": ad_limits,
        "latest_effective_limits": list(latest_effective_limits.values()),
    }


def get_performance_and_tests(
    case_id: str,
    as_of: str,
    extra_delivery_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Query deliveries, outcomes, funnel, secondary reports, A/B tests, and video segments <= as_of."""
    with _connect("case_scopes.sqlite") as conn:
        scope_rows = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM case_scopes WHERE case_id = ? ORDER BY scope_id",
                (case_id,),
            ).fetchall()
        ]
    case_scope_ids = {s["scope_id"] for s in scope_rows}
    extra_ids = list(dict.fromkeys(extra_delivery_ids or []))

    deliveries_by_id: dict[str, dict[str, Any]] = {}
    with _connect("delivery_report.sqlite") as conn:
        if case_scope_ids:
            ph = ",".join("?" for _ in case_scope_ids)
            for r in conn.execute(
                f"""
                SELECT * FROM delivery_report
                WHERE scope_id IN ({ph}) AND delivery_date <= ?
                ORDER BY delivery_id
                """,
                (*sorted(case_scope_ids), as_of),
            ).fetchall():
                d = dict(r)
                d["source_kind"] = "case_scope"
                deliveries_by_id[d["delivery_id"]] = d

        if extra_ids:
            ph = ",".join("?" for _ in extra_ids)
            for r in conn.execute(
                f"""
                SELECT * FROM delivery_report
                WHERE delivery_id IN ({ph}) AND delivery_date <= ?
                ORDER BY delivery_id
                """,
                (*extra_ids, as_of),
            ).fetchall():
                d = dict(r)
                if d["delivery_id"] not in deliveries_by_id:
                    d["source_kind"] = "extra_delivery"
                    deliveries_by_id[d["delivery_id"]] = d

    # Discover relevant ab_tests and pull in any sibling arm deliveries <= as_of
    ab_tests_grouped: dict[str, dict[str, Any]] = {}
    initial_dids = sorted(deliveries_by_id.keys())
    if initial_dids:
        with _connect("ab_tests.sqlite") as conn_ab:
            ph = ",".join("?" for _ in initial_dids)
            comp_rows = conn_ab.execute(
                f"""
                SELECT DISTINCT comparison_id FROM ab_tests
                WHERE delivery_id IN ({ph}) AND reported_on <= ?
                """,
                (*initial_dids, as_of),
            ).fetchall()
            comp_ids = sorted({r["comparison_id"] for r in comp_rows})
            if comp_ids:
                c_ph = ",".join("?" for _ in comp_ids)
                arm_rows = conn_ab.execute(
                    f"""
                    SELECT * FROM ab_tests
                    WHERE comparison_id IN ({c_ph}) AND reported_on <= ?
                    ORDER BY comparison_id, arm_id, delivery_id
                    """,
                    (*comp_ids, as_of),
                ).fetchall()
                missing_dids = sorted(
                    {r["delivery_id"] for r in arm_rows if r["delivery_id"] not in deliveries_by_id}
                )
                if missing_dids:
                    with _connect("delivery_report.sqlite") as conn_del:
                        m_ph = ",".join("?" for _ in missing_dids)
                        for r in conn_del.execute(
                            f"""
                            SELECT * FROM delivery_report
                            WHERE delivery_id IN ({m_ph}) AND delivery_date <= ?
                            """,
                            (*missing_dids, as_of),
                        ).fetchall():
                            d = dict(r)
                            d["source_kind"] = "ab_test_sibling"
                            deliveries_by_id[d["delivery_id"]] = d

                for r in arm_rows:
                    item = dict(r)
                    comp = ab_tests_grouped.setdefault(
                        item["comparison_id"],
                        {
                            "comparison_id": item["comparison_id"],
                            "reported_on": item["reported_on"],
                            "arms": [],
                        },
                    )
                    comp["arms"].append(item)

    all_dids = sorted(deliveries_by_id.keys())
    outcomes_by_delivery: dict[str, dict[str, dict[str, Any]]] = {}
    funnel_by_delivery: dict[str, dict[str, dict[str, Any]]] = {}
    secondary_by_delivery: dict[str, dict[str, dict[str, Any]]] = {}
    video_segments_by_delivery: dict[str, list[dict[str, Any]]] = {}

    if all_dids:
        ph = ",".join("?" for _ in all_dids)

        # Outcome & funnel reports (keep latest snapshot per (delivery_id, event) where reported_on <= as_of)
        with _connect("outcome_reports.sqlite") as conn:
            rows = conn.execute(
                f"""
                SELECT * FROM outcome_reports
                WHERE delivery_id IN ({ph}) AND reported_on <= ?
                ORDER BY delivery_id ASC, event ASC, reported_on ASC, report_id ASC
                """,
                (*all_dids, as_of),
            ).fetchall()
            for r in rows:
                item = dict(r)
                is_pending = item["count"] is None or (
                    item["settles_on"] is not None and item["settles_on"] > as_of
                )
                item["status"] = "pending" if is_pending else "confirmed"
                if is_pending:
                    item["count"] = None
                target_map = outcomes_by_delivery if item["stage"] == "outcome" else funnel_by_delivery
                target_map.setdefault(item["delivery_id"], {})[item["event"]] = item

        # Secondary reports (keep latest snapshot per (delivery_id, metric) where reported_on <= as_of)
        with _connect("secondary_reports.sqlite") as conn:
            rows = conn.execute(
                f"""
                SELECT * FROM secondary_reports
                WHERE delivery_id IN ({ph}) AND reported_on <= ?
                ORDER BY delivery_id ASC, metric ASC, reported_on ASC, report_id ASC
                """,
                (*all_dids, as_of),
            ).fetchall()
            for r in rows:
                item = dict(r)
                is_pending = item["numerator"] is None or (
                    item["settles_on"] is not None and item["settles_on"] > as_of
                )
                if is_pending:
                    item["status"] = "pending"
                    item["numerator"] = None
                    item["value_pct"] = None
                    item["meets_limit"] = None
                elif item["denominator"] == 0:
                    item["status"] = "unavailable"
                    item["value_pct"] = None
                    item["meets_limit"] = None
                else:
                    item["status"] = "confirmed"
                    item["value_pct"] = round((item["numerator"] / item["denominator"]) * 100.0, 2)
                    item["meets_limit"] = None
                secondary_by_delivery.setdefault(item["delivery_id"], {})[item["metric"]] = item

        # Video segment metrics
        with _connect("video_segment_metrics.sqlite") as conn:
            rows = conn.execute(
                f"""
                SELECT * FROM video_segment_metrics
                WHERE delivery_id IN ({ph}) AND reported_on <= ?
                ORDER BY delivery_id ASC, segment_start_ms ASC, segment_report_id ASC
                """,
                (*all_dids, as_of),
            ).fetchall()
            for r in rows:
                item = dict(r)
                item["timestamp_range"] = format_ms_range(item["segment_start_ms"], item["segment_end_ms"])
                starts = item["playbacks_at_start"]
                ends = item["playbacks_at_end"]
                clicks = item["cta_clicks"]
                item["retention_pct"] = round((ends / starts) * 100.0, 2) if starts > 0 else None
                item["cta_clicks_per_100_playbacks"] = (
                    round((clicks / starts) * 100.0, 2)
                    if (starts > 0 and clicks is not None)
                    else None
                )
                video_segments_by_delivery.setdefault(item["delivery_id"], []).append(item)

    # Fetch scope metadata for any extra/ab_test_sibling scopes not in case_scope_ids
    extra_scope_ids = sorted(
        {d["scope_id"] for d in deliveries_by_id.values() if d["scope_id"] not in case_scope_ids}
    )
    extra_scopes: list[dict[str, Any]] = []
    if extra_scope_ids:
        with _connect("case_scopes.sqlite") as conn:
            ph = ",".join("?" for _ in extra_scope_ids)
            extra_scopes = [
                dict(r)
                for r in conn.execute(
                    f"SELECT * FROM case_scopes WHERE scope_id IN ({ph})",
                    extra_scope_ids,
                ).fetchall()
            ]

    return {
        "case_id": case_id,
        "as_of": as_of,
        "deliveries": [deliveries_by_id[did] for did in all_dids],
        "extra_scopes": extra_scopes,
        "outcomes_by_delivery": outcomes_by_delivery,
        "funnel_by_delivery": funnel_by_delivery,
        "secondary_by_delivery": secondary_by_delivery,
        "ab_tests": list(ab_tests_grouped.values()),
        "video_segments_by_delivery": video_segments_by_delivery,
    }


def get_campaign_ads(campaign_id: str) -> list[dict[str, Any]]:
    """Return all campaign and peer ads from ads.sqlite with newline-split media paths."""
    with _connect("ads.sqlite") as conn:
        rows = conn.execute(
            """
            SELECT ad_id, campaign_id, ad_copy, cta, media_path, ad_source, brand
            FROM ads
            WHERE campaign_id = ?
            ORDER BY ad_source ASC, ad_id ASC
            """,
            (campaign_id,),
        ).fetchall()

    ads: list[dict[str, Any]] = []
    for r in rows:
        item = dict(r)
        raw_mp = item.get("media_path") or ""
        item["media_paths"] = [p.strip() for p in raw_mp.splitlines() if p.strip()]
        ads.append(item)
    return ads
