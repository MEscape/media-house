# VFX overlays: catalog, context analysis, semantic query, decisions

Added 2026-11-17 (Pyroteam-Store production). This page is the map; the code is the truth.

## What exists now

| Layer | Piece | Where |
| --- | --- | --- |
| Data | Element catalog (16 elements: name, category, description, intents, visual weight, style, duration, default spec, sound, licence, quality) | `catalog/vfx_elements.json` |
| Domain (pure) | Context analysis, semantic + lexical intent scores, query, 8-criteria rating, budget | `vfx_engine/domain/fx_select.py` |
| Application | `PlanFx` use case: sentence vectors through a `TextEmbedder` port (Content Intelligence's multilingual MiniLM), catalog through `FxCatalogSource` | `vfx_engine/application/plan_fx.py` |
| Infrastructure | JSON catalog reader | `vfx_engine/infrastructure/fx_catalog_file.py` |
| Drawing | 14 procedural overlay parts (stage `overlay`), shared particle/light kit | `motion_graphics_engine/domain/scene_parts_catalog/fx.py`, `infrastructure/skins/sc_fx_*.js`, `fx_kit.js` |
| Pipeline | Sentences of the edit -> decisions -> `scene` orders with variant `overlay`; config key `fx_style` | `media_pipeline/application/fx_inputs.py`, `executors.py` (`graphics`) |
| Timeline | Zone `fx_overlay`: graphics track ABOVE the picture, no background plate, no focus blur | `edit_plan_compiler/domain/values.py` (`OVERLAY_ZONE`), `application/views.py`, `domain/focus.py` |
| Sound | One event per overlay part (`fx_cash`, `fx_coins`, `fx_party`, `fx_sparkle`, `fx_firework`, `fx_impact`, `fx_zap`, `fx_shine`; quiet parts are silent) | `media_pipeline/application/layer4_inputs.py` (`_SCENE_SOUNDS`), `music_and_sound_design/domain/profile.py` |
| Keying | Green/blue-screen keyer: key colour measured from the border, `chromakey` + `despill`, ProRes 4444 alpha, matte verdict | `vfx_engine/domain/keying.py`, `infrastructure/ffmpeg_keyer.py` |

Already present before (unchanged, reused): footage effects rendered by FFmpeg (punch-in, speed
ramp, freeze, blur, glow, light rays, vignette, grain, chromatic aberration, lens distortion,
motion blur, privacy blur/pixelate with tracked box masks, picture-in-picture), the motion-graphics
scene parts (stat, cart, packshot, price ladder, ... ~80 parts), the shine product sticker
(`showcase.py`), the asset vault, the SFX library with licence gate.

## The element catalog

| id | part | category | weight | style | sound | serves (intent: weight) |
| --- | --- | --- | --- | --- | --- | --- |
| money_rain | fx_money_rain | money | 3 | comic | fx_cash | money_high 1.0, celebration 0.25 |
| coin_burst | fx_coin_burst | money | 2 | comic | fx_coins | bargain 1.0, money_high 0.35 |
| confetti | fx_confetti | celebration | 3 | comic | fx_party | celebration 1.0 |
| sparks_burst | fx_sparks | pyro | 2 | cinematic | fx_sparkle | explosion_bang 0.6, fireworks_show 0.55 |
| firework_shells | fx_firework | pyro | 3 | cinematic | fx_firework | fireworks_show 1.0, celebration 0.7 |
| firework_willow | fx_firework (willow) | pyro | 2 | cinematic | fx_firework | fireworks_show 0.75 |
| shockwave | fx_shockwave | impact | 3 | cinematic | fx_impact | explosion_bang 1.0 |
| lightning | fx_lightning | energy | 3 | cinematic | fx_zap | energy_lightning 1.0 |
| smoke_colour | fx_smoke | atmosphere | 2 | cinematic | - | smoke 1.0 |
| lens_flare | fx_lens_flare | light | 1 | clean | - | new_shiny 0.8 |
| glint | fx_glint | light | 1 | clean | fx_shine | new_shiny 1.0 |
| spotlight | fx_spotlight | attention | 1 | clean | - | attention_detail 1.0 (needs a target) |
| arrow | fx_arrow | attention | 1 | clean | fly_in | attention_detail 0.9 (needs a target) |
| glyphs_doubt | fx_glyphs (?) | reaction | 2 | comic | pop_in | doubt 1.0 |
| glyphs_surprise | fx_glyphs (!) | reaction | 2 | comic | pop_in | surprise 1.0 |
| speed_lines | fx_speed_lines | comic | 2 | comic | fly_in | humor_absurd 0.8, surprise 0.5 |
| delivery | fx_delivery | delivery | 2 | comic | fx_vehicle + fx_doorbell (1.75 s later) | delivery 1.0 (added 2026-11-18) |

Since 2026-11-18 (`FX_SELECT_VERSION` 4):

* **Channel quality bar** (`FxStyle.min_quality`, 0.7): an element rated lower is never chosen.
  `coin_burst` is rated 0.6 after the owner's review (generic coins look cheap next to the
  channel graphics); other channels can lower the bar.
* **Topic rule** (`FxContext.topic`, pipeline config `fx_topic`, e.g. `["pyro"]` for a fireworks
  channel): an effect of the channel's own topic needs relevance 0.8 (a sentence about exactly
  that picture). "Moskitos, die in den Himmel fliegen" no longer gets firework shells.
* **Delivery**: intent `delivery` (prototypes + cues "geliefert", "Paket", "Haustür" ...); the
  van races in, a parcel lands, a doorbell rings. Its sounds are two events: the vehicle at the
  start, the doorbell when the bell rings (`_SCENE_FOLLOW_UPS` in `layer4_inputs.py`). Sounds:
  Mixkit 333/934 (doorbell), 1622/1561 (vehicle pass, cut), licence in
  `~/Documents/MediaHouseAssets/LICENSES.md`.

All procedural: drawn by our own code, alpha native (no keying artefacts), any resolution,
deterministic (seeded; any frame renders alone), licence "own work". Default anchors keep the
speaker's face free (sides, floor, upper corners); money rain moves near notes out of the middle third.

## How a decision is made

1. **Sentences** of the edit (timeline words; punctuation or a 0.8 s pause ends one; the first
   figure in it is the landing moment).
2. **Intent scores** per sentence, two independent sources:
   * meaning: cosine of the sentence to prototype sentences per intent (multilingual MiniLM);
   * cues: word stems ("teuer", "Rabatt", "Blitz", "Rauch" ...), an amount and its size RELATIVE
     to every amount said in this video (log scale), "!" and "?".
   `0.55 * meaning + 0.45 * cue (+0.1 when both agree)`. A keyword alone stays weak ("Code
   eingeben" is not a bargain); a meaning without a keyword can win ("Wir sind am Ziel" ->
   celebration).
3. **Query**: each element's relevance = best (intent score x element weight), plus the
   similarity of the sentence to the element's own description (retrieval over the catalog).
4. **Rating** on eight criteria: relevance 0.34, dramaturgy (salience: amount size, emphasis,
   rhetoric) 0.16, visual fit (no full-screen card at that time) 0.10, repetition 0.10,
   distraction (fast speech + loud element) 0.10, timing 0.08, style 0.06, feasibility 0.06.
5. **Budget** per style (`FX_STYLES`): `creator_fun` 1.4/min, 18 s apart, each element at most
   twice, at most 3 per category, threshold 0.6, relevance at least 0.35, sentences of 4+ words; `cinematic` 0.9/min; `clean` 0.6/min, only weight-1 clean elements;
   `off`. A sentence that sounds like a safety/legal notice (meaning or strong cues) blocks
   overlays 8 s around it (the brief's "keine Memes" at the safety scene holds without a rule
   for this video).
6. Every chosen effect and every serious rejection is logged with scores and reason
   ("Overlay effect chosen ... reason=Geldregen: 'Das hat mich insgesamt fast 300 Euro gekostet.'
   -> money_high 1.00; amount 300 (1.00 of the video's largest)").

Without the sentence model (not on disk) the run degrades to cues only and says so
(`analysis=cues only (...)`).

## Add an effect

* Procedural: write `skins/sc_fx_<name>.js` on `fx_kit.js` (transparent, deterministic, keep the
  face free), add a `part(...)` in `scene_parts_catalog/fx.py` with stage `OVERLAY`, add an entry in
  `catalog/vfx_elements.json` (description in German + English, intents, weight, style, sound),
  map its sound in `_SCENE_SOUNDS`, preview with `scripts/layer5/skin_preview.py`.
* Footage (green screen / alpha clip): key it once (`FfmpegKeyer.key`), keep it in the vault as
  kind `overlay` WITH its licence. The catalog entry then names the vault `file`.
  **Not done yet:** drawing a file element on the timeline (the part `fx_clip` that plays a keyed
  clip); a file element is never chosen today (feasibility 0), which the rejection log says.

## Assets and licences

No green-screen footage was downloaded. Reason: most "free green screen" uploads on YouTube have
no licence that permits reuse (the uploader's description is not a licence; YouTube's terms forbid
downloading), and the owner's rule is "commercially usable, provenance documented"
(`~/Documents/MediaHouseAssets/LICENSES.md`). The procedural library covers the requested kinds
(money rain, coins, confetti, sparks, fireworks, impact, lightning, smoke, light, markers,
reactions) with clean alpha. Keyed footage can be added any time through the keyer + vault with a
licence (e.g. a paid stock licence, or CC0 sources).

## Measured

* Keying (`FfmpegKeyer` on the money-rain render composited on a screen, H.264 CRF 20, like a
  download): lime screen #22F21C: mean alpha error 0.5 %, matte IoU 0.977; studio green #00B140:
  alpha error 1.0 %, IoU 0.824 (the green 100-€ notes are keyed away with the screen: a green
  subject on green). Verdict thresholds: >= 25 % keyed out, <= 12 % half-transparent.
* Selection on 12 sample sentences with the real model: money rain on "insgesamt fast 300 Euro",
  confetti on "das große Finale" (no keyword list entry needed), lightning on "grüne Blitze", doubt
  question marks on "da bin ich skeptisch", the safety sentence blocked; budget 6 for 4 minutes.
* Tests: `tests/unit/vfx_engine/test_fx_select.py` (11), `tests/integration/vfx_engine/test_keyer.py` (3).
