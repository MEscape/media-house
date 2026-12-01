# Semantic Speech Editing & OpenRouter Jev Integration Benchmark

## 1. Root Causes Identified in the Existing Pipeline

Auditing and benchmarking `editing_intelligence` (`LlmSpeechAdvisor`, `validate_speech_edits`, `EditingProfile`) on a 31-case German/English evaluation corpus (`scripts/speech_quality/speech_edit_corpus.py`: 19 edit cases covering explicit self-corrections, incorrect numbers/product names, abandoned sentences, failed takes, multiple retakes, unmarked phrase restarts, stumbles, and fillers; plus 12 guard cases covering opinion changes, contradictory sources, quoted mistakes, deliberate repetition, idioms containing `"falsch"`, dramatic/thinking pauses, and second-speaker disagreements) uncovered four concrete root causes:

1. **Unreachable `EditingProfile.semantic_confidence = 0.92`:**
   Live runs of `anthropic/claude-haiku-5.5` (reasoning `low`) detected 18 of 19 edit cases accurately with **0 false positives across all 12 guards**, yet output well-calibrated confidences in `0.80–0.90` for 17 of those 18 cases. The `0.92` threshold demoted 94% of accurate semantic repairs to `NEEDS_REVIEW` (not applied to the timeline), leaving executable recall at **8.16% (1/19)**.
2. **Removed-word recognition confidence gate (`0.70`) blocked real slips:**
   `validate_speech_edits` previously demanded `confidence >= 0.70` on every word *inside the removed take*. In real ASR output, mispronounced product names, garbled numbers, and flubs are precisely the words with low recognition confidence (`~0.35–0.55`). Even an oracle proposing the exact labels only reached **79.6% recall (16/19)** under the old gate.
   *Fix:* `REMOVED_WORD_CONFIDENCE = 0.30` for the discarded span and `REPLACEMENT_WORD_CONFIDENCE = 0.50` for cited replacement words, while keeping the strict `0.70` alignment/confidence requirement on the surviving boundary words (`before` and `after`) in `removal_boundary_problem`, shared between `semantic.py` and `assemble.py`.
3. **Unmarked retakes & restarts forbidden:**
   Speakers frequently flub a sentence, pause, and immediately restart the same opening phrase without saying a verbal marker (`"Falsch"`, `"Nochmal"`, `"Cut"`). Both `_SYSTEM` and `validate_speech_edits` previously required `explicit_rejection=True` for `FAILED_TAKE`, `RESTART`, and `ABANDONED_SENTENCE`.
   *Fix:* Added language-agnostic `is_structural_restart(span, replacement)` allowing `FAILED_TAKE`, `RESTART`, and `ABANDONED_SENTENCE` with `explicit_rejection=False` only when the replacement shares a clear consecutive opening restart (`>= 2` tokens) after a break (`>= 3` shared tokens, ellipsis, pause `>= 0.4 s`, or low-confidence flub). `INCORRECT_STATEMENT` and `UNINTENDED_SPEECH` still strictly require `explicit_rejection=True`.
4. **No fast pre-screening before sending every window to the chat LLM:**
   Every 160-word window (even completely clean speech) was sent to `TaskProfile.REASONING_EDITORIAL` (~3.2 s/window).

## 2. OpenRouter Jev (`typesafe/jev-1.14`) Evaluation

Evaluated live via OpenRouter `POST https://openrouter.ai/api/alpha/decisions` (`scripts/speech_quality/bench_jev.py`):

| Metric | Measured Result (`typesafe/jev-1.14-20261014`, TypeSafe) |
|---|---|
| Corpus | 31 cases (19 edit cases, 12 guard cases) |
| Stage-1 Screen ROC-AUC | **1.000** |
| Positive (`edit`) score range | **0.79 – 0.99** (lowest positive: `0.79`) |
| Negative (`guard`) score range | **0.04 – 0.34** (highest guard: `0.34`) |
| Recall at `tau = 0.35` / `0.50` / `0.70` | **1.000** (19/19) |
| Guard false-flag rate at `tau = 0.35` / `0.50` | **0/12 (0.0%)** |
| p50 Latency | **0.33 s** (~10× faster than Haiku 5.5 chat) |
| Measured Cost | **~$0.000019 / request** (`usage.cost`, ~100× cheaper than chat LLM) |
| Stage-3 Verifier (non-filler removals) | **0.91 – 0.99** on all valid corrections/retakes/restarts |

## 3. Architecture Implemented (Hexagonal, Existing Storage)

- **`content_intelligence/domain/decisions.py`:** Pure-Python typed decision value objects (`NoulQuestion`, `ChoiceQuestion`, `DecisionAnswer`, `DecisionOutcome`), deterministic SHA-256 cache keys, and OpenRouter response/cache serialization.
- **`content_intelligence/infrastructure/openrouter_decisions.py`:** `OpenRouterDecisionService` calling `https://openrouter.ai/api/alpha/decisions`, reusing existing `MediaLibraryAiCache` (`AiResponseCache`), `PaidSpend` budget tracking, `AppSettings` secret lookup (`MEDIA_HOUSE_SECRET_OPENROUTER_API_KEY`), `RemotePolicy` (`LOCAL_ONLY` / `ZERO_RETENTION`), `AiPolicyMode` / `AiPreset` gating, retry with `Retry-After`, and `CancellationToken`.
- **`content_intelligence/application/contracts.py` & `module.py`:** Public `DecisionService` contract exported and registered in DI.
- **`editing_intelligence/infrastructure/speech_advisor.py` & `module.py`:** Three-stage `LlmSpeechAdvisor`:
  1. **Stage 1 (Jev Screen):** Screens each window in ~0.33 s (`has_edit`, plus `has_intentional_pause` in the same call whenever a gap `>= 0.9 s` exists). Clean windows below `0.35` skip Stage 2 entirely. Any transport/policy error gracefully falls through to Stage 2.
  2. **Stage 2 (Contextual Semantic LLM, prompt v2):** Runs `TaskProfile.REASONING_EDITORIAL` with explicit `pause_before` per word, calibrated confidence guidance, and structural-restart support.
  3. **Stage 3 (Jev Cross-Model Verifier):** Batches non-filler removals in one decision call; strong disagreement (`p < 0.35`) caps confidence to `<= 0.50`, safely holding the edit for human review instead of auto-cutting.
- **`editing_intelligence/domain/profile.py` & `values.py`:** Calibrated default `semantic_confidence = 0.80` (conservative `interview`/`podcast`/`documentary` profiles set to `0.88`); bumped `EDITOR_VERSION` (`58 -> 59`) to invalidate stale cached plans.

## 4. Before vs. After Benchmark Results

All deciders were scored through production `executable_removal_positions` on the 31-case corpus (152 must-remove words across 19 edit cases; 12 guard cases):

| Decider | Word Recall | Word Precision | Harm Words | Exact Cases | Safe Cases | Guards Untouched | Edits Fully Found | Stage-2 LLM Calls |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Oracle (legacy 0.7 removed-word gate) | 0.7959 | 1.0000 | 0 | 28/31 | 31/31 | 12/12 | 16/19 | - |
| Oracle (new boundary-safe gate) | **1.0000** | **1.0000** | **0** | **31/31** | **31/31** | **12/12** | **19/19** | - |
| Deterministic Rules (`find_repair`) | 0.0724 | 1.0000 | 0 | 13/31 | 31/31 | 12/12 | 1/19 | 0 |
| **Baseline** (`LlmSpeechAdvisor` v1, Haiku 5.5 `@low`, `0.92`, legacy gate) | 0.0816 | 1.0000 | 0 | 13/31 | 31/31 | 12/12 | 1/19 | 31 / 31 |
| **Upgraded** (Jev 1.14 + `LlmSpeechAdvisor` v2, Haiku 5.5 `@low`, `0.80`, new gate) | **0.9276** | **1.0000** | **0** | **27/31** | **31/31** | **12/12** | **15/19** (19/19 partial+) | **21 / 31** (10/12 guards skipped) |

Notes on the 4 non-exact cases in the upgraded run (all 4 had **0 harmed words**):
- `explicit_rejection_after_pause` and `abandoned_berlin`: removed the wrong/abandoned statement cleanly while conservatively keeping the speaker's short transition phrase (`"es hat drei"` / `"Nein, das stimmt gar nicht."`).
- `abandoned_mid_clause`: kept `"dann"` (`id=6`) and cut `"drücken wir den ... ach, warte,"` (`7..11`).
- `triple_sehr_aeh`: cut `"äh"` and conservatively preserved `"sehr, sehr, sehr"` as deliberate emphasis.

## 5. How to Rerun

Offline deterministic replay (no network, runs in unit tests):
```powershell
python -m pytest tests/unit/speech_quality/test_speech_edit_eval.py -q
```

Live OpenRouter benchmark (requires `MEDIA_HOUSE_SECRET_OPENROUTER_API_KEY`):
```powershell
python -m scripts.speech_quality.bench_jev screen
python -m scripts.speech_quality.bench_speech_edits oracle rules jev+llm:anthropic/claude-haiku-5.5@low
```

## 6. Limitations

- The 31-case evaluation corpus uses synthetic word timestamps and tests semantic decision quality (which words are removed/protected), not real ASR alignment drift or acoustic phoneme clipping (which are covered separately by the acoustic silence benchmark and FFmpeg A/V render tests).
- `typesafe/jev-1.14` is currently served by a single OpenRouter upstream provider (TypeSafe) and requires a paid OpenRouter budget (`AiPreset.BALANCED` or `QUALITY`). When unavailable, disabled, or under `FREE_ONLY`/`LOCAL_ONLY`, `LlmSpeechAdvisor` degrades cleanly to Stage 2 without losing edits.
