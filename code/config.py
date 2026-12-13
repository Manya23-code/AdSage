"""Configuration loader for split-provider HackerRank Orchestrate marketing agent."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

CODE_DIR = Path(__file__).resolve().parent
REPO_ROOT = CODE_DIR.parent
DATASET_DIR = REPO_ROOT / "dataset"
CACHE_DIR = CODE_DIR / "cache"
TRACES_DIR = CODE_DIR / "traces"
MEDIA_CACHE_PATH = CACHE_DIR / "media_cache.json"
EVAL_DIR = CODE_DIR / "evaluation"

# Load code/.env first, then fallback to repo-root .env without overriding existing env vars.
load_dotenv(CODE_DIR / ".env", override=False)
load_dotenv(REPO_ROOT / ".env", override=False)

SUPPORTED_PROVIDERS = {"gemini", "groq", "openrouter", "openai_compat"}

# Approximate per-1M-token USD pricing for reporting (input_usd_per_1m, output_usd_per_1m).
# Free-tier Groq/Gemini calls still log token counts and list catalog-equivalent rates for transparency.
MODEL_PRICING_PER_1M: dict[str, tuple[float, float]] = {
    "gemini-3.5-flash-lite": (0.10, 0.40),
    "gemini-3.1-flash-lite": (0.10, 0.40),
    "gemini-3.1-flash-lite-preview": (0.10, 0.40),
    "gemini-3.5-flash": (0.15, 0.60),
    "gemini-3.7-flash": (0.15, 0.60),
    "gemini-3.8-flash": (0.15, 0.60),
    "gemini-3-flash-preview": (0.15, 0.60),
    "gemini-flash-latest": (0.15, 0.60),
    "gemini-2.5-flash": (0.15, 0.60),
    "gemini-2.5-flash-lite": (0.10, 0.40),
    "gemini-2.5-pro": (1.25, 10.00),
    "gemini-2.0-flash": (0.10, 0.40),
    "openai/gpt-oss-120b": (0.15, 0.60),
    "openai/gpt-oss-20b": (0.075, 0.30),
    "qwen/qwen3.8-27b": (0.20, 0.60),
    "google/gemini-2.5-flash": (0.15, 0.60),
    "google/gemini-2.5-pro": (1.25, 10.00),
    "openai/gpt-4o-mini": (0.15, 0.60),
    "openai/gpt-4o": (2.50, 10.00),
}


def estimate_cost_usd(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    """Estimate USD cost for a model call given token counts."""
    normalized = model.strip().lower()
    in_rate, out_rate = MODEL_PRICING_PER_1M.get(normalized, (0.0, 0.0))
    if in_rate == 0.0 and out_rate == 0.0:
        for key, rates in MODEL_PRICING_PER_1M.items():
            if key in normalized:
                in_rate, out_rate = rates
                break
    return round((prompt_tokens * in_rate + completion_tokens * out_rate) / 1_000_000.0, 8)


@dataclass(frozen=True)
class Settings:
    """Runtime settings loaded from environment variables."""

    llm_provider: str
    agent_provider: str
    vlm_provider: str
    eval_provider: str
    agent_model: str
    vlm_model: str
    eval_model: str
    groq_api_key: str
    groq_base_url: str
    groq_fallback_models: tuple[str, ...]
    groq_min_interval_sec: float
    agent_fallback_routes: tuple[tuple[str, str], ...]
    gemini_api_key: str
    gemini_fallback_models: tuple[str, ...]
    openrouter_api_key: str
    openrouter_base_url: str
    openai_compat_api_key: str
    openai_compat_base_url: str
    max_workers: int
    max_retries: int
    retry_min_wait_sec: float
    retry_max_wait_sec: float
    request_timeout_sec: float


def get_settings() -> Settings:
    """Build immutable Settings from environment variables."""
    llm_provider = os.getenv("LLM_PROVIDER", "groq").strip().lower()
    agent_provider = os.getenv("AGENT_PROVIDER", llm_provider).strip().lower()
    vlm_provider = os.getenv("VLM_PROVIDER", "gemini").strip().lower()
    eval_provider = os.getenv("EVAL_PROVIDER", agent_provider).strip().lower()

    for pname, pval in (
        ("LLM_PROVIDER", llm_provider),
        ("AGENT_PROVIDER", agent_provider),
        ("VLM_PROVIDER", vlm_provider),
        ("EVAL_PROVIDER", eval_provider),
    ):
        if pval not in SUPPORTED_PROVIDERS:
            raise ValueError(f"Unsupported {pname}: {pval!r}")

    raw_fallbacks = os.getenv(
        "GROQ_FALLBACK_MODELS",
        "openai/gpt-oss-20b",
    )
    fallbacks = tuple(m.strip() for m in raw_fallbacks.split(",") if m.strip())

    raw_gem_fallbacks = os.getenv(
        "GEMINI_FALLBACK_MODELS",
        "gemini-3.1-flash-lite,gemini-3.8-flash,gemini-3.7-flash,gemini-3-flash-preview,gemini-flash-latest,gemini-3.5-flash-lite,gemini-3.5-flash,gemini-3.1-flash-lite-preview",
    )
    gem_fallbacks = tuple(m.strip() for m in raw_gem_fallbacks.split(",") if m.strip())

    raw_routes = os.getenv(
        "AGENT_FALLBACK_ROUTES",
        "gemini:gemini-3.1-flash-lite,gemini:gemini-3.8-flash,gemini:gemini-3.7-flash,gemini:gemini-3-flash-preview,gemini:gemini-flash-latest,gemini:gemini-3.5-flash-lite,gemini:gemini-3.5-flash,gemini:gemini-3.1-flash-lite-preview,groq:openai/gpt-oss-20b",
    )
    routes: list[tuple[str, str]] = []
    for item in raw_routes.split(","):
        item = item.strip()
        if ":" in item:
            p, m = item.split(":", 1)
            p, m = p.strip().lower(), m.strip()
            if p in SUPPORTED_PROVIDERS and m:
                routes.append((p, m))

    return Settings(
        llm_provider=llm_provider,
        agent_provider=agent_provider,
        vlm_provider=vlm_provider,
        eval_provider=eval_provider,
        agent_model=os.getenv("AGENT_MODEL", "openai/gpt-oss-120b").strip(),
        vlm_model=os.getenv("VLM_MODEL", "gemini-3.5-flash-lite").strip(),
        eval_model=os.getenv("EVAL_MODEL", "openai/gpt-oss-120b").strip(),
        groq_api_key=os.getenv("GROQ_API_KEY", "").strip(),
        groq_base_url=os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1").strip().rstrip("/"),
        groq_fallback_models=fallbacks,
        groq_min_interval_sec=float(os.getenv("GROQ_MIN_INTERVAL_SEC", "1.5")),
        agent_fallback_routes=tuple(routes),
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_fallback_models=gem_fallbacks,
        openrouter_api_key=os.getenv("OPENROUTER_API_KEY", "").strip(),
        openrouter_base_url=os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1").strip().rstrip("/"),
        openai_compat_api_key=os.getenv("OPENAI_COMPAT_API_KEY", "").strip(),
        openai_compat_base_url=os.getenv("OPENAI_COMPAT_BASE_URL", "").strip().rstrip("/"),
        max_workers=int(os.getenv("MAX_WORKERS", "2")),
        max_retries=int(os.getenv("MAX_RETRIES", "5")),
        retry_min_wait_sec=float(os.getenv("RETRY_MIN_WAIT_SEC", "1.0")),
        retry_max_wait_sec=float(os.getenv("RETRY_MAX_WAIT_SEC", "30.0")),
        request_timeout_sec=float(os.getenv("REQUEST_TIMEOUT_SEC", "120.0")),
    )
