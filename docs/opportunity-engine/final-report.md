# Final report: Opportunity Engine pass (prompt v3 rev 2), 2026-11-13/14

Numbers, no celebration. What is built, what it measured, what is not done.

## Built (branch `opportunity-engine/foundation`, commits `9c5a5fa` .. latest)

| piece | where | state |
| --- | --- | --- |
| catalog (180 types, trigger signatures), Lidl fit, gold plan (281 items) | `catalog/`, `benchmarks/lidl_kw46/` | data + 8 tests |
| SpokenTruth: words, script divergences, number conflicts, scene boundaries from speech, directions as anchors | `modules/spoken_truth` | 34 tests; run on 24 real takes |
| Opportunity Engine: signals, number ledger, mining (sweep, block grammar, scoreboards, hand-offs, callbacks, combinations), curation with reason codes, idle fill, coverage, gold evaluation, suggestions, number-integrity gate | `modules/opportunity_engine` | 14 tests |
| Compliance as data (`compliance/lidl_kw46.json`) applied at curation | same | forbidden flags, transition allow-list, paper rule |
| Screen Recording Engine: measure, events, crop + page start, OCR, alignment, retiming, camera, PII/payment | `modules/screen_recording_intelligence` | 13 tests, real capture probed |
| Style gate (rule detectors, calibrated) + 3 clean skins + `craft.feel` | `modules/style_gate`, `motion_graphics_engine` | 7 tests; previews rendered |
| density profile `ranking_sponsored_dense` | `catalog/profiles/` | data |

## Measured

* Gold recall (219 scored items, script-derived timeline): 28.2 % -> **43.4 % strict**, 59.1 % -> **73.1 % mined**,
  48.6 % -> **64.4 % soft** in 6 loops; current pipeline on the 149 graphic items: **11.4 % strict, 22.1 % soft** (A in loss-funnel).
* Density: 287 placed visuals for the 7:55 video (about 36 per minute; measured SELTIX band 18.6-40), longest speech stretch without a visual change 2.5 s (first measure 28 s), 316 gaps listed (see gap_report.md).
* Funnel and hypotheses: `loss-funnel.md`. Module audit: `module-audit.md`. Rejections: `rejected_analysis.md`.
* Screen recording on the Lidl capture (1280x720, 3:35): page starts at 3.5 s, crop y 0.078-0.933, 1920 px output needs 1.5x upscale (soft), 13 navigations, 28 clicks, 86 scroll runs, 14 dead stretches, 8 blur masks (account menus), no payment text. Sync accuracy and crop IoU against hand labels: **not measured** (no labels).
* Style gate: references (clean_stat, clean_rank, clean_panel) pass; rank_slam, counter, sticker, product_showcase, spec_instruments fail.

## Not done (the prompt asked; no number exists)

1. **Pipeline wiring: done for graphics (`--opportunities --graphics-feel clean`, commit bb1deb2); no finished video exists.** A real run added 9 opportunity graphics (55 total, all drawn). The Resolve render then failed (`Error decoding full resolution media ... .mov` at 1:18, Resolve crashed; a retry hit a lost connection) and the owner stopped the cycle. Footage, edit moves and the screen plan are still not applied. Earlier note: **No pipeline wiring.** The planner outputs `GraphicSuggestion`/`FootageSuggestion`/`EditSuggestion`; `media_pipeline`
   does not call it yet, so no video changed. Next step: a pipeline task that builds SpokenTruth from the stored transcripts,
   plans, and feeds `GraphicOrder`s (mapping exists for chart counter, rank card, url card, deadline chip) plus the screen plan to the compiler.
2. **No improved video, before/after reel, coverage visualisation of a rendered video.**
3. **AssetGraph, B-roll verification (VLM), semantic captions, gesture/direction, SigLIP retrieval** (needs models; no GPU).
4. **ContentGraph by language model; model bake-off; ablation H-I** (no GPU, NDA).
5. **L0 2.5D camera rig, tracking, matte, text-behind-speaker, interactive full-screen sequences (search/URL typing, sliders, toasts), 40-80 L1/L2 parts.**
   Only the 3 clean skins exist. The build priority list is `gap_report.md`.
6. **Hold-out second gold plan by an independent agent; third video judged by the critic and the owner.**
7. **Embedding classifier and VLM judge of the style gate; contact sheet for the owner to confirm the negative set.**
8. **Frame-level compliance audit** (OCR + VLM of rendered frames); only the number-integrity function exists (tested, not run on a render).
9. Face mosaic tracking, brand scan of archive/prospekt, PII blur rendering.

## Open owner decisions

API use for Lidl footage (kept local), density profile and its gated entries (D4), `craft.feel=clean` as default (D9),
S13 kept (the take contains it), product footage (none supplied: everything stays Symbolbild), brand red `#C4131A`,
S05 recording: 1280x720 source is soft at 1080p, a re-capture at 1080p+ is advised; the first take starts with the OBS window.

## Assumptions worth checking

* Number status: facts of the brief's table stay unverified against the live page; "verified" means two sources agree.
* Recall is partly circular (D6) and measured on a synthetic timeline; do not read 44 % as a quality score of an edit.
* The rule-based signals are German and tuned on one brief; the ALDI run only shows that nothing is Lidl-specific in code.
