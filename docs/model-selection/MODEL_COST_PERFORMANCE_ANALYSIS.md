# Model cost / performance analysis (2026-11-17)

All costs are **billed** OpenRouter cost (`usage.cost` per call, or the credit delta per run),
not list prices. Raw data: `benchmarks/model_selection/results/`.

## 1. Cost per accepted result: what can and cannot be measured

The app keeps **no acceptance record**: nobody logs whether a script, a scene or a tip was used,
edited or thrown away. "Cost per accepted result" therefore cannot be measured yet. The proxy
used here:

> cost of one script = writer run + fact check, and the **work left for a person** = hard fact
> errors the gate flags (each one must be read and fixed or waved through).

Building the acceptance record is step R6 in `MODEL_SELECTION_ROADMAP.md`.

## 2. Script writing (BM-2, one ALDI script each, n = 1)

| Writer (first route) | Writer USD | Check USD | **Total USD** | Hard flags / 100 sentences | Craft | Wall |
|---|---|---|---|---|---|---|
| `openai/gpt-6-luna` | 0.010 | 0.016 | **0.026** | **11** | 78 | 7.7 min |
| `nvidia/nemotron-3-ultra-550b-a55b:free` | 0.000 | 0.016 | 0.016 | 38 | 86 | 21.4 min |
| `anthropic/claude-haiku-5.5` (reasoning off) | 0.028 | 0.042* | 0.070 | 19 | 85 | 9.2 min |
| `google/gemini-3.8-flash` | 0.063 | 0.016 | 0.079 | 34 | 92 | 4.1 min |
| `anthropic/claude-haiku-5.5` (effort low) | 0.045 | 0.064* | 0.109 | 15 | 86 | 26.4 min |
| `anthropic/claude-sonnet-5.5` | 0.354 | 0.049* | 0.403 | 14 | 86 | 3.5 min |
| `~deepseek/deepseek-flash-latest` | 0.028 | 0.006 | – (unusable) | 25 | 82 | 26.0 min |

\* Claude-written scripts are checked twice (Haiku + DeepSeek) so the checker is not only the
writer's own family.

**Reading:** every script costs cents. The expensive part is the person fixing errors. Luna
leaves about a third of Nemotron's errors for 1-3 cents more; Sonnet costs 15× Luna for faster,
smoother runs but not fewer errors. Money does not decide this choice; error rate and craft do.

## 3. Fact gate (BM-1 + BM-2)

| Checker | USD / 1k sentences | Accuracy (hard 40) | Per script (~100 sentences, full brief cached) |
|---|---|---|---|
| `anthropic/claude-haiku-5.5` | 0.25 (fact sheet) / ~0.22 (full brief, cached) | 0.975 | ~0.02 USD |
| `~deepseek/deepseek-flash-latest` | 0.11 / ~0.18 | 0.95-0.975 | ~0.02 USD |
| `typesafe/jev-1.14` (decisions) | 0.05 | 0.90-0.925 (recall 1.0) | ~0.005 USD |
| Jev → Haiku cascade (simulated) | 0.19 | 0.975 | saves < 0.01 USD per script: not worth a second moving part |

Prompt caching matters: the 26k-character brief is sent once per sentence; with
`cache_control` on the brief, Haiku's per-script check costs about 0.02 USD.

## 4. The spend ledger is wrong by up to 4×

The router books a catalog estimate (`router.py` `estimate_cost_usd`), not the bill:

| Run | Ledger says | Billed | Ratio |
|---|---|---|---|
| Sonnet 5.5 | 0.086 | 0.354 | **booked 4.1× too low** |
| Gemini 3.8 Flash | 0.033 | 0.063 | 1.9× too low |
| DeepSeek Flash | 0.016 | 0.028 | 1.8× too low |
| GPT-6 Luna | 0.036 | 0.010 | 3.5× too high |
| Haiku 5.5 effort low | 0.124 | 0.045 | 2.7× too high |
| Haiku 5.5 reasoning off | 0.053 | 0.028 | 1.9× too high |

Consequence: `daily_budget_usd` (2.0) and `per_run_budget_usd` (0.5) do not protect anything on
the quality preset; a Sonnet day could bill about 8 USD while the ledger shows 2. Fix: book
`usage.cost` (routing design change 3, roadmap R3).

## 5. Latency

| Task | Fastest acceptable | Note |
|---|---|---|
| Fact check per sentence | Jev 0.3 s, Haiku 1.3 s | 100 sentences at 3 parallel ≈ 1 min for Haiku; 20 req/min limit per model on a new account is the real cap |
| Full script | Sonnet 3.5 min, Gemini 3.8 4.1 min, Luna 7.7 min | Haiku with `effort: low` 26 min: thinking on every call |

## 6. Spend of this study

| Part | USD |
|---|---|
| BM-1 fact check (all routes, repeats) | ~0.45 |
| MS-05 Haiku reasoning probes + first (failed) Haiku script run | ~0.13 |
| BM-2 seven script runs | 0.53 |
| BM-2 fact checks | 0.21 |
| **Total** | **1.32** of the 10 USD credit (25 USD approved) |
