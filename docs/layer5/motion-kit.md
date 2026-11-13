# Motion Kit: craft skins

A **skin** is hand-authored scene code (HTML/JS timeline, GSAP) that draws a graphic the planner
already decided. The planner still owns WHAT (content, kind), WHERE (zone, safe areas, speaker
avoidance) and WHEN (timing, events the sound design uses). A skin only replaces HOW the frames are
drawn: layered, choreographed, with texture, instead of a flat panel with a pop-in.

```text
planner / layout  -> Built (zone, timing, events)
domain/skins.py   -> plan_skin(): skin id + plain JSON params (zone, duration, impact, seed, colours, faces, content)
infrastructure/   -> skin_composer.py: kit.js + <skin>.js + params -> one deterministic HyperFrames document
HyperFrames       -> ProRes 4444 with alpha (same render, QC and library cache as every other graphic)
```

Switch: `MotionGraphicsProfile.craft.skins` (default on). Off, or a skin missing, or a kind without
a skin = the flat template as before. The skin's digest is part of the render fingerprint.

## Rules every skin follows

1. At least four layers moving at different speeds (plate, hero, support, accents/texture).
2. Lifecycle: anticipation, entry with overshoot and settle, **alive hold** (idle motion until the
   exit), varied exit (the exit differs between consecutive graphics: `seed` picks).
3. The first hit lands exactly on the planner's `enter_peak` (`P.impact`), so the sound effect the
   sound design locks to that event stays on the visual peak.
4. Hand-made edge: boiling outline (three path variants at 8 fps), wobble, tilt noise, halftone.
5. Deterministic: only the seeded generator (`K.rng(P.seed)`), no clock, no network, no
   `Math.random` (tested). The timeline ends with `progress(1).progress(0)` so parallel workers that
   seek to arbitrary frames draw the same pixels as a sequential render.
6. Palette, faces come from the resolved style (`P.colors`, `P.fonts`), never hard-coded.
7. Text is exact: figures roll up to the supplied value (`K.count`), nothing is invented.

## Catalogue

| Skin | Draws (planner kind) | Layers / moves |
| --- | --- | --- |
| `product_showcase` | product intro (`rank_card` intro) and data card (`spec_card` showcase), landscape and 9:16 | own ground + embers, halftone field, giant outlined numeral, speed lines, boiling comic burst, cut-out with white sticker edge + parallax float, ribbon label slam with squash and shake, name letters with irregular stagger, spec rows (rolling numbers, ink underline), price stamp, sparks |
| `rank_slam` | `rank_card` | burst with numeral, ribbon slams across (squash/stretch), speed lines, sparks |
| `spec_instruments` | `spec_card` (small) | tilted plate, halftone, headline, rows with rolling numbers and ink underlines |
| `price_swing` | `price_tag` | tag on a string, damped pendulum (8 swings), rolling price, yank exit |
| `sticker` | `callout`, `lower_third`, `text_panel`, `highlight_panel`, `deadline_chip` | slap-on with squash, white sticker edge, eyebrow tab, words pop one by one, highlighted words, sway, peel-off or drop exit |
| `counter` | `chart` counter | ring fills with the count, 36 ticks light up, number rolls and lands, spark burst |
| `strike_stamp` | `strike_value` | old value struck by a slammed slash, new value stamped with shake and sparks |
| `timeline_ribbon` | `timeline` (one or two lanes) | rail draws itself, dots pop when reached, dates rise with a marker stroke, newest dot pulses |

## Previewing a skin by eye

```text
uv run python scripts/layer5/skin_preview.py SKIN params.json OUTDIR --bg frame.png --image cutout.png --strips 0:1.6
```

Renders through the production composer (software GL by default: **no GPU needed**; the
`--hardware-gl` flag uses one when present), composites over a footage frame and writes a
filmstrip (`see.py strip`). Frames are judged against `rubric.md`.

## Limits (honest)

* A skin does not track footage or occlude the subject yet (integration layer: planned, see
  `decisions.md` D6/D8). It respects the planner's zone, which keeps clear of the speaker.
* `still` previews (quality `preview`) use the flat template.
* Extra hits inside a skin (label slam, price stamp) have no sound effect of their own: the sound
  design keeps its deliberately small vocabulary and spacing.
* Batched caption groups are not skins (caption look is `caption_engine`'s).
