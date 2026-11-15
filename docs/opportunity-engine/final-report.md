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


## Pass 2 (2026-11-14/15): scene parts, scene composer, three rendered videos

The planner's choices now reach the screen. New since pass 1 (commits `f03cbeb` .. latest):

| piece | where | state |
| --- | --- | --- |
| graphic kind `scene`: component + JSON spec, drawn by scene code | `motion_graphics_engine/domain/scene_parts.py`, `presets.py`, `layout.py`, `skins.py` | tests `test_scene_parts.py` |
| 28 clean parts on one design system (`scene_kit.js`): stat, cart, price ladder, bars (ghost delta), spec card, rank, equation, stopwatch, barcode, spectrum, redaction, clock, stamp, date chip, toast, packshot, silhouette, keyword, url bar, source tag, search (full-screen typed search UI), two-lane timeline, matrix, 2x2 scatter, waterfall, leaderboard, line-up, title | `infrastructure/skins/sc_*.js`, contract `scene-parts.md` | every part previewed on real data and fuzzed (`scripts/layer5/skin_preview.py`, `snap.py`) |
| scene composer: plan choices -> parts filled from the VERIFIED facts table, anchored on the spoken word (fully in 2 frames before it), beats on later words, lanes (left, right, band, full) without overlap, minimum time before a trim, full-screen parts give way to footage | `opportunity_engine/domain/scenes.py`, `brief_tables.py` | tests `test_scenes.py`; notes in the app log |
| pipeline: `--opportunities` sends `scene` orders, legacy rank/price/card graphics and the automatic brief's guesses off, library cut-outs for packshots | `media_pipeline/application/layer4_inputs.py` | |

### Rendered results (Lidl x Nico, real takes, Resolve Studio render, 8:42 incl. intro/outro)

| run | scene parts drawn | parts per minute of speech | speech covered by a part | longest stretch without a part | notes |
| --- | --- | --- | --- | --- | --- |
| r1 | 36 (+10 comic auto-brief stickers) | 4.4 | ~25 % | ~60 s | Seven Kings block missed, spellings and rounded numbers unmatched |
| r2 | 53 | 6.5 | ~40 % | 44.6 s (cold open on footage) | all 5 blocks; payoffs trimmed; two small text bugs |
| r3 | 55 | 6.7 | 42 % | 44.6 s (cold open on footage) | final of this pass: `C:\Users\L14\mh-opp-out\r3\r3.mp4` |

The uncovered time is mostly the archive cold open and the intro (footage), and talking passages
without a fact (S12 tail, S13 explanation, S16 farewell). Loudness of the delivery: -14.0 LUFS,
true peak -1.5 dBTP.

### Numbers on screen

Every number a part shows comes from the brief's table (or a sum of its rows), never from the
recogniser; it is shown only when the speaker states it in the block of its own product (unit
must match; rounded speech "rund 6 Gramm" within 12/20 %). Example check of r2/r3 frames:
1.183 g ÷ 187 Schuss ≈ 6,3 g; basket 79,99 -> 169,98 -> 259,97 -> 359,96 -> 494,95 €; 494,95 € +
199,75 € = 694,70 € (the speaker said "70 cent"; the bridge takes the brief's total).
The take itself differs from the script in places (e.g. "die günstigste von den 4" instead of "der
fünf"); the graphics follow the table, the divergence is the owner's to judge.

### Still open (honest)

1. The cold open title, keyword lines and the end are plain on the talking picture; the brief's
   alarm-clock "04:30" is not in the recorded take, so the opening clock motif cannot be anchored.
2. Coverage 42 %: passages without facts stay on the talking head (single 1080p camera: a tighter
   crop would be soft; second angle or reaction inserts would help: see the gap report).
3. Screen recording: shown as a card with the address typed over it; event-level sync of the
   recording to "anklicken / Warenkorb" (screen_recording_intelligence) is not wired yet.
4. Speech recognition failed for 3 of 24 takes under parallel load (now retried once, reason logged).
5. Not reviewed by a person: sound of the graphics, overall pacing at 8:42 against the 7:30 target.

## Pass 3 (2026-11-15): other projects, B-roll in the right place, sound per part

Owner's review of r3: does it work for other projects; the Lidl opening recording is not in the
hook; B-roll intelligence and SFX need work; finish what is open (length does not matter).

| finding | cause | fix (commit) |
| --- | --- | --- |
| composer partly fireworks-specific (column names) | product blocks matched "Schuss", "Effekthöhe" ... by name | parts follow a column's unit and shape: price, count, measure, duration, value per unit, rate, total -> packshot/basket, stat, bars, stopwatch, barcode, equation; table, 2x2 map, spectrum from the brief's own columns and types (`4d03ddb`) |
| a Brief-to-Cut project gets no product parts | its facts table is key/value (`shots_<product>`); the parser read the page column "S. 2" as a value | key/value tables read by key; only value cells are facts; tested on the ALDI draft: 29 parts (`4d03ddb`) |
| opening rush recording at 0:42 with its crowd audio, not in the hook | the archive clip's speech was matched to script lines (it became a talking take); its name word "Ansturm" is only in the scene direction | archive/screen/background clips never speak script lines; a scene direction naming a clip places it (`4d03ddb`); the cover follows its line when the edit trims it (`3fdc827`) |
| screen recording played from its start for 32 s | one cover from the in-point | each narration line plays from where the page shows what is said (OCR of the stored analysis), monotonic, holds through pauses (`62164b6`); slivers of a few frames are absorbed (`3fdc827`) |
| all SFX one whoosh at -21 dB | scene parts only sent "flies in"; rank/full-screen/stamp rules not allowed under speech | each part has its own sound (till, ticks, typing, stamp, notification, impact, long whoosh); script directions bring theirs (record scratch); key accents soft under speech, typing -9 dB (`4d03ddb`, `b427951`) |

Final: r7 (`C:\Users\L14\mh-opp-out\r7\r7.mp4`, 8:18): hook = alarm -> the night queue at the
store (5.3 s, starts after the recorded player's overlay, `7f9941f`, `9e59813`) -> studio; walkthrough
step-synced; 51 effects in 10 kinds (incl. rank impacts, full-screen swooshes, record scratch).

r4 (before the last two fixes): the walkthrough shows landing page with the typed address, the
product grid at "alle fünf Neuheiten", the product page at "Batterie anklicken", details and the
"Im Warenkorb" notice; SFX: 35 effects in 7 kinds. r5 renders with all fixes.

Still not done: the archive clip keeps the original uploader's small watermark and unblurred faces (brief: mosaic); a brand scan of footage (the archive clip "letztes Jahr" shows other brands and is
only kept out because nothing places it), face mosaic on archive faces, reaction inserts keyed to
jokes (the reaction file holds several reactions and is not segmented), nobody has listened to the
mix.

## Open owner decisions

API use for Lidl footage (kept local), density profile and its gated entries (D4), `craft.feel=clean` as default (D9),
S13 kept (the take contains it), product footage (none supplied: everything stays Symbolbild), brand red `#C4131A`,
S05 recording: 1280x720 source is soft at 1080p, a re-capture at 1080p+ is advised; the first take starts with the OBS window.

## Assumptions worth checking

* Number status: facts of the brief's table stay unverified against the live page; "verified" means two sources agree.
* Recall is partly circular (D6) and measured on a synthetic timeline; do not read 44 % as a quality score of an edit.
* The rule-based signals are German and tuned on one brief; the ALDI run only shows that nothing is Lidl-specific in code.
