# opportunity_engine: find every place a visual helps, decide, place (prompt v3 sections 4, 8, 9)

Answers "what should be on screen when, and why" from the **whole timeline**, not per sentence.

```text
SpokenTruth (words, numbers, scenes, directions)
  -> number ledger (facts + speech + derived, status verified/unverified/conflict)
  -> content signals (domain/signals.py: ~70 trigger ids, each with word ids and evidence)
  -> mining (domain/mining.py): catalog sweep (pass 0), block grammar P3, scoreboards P2,
     hand-offs P4, callbacks P5, combinations (pass 4)
  -> curation (domain/curation.py): hard rules, then soft budgets, every drop has a reason code
  -> idle pass (domain/plan.py): fill stretches without a visual change
  -> OpportunityPlan: signals, opportunities, chosen (with word anchor, timing, rationale),
     rejected, gaps (pickup / capability / build), ledger, coverage
```

* **Data, not code, holds the brief:** `catalog/motion_catalog.json` (180 types with trigger
  signatures), `catalog/fit/<brief>.json` (Use/Adapt/Avoid), `compliance/<brief>.json`,
  `catalog/profiles/<profile>.json` (soft budgets; `ranking_sponsored_dense` = identity v3 profile).
* **Hard** (never relaxed): brief fit (Avoid), forbidden compliance flags (third-party brand, fake
  official record, burned-in subtitles ...), the transition allow-list, paper styles only for paper
  content, number conflicts, feasibility. **Soft:** layer capacities (persistent / event / accent /
  footage), repeat spacing, value floor, card penalty (cards outside the closed list are discounted).
* **Feasibility** is explicit: `ready` (a skin exists), `build_component` (primitives exist, the
  part does not), `needs_asset` (a pickup, with a spec), `blocked_capability` (matte, tracking,
  depth, 3D, screen event timeline, OCR). Nothing silently falls back to a generic card.
* `evaluate` scores a plan against a gold plan (strict = same catalog type in the scene; soft = same
  layer family) and reports the planning-stage loss funnel (F1 no signal, F2 no candidate, F3
  feasibility, F4 selection, F7 gates).

## Measured (Lidl KW46, script-derived timeline, no recogniser; `scripts/opportunity/eval_gold.py`)

First measurement of this module on the 219 scored gold items: strict recall 28 %, mined 59 %, soft
49 %. After fixing the top causes (stage-by-stage in `docs/opportunity-engine/iteration-log.md`):
strict 44 %, mined 73 %, soft 65 %; about 281 placed items (about 36 per minute of the 7:55 video),
longest stretch without a visual change 2.5 s. What is still lost: capabilities the pipeline lacks
(28 items), selection between simultaneous items (35), 10 signals not understood.

## Limits (honest)

* Signals are German rules over words, numbers and the ledger, not a language model; a local model
  may add signals through the same `Signal` type. Jokes are a weak heuristic (stage directions of the
  script help a lot).
* The synthetic timeline measures the planner, not the recogniser; timing against a real take is
  not measured. "Brief fit" scenes are an input and also part of the gold plan (the catalog's Use
  rows), so recall is partly circular; the held-out test needs a second brief.
* A derived ledger value is a plausibility check (sums, products, quotients of facts), not proof.
* Nothing here renders. Chosen items are orders for `motion_graphics_engine`, B-roll and the edit
  plan; components marked `build_component` still have to be built.
