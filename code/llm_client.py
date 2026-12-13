"""Split-provider LLM & VLM client supporting Groq, Gemini, and OpenRouter/OpenAI-compatible REST."""

from __future__ import annotations

import base64
import json
import mimetypes
import re
import threading
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

import cv2
import httpx
from google import genai
from google.genai import types as genai_types
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

from config import CACHE_DIR, Settings, estimate_cost_usd, get_settings


@dataclass
class UsageRecord:
    timestamp: str
    provider: str
    model: str
    purpose: str
    case_id: str | None
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    estimated_cost_usd: float


class UsageLedger:
    """Thread-safe usage tracker for model calls, tokens, and estimated USD costs."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._records: list[UsageRecord] = []

    def record(
        self,
        provider: str,
        model: str,
        purpose: str,
        case_id: str | None,
        prompt_tokens: int,
        completion_tokens: int,
    ) -> UsageRecord:
        total = prompt_tokens + completion_tokens
        cost = estimate_cost_usd(model, prompt_tokens, completion_tokens)
        entry = UsageRecord(
            timestamp=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            provider=provider,
            model=model,
            purpose=purpose,
            case_id=case_id,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total,
            estimated_cost_usd=cost,
        )
        with self._lock:
            self._records.append(entry)
        return entry

    def records(self) -> list[UsageRecord]:
        with self._lock:
            return list(self._records)

    def case_summary(self, case_id: str) -> dict[str, Any]:
        with self._lock:
            recs = [r for r in self._records if r.case_id == case_id]
        by_model: dict[str, dict[str, Any]] = {}
        for r in recs:
            key = f"{r.provider}:{r.model}"
            m = by_model.setdefault(
                key,
                {
                    "provider": r.provider,
                    "model": r.model,
                    "calls": 0,
                    "prompt_tokens": 0,
                    "completion_tokens": 0,
                    "total_tokens": 0,
                    "estimated_cost_usd": 0.0,
                },
            )
            m["calls"] += 1
            m["prompt_tokens"] += r.prompt_tokens
            m["completion_tokens"] += r.completion_tokens
            m["total_tokens"] += r.total_tokens
            m["estimated_cost_usd"] = round(m["estimated_cost_usd"] + r.estimated_cost_usd, 8)
        return {
            "calls": len(recs),
            "prompt_tokens": sum(r.prompt_tokens for r in recs),
            "completion_tokens": sum(r.completion_tokens for r in recs),
            "total_tokens": sum(r.total_tokens for r in recs),
            "estimated_cost_usd": round(sum(r.estimated_cost_usd for r in recs), 6),
            "models_used": sorted(by_model.keys()),
            "by_model": list(by_model.values()),
        }

    def summary(self) -> dict[str, Any]:
        with self._lock:
            recs = list(self._records)
        by_model: dict[str, dict[str, Any]] = {}
        total_prompt = 0
        total_completion = 0
        total_cost = 0.0
        for r in recs:
            total_prompt += r.prompt_tokens
            total_completion += r.completion_tokens
            total_cost += r.estimated_cost_usd
            m = by_model.setdefault(
                f"{r.provider}:{r.model}",
                {
                    "provider": r.provider,
                    "model": r.model,
                    "calls": 0,
                    "prompt_tokens": 0,
                    "completion_tokens": 0,
                    "total_tokens": 0,
                    "estimated_cost_usd": 0.0,
                },
            )
            m["calls"] += 1
            m["prompt_tokens"] += r.prompt_tokens
            m["completion_tokens"] += r.completion_tokens
            m["total_tokens"] += r.total_tokens
            m["estimated_cost_usd"] = round(m["estimated_cost_usd"] + r.estimated_cost_usd, 6)

        return {
            "total_calls": len(recs),
            "prompt_tokens": total_prompt,
            "completion_tokens": total_completion,
            "total_tokens": total_prompt + total_completion,
            "estimated_cost_usd": round(total_cost, 6),
            "by_model": list(by_model.values()),
        }

    def export_jsonl(self, path: Path, append: bool = True) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            recs = list(self._records)
        mode = "a" if append and path.exists() else "w"
        with open(path, mode, encoding="utf-8", newline="\n") as f:
            for r in recs:
                f.write(json.dumps(asdict(r), ensure_ascii=False) + "\n")


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class LLMResponse:
    text: str
    tool_calls: list[ToolCall]
    prompt_tokens: int
    completion_tokens: int
    model_used: str = ""
    raw_content: Any = None
    raw: Any = None


def _is_network_error(exc: BaseException) -> bool:
    if isinstance(exc, (httpx.TimeoutException, httpx.TransportError, ConnectionError, TimeoutError, OSError)):
        return True
    msg = str(exc).lower()
    return any(
        tok in msg
        for tok in (
            "getaddrinfo",
            "connecterror",
            "connection reset",
            "connection aborted",
            "temporarily unavailable",
            "timed out",
            "network",
        )
    )


def _is_retryable(exc: BaseException) -> bool:
    if _is_network_error(exc):
        return True
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code in {408, 409, 425, 429, 500, 502, 503, 504}
    msg = str(exc).lower()
    return any(tok in msg for tok in ("429", "rate limit", "quota", "503", "500", "unavailable", "timeout", "deadline"))


def _is_rate_limit(exc: BaseException) -> bool:
    if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code in {429, 413}:
        return True
    msg = str(exc).lower()
    return "429" in msg or "413" in msg or "rate limit" in msg or "rate_limit" in msg


def strip_thinking_blocks(text: str) -> str:
    """Remove <think>...</think> reasoning blocks if emitted by reasoning models."""
    return re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()


def extract_video_frames_with_timestamps(
    video_path: Path,
    num_frames: int = 8,
) -> list[tuple[str, bytes]]:
    """Extract evenly spaced JPEG frames and MM:SS.s timestamps from an .mp4 file."""
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"Failed to open video: {video_path}")
    try:
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        if frame_count <= 0:
            raise RuntimeError(f"Video has no frames: {video_path}")

        n = min(num_frames, frame_count)
        indices = [int(round(i * (frame_count - 1) / max(n - 1, 1))) for i in range(n)]
        seen: set[int] = set()
        frames: list[tuple[str, bytes]] = []
        for idx in indices:
            if idx in seen:
                continue
            seen.add(idx)
            cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
            ok, img = cap.read()
            if not ok or img is None:
                continue
            ok_enc, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
            if not ok_enc:
                continue
            sec = idx / fps
            mm = int(sec // 60)
            ss = sec % 60
            ts = f"{mm:02d}:{ss:04.1f}"
            frames.append((ts, buf.tobytes()))
        return frames
    finally:
        cap.release()


def _seconds_until_next_utc_reset(hour: int = 8, minute: int = 0) -> float:
    """Return seconds until next daily reset time in UTC (default 08:00 UTC = 13:30 IST)."""
    now = datetime.now(timezone.utc)
    target = now.replace(hour=hour, minute=minute, second=5, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    return max(60.0, (target - now).total_seconds())


def _parse_cooldown_seconds(provider: str, msg: str, is_daily: bool) -> float:
    """Extract exact retry delay seconds from provider error text, or use exact UTC reset timestamp for Gemini RPD."""
    m_rd = re.search(r"['\"]?retrydelay['\"]?\s*[:=]\s*['\"]?([0-9]+(?:\.[0-9]+)?)s", msg, re.IGNORECASE)
    if m_rd:
        return float(m_rd.group(1)) + 2.0
    m_hms = re.search(
        r"(?:try|retry)\s+again\s+in\s+(?:([0-9]+)h)?(?:([0-9]+)m)?(?:([0-9]+(?:\.[0-9]+)?)s)?",
        msg,
        re.IGNORECASE,
    )
    if m_hms and any(m_hms.groups()):
        h = float(m_hms.group(1) or 0)
        m = float(m_hms.group(2) or 0)
        s = float(m_hms.group(3) or 0)
        tot = h * 3600.0 + m * 60.0 + s
        if tot > 0:
            return tot + 2.0
    if is_daily:
        if provider == "gemini":
            return _seconds_until_next_utc_reset(8, 0)
        return 3600.0
    return 30.0


class LLMClient:
    """Unified split-provider wrapper over Groq, Gemini (google-genai), and OpenRouter/OpenAI-compat."""

    def __init__(self, settings: Settings | None = None, ledger: UsageLedger | None = None) -> None:
        self.settings = settings or get_settings()
        self.ledger = ledger or UsageLedger()
        self._gemini_client: genai.Client | None = None
        self._http_clients: dict[str, httpx.Client] = {}
        self._client_lock = threading.Lock()
        self._pace_lock = threading.Lock()
        self._last_call_by_provider: dict[str, float] = {}
        self._groq_tpm_window: dict[str, list[tuple[float, int]]] = {}
        self._cooldown_until: dict[tuple[str, str], float] = {}
        self._daily_cooldown_path = CACHE_DIR / "daily_cooldowns.json"
        self._load_daily_cooldowns()

    def _load_daily_cooldowns(self) -> None:
        if not self._daily_cooldown_path.exists():
            return
        try:
            data = json.loads(self._daily_cooldown_path.read_text(encoding="utf-8"))
            now_wall = time.time()
            now_mono = time.monotonic()
            active: dict[str, float] = {}
            for key_str, until_wall in data.items():
                rem = float(until_wall) - now_wall
                if rem > 0 and ":" in key_str:
                    p, m = key_str.split(":", 1)
                    self._cooldown_until[(p, m)] = now_mono + rem
                    active[key_str] = float(until_wall)
            if len(active) != len(data):
                self._daily_cooldown_path.write_text(json.dumps(active, indent=2) + "\n", encoding="utf-8")
        except Exception:
            pass

    def _save_daily_cooldown(self, provider: str, model: str, seconds: float) -> None:
        try:
            self._daily_cooldown_path.parent.mkdir(parents=True, exist_ok=True)
            now_wall = time.time()
            data: dict[str, float] = {}
            if self._daily_cooldown_path.exists():
                raw = json.loads(self._daily_cooldown_path.read_text(encoding="utf-8"))
                data = {k: float(v) for k, v in raw.items() if float(v) > now_wall}
            data[f"{provider}:{model}"] = now_wall + seconds
            self._daily_cooldown_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        except Exception:
            pass

    def _estimate_payload_tokens(
        self,
        messages: list[dict[str, Any]],
        system_prompt: str | None,
        tools: list[dict[str, Any]] | None,
    ) -> int:
        chars = len(system_prompt or "") + sum(len(str(m.get("content", ""))) for m in messages)
        if tools:
            chars += len(json.dumps(tools))
        return max(500, chars // 4 + 400)

    def _has_route_key(self, provider: str) -> bool:
        if provider == "groq":
            return bool(self.settings.groq_api_key)
        if provider == "gemini":
            return bool(self.settings.gemini_api_key)
        if provider == "openai_compat":
            return bool(self.settings.openai_compat_api_key and self.settings.openai_compat_base_url) or bool(
                self.settings.openrouter_api_key
            )
        return bool(self.settings.openrouter_api_key)

    def select_agent_routes(
        self,
        primary_provider: str,
        primary_model: str,
        est_tokens: int,
        allow_cross_provider: bool = True,
    ) -> list[tuple[str, str]]:
        """Order (provider, model) routes by headroom, preferring strong models before gpt-oss-20b."""
        raw_routes: list[tuple[str, str]] = [(primary_provider, primary_model)]
        if allow_cross_provider:
            for p, m in self.settings.agent_fallback_routes:
                if (p, m) not in raw_routes and self._has_route_key(p):
                    raw_routes.append((p, m))
        elif primary_provider == "groq":
            for m in self.settings.groq_fallback_models:
                if (primary_provider, m) not in raw_routes:
                    raw_routes.append((primary_provider, m))

        with self._pace_lock:
            now = time.monotonic()
            ready: list[tuple[str, str]] = []
            saturated: list[tuple[float, tuple[str, str]]] = []
            for p, m in raw_routes:
                cd = self._cooldown_until.get((p, m), 0.0)
                if p == "groq":
                    hist = [(t, tok) for (t, tok) in self._groq_tpm_window.get(m, []) if now - t < 62.0]
                    self._groq_tpm_window[m] = hist
                    used = sum(tok for _, tok in hist)
                    if now < cd:
                        saturated.append((cd, (p, m)))
                    elif used == 0 or (used + est_tokens) <= 6800:
                        ready.append((p, m))
                    else:
                        unblock_at = hist[0][0] + 62.0 if hist else now + 10.0
                        saturated.append((unblock_at, (p, m)))
                else:
                    if now < cd:
                        saturated.append((cd, (p, m)))
                    else:
                        ready.append((p, m))
            saturated.sort(key=lambda x: x[0])
            return ready + [r for _, r in saturated]

    def _pace(self, provider: str, model: str = "", est_tokens: int = 0) -> None:
        """Reserve next rate-limit slot under lock per (provider, model), then sleep OUTSIDE lock."""
        if provider == "groq":
            min_interval = self.settings.groq_min_interval_sec
        elif provider == "gemini":
            min_interval = 4.2
        else:
            min_interval = 0.5

        wait_sec = 0.0
        with self._pace_lock:
            now = time.monotonic()
            target = now
            cd = self._cooldown_until.get((provider, model), 0.0)
            if cd > target:
                target = cd
            if provider == "groq" and model:
                hist = [(t, tok) for (t, tok) in self._groq_tpm_window.get(model, []) if now - t < 62.0]
                used = sum(tok for _, tok in hist)
                if used > 0 and (used + est_tokens) > 6800 and hist:
                    target = max(target, hist[0][0] + 62.0)
                self._groq_tpm_window[model] = hist

            pace_key = f"{provider}:{model}" if (provider == "gemini" and model) else provider
            last_model = self._last_call_by_provider.get(pace_key, 0.0)
            target = max(target, last_model + min_interval)
            if provider == "gemini":
                last_prov = self._last_call_by_provider.get(provider, 0.0)
                stagger = max(now, last_prov + 0.5)
                if stagger > target and target <= now + 10.0:
                    target = stagger
                self._last_call_by_provider[provider] = min(target, now + 2.0)
            self._last_call_by_provider[pace_key] = target
            wait_sec = max(0.0, target - now)

        if wait_sec > 30.0:
            print(f"[pace] Waiting {wait_sec:.1f}s for {provider}:{model} cooldown/reset...")
        if wait_sec > 0:
            time.sleep(min(wait_sec, 3600.0))

    def _record_groq_tpm(self, model: str, total_tokens: int) -> None:
        with self._pace_lock:
            now = time.monotonic()
            hist = [(t, tok) for (t, tok) in self._groq_tpm_window.get(model, []) if now - t < 62.0]
            hist.append((now, total_tokens))
            self._groq_tpm_window[model] = hist

    def _mark_cooldown(self, provider: str, model: str, seconds: float = 30.0, persist_daily: bool = False) -> None:
        with self._pace_lock:
            self._cooldown_until[(provider, model)] = max(
                self._cooldown_until.get((provider, model), 0.0),
                time.monotonic() + seconds,
            )
            if persist_daily:
                self._save_daily_cooldown(provider, model, seconds)

    def _get_gemini(self) -> genai.Client:
        with self._client_lock:
            if self._gemini_client is None:
                if not self.settings.gemini_api_key:
                    raise RuntimeError("GEMINI_API_KEY is not set in environment or code/.env.")
                self._gemini_client = genai.Client(
                    api_key=self.settings.gemini_api_key,
                    http_options=genai_types.HttpOptions(
                        retry_options=genai_types.HttpRetryOptions(attempts=1)
                    ),
                )
            return self._gemini_client

    def _get_http(self, provider: str) -> httpx.Client:
        with self._client_lock:
            if provider in self._http_clients:
                return self._http_clients[provider]
            if provider == "groq":
                if not self.settings.groq_api_key:
                    raise RuntimeError("GROQ_API_KEY is not set in environment or code/.env.")
                client = httpx.Client(
                    base_url=self.settings.groq_base_url,
                    timeout=self.settings.request_timeout_sec,
                    headers={
                        "Authorization": f"Bearer {self.settings.groq_api_key}",
                        "Content-Type": "application/json",
                    },
                )
            elif provider == "openai_compat" and self.settings.openai_compat_api_key and self.settings.openai_compat_base_url:
                client = httpx.Client(
                    base_url=self.settings.openai_compat_base_url,
                    timeout=self.settings.request_timeout_sec,
                    headers={
                        "Authorization": f"Bearer {self.settings.openai_compat_api_key}",
                        "Content-Type": "application/json",
                    },
                )
            else:
                if not self.settings.openrouter_api_key:
                    raise RuntimeError("OPENROUTER_API_KEY (or OPENAI_COMPAT_API_KEY + OPENAI_COMPAT_BASE_URL) is not set.")
                client = httpx.Client(
                    base_url=self.settings.openrouter_base_url,
                    timeout=self.settings.request_timeout_sec,
                    headers={
                        "Authorization": f"Bearer {self.settings.openrouter_api_key}",
                        "Content-Type": "application/json",
                    },
                )
            self._http_clients[provider] = client
            return client

    def _run_with_retry(self, fn: Callable[[], Any], max_attempts: int | None = None) -> Any:
        attempts = max_attempts if max_attempts is not None else self.settings.max_retries
        # Even when fail-fast routing uses max_attempts=1 for 429s, always retry transient DNS/ConnectError up to 3x
        if attempts == 1:
            retrying = retry(
                retry=retry_if_exception(_is_network_error),
                stop=stop_after_attempt(3),
                wait=wait_exponential(multiplier=1.5, min=1.5, max=8.0),
                reraise=True,
            )
            return retrying(fn)()
        retrying = retry(
            retry=retry_if_exception(_is_retryable),
            stop=stop_after_attempt(attempts),
            wait=wait_exponential(
                multiplier=1.0,
                min=self.settings.retry_min_wait_sec,
                max=self.settings.retry_max_wait_sec,
            ),
            reraise=True,
        )
        return retrying(fn)()

    def _dispatch_single_route(
        self,
        *,
        provider: str,
        model: str,
        messages: list[dict[str, Any]],
        system_prompt: str | None,
        tools: list[dict[str, Any]] | None,
        media_paths: list[Path] | None,
        temperature: float,
        response_mime_type: str | None,
        video_frames: int,
        max_attempts: int | None = None,
    ) -> LLMResponse:
        if provider == "gemini":
            return self._call_gemini(
                messages=messages,
                model=model,
                system_prompt=system_prompt,
                tools=tools,
                media_paths=media_paths,
                temperature=temperature,
                response_mime_type=response_mime_type,
                max_attempts=max_attempts,
            )
        return self._call_openai_compat(
            provider=provider,
            messages=messages,
            model=model,
            system_prompt=system_prompt,
            tools=tools,
            media_paths=media_paths,
            temperature=temperature,
            response_mime_type=response_mime_type,
            video_frames=video_frames,
            max_attempts=max_attempts,
        )

    def generate(
        self,
        *,
        messages: list[dict[str, Any]],
        provider: str | None = None,
        model: str | None = None,
        system_prompt: str | None = None,
        tools: list[dict[str, Any]] | None = None,
        media_paths: list[Path] | None = None,
        temperature: float = 0.0,
        response_mime_type: str | None = None,
        purpose: str = "agent",
        case_id: str | None = None,
        video_frames: int = 8,
        allow_cross_provider: bool = True,
    ) -> LLMResponse:
        """Send a text, tool-calling, or multimodal request with cross-provider fallback."""
        target_provider = (provider or self.settings.agent_provider).strip().lower()
        target_model = model or (
            self.settings.vlm_model
            if target_provider == self.settings.vlm_provider and media_paths
            else self.settings.agent_model
        )

        # VLM calls stay pinned to VLM provider + Gemini fallback chain
        if media_paths and target_provider == "gemini":
            candidate_routes = [
                ("gemini", m)
                for m in [target_model] + [g for g in self.settings.gemini_fallback_models if g != target_model]
            ]
        else:
            est_tok = self._estimate_payload_tokens(messages, system_prompt, tools)
            candidate_routes = self.select_agent_routes(
                target_provider,
                target_model,
                est_tok,
                allow_cross_provider=allow_cross_provider and not media_paths,
            )

        last_exc: BaseException | None = None
        resp: LLMResponse | None = None
        used_provider = target_provider

        for idx, (cand_prov, cand_model) in enumerate(candidate_routes):
            try:
                # Fail fast to next available route instead of sleeping on tenacity when fallbacks exist
                attempts = 1 if idx < len(candidate_routes) - 1 else 2
                # Force JSON mime type on Gemini when tools are not attached
                eff_mime = response_mime_type
                if cand_prov == "gemini" and not tools and eff_mime is None and purpose in {"agent_solve", "agent_repair", "eval_judge"}:
                    eff_mime = "application/json"
                resp = self._dispatch_single_route(
                    provider=cand_prov,
                    model=cand_model,
                    messages=messages,
                    system_prompt=system_prompt,
                    tools=tools,
                    media_paths=media_paths,
                    temperature=temperature,
                    response_mime_type=eff_mime,
                    video_frames=video_frames,
                    max_attempts=attempts,
                )
                used_provider = cand_prov
                break
            except Exception as exc:
                last_exc = exc
                msg = str(exc).lower()
                is_unavail = any(
                    tok in msg
                    for tok in ("404", "not_found", "no longer available", "503", "unavailable", "high demand", "overloaded")
                )
                is_gen_err = "tool_use_failed" in msg or "json_validate_failed" in msg
                is_net = _is_network_error(exc)
                is_rl = _is_rate_limit(exc) or "resource_exhausted" in msg
                if is_rl or is_unavail:
                    is_daily = (
                        "perday" in msg
                        or "per day" in msg
                        or "generaterequestsperday" in msg
                        or bool(re.search(r"limit:\s*20\b", msg))
                    )
                    wait_s = _parse_cooldown_seconds(cand_prov, msg, is_daily)
                    self._mark_cooldown(cand_prov, cand_model, wait_s, persist_daily=(is_daily or wait_s >= 300.0))
                if (is_rl or is_unavail or is_gen_err or is_net) and idx < len(candidate_routes) - 1:
                    continue
                if is_rl and idx == len(candidate_routes) - 1:
                    m_wait = re.search(r"try again in\s+([0-9]+(?:\.[0-9]+)?)s", msg, re.IGNORECASE)
                    sleep_s = min(float(m_wait.group(1)) + 1.5, 62.0) if m_wait else 30.0
                    time.sleep(sleep_s)
                    p0, m0 = candidate_routes[0]
                    resp = self._dispatch_single_route(
                        provider=p0,
                        model=m0,
                        messages=messages,
                        system_prompt=system_prompt,
                        tools=tools,
                        media_paths=media_paths,
                        temperature=temperature,
                        response_mime_type=response_mime_type,
                        video_frames=video_frames,
                        max_attempts=2,
                    )
                    used_provider = p0
                    break
                raise

        if resp is None and last_exc is not None:
            raise last_exc

        assert resp is not None
        actual_model = resp.model_used or target_model
        self.ledger.record(
            provider=used_provider,
            model=actual_model,
            purpose=purpose,
            case_id=case_id,
            prompt_tokens=resp.prompt_tokens,
            completion_tokens=resp.completion_tokens,
        )
        return resp

    def run_tool_loop(
        self,
        *,
        user_prompt: str,
        system_prompt: str,
        tool_schemas: list[dict[str, Any]],
        tool_handlers: dict[str, Callable[..., Any]],
        provider: str | None = None,
        model: str | None = None,
        max_turns: int = 10,
        case_id: str | None = None,
        purpose: str = "agent_loop",
    ) -> tuple[str, list[dict[str, Any]]]:
        """Execute a multi-turn tool-calling loop, keeping provider consistent across turns."""
        target_provider = (provider or self.settings.agent_provider).strip().lower()
        target_model = model or self.settings.agent_model
        est_tok = self._estimate_payload_tokens([{"content": user_prompt}], system_prompt, tool_schemas)
        pinned_provider, pinned_model = self.select_agent_routes(
            target_provider, target_model, est_tok, allow_cross_provider=True
        )[0]

        messages: list[dict[str, Any]] = [{"role": "user", "content": user_prompt}]
        tool_trace: list[dict[str, Any]] = []

        for turn in range(max_turns):
            resp = self.generate(
                messages=messages,
                provider=pinned_provider,
                model=pinned_model,
                system_prompt=system_prompt,
                tools=tool_schemas,
                purpose=purpose,
                case_id=case_id,
                allow_cross_provider=(turn == 0),
            )
            # If turn 0 fell back to another provider, pin subsequent turns to it
            if turn == 0 and resp.model_used:
                if "gemini" in resp.model_used.lower():
                    pinned_provider, pinned_model = "gemini", resp.model_used
                elif resp.model_used in self.settings.groq_fallback_models or "gpt-oss" in resp.model_used:
                    pinned_provider, pinned_model = "groq", resp.model_used

            if not resp.tool_calls:
                return resp.text, tool_trace

            messages.append(
                {
                    "role": "assistant",
                    "content": resp.text,
                    "raw_content": resp.raw_content,
                    "tool_calls": [
                        {"id": tc.id, "name": tc.name, "arguments": tc.arguments}
                        for tc in resp.tool_calls
                    ],
                }
            )
            for tc in resp.tool_calls:
                handler = tool_handlers.get(tc.name)
                if handler is None:
                    result: Any = {"error": f"Unknown tool: {tc.name}"}
                else:
                    try:
                        result = handler(**tc.arguments)
                    except Exception as exc:
                        result = {"error": f"{type(exc).__name__}: {exc}"}
                tool_trace.append(
                    {
                        "turn": turn + 1,
                        "tool": tc.name,
                        "arguments": tc.arguments,
                        "result_preview": (
                            result if isinstance(result, str) else json.dumps(result, ensure_ascii=False)
                        )[:600],
                    }
                )
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "name": tc.name,
                        "content": result if isinstance(result, str) else json.dumps(result, ensure_ascii=False),
                    }
                )
        raise RuntimeError(f"Tool loop exceeded max_turns={max_turns} for case_id={case_id}")

    def _call_gemini(
        self,
        *,
        messages: list[dict[str, Any]],
        model: str,
        system_prompt: str | None,
        tools: list[dict[str, Any]] | None,
        media_paths: list[Path] | None,
        temperature: float,
        response_mime_type: str | None,
        max_attempts: int | None = None,
    ) -> LLMResponse:
        client = self._get_gemini()

        contents: list[genai_types.Content] = []
        for idx, msg in enumerate(messages):
            role = msg["role"]
            if role == "user":
                parts: list[genai_types.Part] = []
                if msg.get("content"):
                    parts.append(genai_types.Part.from_text(text=str(msg["content"])))
                if idx == 0 and media_paths:
                    for mp in media_paths:
                        mime, _ = mimetypes.guess_type(str(mp))
                        mime = mime or ("video/mp4" if mp.suffix.lower() == ".mp4" else "image/jpeg")
                        parts.append(genai_types.Part.from_bytes(data=mp.read_bytes(), mime_type=mime))
                contents.append(genai_types.Content(role="user", parts=parts))
            elif role == "assistant":
                raw_content = msg.get("raw_content")
                if isinstance(raw_content, genai_types.Content):
                    contents.append(raw_content)
                else:
                    parts = []
                    if msg.get("content"):
                        parts.append(genai_types.Part.from_text(text=str(msg["content"])))
                    for tc in msg.get("tool_calls", []):
                        parts.append(
                            genai_types.Part.from_function_call(name=tc["name"], args=tc["arguments"])
                        )
                    contents.append(genai_types.Content(role="model", parts=parts))
            elif role == "tool":
                payload_text = str(msg.get("content", ""))
                try:
                    parsed = json.loads(payload_text)
                    resp_obj = parsed if isinstance(parsed, dict) else {"result": parsed}
                except Exception:
                    resp_obj = {"result": payload_text}
                part = genai_types.Part.from_function_response(name=msg["name"], response=resp_obj)
                if contents and contents[-1].role == "user" and any(p.function_response for p in contents[-1].parts):
                    contents[-1].parts.append(part)
                else:
                    contents.append(genai_types.Content(role="user", parts=[part]))

        genai_tools = None
        if tools:
            decls = [
                genai_types.FunctionDeclaration(
                    name=t["name"],
                    description=t.get("description", ""),
                    parameters_json_schema=t.get("parameters", {"type": "object", "properties": {}}),
                )
                for t in tools
            ]
            genai_tools = [genai_types.Tool(function_declarations=decls)]

        cfg = genai_types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=temperature,
            tools=genai_tools,
            response_mime_type=response_mime_type,
        )

        def _invoke() -> Any:
            self._pace("gemini", model=model)
            return client.models.generate_content(model=model, contents=contents, config=cfg)

        raw = self._run_with_retry(_invoke, max_attempts=max_attempts)
        tool_calls: list[ToolCall] = []
        text_parts: list[str] = []
        if raw.candidates:
            for part in raw.candidates[0].content.parts or []:
                if getattr(part, "function_call", None):
                    fc = part.function_call
                    tool_calls.append(
                        ToolCall(
                            id=f"call_{fc.name}_{int(time.time() * 1000)}_{len(tool_calls)}",
                            name=fc.name,
                            arguments=dict(fc.args or {}),
                        )
                    )
                elif getattr(part, "text", None):
                    text_parts.append(part.text)

        usage = getattr(raw, "usage_metadata", None)
        prompt_tokens = int(getattr(usage, "prompt_token_count", 0) or 0)
        completion_tokens = int(getattr(usage, "candidates_token_count", 0) or 0)

        raw_content_obj = raw.candidates[0].content if raw.candidates else None
        return LLMResponse(
            text="\n".join(text_parts).strip(),
            tool_calls=tool_calls,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            model_used=model,
            raw_content=raw_content_obj,
            raw=raw,
        )

    def _call_openai_compat(
        self,
        *,
        provider: str,
        messages: list[dict[str, Any]],
        model: str,
        system_prompt: str | None,
        tools: list[dict[str, Any]] | None,
        media_paths: list[Path] | None,
        temperature: float,
        response_mime_type: str | None,
        video_frames: int,
        max_attempts: int | None = None,
    ) -> LLMResponse:
        client = self._get_http(provider)
        oai_messages: list[dict[str, Any]] = []
        if system_prompt:
            oai_messages.append({"role": "system", "content": system_prompt})

        for idx, msg in enumerate(messages):
            role = msg["role"]
            if role == "user":
                if idx == 0 and media_paths:
                    content_blocks: list[dict[str, Any]] = []
                    if msg.get("content"):
                        content_blocks.append({"type": "text", "text": str(msg["content"])})
                    for mp in media_paths:
                        if mp.suffix.lower() == ".mp4":
                            frames = extract_video_frames_with_timestamps(mp, num_frames=video_frames)
                            for ts, jpg_bytes in frames:
                                b64 = base64.b64encode(jpg_bytes).decode("ascii")
                                content_blocks.append({"type": "text", "text": f"[{mp.name} frame at {ts}]"})
                                content_blocks.append(
                                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}}
                                )
                        else:
                            mime, _ = mimetypes.guess_type(str(mp))
                            mime = mime or "image/jpeg"
                            b64 = base64.b64encode(mp.read_bytes()).decode("ascii")
                            content_blocks.append(
                                {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}
                            )
                    oai_messages.append({"role": "user", "content": content_blocks})
                else:
                    oai_messages.append({"role": "user", "content": msg.get("content", "")})
            elif role == "assistant":
                entry: dict[str, Any] = {"role": "assistant", "content": msg.get("content") or ""}
                if msg.get("tool_calls"):
                    entry["tool_calls"] = [
                        {
                            "id": tc["id"],
                            "type": "function",
                            "function": {"name": tc["name"], "arguments": json.dumps(tc["arguments"])},
                        }
                        for tc in msg["tool_calls"]
                    ]
                oai_messages.append(entry)
            elif role == "tool":
                oai_messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": msg["tool_call_id"],
                        "name": msg["name"],
                        "content": str(msg.get("content", "")),
                    }
                )

        payload: dict[str, Any] = {
            "model": model,
            "messages": oai_messages,
            "temperature": temperature,
        }
        if provider == "groq":
            if "gpt-oss" in model:
                payload["max_tokens"] = 3500
                payload["reasoning_effort"] = "medium" if "120b" in model else "low"
            elif "qwen" in model:
                payload["max_tokens"] = 950
        if tools:
            payload["tools"] = [
                {
                    "type": "function",
                    "function": {
                        "name": t["name"],
                        "description": t.get("description", ""),
                        "parameters": t.get("parameters", {"type": "object", "properties": {}}),
                    },
                }
                for t in tools
            ]
        if response_mime_type == "application/json" and not tools and provider != "groq":
            payload["response_format"] = {"type": "json_object"}

        est_tokens = max(500, sum(len(str(m.get("content", ""))) for m in oai_messages) // 4 + 400)

        def _post() -> dict[str, Any]:
            self._pace(provider, model=model, est_tokens=est_tokens)
            r = client.post("/chat/completions", json=payload)
            if r.status_code >= 400:
                err_msg = f"HTTP {r.status_code} ({provider}:{model}): {r.text[:500]}"
                raise httpx.HTTPStatusError(err_msg, request=r.request, response=r)
            return r.json()

        raw = self._run_with_retry(_post, max_attempts=max_attempts)
        usage = raw.get("usage") or {}
        p_tok = int(usage.get("prompt_tokens", 0) or 0)
        c_tok = int(usage.get("completion_tokens", 0) or 0)
        if provider == "groq":
            self._record_groq_tpm(model, p_tok + c_tok)
        choice = raw["choices"][0]["message"]
        tool_calls: list[ToolCall] = []
        for tc in choice.get("tool_calls") or []:
            fn = tc["function"]
            args_raw = fn.get("arguments") or "{}"
            args = json.loads(args_raw) if isinstance(args_raw, str) else dict(args_raw)
            tool_calls.append(ToolCall(id=tc["id"], name=fn["name"], arguments=args))

        text = strip_thinking_blocks((choice.get("content") or "").strip())
        return LLMResponse(
            text=text,
            tool_calls=tool_calls,
            prompt_tokens=p_tok,
            completion_tokens=c_tok,
            model_used=raw.get("model", model),
            raw=raw,
        )
