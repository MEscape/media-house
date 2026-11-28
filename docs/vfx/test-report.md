# Test report: VFX overlays, keying, shop capture (2026-11-17)

## Automated tests (all green)

| Suite | Tests | What they prove |
| --- | --- | --- |
| `tests/unit/vfx_engine/test_fx_select.py` | 13 | large sum -> money rain, small price alone -> nothing; meaning without keyword wins; keyword alone weaker than keyword + meaning; safety passage blocks; budget, min gap, per-element and per-category caps; clean style excludes loud elements; target elements need a target; busy frame lowers visual fit; determinism; word-start cue matching; repository catalog loads and names known parts |
| `tests/integration/vfx_engine/test_keyer.py` | 3 | real FFmpeg: white box on green keys to ~88 % transparent; non-screen footage refused; key colour measured, noisy mattes refused |
| `tests/unit/screen_recording_intelligence/test_shop.py` | 9 | price parsing; cart row read and checked (unit x qty = total); a summary price on the row is not the line total; the address bar is not a name; merge keeps "Aeon"/"Aidos" apart but joins OCR slips and cut names; totals; page visits with gaps and private pages; subtotal changes explained (code -5 %, +1 product, ambiguity named) |
| `tests/unit/opportunity_engine/test_short_name_match.py` | 2 | "Aion"->"Aeon", "Eidos"->"Aidos", "Ahsoka"->"Asoka" found; "nice" is never "Nico", "Wecko" never "Weco" |
| `tests/architecture` | 138 + 1 | layer rules hold for the new code (one failure was a peer session's `opportunity_engine` import, fixed by them) |

## Tests on real material

| Test | Material | Result |
| --- | --- | --- |
| Overlay look (14 parts) | rendered with HyperFrames over a real frame of the talking take (`scripts/layer5/skin_preview.py`) | judged frame by frame; first round found: bills without print on the back, notes/coins/sparks/lightning/shockwave/flare on the face, fireworks too faint on a bright wall. Fixed: printed both sides, face kept clear (side/floor anchors, clear middle third), sky dimming under fireworks, ground shockwave. Speed lines: one transient HyperFrames capture failure, rendered on retry |
| Keying accuracy | money-rain render composited on two screen colours, H.264 CRF 20, keyed back | lime #22F21C: alpha error 0.5 %, IoU 0.977; green #00B140: 1.0 %, IoU 0.824 (green notes keyed away: subject in screen colour) |
| Effect selection | 12 typical sentences, real MiniLM | money rain / confetti / lightning / doubt / smoke chosen as intended; safety sentence blocked |
| Effect selection in the pipeline | GX032002 (138 s) edit + layer 4 | decision logged, overlay order drawn with alpha (`fx:0:money_rain ok scene overlay`), but chosen for a 17,95 € price because a short clip has one amount -> fixed (relative scale only with >= 4 amounts) |
| Effect selection, whole video (iteration 1) | 4 takes, ~10 min edit | 14 overlays; found: five firework-type overlays (no category cap) and one on a fragment ("dabei.") -> fixed for iteration 2 |
| Shop capture | 21-min screen recording | 90 page visits, 28 cart lines, every line unit x qty = total, sum = subtotal 512,65 € (self-check passed); code -5 % -> 487,02 €; later +16,95 € ambiguous between Medusa and Orchid (named as such) |
| Product pictures | same recording | 28 products; first pass mismatched 2 pictures (visit edges on a 4 s address-bar grid) -> edges kept 2.5 s away, all visits of a page used; second pass: all correct, 3 cut at the top (page scrolled) |
| Logo | 48 header frames | averaged, 4x, transparent, signet disk fitted; a light variant for dark grounds |

## Difficult cases looked at

* Fast movement / camera motion: not in this material (static GoPro); the overlays do not track
  anything (procedural, frame-anchored), so motion cannot break them.
* Overlapping effects: one overlay lane in the planner (`fx_overlay`), cards and overlays never
  stack two overlays; overlays avoid full-screen cards (visual-fit score).
* Ambiguous statements: semantic + cue scores; a keyword alone stays below the bar; fragments ignored.
* Different formats: all overlay parts draw on a 1920x1080 design canvas scaled into the frame
  (`UI.full()`), so 9:16 works (not rendered in this pass).

## Not tested / not done

* Tracking-based masks and mosaic reveals on real footage (the existing privacy pixelate on
  tracked boxes was not extended to a "tease" request).
* File-based (keyed) overlay elements on the timeline: keyed files can be made and kept, but no
  part places them yet.
