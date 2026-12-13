"""Lazy disk-cached VLM Creative Fact Sheet inspector (routed via VLM_PROVIDER)."""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

from config import DATASET_DIR, MEDIA_CACHE_PATH, Settings, get_settings
from llm_client import LLMClient

_CACHE_LOCK = threading.Lock()


def load_media_cache(cache_path: Path = MEDIA_CACHE_PATH) -> dict[str, Any]:
    if not cache_path.exists():
        return {}
    try:
        return json.loads(cache_path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_cache(cache_path: Path, data: dict[str, Any]) -> None:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = cache_path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(cache_path)


def inspect_media(
    media_path: str,
    *,
    llm_client: LLMClient | None = None,
    settings: Settings | None = None,
    video_segments: list[dict[str, Any]] | None = None,
    ad_copy: str | None = None,
    case_id: str | None = None,
    cache_path: Path = MEDIA_CACHE_PATH,
    force_refresh: bool = False,
) -> dict[str, Any]:
    """Inspect an image (.jpg) or video (.mp4) via VLM_PROVIDER and cache its Creative Fact Sheet."""
    norm_key = media_path.strip().replace("\\", "/")
    if not norm_key:
        raise ValueError("media_path must be non-empty")

    with _CACHE_LOCK:
        cache = load_media_cache(cache_path)
        if not force_refresh and norm_key in cache:
            return cache[norm_key]

    full_path = DATASET_DIR / norm_key
    if not full_path.exists():
        raise FileNotFoundError(f"Media file not found: {full_path}")

    cfg = settings or get_settings()
    client = llm_client or LLMClient(settings=cfg)
    is_video = full_path.suffix.lower() == ".mp4"

    seg_lines = ""
    if video_segments:
        lines = [
            f"- {s.get('timestamp_range', '')} ({s.get('segment_start_ms')}ms–{s.get('segment_end_ms')}ms): "
            f"playbacks {s.get('playbacks_at_start')}->{s.get('playbacks_at_end')}, cta_clicks={s.get('cta_clicks')}"
            for s in video_segments
        ]
        seg_lines = "\nTracked video segments (must be covered in timestamped_scenes):\n" + "\n".join(lines)

    copy_line = f"\nAssociated ad copy: {ad_copy}" if ad_copy else ""

    prompt = (
        "Inspect this advertising creative carefully and return a compact JSON Creative Fact Sheet with keys:\n"
        "{\n"
        '  "summary": "1-2 sentence overview of the creative",\n'
        '  "on_screen_text": ["exact OCR strings, headlines, prices, offers, CTAs, or disclaimers"],\n'
        '  "visual_framing": "composition, subjects, single vs multiple items, UI/device shots",\n'
        '  "product_brand_details": "exact brand, product/SKU names, parlours, or features shown",\n'
        '  "locale_or_disclaimer_cues": "any city/country/language/eligibility cues or disclaimers",\n'
        '  "opening_hook": "what viewers see/hear in the opening 00:00–00:03 (or main focal point for still images)",\n'
        '  "timestamped_scenes": [{"timestamp": "MM:SS–MM:SS", "description": "scene & on-screen text"}]\n'
        "}\n"
        "For still images, set timestamped_scenes to []. For videos, describe every tracked segment timestamp "
        "window (plus any distinct shot transitions) using MM:SS–MM:SS from the start of the video."
        + copy_line
        + seg_lines
    )

    resp = client.generate(
        messages=[{"role": "user", "content": prompt}],
        provider=cfg.vlm_provider,
        model=cfg.vlm_model,
        media_paths=[full_path],
        temperature=0.0,
        response_mime_type="application/json",
        purpose="vlm_media_inspect",
        case_id=case_id,
    )

    try:
        parsed = json.loads(resp.text)
    except Exception:
        parsed = {
            "summary": resp.text,
            "on_screen_text": [],
            "visual_framing": "",
            "product_brand_details": "",
            "locale_or_disclaimer_cues": "",
            "opening_hook": "",
            "timestamped_scenes": [],
        }

    entry = {
        "media_path": norm_key,
        "media_type": "video" if is_video else "image",
        "vlm_provider": cfg.vlm_provider,
        "model": resp.model_used or cfg.vlm_model,
        **parsed,
    }

    with _CACHE_LOCK:
        cache = load_media_cache(cache_path)
        cache[norm_key] = entry
        _save_cache(cache_path, cache)

    return entry
