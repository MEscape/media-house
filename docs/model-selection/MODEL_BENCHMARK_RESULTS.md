# Model benchmark results (2026-11-17)

All runs on the owner's OpenRouter / Gemini / Groq keys, temperature 0, same prompt per task.
Raw answers, tokens, billed cost, served model and latency per call are kept in
`benchmarks/model_selection/results/` so every number can be re-scored without new calls.

## BM-1: script fact check (is a sentence supported by the brief?)

**Why this task:** it closes a known gap (`docs/script-craft/research.md` §10: the number and
superlative gates miss mixed-up product details and invented claims), it has an objective answer,
and every candidate kind (decision model, cheap chat, strong chat, router) can do it.

**Data** (`benchmarks/model_selection/data/`): the ALDI fact sheet (product table from the brief,
~1.3k tokens); 64 easy sentences (36 supported); 40 hard sentences (17 supported) taken from real
model-written ALDI scripts (`scratch/aldi-review-final`) plus traps: arithmetic ("dichteste
Schussfolge"), counts ("dreimal umbenannt"), dropped hedges, one wrong value inside a long
enumeration; 7 "strict" judgement calls reported apart. Labels by hand before any model ran.
Positive class = unsupported. Prompt `fc-1`, `bench_fact_check.py`.

**Easy set:** every decision model scored 0.98-1.00. The set cannot separate models; it is used
only to choose thresholds.

**Hard set (40 items), sorted by accuracy:**

| Route | Acc | Missed errors (of 23) | False alarms (of 17) | USD / 1k checks | p50 s | Notes |
|---|---|---|---|---|---|---|
| chat Claude Haiku 5.5 | **0.975** | 0 | 1 | 0.25 | 1.3 | identical answers on a 2nd run |
| chat Claude Sonnet 5.5 | 0.975 | 0 | 1 | 4.39 | 1.7 | prose before JSON in 32/47 (app's strict validator would refuse) |
| chat Qwen 3.8 Flash | 0.975 | 0 | 1 | 0.12 | 3.1 | 1st run 1.000; 3 flips on a 2nd run |
| chat Nemotron 3 Ultra :free | 0.975 | 1 | 0 | 0 | 6.3 | current free creative route |
| chat openrouter/auto | 0.975 | 0 | 1 | 0.37 | 2.0 | different model per call |
| chat DeepSeek v4.1 Flash | 0.950-0.975 | 0 | 1-2 | 0.11 | 1.3 | flips between runs |
| chat GPT-6 Luna | 0.950 | 0 | 2 | 0.14 | 3.1 | 429 at 8 parallel (new-account limit) |
| chat Gemini 3.8 Flash | 0.950 | 0 | 2 | 1.44 | 3.7 | 429 at 8 parallel |
| chat Jev Router | 0.950 | 0 | 2 | 0.15 | 2.1 | served DeepSeek / Luna / Terra |
| chat MiniMax M3.1 Flash | 0.950 | 2 | 0 | 0.11 | 1.3 | |
| chat GLM Flash | 0.950 | 2 | 0 | 0.18 | 1.2 | missed an arithmetic trap |
| decide Gemini Decision 1 | 0.925 | 3 | 0 | 0.11 | 0.5 | |
| decide Liquid d1.2 | 0.925 | 1 | 2 | 0.02 | 0.7 | |
| decide **Jev 1.14** (3 runs) | 0.900-0.925 | **0** | 3-4 | 0.05 | **0.3** | p drifts ≤0.12 between runs |
| chat Groq gpt-oss-120b (free) | 0.900 | 3 | 1 | 0 | 0.8 | |
| decide Liquid d1.2-ultra | 0.900 | 2 | 2 | 0.04 | 0.4 | |
| decide Perplexity Decider flash v1.2 | 0.875 | 3 | 2 | 0.01 | 0.5 | |
| decide Perplexity Decider v1.3 :free | 0.875 | 4 | 1 | 0 | 0.5 | |
| decide GPT-6 Luna Decisions | 0.875 | 4 | 1 | 0.11 | 0.4 | |
| chat Gemini 3.5 Flash-Lite (direct, free) | **0.850** | 4 | 2 | 0 | 7.4 | **current `fast_structured` first route** |

**Strict set (7 judgement calls):** Haiku 5.5 6/7, Sonnet/Gemini 3.8/DeepSeek/auto/Jev Router
6/7, every decision model 1-3/7. Decision models read criteria literally.

**Label caveat:** h22 ("die massive Bauform erinnert stark an Pyromould"; facts: "Optik erinnert an
Pyromould") was labelled supported; 15 of 20 routes call it unsupported because of the added
"massive". Arguably the label is wrong; with it flipped, Haiku, Sonnet, Qwen and auto score 1.000.

**Cascade (simulated from the stored answers):** Jev first, Haiku only on Jev-flagged sentences:
0.975, 22 of 40 escalated, 0.19 USD/1k vs Haiku alone 0.25 USD/1k. Not worth it at this volume.

**Integration findings from BM-1**

* OpenRouter new accounts: 20 requests/min per model (HTTP 429 `new-account-rpm`).
* Groq's edge returns 403 to the default `Python-urllib` User-Agent; the app (http.client, no UA)
  is not affected.
* Sonnet 5.5 ignores `response_format: json_object` and writes reasoning first.

## BM-2: full script through the app's own steps (concepts → blueprint → script → revision)

**Setup:** `scripts/generate_script_with_model.py` unchanged, preset `free_only`, `--route` puts
the candidate first in `creative_longform`; the app's normal failover stays behind it. ALDI brief
(`scratch/aldi-brief-extracted.txt`). One run per configuration (n = 1). The only change to the
app's requests: `benchmarks/model_selection/script_bench_entry.py` adds the OpenRouter
`reasoning` field (default `{"effort": "low"}`), because without it Haiku 5.5 returns nothing
(MS-05). Billed cost = OpenRouter credit delta per run (includes failover calls).

**Fact check of the finished script:** every spoken sentence (stage notes, `{{fact:...}}` slots
and lines under 3 words skipped) checked against the **full brief** by Claude Haiku 5.5 (prompt
`fc-2`: sentences without a factual claim count as supported). For Claude-written scripts the
check was repeated with DeepSeek v4.1 Flash (other family): the two checkers agree on 88-93 % of
sentences. "Soft" flags are size comparisons the craft rules ask for (Stockwerke, Lkw,
Zuckerwürfel); "hard" flags are everything else (moved details, invented verdicts, dropped hedges,
wrong values). Spot-read: most hard flags are real errors, a few are pedantic ("fett drauf").

| Candidate (first route) | Calls | First try by candidate | Failed whole call | Validator refusals | Craft | Planned length | Wall | Billed USD | Sentences | Hard flags | Hard rate |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `anthropic/claude-sonnet-5.5` (effort low) | 13 | 12 | 0 | **1** | 86 | 7:00 | **3.5 min** | 0.354 | 123 | 17 | 0.14 |
| `openai/gpt-6-luna` (effort low) | 12 | 10 | 0 | 3 | 78 | 5:16 | 7.7 min | **0.010** | 80 | **9** | **0.11** |
| `anthropic/claude-haiku-5.5` (effort low) | 13 | 10 | 2 | 9 | 86 | 7:14 | 26.4 min | 0.045 | 123 | 19 | 0.15 |
| `anthropic/claude-haiku-5.5` (reasoning off) | 11 | 7 | 1 | 6 | 85 | 5:18 | 9.2 min | 0.028 | 99 | 19 | 0.19 |
| `google/gemini-3.8-flash` (effort low) | 11 | 8 | 0 | 5 | **92** | 4:24 | 4.1 min | 0.063 | 62 | 21 | 0.34 |
| `nvidia/nemotron-3-ultra-550b-a55b:free` (current 1st free route) | 12 | 9 | 0 | 3 | 86 | 4:29 | 21.4 min | 0.000 | 64 | 24 | **0.38** |
| `~deepseek/deepseek-flash-latest` (effort low) | 7 | **1** | **4** | 8 | 82 | **1:58** | 26.0 min | 0.028 | 24 | 6 | 0.25 |

Craft sub-scores (hook / rhythm / curiosity / concreteness / delivery / memes): Sonnet 100/45/70/78/100/82,
Luna 100/45/85/55/35/56, Haiku low 90/45/78/66/100/77, Gemini 3.8 100/55/85/79/100/93,
Nemotron 100/45/68/81/95/94. Rhythm is 45-55 for every model: a prompt/scorer issue, not a model one.

**What the runs show**

1. **Craft score and facts pull apart.** Gemini 3.8 Flash has the best craft score (92) and the
   second-worst fact rate (21 hard flags in 62 sentences): it stamps "Echte Neuheit!" on products
   the brief leaves open, drops "sehr wahrscheinlich", calls a fountain a "Leuchtfeuerwerk". Choosing
   by craft score alone picks the wrong model. The fact gate is not optional.
2. **The current free first route (Nemotron) is the least accurate writer** (0.38): "achtzig Meter
   Höhe" for a misprint, "im Prospekt" for a Prospekt that is not out, wrong weight per shot.
3. **GPT-6 Luna: fewest errors, cheapest, weakest craft** (delivery 35, memes 56, momentum 62).
   Its errors are still real (Power Circus "wiegt weniger" when it weighs more).
4. **Sonnet 5.5: fastest and fewest refusals**, 35× Luna's cost; still 17 hard errors ("Pyrotechnik
   gibt es ab 18" when F1 is ab 12; "null Euro"). A strong model does not remove the need for the gate.
5. **Haiku 5.5:** good craft, mid accuracy. With `effort: low` it is slow (26 min, thinking on
   every call); with reasoning off it fails over to Nemotron on 3 of 11 calls (wrong `scene_id`,
   loop rules), so part of that script is Nemotron's.
6. **DeepSeek v4.1 Flash is unfit as a writer here:** reasoning leaks into the answer
   (`{": ": "} This is not right. I need to output valid JSON only...`), one 55 kB runaway answer,
   4 of 7 calls failed entirely; the remaining script is 2 minutes and mostly Gemini Flash-Lite's.
   As a *checker* it works (BM-1 0.95-0.975; 88-93 % agreement with Haiku here).

**Limits:** n = 1 per configuration, one brief, one checker as reference (validated at 0.975 on
40 short sentences, not on full-brief checks). Differences of a few hard flags are noise; the
ranking at the ends (Luna/Sonnet low, Nemotron/Gemini 3.8 high, DeepSeek broken) is not.
Total BM-2 cost: 0.53 USD runs + 0.21 USD checks.

## BM-3: writer repeat (3 runs each, 2026-11-18)

Same setup as BM-2 (ALDI brief, app's own steps, `--route` forces the first creative route,
failover stays on), but on a frozen code copy with the app's own reasoning setting per route (R1:
creative → `effort: low`). Flags are **raw** Haiku-check flags (BM-2 raw for comparison: Luna
9/80 = 0.11, Sonnet 21/123 = 0.17, Haiku low 20/123 = 0.16). Results: `results/script/bm3_*`,
`score_bm3.jsonl`.

| Run | Script written by | Craft | Billed USD | Min | Haiku flags | DeepSeek flags |
|---|---|---|---|---|---|---|
| luna_1 | GPT-6 Luna | 71 revise | 0.010 | 5.7 | 5/79 | – |
| luna_2 | GPT-6 Luna | 71 revise | 0.052* | 7.4 | 6/76 | – |
| luna_3 | **Nemotron free** (Luna refused 3×) | 79 | 0.016 | 21.3 | 10/73 | – |
| sonnet_1 | Sonnet 5.5 | 86 | 0.241* | 1.4 | 14/75 | 11/75 |
| sonnet_2 | Sonnet 5.5 | 84 | 0.391* | 10.1 | 21/82 | 15/82 |
| sonnet_3 | Sonnet 5.5 | 85 | 0.322 | 7.8 | 10/70 | 5/70 |
| haiku_1 | **deterministic** (Haiku failed) | 75 | 0.038 | 17.7 | 2/41 | 3/41 |
| haiku_2 | Haiku 5.5 | 89 | 0.035 | 66.5 | 34/106 | 29/106 |
| haiku_3 | Haiku 5.5 | 84 | 0.039 | 42.1 | 22/109 | 17/109 |

\* credit deltas lag a few seconds; per-run values shift between neighbours. Sum: 1.14 USD.

Pooled over the scripts the model itself wrote (Haiku check):

| Writer | Flag rate | Craft | USD/script | Min/script | Wrote its own script |
|---|---|---|---|---|---|
| GPT-6 Luna | **11/155 = 0.07** | 71 | 0.03 | 6.5 | 2 of 3 |
| Sonnet 5.5 | 45/227 = 0.20 | **85** | 0.32 | **6.4** | **3 of 3** |
| Haiku 5.5 (low) | 56/215 = 0.26 | 86 | 0.04 | 54 | 2 of 3 |

**Findings**

1. **Ranking on facts holds:** Luna fewest flags again (0.07, BM-2 0.11), then Sonnet, then Haiku.
   DeepSeek as second checker gives the same order (Sonnet 0.14, Haiku 0.21).
2. **Luna's craft is consistently the weakest** (71, 71; both "revise"), and 1 of 3 runs did not
   produce a Luna script: the validator refused 3 answers in a row and Nemotron took over.
3. **Sonnet is the only writer that delivered 3 of 3**, with stable craft (84-86), 10× Luna's cost.
4. **Haiku as writer is slow and unreliable here:** 18-66 min, one run fell back to the
   deterministic script, highest flag rate. It stays 2nd in the balanced creative route only
   because it is still better on facts than the free fallback (Nemotron, BM-2 0.42 raw).
5. **Ledger vs bill (R3 live check):** every call carried `usage.cost` (`cost_source` billed);
   served model = requested model on every paid call (R9). But the ledger summed to **0.91 vs
   1.14 USD billed**: answers refused by the validator are billed and were not booked. Fixed in
   the router (`_book_spend`), see `IMPLEMENTATION_LOG.md`.
6. **Validator side finding:** several refusals name things that are not products
   ("Diese Artikel müssen mit Namen im gesprochenen Text stehen: Prüfstatus der fünf Artikel",
   "Kommentar-Frage, Catchphrase"). The must-name list picks up plan items that are not articles;
   this drives refusals and failovers for every writer. Not fixed (outside model selection).

**Live fact gate (R4, through `CheckScriptFacts`):** sonnet_1 project copy, balanced preset.
75 sentences asked, all answered by `~deepseek/deepseek-flash-latest` (writer family `anthropic`
skipped as designed), 12 flags, all dropped hedges / invented numbers ("23,5 Stockwerke").
Second run asked 0 (kept checks). Ledger 0.021 vs credit delta 0.024 USD.

## Not benchmarked (and why)

| Task | Reason |
|---|---|
| Vision tasks (L18, L20, L21) | no labelled set; ALDI pack shots print the name on the box (product ID is trivial OCR) |
| Continuity risk, shot ranking, retakes | no labels exist; harness ready (`harness.decide`) |
| Transcription, B-roll retrieval, OCR | measured in `docs/model_audit/` (local models, 0 USD); nothing on OpenRouter beats 0 USD + no upload for these |
| Image generation | Nano Banana 2.1 chosen 2026-11-15 on face likeness (owner's photos); not re-run |
