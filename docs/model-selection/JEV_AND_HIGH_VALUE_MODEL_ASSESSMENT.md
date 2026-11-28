# Jev and other high-value models (2026-11-17)

## 1. What "Jev" is (verified, not assumed)

| Item | Value (source: OpenRouter `/api/v1/models`, `/endpoints`, a live call) |
|---|---|
| Maker | TypeSafe (OpenRouter author slug `typesafe`) |
| Model ids | `typesafe/jev-1.14` (served as `typesafe/jev-1.14-20261014`), `typesafe/jev-1.13`, alias `~typesafe/jev-latest` |
| Kind | **typed decision model** ("System One"): output modality `decisions`, not text |
| API | `POST https://openrouter.ai/api/alpha/decisions` (alpha), questions of type `noul` (yes/no probability), `choice`, `score`, `box` |
| Input | text and images, 262k context |
| Price | 0.042 USD per 1M input tokens, output free; billed cost comes back in `usage.cost` |
| Providers | one (TypeSafe); no provider fallback |
| Related | `typesafe/jev-router`: a chat router that uses Jev to pick a model and reasoning effort per request (variable price) |
| Not the same thing | `jg` ("jev grep") in this repo's tooling is a search CLI, unrelated |

Jev cannot write a script, a summary or JSON. It answers typed questions with calibrated-looking
probabilities. That makes it a candidate for every **classify / check / pick-one / score** task,
and for confidence-based routing (the probability is the routing signal).

## 2. Measured (BM-1, fact check of German script sentences against the ALDI fact sheet)

Data: `benchmarks/model_selection/data/` (64 easy items, 40 hard items from real model-written
ALDI scripts plus calculation/hedge traps, 7 "strict" items where a careful editor and a lenient
one could disagree). Labels by hand. Positive class = unsupported sentence (the error to catch).
Full table: `MODEL_BENCHMARK_RESULTS.md`.

| Route | Easy acc | Hard acc | Hard errors missed | Hard false alarms | USD / 1k checks | p50 latency |
|---|---|---|---|---|---|---|
| **Jev 1.14** (3 runs) | 1.000 | 0.900-0.925 | **0 in every run** | 3-4 | 0.054 | 0.3 s |
| Liquid d1.2 | 0.984 | 0.925 | 1 | 2 | 0.020 | 0.7 s |
| Liquid d1.2-ultra | 1.000 | 0.900 | 2 | 2 | 0.041 | 0.4 s |
| Perplexity Decider v1.3 (free) | 1.000 | 0.875 | 4 | 1 | 0 | 0.5 s |
| Gemini Decision 1 | 0.984 | 0.925 | 3 | 0 | 0.108 | 0.5 s |
| GPT-6 Luna Decisions | 0.984 | 0.875 | 4 | 1 | 0.106 | 0.4 s |
| Jev Router (chat) | – | 0.950 | 0 | 2 | 0.151 | 2.1 s |
| Claude Haiku 5.5 (chat, 2 runs) | – | **0.975** | 0 | 1 | 0.248 | 1.3 s |

What this says:

* **Jev is the best decision model at catching errors** (never missed an unsupported sentence,
  including the calculation traps "densest shot rate" and "twice the shots per second" that
  Perplexity, Gemini Decision and Liquid-ultra missed). Its cost is a fifth of Haiku's, its latency
  a quarter.
* **It over-flags.** 3-4 of 17 true hard sentences flagged (a paraphrase with filler words, a price
  "um vier Euro" for 3.79-3.99). As a gate that sends work to a person, that is ~20 % extra review.
* **Not fully deterministic.** The same request twice moved probabilities by up to 0.12 and flipped
  one item. Fine for a screen, not for a cache key that must reproduce exactly.
* **Strict items (judgement calls):** Jev agreed with the strict label on 3 of 7; Haiku on 6 of 7.
  Jev follows the literal criteria, not editorial nuance.
* **Cost does not decide this task.** A 150-sentence script costs 0.008 USD with Jev and 0.04 USD
  with Haiku (with an 8k-token brief as facts: ~0.05 vs ~0.12; Haiku's prompt cache at 0.01/M cuts
  that further). The quality difference matters more than the cents.

## 3. Where Jev should (and should not) be used

| Task (inventory id) | Jev fit | Why / next test |
|---|---|---|
| Script fact gate (new, closes the gap in `research.md` §10) | **screen only** | perfect recall, cheap, fast; Haiku is better alone (§2). Use Jev only if the volume grows ~100× (e.g. every transcript sentence of every recording) |
| Jump-cut continuity risk (L13) | **strong candidate** | it is literally a `score` question; today a chat model returns a float in JSON. Needs a labelled set of cut pairs (none exists) |
| Shot ranking for coverage (L12) | candidate | `choice` over shot ids with frame images; needs the owner's cover labels |
| Retake / blooper / keep per sentence | **strong candidate** | high volume (every sentence of every take), yes/no, probabilities give an "ask a person" band |
| Brief item category (product / claim / instruction) | candidate | `choice`; the current JSON step fails over on parse errors |
| Thumbnail pick among N concepts | weak | taste decision; needs owner preference data first |
| Relabel twin check (product picture A vs B) | candidate, untested | `noul` with two images; only 3 known pairs in ALDI, too few to measure |
| Script writing, rewriting, concepts, summaries | **no** | Jev produces no text |
| Model selection itself (Jev Router) | no for production | picks different models per call (DeepSeek 26×, Luna 20×, Terra 1× in 47 calls): breaks stable output and exact caching; 0.950 vs Haiku 0.975 |

## 4. Other high-value models found

* **Claude Haiku 5.5** (`anthropic/claude-haiku-5.5`, 0.10/0.50): best accuracy-per-dollar on the
  check task, identical answers on a repeat run, honours JSON mode, five providers behind one id,
  prompt cache 0.01/M. Replaces the stale `claude-3.5-haiku` (0.80/4.00) in the catalog.
* **DeepSeek v4.1 Flash** (`~deepseek/deepseek-flash-latest`, 0.036/0.50): 0.950-0.975, cheapest
  strong chat model; flips on borderline items between runs.
* **Nemotron 3 Ultra free** (current free creative route): 0.975 on the hard set at 0 USD, but
  6-10 s per call and free-tier limits. Keep as free fallback, not as primary.
* **Gemini 3.5 Flash-Lite** (current `fast_structured` primary in `balanced` and `free_only`):
  **0.850, the weakest chat model tested**; missed four errors including a product mix-up. It
  should not be the first route for checks.
* **Claude Sonnet 5.5**: same accuracy as Haiku on this task at 18× the price, and it ignores
  `response_format` (writes reasoning, then JSON) in 32 of 47 answers: the app's strict validator
  would refuse those.

## 5. Open (needs data the repo does not have)

Labelled cut pairs (continuity), the owner's shot preferences (coverage), retake labels per
sentence. Each is a small labelling job; the harness (`benchmarks/model_selection/harness.py`,
`decide()`) is ready for them.
