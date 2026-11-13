# Layer 5 changelog (quality upgrade)

## 2026-11-13 (craft engine): skins, seeing tools, gap audit

Why: the owner rates the output about 50 of a possible 1000 and called the graphics "generic,
AI-made". `gap-audit.md` confirmed from frames: flat template cards, overlays that ignore the shot,
dead holds, long stretches without any visual help.

* **Craft skins** (`motion_graphics_engine/domain/skins.py`, `infrastructure/skin_composer.py`,
  `infrastructure/skins/*.js`): hand-authored scene code that draws what the planner already decided
  (layers, anticipation, overshoot, alive hold, varied exit, boiling outline). 8 skins, see
  `motion-kit.md`. `MotionGraphicsProfile.craft.skins` switches them; off = flat templates.
  Render identity includes the skin digest. No GPU needed (software GL), GPU optional.
* **Tools** (`scripts/layer5/`): `see.py` (contact sheet, filmstrip, frames at times, diff),
  `skin_preview.py` (render a skin by itself over a footage frame), `board.py` (labelled
  reference boards), `scoreboard.py` (per-pass scores, refuses regressions).
* **Docs**: `gap-audit.md`, `rubric.md`, `decisions.md`, `motion-kit.md`, `iteration-log.md`.

## 2026-11-13: measured gap, figure cards, recorder window

Why: the owner judged the greenfield render "still not SELTIX quality". Instead of guessing, the
same model-free analyzer (`scripts/layer5/reference_metrics.py`) was run on four SELTIX videos, the
owner's v6 render and our greenfield render (`seltix-discovery.md`).

Measured gap (observed): SELTIX main 14 cuts/min and 26-30 picture events/min, never more than
16 s without an event; our greenfield 5.5 cuts/min, 5 events/min and 58 s without any event.

Root causes found in the pipeline (not in the footage):

1. `content_intelligence` cut every figure down to a bare number ("22.", "5, 25", "40, 110") because
   its unit list did not know grams, seconds or metres. The motion planner then (rightly) refuses a
   bare figure, so whole stretches got nothing. New `domain/figures.py` copies the figure verbatim
   with its unit, qualifier and naming noun ("Brenndauer von 140 Sekunden", "bis zum 22. Januar").
   `PROCESSING_VERSION` 3. One figure card per sentence is allowed in a passage (was one per kind).
2. `editing_intelligence` dropped graphic requests of short passages (need 0.34 against the B-roll
   threshold 0.45). A graphic covers no picture, so it has its own `graphic_threshold` (0.3).
   `EDITOR_VERSION` 17.
3. The motion planner turned every figure of a product section into the one spec card and skipped
   the rest. A figure that none of the product's price/spec facts carries is now drawn by itself.
4. A figure card was placed at the start of its passage, not when the figure is said. The pipeline
   now passes the time of the spoken number (`layer4_inputs._said_at`).
5. A recording that opens with the recorder's own window (recorder, browser, player spinner) was cut
   in from its first second. `VideoFacts.lead_in_end()` finds where its footage starts from the shot
   content profile (`tutorial_screen` first, footage after, screen under half of the length); the
   judge cuts sentences that end before it.

Result: see the table in `seltix-discovery.md` (updated after each render).

6. Single measures ("140 Sekunden", "über 1600 Gramm", "ab 18 Jahren") are drawn as counting figures
   (the motion engine's own counter chart): the number counts up to what is said. Dates and times
   stay text. `PLANNER_VERSION` 12.
7. The compiler blurred the whole picture, speaker included, under every "chart" card. A figure in a
   side callout zone no longer blurs it. `COMPILER_VERSION` 11.
8. Setup lesson: an analysis home without the sound library (`scratch/import_sound_library.py`) plans
   no music and no effects at all, silently ("the library has no pop sound"). Import it into every
   home that renders.
9. Tools: `scripts/layer5/reference_metrics.py` (same numbers for any video), `compare.py` (table),
   `sync_check.py` (with a chance baseline, which showed the rendered mix cannot prove sync).
