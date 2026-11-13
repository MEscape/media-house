# Opportunity Engine (master prompt v3 rev 2): status and decisions

Source prompt: `seltix-fusion-master-prompt-v3-opportunity-engine.md` (owner's Downloads). Inputs:
the KW46 Edit-Plan PDF (13 pages) and the Motion Graphics Catalog PDF (15 pages).
Branch: `opportunity-engine/foundation` (from `layer5/craft-engine` at `ac1e124`).

## Done (slice 1: data foundation, no behaviour change)

| Prompt section | Deliverable | Notes |
| --- | --- | --- |
| 2.1 gold plan | `benchmarks/lidl_kw46/gold_plan.json` | 281 items: 188 from the plan (`source_page` 1-13), 84 from the catalog, 9 from the seven new ideas; 84 catalog items are conditional where the brief fit is Adapt |
| 14.2 universal catalog | `catalog/motion_catalog.json` | 154 PDF rows + 26 extension seeds (14.4); trigger signatures over a 90-signal vocabulary, capabilities, tier, style risk, compliance flags |
| 14.2 per-brief fit | `catalog/fit/lidl_kw46.json` | Use 109 / Adapt 32 / Avoid 13, with reasons and scenes, as the catalog states them |
| 14.5 c | every catalog "Use" row with a scene is covered by a gold item (tested) | block-template rows use `repeats_in` |
| tests | `tests/unit/motion_catalog` (8 tests) | references resolve, no gold item asks for an Avoid row, Adapt means conditional, every scene covered |

## Decisions (defaults, recorded as the prompt asks)

1. **Docs folder is `docs/opportunity-engine/`, not `docs/layer6/`.** `docs/layer6/` already holds the
   review/refinement layer. Prompt names `docs/layer6/loss-funnel.md` etc.: they go here instead.
2. **Gold plan has 281 items, not the 120-200 the prompt expected.** The plan alone gives 188 once
   per-scene sound, budgets and compliance lines are counted. Filter by `source == "plan"` for the
   strict benchmark. Types: graphic 155, edit-move 46, b-roll 26, sound 22, combined 21, compliance 11.
3. **Data lives at repo root** (`catalog/`, `benchmarks/lidl_kw46/`); compliance rules will follow as
   `compliance/lidl_kw46.yaml`. A loader port/adapter comes with the first consumer (opportunity mining).
4. **Tier `EDIT`, `SFX`, `RULE` added** next to L0-L4: punch-ins, J-cuts, speed ramps belong to the
   edit-plan compiler, not to Moment Studio. 21 catalog rows are `EDIT`.
5. Catalog rows that the catalog itself marks as duplicates (freeze frame, crash zoom, screen shake,
   RGB split) are kept as separate rows so the PDF stays traceable; the gold plan maps one item to
   both ids.
6. The gold plan is a hand conversion. Audit through `source_page`; nothing was auto-extracted.

## Findings that change the plan

* **Existing skins contradict section 0A.** All 12 craft skins (`motion_graphics_engine/infrastructure/skins/`)
  use boiling outlines, halftone, comic bursts, squash/stretch and overshoot, i.e. exactly what the
  owner now calls cartoonish for information graphics. In the catalog they carry `implemented: skin:*`
  and `style_risk` medium/high. The style gate (17) has to exist before more skins are added.
* (slice 1 note) The Lidl **test material is present** (`Downloads/yt-video/`: 20 camera files, 2 screen recordings,
  6 packshots, archive, background fireworks, transcript) but the **analysis home was deleted** at the
  end of the last pass (`final-report.md` open decision 7). The loss funnel (3) needs the unchanged
  pipeline re-run: about 100 min of CPU analysis plus 37-68 min per full run; the previous home was 34 GB.
* No GPU probe was possible from WSL (`nvidia-smi` missing here); the previous pass ran CPU-only.
* The catalog PDF says its "Seltix-like" reading rests on creator-style sources, not on SELTIX
  material; the measured reference census (`docs/layer5/seltix-evidence.json`) stays the style source.

## Update (2026-11-14): slices 2-6 built, see `final-report.md`

SpokenTruth, Opportunity Engine, Screen Recording Engine, Style Gate and clean skins exist and are tested; the planner is not yet wired into `media_pipeline`. Reports: `loss-funnel.md`, `module-audit.md`, `iteration-log.md`, `decisions.md`, `gap_report.md`, `rejected_analysis.md`, `model-registry.json`.

## Not started at slice 1 (kept for history)

1. Loss funnel (3) and module audit (3.2): needs the baseline run above.
2. Style gate (17) and Motion Kit L0 primitives (15), clean-professional tokens in identity v3.
3. SpokenTruth (4.1): word-level ASR of the real take, divergence report, number conflicts.
4. Screen Recording Engine (5): ROI, UI events, sync points, PII. Fixes the start-time and crop bug.
5. AssetGraph, B-roll Engine (6), ContentGraph (4.2), opportunity mining and curation (4.4-4.5).
6. Compliance Engine (7), coverage and number-integrity gates (8), interactive sequences (16).
7. Second gold plan on a different video (11.3), model bake-off and registry (10).
