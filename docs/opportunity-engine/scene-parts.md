# Scene parts: data-driven motion pieces (kind `scene`)

The Opportunity Engine decides WHICH part, WITH WHAT data and WHEN. A part is scene code
(`motion_graphics_engine/infrastructure/skins/sc_<name>.js`) that draws itself from a JSON spec.
Registry and required keys: `motion_graphics_engine/domain/scene_parts.py` (`SCENE_PARTS`).
Shared design system: `skins/scene_kit.js` (global `UI`), on top of `skins/kit.js` (global `K`).
Reference part (quality bar): `skins/sc_stat.js`.

## Contract

```js
SKINS.sc_<name> = (P, K, tl) => { ... }   // tl = paused GSAP timeline, seekable, deterministic
```

* `P.content.scene` (= `UI.spec`): the spec. Every value, label, count and beat comes from it. Never
  hard-code content (product names, prices, counts). Handle 1..N items (fuzz: 1, 3, 5, 8 items,
  long German labels with umlauts, empty optional keys, values 0 and 99.999).
* `P.zone {left, top, width, height}`: the room. `side` parts: a band beside the speaker
  (~634x713 px at 1080p), `P.side` = "left" | "right" (align toward the outer edge: `UI.room(dw, dh)`
  does it). `band` parts: a wide strip low in the frame (~1690x238). `full` parts: whole canvas;
  draw your own ground (`UI.full()` + `UI.ground(tl, g)`), 1920x1080 design units.
* `P.duration` (s), `P.impact` (s: fully in, the spoken keyword lands here). `UI.time()` gives
  `{d, ex, exitAt, imp, inAt}`. Everything must be gone (opacity 0) by `P.duration`.
* `spec.beats` (optional): local seconds when the speech reaches item 1, 2, 3 ... Use
  `UI.beats(n, first, last)` to get n times (falls back to an even spread).
* `P.images` (`band/full/side` parts with pictures): URLs of supplied cut-outs (PNG with alpha);
  `UI.picture(parent, i, x, y, w, h, {silhouette})`.
* Deterministic: no `Math.random`, `Date`, `performance.now`; `K.rng(P.seed)` if needed.

## Look (owner's rule 0A / 17: clean-professional, NOT cartoon)

* Dark glass surfaces (`UI.panel`), hairlines (`UI.hairline`), 8 px grid, radius 6/10/14/20.
* Type: Poppins (`UI.F.bold` 700, `UI.F.black` 800 sparingly, `UI.F.regular` 400). Labels small
  caps with tracking (`UI.label`). Numbers tabular (`fontVariantNumeric: tabular-nums`), German
  format (`UI.fmt`, `UI.money`: "1.183", "79,99 â‚¬").
* One accent per scene: `UI.T.accent` (brand yellow). Red only for "struck"/"no". Green
  (`UI.T.good`) only for savings. Light UI (`UI.L`) only for simulated interfaces.
* Motion: `expo.out` / `power3.out` entrances 0.4-0.7 s, `power2.in` exits 0.25-0.35 s. Overshoot
  <= 3-4 %; `UI.punch` (<= 8 %) only for stamps. Stagger 60-120 ms. Something keeps moving gently
  during holds (counter settling, bar growth, drift 2-3 px), never a wobble or shake.
* Forbidden: black outlines, comic fonts (Bangers/Anton), halftone, boiling lines, bursts,
  squash/stretch, emoji, sparks. Not a generic pop-up card: compose a designed layout.
* No real brand UI: search/address/shop interfaces are generic and invented (no Google/Lidl look).
* Never overflow: measure text (`UI.measure`, `UI.fitSize`) and shrink or wrap; nothing may leave
  the zone or the frame; keep 32 px inner padding.

## Preview and judge (mandatory for every part)

```
uv.exe run --no-sync python scripts/layer5/skin_preview.py sc_<name> PARAMS.json OUTDIR \
   --bg 'C:\Users\L14\mh-opp-out\prev\bg.png' --strips 0:2 --at 0.5,1.5,3.0 [--image cut.png ...]
```

PARAMS.json: `{"duration": 4, "impact": 0.7, "side": "right", "zone": {...},
"content": {"scene": {...spec...}}}`. Open the written JPGs with the Read tool and judge them
yourself: alignment, hierarchy, overflow, legibility at phone size, motion in the strips. Iterate
until it looks like a professional editorial / product-UI motion graphic. Fuzz at least: the
fewest and the most items, the longest label.

Zones at 1920x1080: side right `{"left":1219,"top":184,"width":634,"height":713}`, side left
`{"left":67,"top":184,"width":634,"height":713}`, band `{"left":115,"top":734,"width":1690,"height":238}`,
full `{"left":0,"top":0,"width":1920,"height":1080}`.
Packshots for tests: `C:\Users\L14\Downloads\yt-video\03_pck\*.png`.

## Parts and their specs

| part | stage | spec |
| --- | --- | --- |
| stat | side | `{label, value, unit?, eyebrow?, approx?, source?, compare?: [{label, value, current?}]}` |
| cart | side | `{title?, from, to, count_from?, count_to?, add?: {name, price}, max?}` running basket total; item row slides in, total rolls `from`->`to` on the beat |
| price_ladder | side | `{rungs: [{name, price}], current}` rungs sorted by price, current lit, others dim, a marker climbs to current |
| bars | side | `{title, unit, bars: [{label, value, current?, ghost?}], approx?, note?}` horizontal bars; `ghost` draws a dashed previous value to show a delta |
| spec_card | side | `{title, eyebrow?, chip?, rows: [[label, value], ...]}` rows with empty value collapse; rows build on beats |
| rank | side | `{index, total, name, chip?, price?}` "BATTERIE 2/5" with a 5-step strip, name set large |
| equation | side | `{terms: [{value, label}], ops: ["Ã·"], result: {value, label}, approx?}` each term lands on its beat, result last |
| stopwatch | side | `{seconds, label, compare?: {label, seconds}}` a dial/ring + mm:ss that runs up |
| barcode | side | `{rate, seconds, label, compare?: {label, rate}}` ticks appear at `rate` per second (time-compressed if long) |
| spectrum | side | `{left, right, items: [{name, pos}], current}` pos 0..1 between two poles |
| redaction | side | `{hint, text?}` a redacted line with a "gleich mehr" hint |
| clock | side | `{time, strike?, label?}` clean alarm-clock face / digits, struck in red when `strike` |
| stamp | side | `{text, sub?}` a rule stamped once (the one allowed punch) |
| date_chip | side | `{label, date}` |
| toast | side | `{text, sub?, icon?}` UI notification (icons: cart, check, truck, ...) |
| packshot | side | `{name, price?}` + 1 image: clean cut-out with even white edge, soft shadow, slight tilt |
| silhouette | side | `{label, name?}` + 1 image: the next product as a dark silhouette, "Als NÃ¤chstes" |
| keyword | band | `{text, eyebrow?}` a key line set in type (max ~6 words), word-by-word reveal |
| url_bar | band | `{url, label?}` generic address bar typing the address, caret, then a soft highlight |
| source_tag | band | `{text, kind: source|approx|example}` small footnote chip bottom-left |
| search | full | `{query, suggestions?: [..], result?: {title, url, sub}}` generic search UI (light): field, caret, characters typed over the beats, dropdown, click, result card |
| two_lane | full | `{lanes: [{label, events: [{date, text}]}], active?: 1, strike?: {lane, text}}` |
| matrix | full | `{columns: [..], rows: [[name, v1, ...]], winners?: {"<col>": <row>}, approx_cols?: [..], winner_beats?: [{col, at}]}` builds column by column; each winner chip lands at its `winner_beats` local second (the word naming the category) |
| scatter | full | `{x: {label, unit}, y: {label, unit}, points: [{name, x, y, group?}], groups?: {...}}` |
| waterfall | full | `{unit, steps: [{label, value}], total: {label}}` bars stack to the total |
| leaderboard | full | `{title, categories: [{label, winner, value}]}` |
| lineup | full | `{title?, products: [{name, price?}]}` + N images side by side |
| title | full | `{title, sub?, eyebrow?}` |

## How a new project gets its parts (nothing here is Lidl- or fireworks-specific)

The composer reads the brief's facts table (a product table with one column per attribute, or
Brief-to-Cut's key/value table `shots_<product> | 100 Schuss`) and decides each part from what a
column IS, by its unit and shape:

| column | part when the speaker says the value in the product's block |
| --- | --- |
| price (EUR) | packshot with price + running basket (`cart`) |
| count (no unit: "Schuss", "Teile") | `stat`, compared with every product |
| measure (m, mm, mAh, GB ...) | `bars` of all products, current lit |
| duration (s, min, h) | `stopwatch` |
| value per unit ("X pro Y") | `bars`, marked as derived (â‰ˆ) |
| rate ("... pro Sekunde") | `barcode`, against the product named next to it |
| total the table also divides ("X" with "X pro Y" and "Y") | `equation` X Ã· Y â‰ˆ X pro Y |

Product blocks are found where the speech first names a product and states at least two of its
facts; block numbers follow the table. Comparison scenes (three or more products named) get the
2x2 map (a per-unit column against a rate, else the first two columns), the table of all shared
columns with the winners (cheapest price, most of everything else) and, when the brief gives
product types, a spectrum between the types of the two ends. Without pictures, prices or types the
matching parts are simply not drawn. Tested on the Lidl take (55 parts) and the ALDI Brief-to-Cut
draft (29 parts from its key/value table, no prices).

What still assumes German speech: phrase lists for dates ("bis zum", "geliefert"), forward
references ("gleich mehr"), comment prompts ("Kommentare"), legal lines ("ab 18"), rounding words
("rund", "fast") and the unit words of comparisons ("Sekunden", "Meter"). A brief in another
language needs those lists (they sit together at the top of `scenes.py`).
## Catalog parts (80, added 2026-11-17)

Every part: skin `sc_<name>.js` on `scene_kit.js`, `use` + `fields` in `domain/scene_parts_catalog/<family>.py`. Planners: the composer, the grounded semantic beat planner (`opportunity_engine/domain/beats.py`), still cues (`domain/stills.py`).

### charts

| part | stage | catalog | use |
|---|---|---|---|
| columns | side | dat_animated_bar_chart | One measure is named for several products and their sizes are compared ('30 Meter gegen 25 und 18'); the verti |
| donut | side | dat_pie_donut | A whole is split into parts and the shares are said ('60 Prozent gehen für Batterien drauf', budget per catego |
| line_chart | side | dat_line_chart_glow | A value changes over time and the speaker walks through it ('2022 noch 24,99, heute 19,99'): price history, sa |
| dot_plot | side | ext_dot_plot | Several products' values of one measure are close together and the spread matters ('alle zwischen 19 und 30 Mi |
| slope_chart | side | ext_slope_chart | Each product has a before and an after, or two sources disagree ('im Prospekt 24,99, am 31. nur noch 19,99'; S |
| treemap | side | ext_treemap | Many parts of one whole are named and their relative size matters more than exact numbers (assortment per bran |
| sparklines | side | ext_sparkline_histogram | A course over time or a distribution is mentioned in passing for one or a few items ('der Preis fiel den ganze |
| receipt | side | dat_receipt_strip | Prices of several bought items add up to a total ('19,99 plus zweimal 9,99 ... macht zusammen'); never a real  |
| venn | side | dat_venn_flowchart | Two or three things are compared by what they have in common ('beide haben ... ', 'gibt es bei ALDI und Lidl') |
| flowchart | full | dat_venn_flowchart | A procedure or a rule with a condition is explained ('erst die Kategorie prüfen; wenn F2, dann nur an Silveste |
| bump_chart | full | ext_bump_chart | Products are ranked in several categories in turn and the speaker follows who wins where ('bei Schuss vorn, be |
| heatmap | full | ext_heatmap | A whole facts table is summed up at once and the pattern matters more than each number ('wer ist wo stark'); 3 |
| small_multiples | full | ext_small_multiples | One product is followed across every measure of the facts table against the others ('und so schlägt sich der P |
| sankey | full | ext_sankey | An amount is split and passed on ('von 240 € Budget gehen 120 zu ALDI, davon 60 in die Batterie'): budget -> s |
| versus | full | dat_versus_split | Exactly two products are compared directly ('Phoenix gegen Inferno'); optional cut-out pictures (left, right)  |

### typography

| part | stage | catalog | use |
|---|---|---|---|
| lower_third | band | tx_lower_third, ext_lower_third_family | A person or brand is named on screen (name + role), a topic is titled, or a claim is sourced and the source sh |
| quote_card | side | tx_quote_card | Someone's exact sentence is quoted (an official, an expert, a customer, a document) and the words themselves s |
| typewriter | band | tx_typewriter_reveal | A scene opens on a place, time or plain fact that is read out as if written down, or a message/note is being c |
| overlay_text | band | tx_slide_up_mask_reveal, cam_text_overlay_system | A short phrase (3-5 words) the speaker says should stand on screen: repeated (reinforce), stressed (emphasis), |
| marker_swipe | band | tx_marker_highlight_swipe | The speaker stresses one phrase inside a sentence (the key term, the verdict) and that phrase should be highli |
| location_stamp | band | ext_location_title_stamp | A scene opens at a named place or time ('Mülheim, 29. Dezember, 7:58 Uhr') that orients the viewer. |
| stack_headline | full | cam_oversized_stacked_headline | A chapter or the video opens on a short, strong title phrase (best 2-8 words) that should own the whole frame. |
| glitch_text | band | cam_glitch_rgb_text | A punchline or twist lands hard ('und dann war alles weg'); never when the brief or channel style forbids glit |
| dynamic_words | full | tx_dynamic_layout_text | A title phrase or claim is spoken word by word and the words should arrive with the speech (kinetic typography |
| fluid_type | band | tx_fluid_typography, ext_per_letter_variable_font | Two states are contrasted in one word ('teuer' to 'günstig', 'vorher' to 'nachher'), or a single word gains we |
| text_path | band | ext_text_on_path | A phrase about movement, height, distance or a route ('bis zu 120 Meter hoch') should travel across the frame. |
| step_counter | band | tx_progress_step_counter | The speaker moves to the next item of a numbered sequence (step, product, chapter) and the viewer should see h |
| extrude_text | full | cam_extruded_3d_text | A flagship title (the video's name, the winner, the big reveal) is announced and should feel solid and premium |

### interface

| part | stage | catalog | use |
|---|---|---|---|
| social_post | side | ui_social_popup | A viewer post, tweet-like statement or public question is quoted or read out. |
| chat_thread | side | ui_chat_bubbles | A conversation, a message someone sent or a punchline delivered as a text message. |
| order_confirmation | side | ui_fake_order_confirmation | The speaker says an order went through or shows what a finished order contains. |
| os_windows | full | ui_os_windows | Things pile up on screen (tabs, tasks, errors) or a loading joke; a window per item. |
| loading_bar | band | ui_fake_progress_bar | Something is loading, being calculated or progressing in steps (a waiting gag). |
| autocomplete | side | ui_autocomplete_dropdown | The speaker says what people search for or the questions that come up when typing. |
| checkout_scan | side | ext_checkout_scanner_ui | Items are put on the belt or added one by one and the sum runs up at the register. |
| frosted_panel | side | ext_frosted_panel | A short calm note or a few facts beside the speaker that should feel light. |
| pinned_comment | side | tx_pinned_comment_card | The speaker reads or answers a viewer comment or question from the comments. |
| video_call | full | tx_video_call_window | A call, meeting or several people weighing in; picture i is person i's face. |
| device_frame | side | tx_device_mockup_frame | A screenshot, app screen or web page is shown as seen on a device. |
| quantity_stepper | side | tx_quantity_selector | A quantity is chosen or a purchase limit per customer is stated. |
| toggle_switch | side | tx_toggle_slider | A two-state contrast: with or without, before or after, on or off. |
| subscribe_cta | band | cam_subscribe_bell | The speaker asks viewers to subscribe, ring the bell or like the video. |

### paper

| part | stage | catalog | use |
|---|---|---|---|
| photo_focus | full | pap_ken_burns, tx_zoom_lens_spotlight | The speaker talks about something visible IN a supplied photo (a product in the vitrine, a line on a brochure  |
| polaroid | side | pap_polaroid_print | A photo of a real place or thing is shown as evidence or memory (the shop, last year's product, the box at hom |
| sticky_notes | side | pap_sticky_notes | The speaker lists short reminders, rules or pros/cons ('ab 18', 'nur 31.12.', 'Ausweis mitnehmen') that read l |
| torn_reveal | side | pap_torn_paper_tape | A product or picture is introduced with one strong name or claim, in a collage / flyer tone (e.g. a brochure p |
| news_clipping | side | pap_halftone_newspaper | The speaker quotes or paraphrases a press report and its headline matters (the story text is known, no screens |
| evidence_board | full | pap_detective_corkboard | The speaker connects several facts, products or events to show they belong together (same maker, renamed produ |
| headline_cutout | side | ui_headline_cutout | The speaker cites a news article and a screenshot of it is supplied: its headline is lifted out and shown with |
| case_file | side | dat_typewriter_case_file | The speaker lays out facts of a case one by one (dates, numbers, findings), like reading from a file. |
| pen_reveal | band | dat_handwriting_reveal | A personal note, conclusion or aside the speaker 'writes down' (a takeaway in one line), with one word to unde |
| split_compare | full | cam_pip_split_screen, pap_contrast_cut | Two things are compared directly (this year vs. last year, original vs. copy, ALDI vs. Weco box, before vs. af |
| card_carousel | full | cam_card_carousel_3d | The speaker runs through several products or pictures one after another (a list enumeration) and each has a pi |
| product_turn | side | cam_pseudo3d_product_turn | A product is introduced and its key facts (price, shots, duration) follow right after its name. |
| grid_sheet | full | dat_grid_paper_background | A calculation or side-by-side tally of a few items is worked through (price per shot, totals), in a notebook / |

### process

| part | stage | catalog | use |
|---|---|---|---|
| checklist | side | map_checklist_ticks | The speaker runs through conditions or requirements that are met (or not) one by one. |
| pictograms | side | map_animated_pictograms, ext_line_art_draw_on, cre_animated_emoji_icons | The speaker names concrete things or ideas (product types, delivery, price, warning) or stresses one word that |
| days_left | side | map_days_left_ticker | The speaker says how many days remain until a date (sale start, deadline, New Year). |
| calendar_tear | side | map_calendar_page_tear | The speaker walks through consecutive days or says that days pass until something. |
| step_tracker | band | map_parcel_tracking_steps | The speaker describes stages of a process in order (Bestellt, Unterwegs, Geliefert or Vitrine, Prospekt, Verka |
| route | full | map_trim_path_route_line, ext_route_trace | The speaker traces a way something travels: from factory to warehouse to store. |
| iso_blocks | side | ext_isometric_diagram | The speaker compares amounts or counts of a few things (pallets, shots, grams) where a solid volume reads bett |
| blueprint | full | dat_blueprint_schematic | The speaker gives the size of an object (Maße, Abmessungen: breit, hoch, tief). |
| blob_morph | side | ext_blob_morph | The speaker contrasts two states: before and after, then and now, old and new. |
| bubble | side | cre_speech_thought_bubbles | The speaker quotes someone or voices a thought ('Reicht das?', the customer says). |

### creator

| part | stage | catalog | use |
|---|---|---|---|
| logo_sting | full | ext_logo_sting, cre_animated_logo_bumper | An intro or outro names the channel or brand and the supplied logo should appear on its own: the logo is revea |
| corner_badge | overlay | trn_corner_badge | A brand, partner or channel is named while the footage keeps running: a small badge with its supplied logo or  |
| disclosure | overlay | cam_disclosure_label | The video or segment must be labelled (paid placement, own purchase, independent test): a calm label stays in  |
| end_screen | full | cre_end_screen_layout | The video ends and the speaker points to further videos or asks to subscribe: reserves the zones the platform' |
| accent_embers | overlay | cre_animated_background_loops, ext_particle_light_accents | A festive or flagship moment (a title, a big reveal, the finale is mentioned): soft warm embers drift up over  |
| accent_leak | overlay | pap_light_leaks | A warm, emotional or flagship moment (a title, the end call to action): a warm glow drifts across the footage, |
| trans_burn | overlay | cre_film_burn_light_leak | A flagship title or a new big chapter starts: a warm flash burns over the cut. Length 0.4-0.8 s centred on the |
| trans_push | overlay | trn_slide_push | The speaker moves on to the next topic or product. Length 0.4-0.8 s centred on the cut: transparent at its sta |
| trans_pixels | overlay | trn_pixel_dissolve | A scene or block ends (digital, technical tone). Length 0.4-0.8 s centred on the cut: transparent at its start |
| trans_tunnel | overlay | trn_zoom_tunnel | The speaker goes deeper into a topic ('schauen wir genauer hin'). Length 0.4-0.8 s centred on the cut: transpa |
| trans_swipe | overlay | trn_dynamic_swipes_wipes | A quick topic shift with energy (next product, next round). Length 0.4-0.8 s centred on the cut: transparent a |
| trans_shape | overlay | trn_shape_mask_wipe | The speaker turns to one detail or a new subject. Length 0.4-0.8 s centred on the cut: transparent at its star |
| trans_liquid | overlay | trn_liquid_morph | A soft topic shift (calmer chapter, mood change). Length 0.4-0.8 s centred on the cut: transparent at its star |
| trans_radial | overlay | cre_star_wipes_spirals | Time passes or a countdown section ends ('eine Stunde später'). Length 0.4-0.8 s centred on the cut: transpare |
| trans_ink | overlay | cre_ink_wash_reveal | A reflective or artistic chapter starts; avoid in sober tests and comparisons (tone risk). Length 0.4-0.8 s ce |

