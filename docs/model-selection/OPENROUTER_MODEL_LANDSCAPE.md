# OpenRouter model landscape (snapshot 2026-11-17)

Source: live `GET https://openrouter.ai/api/v1/models?output_modalities=all` (727 models) and
`/api/v1/models/<id>/endpoints`, pulled 2026-11-17. Raw table:
`benchmarks/model_selection/data/openrouter_snapshot_2026-11-17.txt` (id | $/M in | $/M out | context |
modalities | created | structured outputs). Prices change: re-pull before any decision.

## 1. What OpenRouter is good for here

* **One key, one bill, many providers.** The app already has an `openrouter` preset; every model
  below is reachable through it with the same `/chat/completions` call the router uses.
* **Provider fallback per model.** `claude-haiku-5.5` is served by Anthropic, Bedrock, Vertex and
  Azure: one provider down does not stop the model. Single-provider models (Jev: TypeSafe only;
  Qwen: Alibaba only) have no such cover.
* **Typed-decision endpoint** (`POST /api/alpha/decisions`, alpha): models answer `noul` (yes/no
  probability), `choice`, `score` and `box` questions with probabilities. No JSON parsing, no
  invalid output. See `JEV_AND_HIGH_VALUE_MODEL_ASSESSMENT.md`.
* **Real billed cost per call** in `usage.cost` (send `usage: {include: true}`). The app's router
  ignores it today and books a catalog *estimate* instead (`router.py:458`).
* **Privacy controls per request**: `provider.data_collection: "deny"`, `provider.zdr: true`
  (zero-data-retention endpoints only), `provider.only/ignore/order`, `allow_fallbacks`,
  `require_parameters` (only providers that honour `response_format`), `sort: price|latency|throughput`,
  `max_price`. The app sends none of these.

## 2. Limits measured on this key

| Limit | Value | Effect |
|---|---|---|
| Credit | 10 USD bought, 1.50 used before this work | hard stop at the balance |
| New-account rate limit | **20 requests/min per model** (HTTP 429 `new-account-rpm`) | hit at 8 parallel requests on Gemini 3.8 Flash and GPT-6 Luna; the router must back off (it does: `Retry-After`) |
| `:free` models | provider rate limits; earlier sessions saw daily caps | fine for tests, not for a production run |

## 3. Candidate models by job (prices USD per 1M tokens, in / out)

### Typed decisions (classification, yes/no, pick one, score)

| Model | In | Out | Context | Input | Note |
|---|---|---|---|---|---|
| `typesafe/jev-1.14` (`~typesafe/jev-latest`) | 0.042 | 0 | 262k | text, image | TypeSafe "System One" decision model |
| `liquid/d1.2` / `liquid/d1.2-ultra` | 0.02 / 0.042 | 0 | 65k | text, image | `liquid/d1` expires 2026-11-20 |
| `perplexity/pplx-decider-v1.3:free` | 0 | 0 | 262k | text, image | free variant |
| `perplexity/pplx-decider-flash-v1.2` | 0.01 | 0 | 262k | text, image | cheapest paid |
| `google/gemini-decision-1` | 0.10 | 0 | 262k | text, image, **audio, video** | only decision model that takes audio/video |
| `openai/gpt-6-luna-decisions` | 0.10 | 0 | 1.05M | text, image | |

### Cheap general chat (structured JSON, extraction, checks)

| Model | In | Out | Note |
|---|---|---|---|
| `anthropic/claude-haiku-5.5` | 0.10 | 0.50 | cache read 0.01; 5 providers; JSON reliable (measured) |
| `openai/gpt-6-luna` | 0.10 | 0.50 | |
| `~deepseek/deepseek-flash-latest` (= `deepseek-v4.1-flash-1017`) | 0.036 | 0.50 | |
| `~z-ai/glm-flash-latest` | 0.04 | 0.078 | cheapest output |
| `qwen/qwen3.8-flash` | 0.15 | 0.47 | Alibaba only |
| `minimax/minimax-m3.1-flash` | 0.075 | 0.30 | |
| `nvidia/nemotron-3-ultra-550b-a55b:free` | 0 | 0 | current free creative route |

### Strong / long-form writing

| Model | In | Out | Note |
|---|---|---|---|
| `google/gemini-3.8-flash` | 0.825 | 4.125 | best script in the 2026-11-15 free-tier test |
| `anthropic/claude-sonnet-5.5` | 2.0 | 10.0 | |
| `anthropic/claude-opus-5.5` | 4.0 | 20.0 | |
| `openai/gpt-6.1-terra` / `-sol` | 1.0 / 2.0 | 5.0 / 10.0 | |
| `moonshotai/kimi-k3.1-pro` | 0.24 | 8.40 | |
| `google/gemini-4-argon` / `-carbon` | 2.0 | 10.0 | new Gemini 4 family |
| `:batch` variants | about half | about half | for non-urgent bulk work |

### Routers (the model is picked per request)

| Router | Measured on the fact check (47 calls) |
|---|---|
| `typesafe/jev-router` (Jev picks model + effort) | served DeepSeek v4.1 Flash 26×, GPT-6 Luna 20×, GPT-6.1 Terra 1×; 0.15 USD/1k calls |
| `openrouter/auto` | DeepSeek 33×, Terra 13×, Gemini 4 Carbon 1×; 0.42 USD/1k calls |

The served model changes from call to call. That breaks "consistency over randomness" and cache
keys unless the served model is recorded (it is, in `response.model`).

### Image, speech, video (for completeness)

Image: `google/gemini-nano-banana-2.1` (in use for poses), `black-forest-labs/flux-3-image(-klein)`,
`bytedance-seed/seedream-5-5`, `openai/gpt-image-2.6-*`. Transcription: `google/gemini-3.5-transcribe`,
`mistralai/voxtral-*-transcribe-3-0`, `nvidia/nemotron-3.5-transcribe`, `x-ai/grok-stt-2.0`. TTS:
`google/gemini-3.8-flash(-lite)-tts`, `mistralai/voxtral-mini-tts-3-0`. Video: `bytedance/seedance-2.5-flash`,
`minimax/hailuo-3-max`, `x-ai/grok-imagine-video-1.5-lite`. Embeddings/rerank: `nvidia/nemotron-3.5-embed-*:free`,
`nvidia/nemotron-3.5-rerank-8b:free`, `qwen/qwen3-reranker-0.6b`. None of these were benchmarked:
the app has no TTS or video generation, and local Whisper costs 0.

## 4. Where OpenRouter is NOT the best access path

* **Transcription:** local faster-whisper large-v3 (0 USD, measured 8/8 numbers right) stays.
  Hosted STT is billed per audio token and sends the creator's voice out.
* **Gemini free tier:** the direct Gemini key gives free requests OpenRouter bills for. Fine for
  non-confidential tests; Google's free-tier terms allow training on inputs (`docs/overhaul/ai-providers.md`).
* **Groq free tier:** fast and free for short prompts, but rejects requests over ~6-8k tokens
  (HTTP 413, measured 2026-11-15). Not usable for the full brief.

## 5. Stale entries in the app's catalog (`content_intelligence/domain/routing.py`)

`anthropic/claude-3.5-haiku` (0.80/4.00 in the catalog) → `claude-haiku-5.5` costs 0.10/0.50.
`qwen/qwen-2.5-72b-instruct`, `google/gemini-2.5-flash`, `gemini-2.5-pro` are 1-2 generations old.
Unknown paid models are booked at 0.50/1.50 regardless of the real price.
