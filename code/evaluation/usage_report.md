# Token Usage and Cost Report

- **Requests Evaluated:** 500
- **Total Model Calls:** 895
- **Total Input (Prompt) Tokens:** 3,874,367
- **Total Output (Completion) Tokens:** 452,232
- **Total Tokens:** 4,326,599
- **Average Tokens per Request:** 8,653.20
- **Estimated Total Cost (USD):** $0.574798
- **Estimated Cost per Request (USD):** $0.001150

## Breakdown by Stage and Model

| Stage | Provider | Model | Calls | Prompt Tokens | Completion Tokens | Total Tokens | Est. Cost (USD) |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Agent Inference | `gemini` | `gemini-3-flash-preview` | 4 | 18,353 | 2,955 | 21,308 | $0.004526 |
| Agent Inference | `gemini` | `gemini-3.1-flash-lite` | 483 | 2,292,528 | 266,119 | 2,558,647 | $0.335700 |
| Agent Inference | `gemini` | `gemini-3.5-flash-lite` | 227 | 1,050,525 | 111,255 | 1,161,780 | $0.149555 |
| Agent Inference | `gemini` | `gemini-3.7-flash` | 2 | 9,361 | 1,779 | 11,140 | $0.002472 |
| Agent Inference | `gemini` | `gemini-3.8-flash` | 10 | 46,378 | 6,017 | 52,395 | $0.010567 |
| Agent Inference | `groq` | `openai/gpt-oss-120b` | 8 | 30,332 | 13,904 | 44,236 | $0.012892 |
| Agent Inference | `groq` | `openai/gpt-oss-20b` | 24 | 96,498 | 17,258 | 113,756 | $0.012415 |
| Evaluator (Layer 2 Judge) | `gemini` | `gemini-3.1-flash-lite` | 50 | 181,893 | 5,400 | 187,293 | $0.020349 |
| VLM Media Cache Warmup | `gemini` | `gemini-3.5-flash` | 3 | 4,664 | 1,106 | 5,770 | $0.001363 |
| VLM Media Cache Warmup | `gemini` | `gemini-3.5-flash-lite` | 84 | 143,835 | 26,439 | 170,274 | $0.024959 |
