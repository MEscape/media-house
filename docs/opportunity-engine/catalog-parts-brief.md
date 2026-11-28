# Brief: catalog scene parts (one family per builder)

Goal: every feasible entry of `catalog/motion_catalog.json` becomes a drawable **scene part** in ONE
consistent clean style, so the planners (deterministic composer and the semantic beat planner) can
use the whole catalog. The owner judges by eye: parts must look like one professional channel
design system, never comic/cartoon, never generic AI slop.

## Read first
- `docs/opportunity-engine/scene-parts.md` (contract), `CLAUDE.md` (repo rules).
- `src/media_house/modules/motion_graphics_engine/infrastructure/skins/scene_kit.js` (THE design
  system: tokens `T` (colours, radii, accent), `L` (light UI), `F` (fonts), helpers `el`, `text`,
  `panel`, `label`, `chip`, `hairline`, `room`, `full`, `ground`, `enter`, `leave`, `time`, `beats`,
  `measure`, `fitSize` ...). Use ONLY these tokens/helpers for colour, type, radius, shadow, motion
  timing. No new fonts, no new colours, no comic effects (halftone, boil, speed lines, bursts).
- Examples: `skins/sc_stat.js`, `skins/sc_matrix.js`, `skins/sc_packshot.js`, `skins/sc_toast.js`.
- `domain/scene_part_model.py` (`part(...)`: name, stage side|band|full, required keys, note,
  images (min,max), use, fields, catalog ids).
- Preview tool: `scripts/layer5/skin_preview.py` (renders a skin through the real composer with
  HyperFrames; `--bg` a frame, `--image` pictures, `--at` full-size stills). Frames to use:
  talking picture `C:\Users\L14\AppData\Local\Temp\claude\C--Users-L14-Documents-Programming-media-house\4b3c0393-d8d6-42ef-b140-003bafa2f6e9\scratchpad\prev\talk.png`,
  pictures in `C:\Users\L14\Downloads\aldi-feuerwerk-assets\03_pck\*`, `04_arc\vitrine_*.jpg`,
  `04_arc\news_*.png`, logos `06_gfx\ALDI-Sued-Logo.png`.

## Deliver (only YOUR files)
1. `src/media_house/modules/motion_graphics_engine/infrastructure/skins/sc_<name>.js` per part.
2. Fill `PARTS` in `src/media_house/modules/motion_graphics_engine/domain/scene_parts_catalog/<family>.py`
   (already registered; do NOT edit `__init__.py`, `scene_parts.py`, `scene_kit.js` or other
   families' files). Every part: `use` (one sentence: what is SAID or shown that calls for it),
   `fields` (every spec key + one line), `catalog` (the catalog ids it realises), sensible
   `required`. Names: short snake_case, not clashing with existing parts (stat, cart,
   price_ladder, bars, spec_card, rank, source_tag, date_chip, stamp, equation, stopwatch, barcode,
   spectrum, redaction, clock, keyword, url_bar, toast, packshot, silhouette, search, two_lane,
   matrix, scatter, waterfall, leaderboard, lineup, title).
3. Specs carry ONLY data (texts, numbers, labels, item lists, optional `beats` = local seconds
   when items should act). Nothing content-specific in the skin; item counts variable; long
   texts fitted (fitSize / two lines / ellipsis); empty optional keys collapse cleanly.
4. Motion: enter on `t.inAt`, act on `beats`, leave with `UI.leave` at `t.exitAt`; eased,
   calm, no bounce/overshoot except a short settle; respect 16:9 1920x1080 and keep side parts
   inside their side band. Full-screen parts use `UI.ground` (opaque, same look as the others).
5. Previews: render EVERY part at least twice (normal data + stress data: longest text, max items)
   into `scratch/catalog_preview/<family>/<name>/`, then LOOK at the strips/stills with the Read
   tool and fix overlaps, overflow, clipping, unreadable sizes, inconsistent style. Repeat until
   clean. German sample data from the fireworks/discounter world (e.g. ALDI, Weco, "Golden
   Phoenix 21 Schuss", prices with decimal comma "19,99 €").
6. Test `tests/unit/motion_graphics_engine/test_catalog_<family>.py`: every part's skin file
   exists, required keys are in fields, a sample spec passes `scene_problems`, catalog ids exist
   in `catalog/motion_catalog.json`.
7. Gates: `uv run --no-sync ruff check` + `ruff format` on your Python files, `uv run --no-sync
   mypy --strict src/media_house/modules/motion_graphics_engine`, `node --check` on each JS,
   `uv run --no-sync pytest -q -p no:cacheprovider tests/unit/motion_graphics_engine`.

## Do not
Edit files outside the list above, run the pipeline, Resolve or git commit. If a catalog entry
cannot be done as a clean 2D part (needs tracking, segmentation, 3D models), skip it and say why.

## Report (under 350 words)
Table: part name | stage | catalog ids | one-line look. Skipped entries with reason. Preview folder.
Test/gate results.
