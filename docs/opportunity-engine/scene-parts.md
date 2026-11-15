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
  format (`UI.fmt`, `UI.money`: "1.183", "79,99 €").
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
| equation | side | `{terms: [{value, label}], ops: ["÷"], result: {value, label}, approx?}` each term lands on its beat, result last |
| stopwatch | side | `{seconds, label, compare?: {label, seconds}}` a dial/ring + mm:ss that runs up |
| barcode | side | `{rate, seconds, label, compare?: {label, rate}}` ticks appear at `rate` per second (time-compressed if long) |
| spectrum | side | `{left, right, items: [{name, pos}], current}` pos 0..1 between two poles |
| redaction | side | `{hint, text?}` a redacted line with a "gleich mehr" hint |
| clock | side | `{time, strike?, label?}` clean alarm-clock face / digits, struck in red when `strike` |
| stamp | side | `{text, sub?}` a rule stamped once (the one allowed punch) |
| date_chip | side | `{label, date}` |
| toast | side | `{text, sub?, icon?}` UI notification (icons: cart, check, truck, ...) |
| packshot | side | `{name, price?}` + 1 image: clean cut-out with even white edge, soft shadow, slight tilt |
| silhouette | side | `{label, name?}` + 1 image: the next product as a dark silhouette, "Als Nächstes" |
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
| value per unit ("X pro Y") | `bars`, marked as derived (≈) |
| rate ("... pro Sekunde") | `barcode`, against the product named next to it |
| total the table also divides ("X" with "X pro Y" and "Y") | `equation` X ÷ Y ≈ X pro Y |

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
