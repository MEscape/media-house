# Intelligent model routing: design (2026-11-17)

The app already has the right skeleton: `AiRouter` (`content_intelligence/application/router.py`)
routes by **preset × task profile**, fails over on quota / error / validation, keeps circuit
breakers, a reply cache and a spend ledger. This document says what to change, not what to
rebuild. **Implemented 2026-11-17 after the owner's approval** (changes 1-4, 6, 7; change 5 waits
for labels); see `IMPLEMENTATION_LOG.md`.

## 1. What the measurements say about routing

| Strategy | Tested | Result |
|---|---|---|
| A Task-based routing | yes (profiles exist) | keep; add one profile for typed decisions |
| B Complexity-based | no | no complexity signal exists that predicts difficulty for our tasks; not worth building now |
| C Quality-based escalation (cheap → strong on validation failure) | yes, the router does it | keep; but it escalates on *format* failures only, and the stale first routes fail often (e.g. Gemini 3.5 Flash-Lite missed 4 of 24 errors without failing validation: escalation never triggers on *wrong* answers) |
| D Multi-model (writer + independent checker) | yes (fact check) | **keep, for the fact gate only**: the checker must be a different family from the writer |
| E Confidence-based (Jev probability → escalate) | yes (simulated on BM-1) | Jev screen + Haiku on flagged: 0.975, same as Haiku alone, 23 % cheaper (0.19 vs 0.25 USD/1k). **Not worth a second moving part at current volume** |
| F Human-review routing | design only | one escalation step, then the owner's list (see `AI_OUTPUT_QUALITY_GATES.md`) |
| Third-party routers (`openrouter/auto`, `typesafe/jev-router`) | yes | 0.975 / 0.950, but a different model per call (non-reproducible); not for production |

## 2. Proposed changes (each independently testable)

1. **Refresh the route tables** (`routing.py` `_REMOTE_MATRICES`, `MODEL_CATALOG`) with measured
   models and current prices; drop `claude-3.5-haiku`, `qwen-2.5-72b`, Gemini 2.5 entries.
   For `fast_structured`/checks: Haiku 5.5 → DeepSeek v4.1 Flash → Nemotron free (Gemini 3.5
   Flash-Lite last, not first).
2. **Per-route reasoning setting** in `LlmSettings` (`reasoning: dict | None`) sent to OpenRouter.
   Measured: Haiku 5.5 without it spends all 16k output tokens thinking and returns nothing on the
   blueprint prompt; with `{"enabled": false}` it answers in 14 s. Without this field every Claude
   4.5+/5.x route is broken for long prompts.
3. **Book the billed cost**, not the catalog estimate: read `usage.cost` (send `usage: {include:
   true}`); fall back to the estimate only when absent.
4. **Privacy per project**: a project flag `remote_ai: none | zdr_only | allowed`. `zdr_only` adds
   `provider: {zdr: true, data_collection: "deny"}`; `none` removes every remote route *including
   failover* (closes the open item in `docs/script-craft/research.md` §10).
5. **Decision profile** (`TaskProfile.DECISION`) backed by `POST /api/alpha/decisions` for yes/no,
   choice and score tasks, with a chat-model fallback that asks the same question as JSON. Start
   with the tasks that have labels (fact check); add continuity / retake once labelled.
6. **Rate-limit awareness**: new OpenRouter accounts get 20 requests/min per model. Parallel work
   (graphics, per-sentence checks) must cap concurrency per model or spread across two models.
7. **Record served model + provider** from the response (`model`, `provider`) in provenance; the
   router records the requested id today.

## 3. Route tables proposed (BM-1 + BM-2; see `RECOMMENDED_MODEL_CONFIGURATION.md`)

| Profile | 1st | 2nd | 3rd (free) | Last resort |
|---|---|---|---|---|
| fast_structured / checks | `anthropic/claude-haiku-5.5` (thinking off) | `~deepseek/deepseek-flash-latest` | `nvidia/nemotron-3-ultra-550b-a55b:free` | local |
| reasoning_editorial | same as above (thinking low) | | | |
| creative_longform, balanced | `openai/gpt-6-luna` (effort low) | `anthropic/claude-haiku-5.5` (effort low) | Nemotron free | Gemini 3.8 Flash direct |
| creative_longform, quality | `anthropic/claude-sonnet-5.5` (effort low) | Haiku 5.5 (effort low) | GPT-6 Luna | – |

Never `~deepseek/deepseek-flash-latest` in creative_longform (BM-2: reasoning leaks into the
answer). Writer choice is n = 1 until BM-3 (roadmap R7).
| vision_multimodal | untested; keep current | | | |
| decision (new) | Haiku 5.5 JSON (accuracy) or Jev (volume) | `liquid/d1.2` | `perplexity/pplx-decider-v1.3:free` | rules |

## 4. What not to build

* No complexity classifier in front of every call: no evidence it pays.
* No chain of three or more models for one answer.
* No automatic switch of the production model on a benchmark result: a route-table change is a
  reviewed commit with the benchmark file next to it.
