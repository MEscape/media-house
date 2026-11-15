# L4 Finishing and graphics audit

Specialist: finishing-and-graphics-auditor. Audit start 2026-11-14. Read-only; nothing was run by me.
Paths are relative to `src/media_house/modules/` unless they start with `scratch/`, `docs/` or `/mnt/`.
"SAW" = read in code or in the baseline run output. "THINK" = my inference.

Order of this file (written in the order the questions were answered):
0. Baseline evidence used
1. Answers to the 10 questions (order: 1, 3, 2, 7, 4, 6, 5, 8, 9, 10)
2. Module table
3. Hand-off contracts and where intent is lost
4. Quality gates
5. Failure and recovery
6. Findings L4-NNN (ranked)
7. Prediction list for the ALDI baseline render

## 0. Baseline evidence used

The finished baseline run `/mnt/c/Users/L14/mh-aldi-out/v0/` (`run.log`, `report.json`, `auto_brief.json`). I did not read the
run's library (`mh-aldi-home`), so I know counts and warnings, not each graphic's content.

| Fact (SAW) | Where |
|---|---|
| Format profile `ranking`, output 1920x1080, identity version 2 | `report.json` task `visual_style` |
| Auto brief ordered 8 graphics: 1 title, 5 `product_sticker:gallery`, 1 `deadline_chip`, 1 `cta` | `run.log:396-403` |
| 16 products got "product cards" (cut-out + fact row); 19 product pictures imported | `run.log:392-393` |
| Graphics: 24 planned, 24 "drawn", status `partial`, 864.6 s; warning "brand asset 'fire_plate' does not exist yet: drawn without a plate" | `run.log:812, 1193-1194`; `report.json` |
| 25 `node` render processes in the whole run (24 graphics + 1 transition overlay) | `grep -c executable=node run.log` |
| `--opportunities` was not used (no Opportunity Engine line in the log): the legacy planners ran | `run.log` |
| Captions: mode `disabled`, 0 captions, reason "disabled by profile ranking: 6 of 6 recent long videos ... have no burned-in captions" | `report.json` task `captions` |
| Transitions: profile `ranking`, 212 boundaries, 5 transitions, 13 fallbacks; 1 rendered overlay | `run.log:829` |
| 4 `slide` transitions "cannot be carried out by the timeline model; the cut stays where it is and nothing replaces it" | `run.log:1207-1210` |
| VFX: profile `clean_enhancement`, 219 treatments, `treated=0` (auto brief set `punch_in.apply: never`) | `run.log:413, 634` |
| Sound: profile `ranking`, 10 music cues, 6 sound effects, 59 declined, 0 missing, 65 sync events; 4 Kevin MacLeod tracks (CC BY 4.0): "Local Forecast - Elevator", "Cyborg Ninja", "Airport Lounge", "Funkorama" | `run.log:835`; `report.json` task `sound_design` |
| Sound stem 857.2 s, peak -16.98 dBFS | `run.log:842` |
| Mix: profile `generic`, delivery `youtube`, -14.0 LUFS, -1.5 dBTP, master trim +3.7 dB; delivered file loudness range 2.3 LU | `report.json` tasks `audio_mix`, `deliver` |
| Thumbnail design skipped: "no thumbnail headline: the words are the owner's (thumbnail_headline)" | `run.log:637` |
| Timeline: 219 picture items, 25 overlays, 12 warnings; built timeline 9 unresolved, 4 unsupported | `run.log:1224-1225` |
| QC warnings: "The main picture ends 600 frames before the end of the timeline", "Caption 3 needs 26 characters per second" (with 0 captions planned, so these are graphic texts; not verified) | `report.json` task `quality_control` |
| Video length about 857 s (14.3 min) against the script's 7:30-9:30 | sound stem seconds |

## 1. Answers

### Q1. Graphic kinds, their renderers, their data, and the benchmark's wishes

**Kinds (SAW).** `motion_graphics_engine/domain/values.py:49-90` lists 32 kinds. Two are executor-only
(`caption`, `transition_overlay`). Orderable kinds and their slot limits are in `domain/presets.py:136-374`.
A kind is drawn by a "skin" (scene code, `infrastructure/skins/*.js`) when `domain/skins.py:97-129` names one,
else by the flat template of `domain/layout.py` + `infrastructure/composition.py`.

| Kind | Variants | Data it needs (slot limits) | Drawn by |
|---|---|---|---|
| title, intro | glow | title <= 40 / 30 chars | flat template |
| section_title | outline | title <= 14 | flat template |
| lower_third | dark, accent | name <= 28, role <= 36 | skin `sticker` (clean: `clean_panel`) |
| callout, text_panel, highlight_panel | dark/accent/highlight | text <= 60 / 40, label <= 18; a bare number needs a label (`presets.py:544-551`) | skin `sticker` / `clean_panel` |
| price_tag | tag | price in cents, product <= 40, label <= 14 | skin `price_swing` (no clean twin) |
| rank_card | outline, intro | rank, product <= 34, price, image, label | `rank_slam` (clean: `clean_rank`); `intro` -> `product_showcase` |
| silhouette_teaser | silhouette | image, rank | `silhouette_teaser` |
| spec_card | tiles, rows, showcase | 1-4 rows of (label, value <= 12), price, image | `spec_instruments`; `showcase` -> `product_showcase` |
| comparison | versus | left, right <= 24, two images | flat template |
| product_sticker | glow, shadow, gallery | image; gallery: 1-5 images, captions <= 18, title <= 32 | `product_sticker`; gallery -> flat template (`skins.py:125`) |
| feature_list, step_list | dark | 1-4 items <= 36 | flat template |
| chart | bars, columns, line, pie, progress, counter | 1-5 (label, German number + unit <= 4 chars) | counter -> `counter` (clean: `clean_stat`); others flat |
| timeline | steps (<= 4), two_lane | (date `dd.mm.`, text <= 22) | `timeline_ribbon` |
| comparison_matrix | table | <= 3 columns (<= 10 chars), <= 5 rows, cells <= 18 | `matrix_board` |
| strike_value | strike | label, old <= 10, new <= 14 | `strike_stamp` |
| url_card | dark, accent, typing | url <= 32 | `url_card` |
| deadline_chip | accent, highlight | date `dd.mm.[yyyy]`, label <= 12 | `sticker` |
| cta | accent | text <= 20 | flat template |
| scene | side, band, full | component + JSON spec, 0-8 images | `sc_<component>` (28 parts, `domain/scene_parts.py:50-82`; all 28 files exist) |
| end_screen, sponsor_label, logo_sting, membership_plug, pip_frame | brand | from style + brand slots | flat template |
| arrow, tracking_label | - | "needs a track" (`presets.py:369-370`), not orderable | no producer found |

Scene parts (only reachable through the Opportunity Engine, `media_pipeline/application/layer4_inputs.py:426-474`):
stat, cart, price_ladder, bars, spec_card, rank, source_tag, date_chip, stamp, equation, stopwatch, barcode, spectrum,
redaction, clock, keyword, url_bar, toast, packshot, silhouette, search, two_lane, matrix, scatter, waterfall,
leaderboard, lineup, title.

**Who orders graphics (SAW).** Four producers feed one planner (`domain/planner.py:788-812`):
1. Editorial GRAPHIC requests of the edit plan (`layer4_inputs.py:367-384`), text grounded in the script.
2. Product cards from the script's fact table: per product a full-screen `rank_card:intro` (2.6 s) and a
   `spec_card:showcase` (5 s) (`layer4_inputs.py:638-726`).
3. Auto brief "wishes" from word rules (`media_pipeline/domain/auto_brief.py:383-554`): title at the first sentence
   starting with aber/doch/jetzt/heute, two-product teaser, brand logos, galleries, comparison matrix, deadline chip, CTA.
4. Optional Opportunity Engine (`--opportunities`): `scene` orders; when it returns scenes, producers 1 and 2 are
   switched off (`layer4_inputs.py:343-364`). Not used in the baseline.

**The benchmark's wishes against the kinds.**

| Wish in the script | Closest kind today | Verdict |
|---|---|---|
| Counter "WIRKLICH NEU: 0 VON 5" that steps through the video and ends on a result | `chart:counter` counts one number up once; `sc_rank` shows "n/N" as a chapter card | NO kind. No graphic carries state from one appearance to the next. |
| Stamps NEU? / ÄHNLICH / SCHON DA / UMBENANNT - SEHR WAHRSCHEINLICH on a packshot | `sc_stamp` (`skins/sc_stamp.js:1`: "a rule stated once, stamped", spec `{text, sub}`, 0 pictures, `scene_parts.py:61`); `strike_stamp` is a struck value | PARTIAL. A text seal exists, only through the Opportunity Engine; it cannot sit on a picture and nothing orders one per verdict. |
| Ruler ("Lineal") and magnifier on the label photo | none | NO kind. No graphic can mark a region of a still. |
| Evidence sheet: label left, model right, data rows that converge | `comparison:versus` (two texts <= 24 + two images, flat template, no rows) | NO kind. |
| Data card Schuss / Kaliber / Brenndauer / Höhe | `spec_card:showcase` | EXISTS, but the row filter only knows `schuss, effekthöhe, höhe, brenndauer, effektmenge` (`layer4_inputs.py:627-633`): Kaliber and Effektladung of the ALDI table are never shown. |
| Rank card "NEUHEIT 1/5" | `rank_card:intro` | EXISTS, label is hard-coded `BATTERIE n/N` or `NR. n` (`layer4_inputs.py:664`). "NEUHEIT" cannot be said; a fountain or rocket set is called "BATTERIE". |
| Comparison matrix of the five with stamp, model, difference | `comparison_matrix` (<= 5 rows, <= 3 columns, cells <= 18 chars) | EXISTS as a kind; not ordered in the baseline (see L4-006). No stamp column, no pictures. |
| Timeline Vitrine -> Prospekt -> Verkauf | `timeline:steps` | PARTIAL. Every event needs a date `dd.mm.` (`presets.py:520-523`); "Prospekt folgt" has none. No rule orders it. |
| Source credit on every third-party picture | `sc_source_tag` (spoken source, Opportunity Engine only) | NO mechanism (see below). |
| Age rule chip (ab 18, F1 ab 12) | callout / text_panel by a hand-written wish | NO rule orders it. |
| Text cards of <= 4 words, chips ("ZURÜCK", "VITRINE ≠ VERKAUF") | callout, text_panel, title | EXISTS; nothing limits to four words and no rule turns the script's "Textkarte" lines into orders. |
| Sticker burst of five packshots | gallery (<= 5), `sc_lineup` (1-8) | EXISTS. |
| Split screen ALDI carton against Weco picture | `comparison` with two images, or gallery | PARTIAL (no data rows, no red differences). |
| Two struck names ("WAS FEHLT") | `strike_value` (one value, <= 10 chars) | PARTIAL. |
| Max 3 overlays at once | `graphics.max_simultaneous = 3` for `ranking` (`visual_style_engine/domain/profile.py:710`), enforced in `motion_graphics_engine/domain/engine.py:376-398`; plus one card per zone (`planner.py:547-592`) | EXISTS. |
| Stickers always over background fireworks | `background_footage` under full-frame cards (`edit_plan_compiler/domain/focus.py:118-150`) | EXISTS only when a `_bg` folder supplies footage. The benchmark has none, so no plate (see L4-004). |
| Logo in `corner_badge` | zone exists (`visual_style_engine/domain/identity.py:148`) | Not verified whether anything places a retailer logo there. |

**How a still picture reaches the screen (SAW).** There are exactly three ways, all as a motion graphic overlay:
1. A product picture (`_pck` folder): imported, named from the file stem (BASE-001), cut out by `AdjustImage`
   (`scratch/run_pipeline.py:836-871`; `rembg`, default BiRefNet general lite, CPU,
   `visual_asset_generation/infrastructure/rembg_segmenter.py:1-52`). It is shown full-screen in the `product_showcase`
   skin (intro 2.6 s, data card 5 s) or as a small sticker beside the speaker (2.4 s, only when there are no product cards,
   `auto_brief.py:536-553`).
2. An archive series: two or more stills in an `_arc` folder whose names differ only by a trailing number
   (`auto_brief.py:282-284, 649-686`) become one `product_sticker:gallery` (flat template, 3.0-5.0 s) when a script line
   contains a word of the file stem.
3. A hand-written wish with `file:` (`scratch/run_pipeline.py:1008-1009`).

A single archive still (the label close-up, a shop-window photo, the news screenshot, the empty shelf) has NO automatic
path: `_cover` takes only video (`auto_brief.py:773 "if f.video"`), `_galleries` skips a series of one
(`auto_brief.py:661 "if len(pictures) < 2: continue"`). The "unused" list names only video
(`run.log:414-415`), so the owner is not told that most of the 69 stills were dropped.
No Ken-Burns or pan/zoom on a still exists (grep for `ken.burns|pan_zoom|still_motion` in `edit_plan_compiler`,
`media_pipeline`, `broll_intelligence`, `editing_intelligence`: no hit). Motion on a still is only the skin's entry, a
few pixels of float during the hold, and the exit.

**Source credit (SAW).** No asset carries a credit or rights field that reaches a graphic. `grep -i "credit|quelle|QUELLEN"`
over the Layer 4 modules, `media_pipeline` and `scratch/run_pipeline.py` finds only music credits
(`executors.py:1723`, `edit_plan_compiler/domain/facts.py:462`) and the scene part `source_tag`
(`scene_parts.py:59`), which the Opportunity Engine places when a spoken sentence contains "laut / offiziell / quelle /
direkt" (`opportunity_engine/domain/signals.py:64`). The benchmark's `QUELLEN.csv` and the "Credit-Einblendung" column of
the asset table are not read by anything.

### Q3. Text on screen: where words and numbers come from

**Sources (SAW).**

| Text | Source | Protection |
|---|---|---|
| Editorial card text (`concept`) | the edit plan's GRAPHIC request; then `ground_concept(concept, script)` (`layer4_inputs.py:383`) | kept if the script contains it; replaced by the script's passage when >= 75 % of its words and all its figures match (`script_grounding.py:51-72`); withheld when a figure is not in the script (`:127-129`) |
| Price, shots, height, duration in legacy cards | `commerce_facts` of the RECOGNISED words of the section (`layer4_inputs.py:181-191, 218-243`) | none against the script: a misheard price is drawn (the product-card price prefers the table, `layer4_inputs.py:665-675`) |
| Product card rows | the script's fact table (`run_pipeline.py:855 fact_rows`), filtered by `_CARD_FACTS` | from the script; "ca." is stripped (`layer4_inputs.py:698`), values over 12 chars dropped silently |
| Product name on cards | the picture's file stem, title-cased (`run_pipeline.py:851`) | none (BASE-001) |
| Card label | hard-coded `BATTERIE n/N` / `NR. n` (`layer4_inputs.py:664`), `Platz` (`profile.py:81`), `NUR BIS` / `AB` (`auto_brief.py:573-576`), `Abonnieren` (`auto_brief.py:529`), `Alle N im Vergleich` (`auto_brief.py:751`), `Werbung` | fixed words in code |
| Gallery title and captions | first word of the file stem, capitalised; caption = year guessed from 4 trailing digits (`auto_brief.py:638-646, 668, 677`) | none (BASE-005) |
| Title card | `inputs.title` (the project title) | owner text |
| Scene parts | Opportunity Engine from the script's facts ("number ledger"); not audited here in depth | script |
| Timing of a figure | the recognised words (`_said_at`, `layer4_inputs.py:567-585`) | falls back to the request time |

No language model writes on-screen text in Layer 4 (SAW: no model call in `motion_graphics_engine`, `layer4_inputs.py`,
`script_grounding.py`). Wording comes from the edit plan (upstream, may be LLM), the script, file names and fixed words.

**Weak points of the number protection (SAW + THINK).**
- Grounding compares digit SETS, not positions: a concept with the figure "80" passes when "80" occurs anywhere in the
  script (`script_grounding.py:127-129`: `digits <= set(re.findall(r"\d+", haystack))`). The benchmark needs the opposite
  care: "80 m" on the label against "80 s" real duration. The unit is not checked.
- `_norm` drops separators inside numbers (`script_grounding.py:32`), so "30,99" and "3099" are the same token, and
  "2,2" equals "22".
- Grounding runs only for editorial requests. Legacy price tags, spec cards from speech and rank cards use the recogniser's
  numbers directly.
- The script text handed in is the spoken sentences joined (`run_pipeline.py:1555`), not the fact tables. The Opportunity
  Engine gets the whole file (`:1558`).
- The script's hedges are not protected: "ca.", "vermutlich", "laut Forum", "[ZAHLEN_PRÜFEN]" are not carried to a card;
  "ca." is actively removed from card values (`layer4_inputs.py:698`, `auto_brief.py:732`). The benchmark's rule
  "UMBENANNT always with SEHR WAHRSCHEINLICH" has no carrier.

**German typography (SAW).**
- Decimal comma and thousands dot: `ResolvedStyle.format_price` (`visual_style_engine/domain/model.py:420-427`, "15,99 €"),
  `german_number` (`motion_graphics_engine/domain/text.py:160`), `parse_number` accepts German format only
  (`presets.py:404-413`).
- Upper case writes ß as SS (`text.py:22-25`). Umlauts: fonts are bundled TTF files (Bangers, Poppins 400/700/800, Anton,
  Noto Color Emoji; `visual_style_engine/domain/identity.py:51-98, 629`); widths are measured from the font's advance
  table (`text.py:31-41`). Not verified: that every bundled face has Ä Ö Ü ß € ≠ →.
- Long compound words: "A word is never split; text that does not fit ... is refused" (`text.py:4-5`). Text shrinks in 4 %
  steps to a floor, then the graphic is dropped with `text.overflow` (`layout.py:97, 301`). There is no hyphenation. A
  word such as "Feuertopf-Glitter-Batterie" in a 14-char slot is rejected at order time (`presets.py:422-423`), and the
  whole order with it.
- Lines are broken in Python and drawn with `white-space: pre` (`text.py:3-4`), balanced (`text.py:128`). This holds for the
  flat templates. Skins break their own lines in JavaScript (`skins/sc_stamp.js:10-12`), with no Python measurement and
  no overflow check (THINK: this is where clipped or tiny text can appear).

**Fonts and colours (SAW).** One source: the resolved visual style (identity v2 "mesc"). Skins get colours by role from the
style palette with hard-coded fallbacks (`domain/skins.py:40-56, 176-183`) and faces by family prefix
(`skins.py:58-64, 186-194`).

### Q2. Render path of graphics, cost, cache

**Tool chain (SAW).** Python lays out or picks a skin -> one HTML document per graphic (GSAP timeline, fonts and pictures
as local files; `infrastructure/skin_composer.py:44-97`, `infrastructure/composition.py`) -> `node hyperframes.mjs render
<project> --format mov --fps <rate> --workers 4 --quiet --strict --no-browser-gpu`
(`infrastructure/hyperframes.py:249-265`) with pinned HyperFrames 0.9.5, GSAP 3.15.0 and a pinned headless Chrome
(`infrastructure/hyperframes_runtime/package.json`) -> ffprobe + decoded alpha check on 3 frames
(`application/render_graphics.py:673-684`, `domain/profile.py:124`) -> registered in the Media Library as a derived
asset of the anchor recording, tag `motion_graphic`.

- Size: the full delivery frame (1920x1080 in the baseline), also for a small chip: every skin is a "full-canvas
  transparent stage" (`skin_composer.py:3`).
- Codec: ProRes 4444 with alpha, `prores_ks -profile:v 4444 -pix_fmt yuva444p10le`, BT.709 limited range
  (`hyperframes.py:180-183, 322-325`). File size is not logged; not measured.
- Software GL is the default ("Same pixels on every machine", `profile.py:121-123`), timeout 900 s per graphic.
- A still preview path exists (one PNG at half size, `RenderQuality.PREVIEW`) but the pipeline always renders `final`.

**Measured cost (SAW, baseline).** 25 render processes, one after the other. Time from `node` start to the asset being
registered, in seconds: 42, 40, 23, 38, 27, 25, 29, 31, 31, 30, 38, 36, 42, 46, 41, 39, 81, 46, 29, 30, 25, 28, 26, 30, 20.
Sum 872 s, mean 34.9 s, min 20 s, max 81 s. The graphics task took 864.6 s for 24 graphics of 2.6-5 s each
(`run.log:627-812`). That is about 20 % of the 70 min run, and the longest Layer 4 stage by a factor of 19
(transitions 45.0 s, sound 26.6 s, captions 24.8 s, VFX 23.6 s).
The figures "390 s for a 36 s video" and "about 25 min per run" from the notes were not found in the five docs I was
asked to verify; the baseline number above replaces them for this project.

**Where the time goes (SAW in code, THINK for shares).**
1. One Chrome start per graphic: `produce()` loops over graphics and calls `_render` for each
   (`render_graphics.py:285-327`). Only caption groups are batched into one file per 60 s (`:328-345`,
   `profile.py:106-110`). A fixed start cost of roughly 15-20 s per graphic is consistent with the 20 s minimum.
2. Every frame of a skin is drawn: the "frames whose picture does not change are rendered once" fast path is switched
   off for skins (`render_graphics.py:592-595`: `if crafted is not None ... samples = ()`), although most skins hold
   still (or float a few pixels) for most of their length.
3. Full-frame 1080p software rendering for small chips.
4. `--workers 4` parallelises frames inside one graphic only. Graphics are not rendered in parallel with each other,
   and captions and transitions wait for the graphics task (`run.log:812-814`).

**Cache (SAW).** Key = Media Library fingerprint of (anchor asset, operation `motion_graphic_render`, version 3, config)
where config = composition digest (HTML with all params, font and picture checksums, GSAP), fps, frames, quality,
renderer name+version, style fingerprint, size, still frame, software_gl, skin digest
(`render_graphics.py:612-630`). A second lookup by "content tag" (same without the style) shares a render between
anchors (`:636-639, 731-764`). Timeline position is not in the key, so moving a card does not re-render it.
Things that DO invalidate (THINK, from the code): any style change (all graphics), a changed `request_id` because the
skin seed is a hash of it (`domain/skins.py:203-204, 251`) and ids contain running numbers (`card:{n}:intro`,
`wish:{n}:{kind}`, `scene:{n}:...`, `layer4_inputs.py:468, 612, 691`): adding one wish renumbers the later ones and
re-renders them with a different seed; and for scene parts any shift of the spoken beats (`skins.py:207-224`).

### Q7. Sound design

**Library (SAW).** The sound library is not part of a project folder. It is imported once per `--home` with
`scratch/import_sound_library.py` (`scratch/run_pipeline.py:61-62`) through
`music_and_sound_design/application/import_library.py`. Size of the library is not in the run output; the baseline used
4 music tracks, all Kevin MacLeod, CC BY 4.0 (`report.json`, `credits`).
Licence gate: only `LicenceState.CLEARED` is selectable by default
(`music_and_sound_design/domain/library.py:95-107`); unconfirmed and non-commercial need an explicit policy switch.
The credit lines travel to the timeline specification (`executors.py:1723`,
`edit_plan_compiler/domain/model.py:529`). Not verified: that they end up in a deliverable the owner sees (description text).

**Music choice (SAW).** By section role -> category list of the sound profile, at most 4 tracks per video
(`domain/profile.py:179-181`), a new track when the section role changes (`:182-184`), cues under 4 s are not started.
Profile `ranking`: hook = `hype_energetic, suspense_build`, reveal = `hype_energetic, cinematic_epic`, hook and reveal
play as a bed (`profile.py:704-720`). Baseline: 10 cues from 4 tracks: "Local Forecast - Elevator", "Cyborg Ninja",
"Airport Lounge", "Funkorama". THINK: lounge jazz, electronic action and funk in one video is three genres; the choice
is by category tag, not by one musical identity per video.

**Where music sits against speech (SAW, profile `ranking`, `profile.py:721-729`).**
- Assumed speech level -18 LUFS, bed 24 LU below speech while someone talks (planned bed about -42 LUFS).
- Between speech the music rises by only 4 dB (`duck_depth_db`), attack 0.2 s, release 0.6 s, pauses under 2.0 s stay ducked.
- Effects 9 LU below speech, weak events at most 2 dB quieter; at most 8 effects per minute, at least 2.0 s apart,
  under speech only "soft" ones.
- Baseline stem: peak -16.98 dBFS over 857 s (`run.log:842`). The final mix is normalised to -14.0 LUFS / -1.5 dBTP
  with +3.7 dB master trim; delivered loudness range 2.3 LU (`report.json`).
- THINK: a bed 24 LU under a continuous talking head is close to inaudible on a phone. The comment in the code says this
  was an owner decision of 2026-11-10 for a voice-over ranking (`profile.py:719-720`); it is now applied to a 14 min
  talking video.

**SFX vocabulary (SAW).** Sounds are attached to events of the other plans (`layer4_inputs.py:105-136, 981-1086`):
`rank_reveal, price_reveal, pop_in, fly_in, drop, reveal, typing, counter, highlight, showcase, logo_sting,
section_change, keyword, emoji` plus transition kinds. Rules pick a library category per kind
(`profile.py:427-480`: impact / cinematic_hit, pop, whoosh / swish_swipe, ...). `one_sound_per_kind` gives every moment of
one kind the same sound. There is no vocabulary for the benchmark's named sounds (stamp hit, record scratch, drumroll,
flash) and no input through which the script could ask for one.

**Density (SAW, baseline).** 65 sync events, 6 effects placed, 59 declined, 0 missing (`run.log:835`): 0.42 effects per
minute against a cap of 8. The reasons for the 59 are in the stored plan (`no_sfx`,
`domain/planner.py:322`), which I did not read. THINK: most graphics are full-screen cards under continuous speech;
"under speech: soft only" plus the strength thresholds (0.7-0.85) remove them.

**Empty library (SAW).** `domain/planner.py:355` adds the warning "the sound library is empty: import the owner's library
first"; the plan is still `ok`, the stem is skipped because `plan.used_asset_ids()` is empty (`executors.py:1700`), and
the task reports `succeeded` with a warning. The video is delivered without music and effects. It is not silent in the
log, but nothing stops or marks the delivery.

**Loudness targets (SAW).** Planning reference -16 LUFS speech (generic) / -18 (ranking); delivery `youtube` -14 LUFS
integrated, -1.5 dBTP (audio_mix_engine, outside this scope; measured in the baseline).

### Q4. Style consistency: how one look is enforced, where two looks can meet

**What enforces one look (SAW).**
- One resolved style document per video (`visual_style_engine`, identity v2, profile `ranking` in the baseline); every
  Layer 4 plan stores its fingerprint (`executors.py:1464-1465`). Colours, fonts, zones, motion tokens and the price
  format come from it. A drift validator blocks a graphic that "breaks a locked style rule"
  (`render_graphics.py:293-299`).
- Presets fix entry/exit and zones per kind (`presets.py:1-12`).
- `craft.skins` (default on) and `craft.feel` (default `comic`, `profile.py:128-142`). The CLI can set
  `--graphics-feel clean`.

**Where two looks meet in one video (SAW).** There are three drawing systems, and one video uses all of them:

| System | Used for | Look |
|---|---|---|
| Flat templates (`layout.py`, `composition.py`) | title, intro, section_title, cta, gallery, comparison, lists, bar/line/pie charts, end screen, sponsor label | panels and outlined type from style tokens |
| Comic skins (15 files) | price tag, rank card, spec card, product showcase, sticker (callout, lower third, deadline chip), counter, timeline, matrix, strike, url | hand-made comic: overshoot, outlines, sparks |
| Clean scene parts (`sc_*`, 28 files, `scene_kit.js`) | everything the Opportunity Engine orders | hairline cards, no overshoot |

- `feel = clean` swaps only three skins (`skins.py:82`: counter, rank_slam, sticker). Price tag, spec card, product
  showcase, timeline, matrix, strike, url card, silhouette and product sticker stay comic.
- With `--opportunities`, scene parts are clean by construction (`skin_composer.py:46-47`), while owner wishes and
  brand moments in the same video go through comic skins or flat templates (`layer4_inputs.py:363`).
- Baseline (legacy path, feel comic): flat title + flat galleries + flat CTA + comic `sticker` deadline chip + comic
  `product_showcase` cards. THINK: the galleries of brochure pages will look like a different design than the product
  cards.

**Style gate (SAW).** `style_gate` is a regex count over the skin source files (`infrastructure/scene_scanner.py:8-41`:
words `boil|wobble|halftone|squash|burst|elastic|bounce`, `K.shake`, `K.sparks`, the `back.out(x)` parameter, stroke
width, emoji). It is called only by `tests/unit/style_gate/test_gate.py` (grep: no other caller); the module registers
nothing (`style_gate/module.py:9-10`). It judges the code of a skin, not a rendered graphic and not a video. It is not a
pipeline gate.

**Docs against code.** `docs/layer5/craft-engine.md` says "12 hand-authored scene-code skins"; the folder has 43 skin files
(15 skins + 28 scene parts) plus two shared kits. `docs/layer5/gap-audit.md` (Lidl) already recorded "no fireworks plate
behind [the packshot cards] although the brief says 'Sticker immer über Hintergrund-Feuerwerk'"; the baseline repeats it
(see L4-004).

### Q6. Transitions and VFX

**Default per format (SAW).** The transition profile is the style profile's name (`executors.py:1584`,
`TRANSITION_PROFILE_OF`). `ranking` (`transition_engine/domain/profile.py:407-422`): hard cuts inside a rank,
`slide` or `whip_pan` at a section change and for requested transitions, at most 1.5 non-cut transitions per minute, at
least 20 s apart, intensity up to 3. Bookends from the graphics plan (end screen: pixel dissolve).

**Allow / forbid list (SAW).** The engine has both lists (`transition_engine/domain/profile.py:50-55`
`Vocabulary.allowed / prohibited`) and the channel style has its own: prohibited =
`dip_to_white, glitch, wipe, shape, mask_reveal` (`visual_style_engine/domain/profile.py:477-478`), enforced at
`transition_engine/domain/planner.py:438, 830`. This is exactly the benchmark's forbidden list, because the script
quotes the channel identity. But there is NO input from the script or the run: the executor passes only a profile name
(`executors.py:1585-1590`, `TransitionConfig(profile=profile)`); `StageSettings` has `sound_overrides` and
`vfx_overrides` but no transition override (`executors.py:438-442`). A video with a different list cannot say so.
The finer rules of the script ("Slide/Whip-Pan only between chapters", "Pixel-Dissolve only into the end screen", "Flash")
are met by the `ranking` profile's contexts, not by reading the script.

**Execution gap (SAW, baseline).** The timeline builder can only build cut, dissolve, fade, dip and a pre-rendered overlay
(`timeline_builder/domain/construct.py:645-661`); everything else is `UNSUPPORTED`. The baseline planned 5 transitions on
212 boundaries: 4 `slide` "cannot be carried out by the timeline model; the cut stays where it is and nothing replaces
it" (`run.log:1207-1210`) and 1 rendered overlay. So the planner's own favourite for chapter changes in this format never
reaches the picture; 13 more were fallbacks at planning time (`run.log:829`).

**Punch-in ownership (SAW).** Two owners exist:
- `vfx_engine`: `PunchIn(apply="request", scale=1.1)` on REFRAME requests of the edit plan
  (`vfx_engine/domain/profile.py:86-89`, `layer4_inputs.py:106`).
- `edit_plan_compiler`: camera arcs `jump_cut_zoom` and the alternating `cut_punch`
  (`edit_plan_compiler/domain/punch.py:57-113`), both OFF by default (`executors.py:447-449`: 1.0 and 0.0).
- A conflict check exists for crop + punch-in on one clip (`edit_plan_compiler/domain/units.py:600-604`).
- The auto brief resolves the conflict for `ranking` by switching the VFX punch-in off
  (`media_pipeline/domain/auto_brief.py:160-165`: `("punch_in.apply", "never")`, reason "camera moves replace
  punch-ins"), but it does not switch the compiler's camera moves on: they stay at the defaults unless a config file
  sets them (`scratch/run_pipeline.py:1196-1198`).
- Baseline: VFX plan `treated=0` of 219 clips (`run.log:634`). THINK: unless the run's config set `jump_cut_zoom` or
  `cut_punch` (not printed in the log), the delivered video has no punch-in at all, against the script's "Punch-Ins
  105-115 % auf Betonungen".
- VFX profile: the style profile `ranking` is not in `FORMAT_PROFILE` (`vfx_engine/domain/profile.py:552-565`); the
  baseline ran `clean_enhancement`.

### Q5. Captions

- **On/off (SAW).** The caption profile follows the style profile. `ranking`, `brochure_review`, `shopping_tour`,
  `unboxing` and the uncut format have `mode = disabled` (`caption_engine/domain/profile.py:407, 426-470`), with the
  evidence string "6 of 6 recent long videos and both owner favourites have no burned-in captions". Shorts profiles burn
  in 2-4 word groups. Baseline: `mode: disabled`, 0 captions (`report.json`). This matches the script's "Keine
  Burned-in-Untertitel". It is a format default, not a reading of the script's rule.
- **Line breaking and timing (SAW in code, not seen rendered).** Burned-in groups: at most 4 words, 0.6-3.0 s, 22 chars/s,
  split at pauses over 0.3 s (`profile.py:408-413`); words come from the recogniser's word times through the sound clips
  of the edit (`layer4_inputs.py:769-795`), so a wrong recognised word is burned in as heard (no script grounding for
  captions). Subtitle cues: 42 chars per line, 2 lines, 1.0-7.0 s, 17 chars/s (`profile.py:319-323`).
- **Baseline hint (SAW).** With burned-in captions off, quality control still reports "Caption 3 needs 26 characters per
  second (comfortable: up to 21)" and two more (`report.json`, task `quality_control`). THINK: these are the exported
  subtitle cues; three of the first seven are too fast to read. Not verified which cues.
- **Editable in Resolve (SAW).** Two strategies (`resolve_adapter/domain/values.py:168-172`): `rendered` (default: the
  animated caption clips as ProRes overlays, "Not editable text") and `rendered_with_editable_cues` (cues also on a
  subtitle track, `resolve_adapter/domain/translate.py:176`), chosen with `--resolve-captions`. Rendered caption groups
  are batched into one file per 60 s (`motion_graphics_engine/domain/profile.py:106-110`), so fixing one word by hand
  in Resolve means replacing a 60 s overlay or re-rendering.

### Q8. Thumbnails

**What it makes (SAW).** `thumbnail_design` renders up to three PNG variants of ONE fixed layout with Pillow
(`thumbnail_design/infrastructure/pillow_renderer.py:1`): a headline of 1-2 lines (at most 3 words and 14 characters per
line, `domain/brief.py:17-20`), a creator reaction picture, up to 3 product cut-outs, a retailer logo, an optional phone
with a shop page and price, an optional "story badge" (a digital alarm clock with a struck-through text of at most 6
characters, `pillow_renderer.py:378-406`), and an optional plate behind the products. Variants: A without badge, B with
badge, C with the alternate headline (`domain/variants.py:1-37`). QC checks exist (`domain/qc.py`, not read in depth).

**Inputs (SAW).** Only the run config's `[thumbnail]` table (`scratch/run_pipeline.py:251, 943-975`):
headline, alternate headline, reaction, products, logo, device, badge, plate. Without a headline the task is skipped
(`executors.py:1736-1740`); without a reaction picture it is skipped too (`:1741-1746`; fallback: newest picture tagged
`reaction`, else the best moment of the recordings).

**Baseline (SAW).** Skipped: "no thumbnail headline: the words are the owner's (thumbnail_headline)" (`run.log:637`). The
script's "Titel und Thumbnail" block (two concepts with their texts) is not read.

**Missing for the script's two concepts.**
- Concept A ("Colour Beast left, Weco Prisma right, red stamp '?' between, text NEU?? ODER ALT?"): two products fit;
  there is no stamp element; a reaction picture is mandatory although the concept has no face; the Prisma picture is
  third-party material (the script wants permission).
- Concept B ("counter 0/5 large, stamp NEU? tilted on the Plasma Pulse label, red ruler 80 m, face with raised eyebrow,
  text 80 METER?!"): no counter element (the badge is an alarm clock, struck through), no stamp, no ruler, no way to
  place a label photo as the hero; the face is supported (best moment of the footage, chosen without a rule for
  "raised eyebrow").
- The script's rule "Prospektseiten nie als Thumbnail" has no check.
