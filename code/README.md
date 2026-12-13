# Marketing Campaign Orchestrator & Dual-Layer Evaluator

An evidence-grounded AI agent and dual-layer evaluation suite built for the **HackerRank Orchestrate December 2026** challenge (*"Are the Campaigns Working?"*).

## Architecture Overview

The pipeline pairs deterministic SQLite verification and math tooling with a split-provider LLM/VLM orchestrator:

1. **Verified Evidence Ledger (`code/tools/db_tools.py`, `code/agent.py`)**
   - Dynamically maps `campaign_id` to `dataset/campaign_briefs/*.md` without hardcoded tables.
   - Queries all 8 SQLite databases (`ads.sqlite`, `campaign_scopes.sqlite`, `ad_limits.sqlite`, `delivery_report.sqlite`, `outcome_reports.sqlite`, `secondary_reports.sqlite`, `ab_tests.sqlite`, `video_segment_metrics.sqlite`) strictly honoring `reported_on <= as_of` and `delivery_date <= as_of`.
   - Separates `stage='outcome'` vs `stage='funnel'` reports, marks `settles_on > as_of` as `pending`, formats `video_segment_metrics` millisecond windows as `MM:SS–MM:SS`, computes `effective_forward_cap_usd` cleanly (never subtracting historical spend from forward caps), enriches `ab_tests` arms with `meets_secondary_limit` and `primary_rank`, and attaches a deterministic `required_fields_guide` + `greedy_allocation_baseline`.

2. **Segment-Synchronized 88-File VLM Media Cache (`code/tools/media_inspector.py`, `code/warm_media_cache.py`)**
   - Pre-analyzes and caches **88 / 88** unique creative assets (`60` images, `28` MP4 videos) once into `code/cache/media_cache.json` (`0` failures), passing `video_segment_metrics` timestamp windows as context for timestamp-aligned scene summaries and OCR cues.
   - Pre-loads cached `vlm_summary` and `scenes` fields directly into `ledger.ads` so inference turns avoid redundant multimodal calls.

3. **Hybrid Tool-Using Orchestrator & Self-Repair Loop (`code/agent.py`, `code/prompts.py`, `code/tools/math_tools.py`, `code/llm_client.py`)**
   - Exposes 5 deterministic / on-demand tools: `fetch_extra_deliveries`, `inspect_creative_media`, `compute_ad_metrics`, `compute_block_projection`, and `compute_test_feasibility`.
   - Parses outputs with `json.JSONDecoder().raw_decode` + schema sanitization and validates every draft with `validate_case_output()` (checking budget conservation, `eligible=1` scope & `ad_limit` forward caps, settled secondary `<=`/`>=` guardrails, full `decision_metrics_json` SQLite math & pair coverage, strict `ab_test` IDs, conditional test pricing/deadline keys, and strict `evidence_refs_json` `source_id` whitelists).
   - Feeds exact validation error lists into an automated self-repair loop (up to 2 retries) and checkpoints per-case traces + `usage_ledger.jsonl` for crash-safe `--resume`.
   - Split-provider routing (`groq`, `gemini`, `openrouter`, optional `openai_compat`) with rate-limit pacing, persistent daily cooldown tracking (`code/cache/daily_cooldowns.json`), and automatic retry with exponential backoff on transient DNS/network errors.

4. **Dual-Layer Evaluator (`code/evaluation/main.py`)**
   - **Layer 1 (Deterministic SQLite Auditor — 100% of rows):** Independently re-queries all 8 SQLite databases at `<= as_of` and verifies schema validity, budget conservation, scope/cap compliance, secondary guardrails, zero post-`as_of` leakage, `decision_metrics_json` completeness, valid `ab_test_id`s, and exact `evidence_refs_json` citations.
   - **Layer 2 (LLM-as-a-Judge):** Evaluates sampled (or all) cases on creative/visual grounding against cached VLM facts, A/B confounder rigor, and rationale completeness, outputting structured Markdown reports (`evaluation.md` and `usage_report.md`).

---

## Development Benchmark (`dataset/sample_marketing_requests.csv`, 37 Cases)

Iterative benchmark comparing `code/main.py` predictions against `dataset/sample_output.csv`:

| Metric | v1 Baseline | v2 + Pre-Prod Polish |
| --- | ---: | ---: |
| Completed Cases | 34 / 37 (91.9%) | **37 / 37 (100.0%)** |
| Validator Pass (`valid=True`) | 31 / 37 (83.8%) | **37 / 37 (100.0%)** |
| Exact `allocations_json` Match | 23 / 37 (62.2%) | **37 / 37 (100.0%)** |
| Exact `unallocated_budget_usd` Match | 29 / 37 (78.4%) | **37 / 37 (100.0%)** |
| `decision_metrics_json` Pair Coverage | 244 / 244 (100.0%) | **270 / 270 (100.0%)** |
| `decision_metrics_json` Primary Exact | 241 / 244 (98.8%) | **270 / 270 (100.0%)** |
| `decision_metrics_json` Secondary Exact | 244 / 244 (100.0%) | **270 / 270 (100.0%)** |
| `comparisons_json` Analyzed & Proposed | — | **37 / 37 (100.0%)** |
| `creative_recommendations_json` Presence | — | **35 / 37 (94.6%)** (34 / 37 ad match) |
| Layer 1 SQLite Audit Pass | — | **37 / 37 (100.0%)** |
| Layer 2 LLM Judge Sample Pass (6 cases) | — | **4 / 6 (66.7%)** |
| Total Tokens / Est. USD Cost | 631,199 / $0.103244 *(34 cases)* | 547,148 / $0.082070 *(agent + eval)* |

---

## Setup

1. Extract `code.zip` into `code/` at the challenge repository root (alongside `dataset/`), or run directly inside the extracted folder.
2. Install exact runtime dependencies:
   ```bash
   pip install -r code/requirements.txt   # or: pip install -r requirements.txt
   ```
3. Create `.env` from `.env.example` (kept out of source control and `code.zip`):
   ```powershell
   Copy-Item code/.env.example code/.env
   ```
4. Populate `GROQ_API_KEY` and `GEMINI_API_KEY` in `code/.env` (optionally add `OPENROUTER_API_KEY` or `OPENAI_COMPAT_API_KEY` + `OPENAI_COMPAT_BASE_URL` as a third worker).
5. **Media Cache Behavior:** `code.zip` excludes runtime caches cleanly. On a fresh run, `tools/media_inspector.py` analyzes `.jpg`/`.mp4` creatives lazily on demand (disk-caching into `cache/media_cache.json` so each of the 88 files is inspected at most once), or you can pre-warm all 88 files upfront via `python code/warm_media_cache.py`.

---

## Reproducing `output.csv`

From the challenge repository root (where `dataset/` sits beside `code/`), run **one command** to regenerate `output.csv` and all per-case traces:

```bash
python code/main.py --input dataset/marketing_requests.csv --output output.csv --traces-dir code/traces --resume --workers 2
```

*(If running from inside the extracted `code/` folder directly, run `python main.py --input ../dataset/marketing_requests.csv --output ../output.csv --traces-dir traces --resume --workers 2`.)*

To run the Dual-Layer Evaluator (`evaluation/evaluation.md` and `evaluation/usage_report.md`):

```bash
python code/evaluation/main.py --requests dataset/marketing_requests.csv --predictions output.csv --traces-dir code/traces --eval-md code/evaluation/evaluation.md --usage-md code/evaluation/usage_report.md --judge-sample-rate 0.10
```

*(Pass `--judge-all` to judge all 500 cases, or `--judge-sample-rate 0` for instant zero-API Layer 1 SQLite verification.)*

---

## How Comparison Results, Evaluation, and Reproducibility Work

### How the Solution Uses Comparison Results (`comparisons_json`)
- **Completed A/B Tests (`status="analyzed"`):** `tools/db_tools.py` joins `ab_tests.sqlite` on `delivery_id <= as_of` and performs **sibling arm expansion**—automatically pulling both `ab_test` delivery arms (`ab_test_sibling`) even if an arm ran outside the direct `case_scopes` filter. `agent.py` computes each arm's primary metric, `primary_rank`, and `meets_secondary_limit` (`<=`/`>=` against `secondary_limit_pct` using settled reports only) so the agent isolates single-variable creative/delivery differences without swapping arms or confounding multi-variable changes.
- **Proposed Follow-Up Tests (`status="proposed"`):** When requested, the agent designs a single-variable follow-up comparison (`comparison_id: null`, explicit `arms`, `varied`, `held_fixed`, and `decision_rule`). When test pricing (`arm_cost`, `setup_fee`) or a delivery/review deadline is specified, `tools/math_tools.py:compute_test_feasibility()` deterministically sets `available_for_test_usd` equal to `unallocated_budget_usd` after rollout allocations, computes `estimated_cost_usd = 2 * arm_cost + setup_fee`, and sets `fits_budget` and `fits_deadline` (without deducting proposed test cost from `unallocated_budget_usd`).

### How the Evaluator Reviews Decisions (`evaluation/main.py`)
- **Layer 1 (Deterministic SQLite Audit — 100% of 500 cases):** Independently re-queries all 8 SQLite databases at `<= as_of` and verifies CSV/JSON schema validity, exact budget conservation (`sum(allocations) + unallocated == budget_usd`), `eligible=1` scopes, forward `scope`/`ad_limit` cap compliance (never subtracting historical spend), settled secondary guardrails, zero post-`as_of` leakage, full `decision_metrics_json` coverage & math parity, valid `ab_test_id`s, valid `ad_id`s, and strict `evidence_refs_json` `source_id` whitelists.
- **Layer 2 (LLM-as-a-Judge):** Grades sampled (or all) cases (`1–5` + pass/fail + notes) on creative/visual grounding against cached VLM facts & copy, A/B confounder isolation, and rationale completeness against every sub-question in the request.

### Model Costs & Nondeterminism Affecting Reproducibility
- **Cross-Provider Free-Tier Routing & Temperature:** Inference uses `temperature=0.0` with split-provider fallback routing (`groq:openai/gpt-oss-120b` + Gemini Flash/Flash-Lite variants, falling back cleanly on RPM/TPM/RPD limits via persistent `daily_cooldowns.json` timestamps). Minor phrasing or judge-sample variance across providers/fallback models can occur under dynamic rate limits.
- **Mitigation via Deterministic Guardrails:** All numeric metrics (`pair_metrics`), forward caps (`effective_forward_cap_usd`), `greedy_allocation_baseline`, `required_fields_guide`, test math (`compute_test_feasibility`), and `validate_case_output()` hard invariants + self-repair retries lock down deterministic allocations, metrics, and citations (`500/500` Layer 1 Pass).
- **End-to-End Cost:** The full 500-case submission run (`758` Agent Inference calls + `87` VLM Warmup calls + `50` Layer 2 Judge calls = `895` calls, `4,326,599` tokens) totaled **~$0.575 (`$0.574798`)**, averaging `$0.001150` per request.

---

## Final 500-Case Production Summary

Official end-to-end run across all **500 / 500** scored cases (`dataset/marketing_requests.csv` → `output.csv`, audited in `code/evaluation/evaluation.md` and `code/evaluation/usage_report.md`):

| Metric | Result |
| --- | ---: |
| Output CSV Integrity (`output.csv`) | **500 / 500** rows (UTF-8 LF, exact order, `0` JSON/NaN errors) |
| Overall Evaluation Pass Rate (`evaluation.md`) | **489 / 500** (`97.8%`) |
| Layer 1 Deterministic SQLite Audit Pass | **500 / 500** (`100.0%`, `0` L1 warnings) |
| Layer 2 LLM-as-a-Judge Pass (`10%` sample = `50` cases) | **39 / 50** (`78.0%`, `11` judge fails) |
| Layer 2 Average Scores (Creative / A/B Rigor / Rationale / Overall, 1–5) | `4.50` / `4.46` / `4.32` / `4.36` |
| Total Model Calls (All 3 Stages) | **895** (`758` Agent Inference + `87` VLM Warmup + `50` Judge) |
| Total Tokens (`3,874,367` prompt + `452,232` completion) | **4,326,599** (`8,653.20` avg/request) |
| Estimated Total Cost (USD) | **$0.574798** (`$0.001150` avg/request) |

### End-to-End Stage Breakdown (`code/evaluation/usage_report.md`)

| Stage | Calls | Total Tokens | Est. Cost (USD) |
| --- | ---: | ---: | ---: |
| VLM Media Cache Warmup (`88/88` files cached; `87` logged calls) | 87 | 176,044 | $0.026322 |
| Agent Inference (`500` cases across Gemini Flash/Lite & Groq) | 758 | 3,963,262 | $0.528127 |
| Evaluator (Layer 2 Judge on `50` sampled cases) | 50 | 187,293 | $0.020349 |
| **Total** | **895** | **4,326,599** | **$0.574798** |
