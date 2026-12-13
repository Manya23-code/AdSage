"""Segment-synchronized VLM cache warmer for all unique creative media files."""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

CODE_DIR = Path(__file__).resolve().parent
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

from config import CACHE_DIR, DATASET_DIR, MEDIA_CACHE_PATH, get_settings
from llm_client import LLMClient
from tools.db_tools import format_ms_range
from tools.media_inspector import inspect_media, load_media_cache

PRIORITY_MEDIA = [
    "media/starbucks/scheduled-pickup-1094349916323568.mp4",
    "media/amul/nashik-scooping-parlour-1931441694681199.jpg",
    "media/ikea/free-kit-family-context-1336231831609815.jpg",
    "media/starbucks/payment-and-rewards-1154833236943632.mp4",
]


def collect_media_catalog() -> list[dict[str, Any]]:
    """Collect all unique media_paths from ads.sqlite with associated ad_copy and video segments."""
    with sqlite3.connect(DATASET_DIR / "ads.sqlite") as conn_ads:
        conn_ads.row_factory = sqlite3.Row
        ad_rows = conn_ads.execute("SELECT ad_id, ad_copy, media_path FROM ads").fetchall()

    with sqlite3.connect(DATASET_DIR / "delivery_report.sqlite") as conn_del:
        conn_del.row_factory = sqlite3.Row
        del_rows = conn_del.execute("SELECT delivery_id, ad_id FROM delivery_report").fetchall()

    with sqlite3.connect(DATASET_DIR / "video_segment_metrics.sqlite") as conn_vsm:
        conn_vsm.row_factory = sqlite3.Row
        vsm_rows = conn_vsm.execute(
            """
            SELECT delivery_id, segment_start_ms, segment_end_ms,
                   playbacks_at_start, playbacks_at_end, cta_clicks
            FROM video_segment_metrics
            ORDER BY segment_start_ms ASC, segment_end_ms ASC
            """
        ).fetchall()

    delivs_by_ad: dict[str, list[str]] = {}
    for d in del_rows:
        delivs_by_ad.setdefault(d["ad_id"], []).append(d["delivery_id"])

    segs_by_deliv: dict[str, list[dict[str, Any]]] = {}
    for s in vsm_rows:
        segs_by_deliv.setdefault(s["delivery_id"], []).append(dict(s))

    catalog: dict[str, dict[str, Any]] = {}
    for r in ad_rows:
        raw_mp = r["media_path"] or ""
        paths = [p.strip().replace("\\", "/") for p in raw_mp.splitlines() if p.strip()]
        for mp in paths:
            entry = catalog.setdefault(
                mp,
                {"media_path": mp, "ad_ids": [], "ad_copies": [], "segments": {}},
            )
            if r["ad_id"] not in entry["ad_ids"]:
                entry["ad_ids"].append(r["ad_id"])
            if r["ad_copy"] and r["ad_copy"] not in entry["ad_copies"]:
                entry["ad_copies"].append(r["ad_copy"])
            for did in delivs_by_ad.get(r["ad_id"], []):
                for seg in segs_by_deliv.get(did, []):
                    key = (seg["segment_start_ms"], seg["segment_end_ms"])
                    if key not in entry["segments"]:
                        entry["segments"][key] = {
                            **seg,
                            "timestamp_range": format_ms_range(seg["segment_start_ms"], seg["segment_end_ms"]),
                        }

    # Order priority items first, then remaining paths sorted alphabetically
    priority_idx = {p: i for i, p in enumerate(PRIORITY_MEDIA)}
    items = list(catalog.values())
    items.sort(key=lambda x: (priority_idx.get(x["media_path"], 9999), x["media_path"]))

    for item in items:
        item["video_segments"] = [
            item["segments"][k] for k in sorted(item["segments"].keys())
        ]
        del item["segments"]
    return items


def main() -> None:
    parser = argparse.ArgumentParser(description="Warm disk cache of VLM Creative Fact Sheets.")
    parser.add_argument("--limit", type=int, default=None, help="Max uncached media files to inspect.")
    parser.add_argument("--force", action="store_true", help="Re-inspect even if already cached.")
    args = parser.parse_args()

    settings = get_settings()
    client = LLMClient(settings=settings)
    catalog = collect_media_catalog()
    cache = load_media_cache(MEDIA_CACHE_PATH)

    print(
        f"Catalog: {len(catalog)} unique media files | Already cached: {len(cache)} | "
        f"VLM: {settings.vlm_provider}:{settings.vlm_model}"
    )

    processed = 0
    for item in catalog:
        mp = item["media_path"]
        if not args.force and mp in cache:
            continue
        if args.limit is not None and processed >= args.limit:
            break

        print(f"Inspecting [{processed + 1}] {mp} (segments={len(item['video_segments'])})...")
        result = inspect_media(
            mp,
            llm_client=client,
            settings=settings,
            video_segments=item["video_segments"] or None,
            ad_copy=" | ".join(item["ad_copies"]) if item["ad_copies"] else None,
            cache_path=MEDIA_CACHE_PATH,
            force_refresh=args.force,
        )
        processed += 1
        print(json.dumps(result, indent=2, ensure_ascii=False))

    client.ledger.export_jsonl(CACHE_DIR / "vlm_warmup_usage.jsonl", append=True)
    usage = client.ledger.summary()
    print(f"\nDone. Newly inspected: {processed}. Cache total: {len(load_media_cache(MEDIA_CACHE_PATH))}.")
    print("VLM Usage:", json.dumps(usage, ensure_ascii=False))


if __name__ == "__main__":
    main()
