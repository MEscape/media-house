# Recommended model configuration (2026-11-17)

**Applied 2026-11-17** after the owner's approval ("everything ok, full adjustment"); see
`IMPLEMENTATION_LOG.md`. The writer choice was confirmed in BM-3 (n = 3). "Validated" = measured on project data in this study;
"hypothesis" = inferred from a neighbouring measurement or price only.

Two preconditions hold for every OpenRouter route below:

1. The request must carry a `reasoning` setting (today it does not). Without it Claude 5.x routes
   return empty answers on long prompts (MS-05).
2. The fact gate runs on every generated script before the owner sees it as "ready".

## Current vs recommended first routes

| Preset × profile | Today (`routing.py`) | Recommended | Status |
|---|---|---|---|
| balanced × fast_structured | `gemini-3.5-flash-lite` (direct) | `anthropic/claude-haiku-5.5`, reasoning off | validated (BM-1: 0.975 vs 0.85) |
| balanced × reasoning_editorial | `gemini-2.5-flash` (outdated) | `anthropic/claude-haiku-5.5`, reasoning low | hypothesis |
| balanced × creative_longform | `gemini-3.8-flash` (direct) | `openai/gpt-6-luna`, reasoning low | validated n=1 (BM-2: hard-flag rate 0.11 vs 0.34) |
| quality × creative_longform | `anthropic/claude-3.5-haiku` (outdated) | `anthropic/claude-sonnet-5.5`, reasoning low | validated n=1 |
| quality × fast/reasoning | Gemini 2.5 / `claude-3.5-haiku` (outdated) | `anthropic/claude-haiku-5.5` | validated for checks; hypothesis otherwise |
| free_only × creative_longform | `nvidia/nemotron-3-ultra-550b-a55b:free` | keep (only free option measured) **but** fact gate mandatory; warn in UI that free scripts carry ~3× the errors | validated n=1 (0.38) |
| free_only × fast_structured | `gemini-3.5-flash-lite` | Nemotron free first, Flash-Lite second | validated (BM-1: 0.975 vs 0.85) |
| vision_multimodal (all) | Gemini 2.5 / 3.5 Flash-Lite | keep; drop retired 2.5 ids once a vision set exists | not benchmarked |

## Per task

### Script fact gate (new, levels 1-3 of `AI_OUTPUT_QUALITY_GATES.md`)
* **Model:** `anthropic/claude-haiku-5.5` · **Provider:** OpenRouter (Anthropic, Bedrock, Vertex behind it; pin with `provider.order` if reproducibility matters) · reasoning `{"enabled": false}`, `response_format: json_object`, brief as cached prefix.
* **Why:** best accuracy (0.975 on 40 hard sentences), identical answers on a repeat, 1.3 s p50, about 0.02 USD per script.
* **Alternatives tested:** 6 decision models (Jev 1.14, Liquid d1.2/ultra, Perplexity Deciders, Gemini Decision, GPT-6 Luna Decisions), 11 chat routes, 2 routers (BM-1).
* **Limits:** validated on one brief; on full-brief checks some flags are pedantic. A person still decides on each flag.
* **Fallback:** `~deepseek/deepseek-flash-latest` (0.95-0.975); also used **instead** of Haiku when the writer is a Claude model (writer ≠ checker family). Agreement with Haiku 88-93 % (MS-07).
* **Escalate:** a flag on a sentence with a number or a product name → owner list; no second model.
* **Status:** validated (checker); the gate itself is a design.

### Script writing (L3-L8)
* **Balanced:** `openai/gpt-6-luna` (OpenAI via OpenRouter) · reasoning `{"effort": "low"}`.
  * Why: fewest fact errors (9 hard flags / 80 sentences), 0.01 USD per script, 7.7 min, 10 of 12 calls first try.
  * Limits: weakest craft (78: delivery 35, memes 56, momentum 62); n = 1; shorter script (5:16).
  * Fallback: `anthropic/claude-haiku-5.5` (effort low; craft 86, rate 0.15, but 26 min), then Nemotron free.
* **Quality:** `anthropic/claude-sonnet-5.5` · reasoning `{"effort": "low"}`.
  * Why: 12 of 13 calls first try, 1 refusal, 3.5 min, craft 86, rate 0.14.
  * Limits: 0.35 USD per script (booked as 0.09 by today's ledger), ignores `json_object` on short prompts (BM-1); errors still occur ("ab 18").
  * Fallback: Haiku 5.5 effort low, then GPT-6 Luna.
* **Alternatives tested:** Haiku 5.5 off/low, Gemini 3.8 Flash, Nemotron free, DeepSeek v4.1 Flash.
* **Do not use first:** Gemini 3.8 Flash (best craft 92 but 0.34 error rate), Nemotron (0.38), DeepSeek v4.1 Flash as writer (reasoning leaks into the answer, 4 of 7 calls failed).
* **Escalate:** validator refusal → next route (as today); fact-gate flags → owner list, not a rewrite loop.
* **Status:** validated, n = 3 (BM-3, 2026-11-18): Luna 0.07 raw flag rate but craft 71 and 1 of 3 runs fell back; Sonnet 0.20, craft 85, 3 of 3; Haiku 0.26, 54 min. Routes kept.

### Extraction from the brief (L1-L2)
* `anthropic/claude-haiku-5.5`, reasoning off · fallback Nemotron free · escalate on validator failure.
* **Status:** hypothesis (nearest measure: BM-1 fact reading).

### Editorial reasoning (L9, L10)
* Local / deterministic first (already there). Remote: Haiku 5.5 reasoning low → Nemotron free.
* **Status:** hypothesis.

### Ranking / scores (L12, L13) and high-volume yes/no screens
* Non-LLM detectors first. Candidate for a later decision profile: `typesafe/jev-1.14` via
  `POST /api/alpha/decisions` (0.3 s, 0.05 USD/1k, recall 1.0 on BM-1, 3-4 false alarms / 17).
* Fallback `liquid/d1.2`, then Haiku 5.5 asking the same question as JSON.
* **Limits:** single provider (TypeSafe); alpha endpoint; probabilities drift up to 0.12 between runs, so never cache a verdict by probability.
* **Status:** validated for screening fact sentences only; no labels for shot ranking / continuity.

### Advice tips (L15-L17, L19)
* Haiku 5.5 reasoning off → Nemotron free. Low risk (advice only). **Status:** hypothesis.

### Vision (L18, L20, L21), images (G1, G2), local models
* Keep as is. Nano Banana 2.1 for poses (measured 2026-11-15), Flux.2 Klein for text-to-image,
  local Whisper/OCR/embeddings (measured in `docs/model_audit/`). **Status:** unchanged.

## Request settings per OpenRouter route

| Route | `reasoning` | other |
|---|---|---|
| `anthropic/claude-haiku-5.5` structured / checks | `{"enabled": false}` | `usage: {include: true}` |
| `anthropic/claude-haiku-5.5` creative | `{"effort": "low"}` | |
| `anthropic/claude-sonnet-5.5` | `{"effort": "low"}` | lenient JSON parse (prose before JSON) |
| `openai/gpt-6-luna` | `{"effort": "low"}` | |
| any route, privacy project | – | `provider: {zdr: true, data_collection: "deny"}`; `none` removes all remote routes incl. failover |

Lidl material stays under NDA: no remote route for that project until a privacy flag exists.
