# Graphics-first Shorts: from prototype to pipeline (2026-11-30)

## Why

The two Aldi / Gaoo Shorts of 2026-11-30 were first cut by the normal pipeline (talking head, captions, small
price chips, packshots for about one second) and judged far below the Pyronord reference. A prototype
(`scripts/gfx_short/`) then reached the wanted look: a graphic scene for every spoken fact, the channel's black
grid behind every full-frame scene, long product scenes with the price inside, wipes, emoji stickers, dense
rule-based SFX. **The prototype is not the product.** Its beat plans are written by hand per Short; the pipeline must
derive them from the speech and the fact table, so every future Short reaches this quality without a script.

## What is already in the pipeline (done, tested)

| Item | Where |
| --- | --- |
| US-dollar money rain (green notes, cream margin, "$" medallion, 1/5/20/50/100); `style: "eur"` keeps the old notes | `motion_graphics_engine/infrastructure/skins/sc_fx_money_rain.js`, `catalog/vfx_elements.json` (`money_rain`: amount 0.75, style usd, quality 0.9) |
| Money named in a Short is always the till (every `price_reveal` event), same sound every time | `music_and_sound_design/domain/profile.py` `for_shorts` |
| Effects well under the voice in a Short (`sfx_below_speech_lu` 6 -> 10) | same |
| Test | `tests/unit/music_and_sound_design/test_profile.py` |

The pop / wipe / slam sounds already exist as rules (`pop_in`, `emoji`, `wipe`, `slide`, `rank_reveal` ...): a graphic
that publishes the event gets the sound, one file per kind per video. New scene parts therefore only have to publish
the right `AnimationEvent`s.

## What the prototype has that the pipeline lacks (to port)

| Prototype scene | Pipeline home | Gap |
| --- | --- | --- |
| black grid behind every full-frame scene | the engine's dark-grid plate (`showcase.py`, format plate) | Shorts must always choose it, never footage or paper |
| calendar flip with the date landing (month change, day drop) | new full part `date_card` next to `sc_calendar_tear` / `sc_date_chip` | composer rule: a spoken date at the start or "ab ..." opens the Short with it |
| brochure page, marker round the item block, logo sticker | new full part `brochure_page` (picture = a page of the supplied brochure; `--brochure` PDF pages exist) | composer rule: a retailer + "Prospekt/Angebot" |
| article scene: rank slam, product floating for the whole sentence, name, price **inside** the scene (count-up starburst), logo | new full part `article_scene`; replaces the separate price chip in Shorts | `short_form.py`: `CARD_MAX` 3.2 s is the reason the cards were too short: the card must last as long as the sentence about the product; exit 0.5 s, not a cut |
| facts board (4 chips popping with the spoken numbers) | new full part `facts_board` | composer rule: 2-4 spoken measures of one product |
| CTA with the products and the question | new full part `cta_vote` | last sentence is a question |
| stamp, keyword slam, hero (product + 3 lines), crossed-out form | `sc_stamp`, `sc_keyword` exist as side/band parts: full-frame variants needed; `hero_product`, `doc_cross` new | composer rules from stage-direction-free speech (a rule stated once, a superlative) |
| wipe between scenes, emoji fly-in / fly-out | transition_engine wipe + caption_engine sticker (smoothed already) | wipe colour from the style |
| Fluent 3D emoji | visual style identity **v4** (released identities are digest-pinned: v2 must not be edited) | add the face to a new identity version, make it the Shorts default |

## Audit 2026-12-01: why the pipeline fell short of the prototype

The catalog is not the problem (about 120 scene parts in `scene_parts.py` + `scene_parts_catalog/`, one
identity). The gaps were in the planning in front of it:

| Finding | Fix (done) |
| --- | --- |
| The scene composer and the beat planner only run on a written script with a facts table; a Short has none, so a take got no scenes (run 5: a date chip and the product cards). | `opportunity_engine/application/speech_brief.py`: the take's own sentences become the script's scenes, the price said for each pictured product (the supplied pictures' names) becomes the facts table; a recogniser's split price (`8` + `,99`) is joined first. Used by `layer4_inputs.opportunity_scenes` when no script is given. `--product-images` now cuts out every picture when `--opportunities` runs without a script. The text is a normal brief: it can be saved, corrected and passed back with `--script`. |
| The planner profile is the Lidl video's (a visual change at most every 2.5 s, scenes 2.5 s apart, a part for the odd sentence). | `catalog/profiles/shorts_dense.json` (idle 1.4 s, scenes 0.7 s apart, `dense_beats`): chosen by `opportunity_scenes(profile=...)` for a portrait edit; the beat planner gets a Short prompt (a part for nearly every sentence). |
| Two scene parts within 2.5 s of each other collided in `_merged` because every scene has the same kind. | The clash needs the same part (`component`) within the gap (0.5 s in a Short). |
| Side/band parts were forced full-screen in a Short: a small chip on an empty plate, and the captions are suppressed under a full-screen card (caption coverage 0.56). | They stay banners over the speaker's top (`scene_kit.room`, portrait banner zone), the face and captions stay free. `sc_keyword` has a narrow, taller design box in portrait. |
| The full-screen product card (`product_sticker` hero) had no price and no place; the price was a separate packshot scene. | Hero orders carry `price` and `rank` from the scene parts said near them (`layer4_inputs._said_price/_said_rank`); the packshot that said it is dropped; the portrait hero keeps the caption band free (picture top 40 %, name and price chip under the band). |
| `Suggestions.edits` (punch-ins) and `.footage` of the opportunity plan are not consumed by any stage. | Open. |
| The third-party clip (vault `FOOTAGE` with `credit`) is not offered to B-roll / the planner. | Open: needs a ShowClip path (cover clip + `source_tag` credit from `VaultEntry.credit`). |
| Brand slot `charcoal_grid` is unbound, so `_ground` draws no grid plate; the grid seen in cards is the skin's own. | Open: bind with `--brand-asset charcoal_grid=ASSET_ID` or draw it in `_ground`. |
| The Short gate still fails: longest still, caption coverage (heroes suppress captions), emoji per minute. | Open. |

## The Shorts scene family (2026-12-01): the prototype's techniques as catalog parts

The hand-cut prototypes' techniques now live in the engine as scene parts
(`scene_parts_catalog/shorts.py`, skins `sc_<name>.js`, shared motion helpers `skins/short_kit.js`: slam-in with
overshoot, decaying screen shake, tumbling letters, starburst, fly-in cards; palette, faces and the grid ground
are the channel's). Preview any skin in seconds with `scratch/preview_skin.py` (renders one skin with fake
params over a picture; not a product).

| Prototype scene | Part (stage) | Planned by |
| --- | --- | --- |
| calendar flip, day drop, chip | `calendar_flip` (full) | a spoken date; in a Short `date_chip` is drawn as it (`SHORTS_LOOK`) |
| stamp slam | `stamp_slam` (band/overlay) | `stamp` in a Short (`SHORTS_LOOK`); beat planner |
| keyword slam (LAUT, DER LAUTESTE ...) | `keyword_slam` (band/overlay) | `keyword` in a Short; beat planner |
| article scene: rank slam, floating product, letters, starburst price counting up | the hero card `product_sticker.js` (rank, price, name) | showcase decision + the price/rank said near it |
| facts board | `facts_board` (full) | beat planner (needs the product's picture: composer rule still open) |
| CTA vote | `cta_vote` (full) | composer: the take ends on a question and 2+ pictured products were named |
| "3 Artikel" ribbon + minis | `ribbon_minis` (band) | composer: a spoken count and 2+ pictured products named after it |
| crossed-out form + banner | `doc_cross` (full) | beat planner ("kein Schein nötig") |
| hero lines over colour bars | `hero_lines` (full) | beat planner / open composer rule |
| brochure page 3D + marker + shop chip | `brochure_page` (full) | a page in the project's `NN_arc` folder whose file name the sentence says ("Aldi Süd ... Jugendfeuerwerk"): `stills.py` rule 0, circled by OCR; any `photo_focus` is drawn as it in a Short |
| logo sticker | `logo_pop` (overlay) | `layer4_inputs._logo_pops`: a named brand with a supplied logo, once per 20 s |
| scene wipe | `wipe_slab` (overlay) | `layer4_inputs._scene_wipes`: before every full-screen scene of a Short; sound `fly_in` |

Also in the pipeline now: the till on every hero-card price (`price_reveal` event), sounds of different kinds
stack (`spacing_per_kind`: pop + whoosh + impact together, same kind 0.7 s apart), dollar rain on money named in a
highlight (`fx_select`), overlay effects on by default in a Short (`creator_fun`), a closing graphic is shortened
instead of dropped when the take ends first, no channel intro/outro/end screen on a Short, the `Motion gap` log.

Still open from the prototype: emoji stickers at the prototype's size and the keyword VFX layer
(`catalog/keyword_fx.json`), the third-party clip with its credit, `facts_board` / `hero_lines` composer rules.

## Acceptance

Run the pipeline (`scratch/run_pipeline.py`, `--format-profile shorts_haul`, Resolve render) on `f1-feuerwerk-aldi-short`
and `lautester-single-shot-short` with only their folders (recording, packshots, logos, brochure page) and no beat plan.
The result must show, unaided: the calendar, the brochure page with the logo, one long scene per product with its price,
the facts board, the CTA; black grid throughout; till on every price; pops and whooshes on every pop-up and wipe;
effects under the voice; passes the Short gate. Only then is `scripts/gfx_short/` retired.

## Order of work

1. Plate and card length in `short_form.py` + tests (smallest change, biggest effect on the current Shorts).
2. `article_scene` part (events: `rank_reveal`, `pop_in`, `price_reveal`) + composer rule.
3. `date_card`, `brochure_page`, `cta_vote`, `facts_board` parts + rules.
4. Identity v4 with the Fluent emoji face.
5. Acceptance run on both recordings.
