# L3 Editorial and story audit

Specialist: editorial-and-story-auditor. Date: 2026-11-14. Read-only audit; nothing was run except the project's own pure
script parser on the benchmark script (text only) and text reads of the finished baseline run.

Evidence sources used
- Code: `src/media_house/modules/...` (paths below are relative to that unless they start with `scratch/` or `docs/`).
- Benchmark script: `aldi-feuerwerk-assets/00_kontext/aldi-transcript.md`, `pipeline-context.md`.
- Baseline run v0 (finished): `C:\Users\L14\mh-aldi-out\v0\run.log`, `auto_brief.json`, `report.json`. Cited as "v0 log:LINE".
  The command line of the run is not in the log, so flags (`--context`, `--opportunities`, `--edit-target-seconds`) are unknown.

"SAW" = read in code or log. "THINK" = my inference.

---

## B. Answers to the eight questions

### Q1. Script -> edit: matching, retakes, leftovers

**How it works (SAW)**

1. `scratch/run_pipeline.py:874-940` `conform_to_script`: parse the script, read the STORED transcript of every input file
   (`catalog.latest`, :895), turn its words into one line per sentence (`sentence_lines`), call `conform`, print the result,
   and hand two things on: the file order and `excluded_speech` (spans to cut). Nothing else of the script reaches the edit.
2. Matching (`production_project/domain/conform.py:174-201`): bag of content words. Text is lower-cased, umlauts folded to
   ASCII, a 90-word German/English stop list removed, words of 1 letter removed (:164-167). Score = Dice coefficient of the
   two word sets (:170). Each spoken line takes its single best script sentence over the WHOLE script (no order, no position
   prior, :190-193). `match_at = 0.3` assigns a scene; `exclude_at = 0.5` plus "shares >= min(3, n) words and >= half of the
   sentence's words" removes speech (:179-180, :198-200).
3. Retakes (`conform.py:307-353`), per recording only: a later line within 3 lines AND 30 s whose 4-letter stems have
   Dice >= 0.5 marks everything from the first attempt up to the retake as rejected (:310-312, :334-341). A line of up to 3
   words that the next line begins with is a false start (:346). A line ending in "..." restarted by the next line: both go
   (:348-352). Ranking: none. "Only the earlier attempt is ever rejected; the last take stands" (:324). No audio quality,
   fluency, completeness or script closeness is compared.
4. Contradiction check: only month names (`conform.py:356-366`). "Figures are not compared" (:358).
5. Applying the cuts (`media_pipeline/application/executors.py:327-344`, :1291-1296): the edit plan is made once, then every
   decision whose source range lies more than half inside an excluded span gets a CUT override and the plan is made a second
   time. The edit plan's own units come from the story plan and content analysis (`editing_intelligence/domain/units.py:1-8`),
   not from script sentences.

**What happens to each case**

| Case | Behaviour | Evidence |
| --- | --- | --- |
| Speech the script does not contain (ad-lib) | Kept. A line under 0.3 gets `scene_id None` and no exclusion; the edit plan judges it like any other sentence. The script never removes unscripted speech. | conform.py:194-196 |
| Script line never spoken | Only reported when a WHOLE scene has no match: "no recording speaks: S..". A missing sentence inside a spoken scene is silent. No hole is marked in the edit. | conform.py:217-218; run_pipeline.py:922-923 |
| Retake seconds later | Earlier attempt cut if inside 3 lines / 30 s. | conform.py:310-341 |
| Retake of a block minutes later, or in another chapter file | Not seen by `retakes` (window, and `by_asset` grouping :326-329). Both copies stay unless the editing module's own repeat signal catches them (not verified). | v0 log:358-365: S04 is matched in all four chapters, S01 in three, S17 in three, S20 in three |
| Sentence crossing a chapter-file boundary | `sentence_lines` works per asset (:259-276): the first half ends the last line of file N without a sentence end, the second half opens file N+1 as its own line. Each half is matched alone; the cut between the files falls inside the sentence. Chapters are never joined (BASE-004). | conform.py:259-276; run_pipeline.py:889-903 |
| `[OPTIONAL]` | Parsed (`optional=True`, script.py:158-161) but `conform` never reads `optional`. An optional block that was recorded is always in. Length never switches it off. | grep: `optional` has no reader in conform.py or media_pipeline |
| `{SLOT}` bare | Sentence marked `UNFILLED_SLOT` (script.py:195-200). A spoken line matching the REST of that sentence at >= 0.5 is CUT. | conform.py:182, :200 |
| `{SLOT: proposal}` (the ALDI form) | Not recognised as a slot (`_SLOT = \{[A-Z][A-Z0-9_]*\}`, script.py:46). 12 such slots become ordinary spoken sentences, proposal text included, and go into `script_text`. | measured: parser run, see Annex 1 |
| `[PRÜFEN_VOR_VERÖFFENTLICHUNG]` | Not a gate (`_GATE_OPEN`, script.py:32-35 knows only `NUR_MIT_*FREIGABE`, `ONLY_WITH_*`, `CONDITIONAL`, `BEDINGT`). The tag line is dropped as a direction, the 10 sentences inside the 5 blocks are usable. If spoken, they stay in the video; no flag, no report. | measured: all 10 have `exclusion none`; `grep PRÜFEN src scratch scripts` = 0 hits |
| `[FALLBACK ...]`, `[Beleg: ...]`, `[ZAHLEN_PRÜFEN]`, `[PLATZHALTER]` | Removed as directions (script.py:45, :184). Harmless. | |
| "(Nur sprechen, Marke nicht einblenden.)" | Round brackets are speech: it is sentence S04#10 and part of `script_text`. | measured |

**Measured on the baseline (v0 log:357-390)**: 24 scenes, 155 "sentences"; 2 cuts for `unfilled_slot` (both "match 0.5"),
16 cuts for retakes/false starts over 32.6 minutes of take. Everything else went to the edit planner as usable speech.

**Where a wrong take, half sentence or duplicate survives (SAW in code, partly confirmed in v0)**

1. A filled slot is cut as "unfilled". `conform` strips the slot name and matches the carrier words (conform.py:22-23, :182),
   then applies the sentence's exclusion (:200). "Plasma Pulse: {STEMPEL_PLASMA_PULSE}." leaves the words {plasma, pulse}.
   A spoken verdict "Plasma Pulse: neu, mit Fragezeichen ..." shares both words: Dice 0.5 with six content words, both
   conditions hold, the line is cut. v0 log:375-376 shows exactly two such cuts at score 0.5: GX01 483.2-486.0 s (directly
   after the retake "Mit Fragezeichen, denn nicht gefunden heißt nicht bewiesen", log:386) and GX03 436.4-438.1 s (GX03 holds
   S17, the tally). THINK: these are the presenter's stamp verdicts, the payoff lines of the video. The log does not print the
   text of excluded lines, so this needs one look at the transcript.
2. Third-party clips are edited in as talking recordings. Every input file with a transcript takes part. v0 log:358-365:
   `effekt_hornito.mp4: S04, S07, S17`, `effekt_goldfinger_lidl-2025.mp4: S05, S07, S13`, `effekt_heavy-metal-reloaded.mp4: S11`,
   `effekt_ivanhoe.mp4: S16` are "placed" and the returned order is GX01, hornito, goldfinger, GX02, heavy-metal, GX03,
   ivanhoe, GX04 (`placed`, run_pipeline.py:925). Other creators' commentary is now part of the main sequence. Cause: one
   line at Dice 0.3 against any of 155 short sentences is enough to place a file, and the "ca." split (below) makes
   two-word sentences like "40 Sekunden, ca." that almost any product talk hits.
3. "ca." ends a sentence in the script parser (`_SENTENCE`, script.py:52-55, no abbreviation rule): "Starboy: ca." /
   "50 Sekunden, ca." / "45 Meter, 464 Gramm." are three sentences; 20+ fragments of one to three content words exist. Short
   fragments win Dice against short spoken lines, so scene labels scatter (one chapter "speaks" 18 scenes, log:363) and the
   figure sentences cannot be checked as a unit.
4. Retake choice is "last wins". When the presenter says a clean take, then adds a worse afterthought with the same stems
   within 30 s, the clean one is cut. When the retake comes after 4 or more lines (a whole paragraph redone), nothing is cut.
5. Retake marker words are not understood. "Falsch, falsch, falsch." (log:381), "Falsch, nein, nein, nein." (log:387),
   "Falsch, nicht Powershots." (log:383) were only cut because a similar line followed within the window. There is no rule
   "after 'Falsch'/'nochmal' drop the previous attempt". A marker with no near repeat stays in.
6. The script order is not enforced inside a recording. Only whole files are reordered (weighted median of matched scene
   order, conform.py:203-215). In one 32-minute take, material stays in recording order; a scene re-recorded at the end stays
   at the end.
7. Numbers are never compared between speech and script at this stage (conform.py:358). A spoken "70 Sekunden" for a
   scripted "80 Sekunden" passes.
8. Exclusions are applied by "more than half of the decision lies in the span" (executors.py:338-339). A decision unit that
   is longer than the excluded sentence (two sentences in one unit) keeps the excluded words.

### Q2. Which stage directions does any code read

| Script element | Read by the pipeline run (`scratch/run_pipeline.py` + `media_pipeline`) | Read elsewhere |
| --- | --- | --- |
| `## Sxx` heading | Yes, weakly: one heading per whole RECORDING by majority vote (`media_pipeline/application/auto_brief.py:193-204`), used only to detect a "screen" scene (`domain/auto_brief.py:201`, :793). With 8-11 minute chapters one heading is meaningless. | Brief-to-Cut UI, chapters (`production_project/domain/metadata.py:97-99`) |
| Time hint `ca. 0:55-1:35` | No. Parsed (script.py:43, :214) and shown in the UI only. "First proof by 0:55" is not a constraint anywhere. | `control_center/.../brief_to_cut_view.py:1304` |
| `Absicht:` (444 characters of cold-open design in S01) | No. `scene.intent` has no reader in `media_pipeline`, `editing_intelligence`, `motion_graphics_engine` or `opportunity_engine`. | `production_project` only (story_step.py:693, material.py:155-161, script_tools.py:141) |
| `Grafik:` / `Funktion:` lines | The ALDI script has none (measured: `gfx 0`, `fn ''` for all 24 scenes), so `function`-driven logic (`scene.function == "product"`, claims.py:375, material.py:160) is off. | |
| `[Lupe auf dem Etikett, Lineal knallt rein]`, `[Stempel ÄHNLICH]`, `[Prisma einblenden]` | No. Removed by `_DIRECTION` (script.py:45, :184) before anything sees them. run_pipeline.py:1556 says so: "stage directions never become on-screen text". | none |
| Fact tables | Yes: `fact_rows` (script.py:227-252) gives the rows whose first cell equals a product-picture name; they become product cards (run_pipeline.py:855-869). Also the Opportunity Engine reads the tables when `--opportunities` is on (Q6). | |
| Slot table, "Vor der Veröffentlichung abhaken" | No. | |
| Asset mapping "Szene -> Datei" | No. No code parses it (`grep Zuordnung src` = 0 hits). Assets are placed by file-name words against spoken words (Q5). The table's paths are also stale since the re-shelving (`07_vitrine/`, `08_vergleich-weco/` no longer exist). | none |
| Credit texts | No. There is no source-credit graphic fed from the script or from `QUELLEN.csv` (`grep -i credit|Quellenangabe` in `media_pipeline`, `motion_graphics_engine` inputs: only music credits). | |
| Title / thumbnail section | No. Lines before the first `## S` heading are skipped (script.py:144-145). v0 log:1199: `thumbnail_design skipped_unavailable: no thumbnail headline: the words are the owner's`. | |
| "Kontext für die Pipeline" block (LOOK, HARTE REGELN) | No, same reason. Only `--context FILE` carries context, and only to the story LLM (Q3). | |

THINK: the owner wrote a shot-by-shot design (label macro, ruler, stamps, counter, split screens, which file in which scene).
The pipeline keeps the spoken words and four data columns and discards the rest. The video the script describes cannot come
out of this hand-off, whatever the later layers do.

### Q6. Opportunity Engine: wired vs planned, and what it gives this script

**Wired today (SAW)**

- Switch: `--opportunities` (run_pipeline.py:1476) -> `opportunity_script` = the WHOLE script file, tables included
  (run_pipeline.py:1557-1559) -> `media_pipeline/application/layer4_inputs.py`.
- Path A, flat graphics: `opportunity_orders` (layer4_inputs.py:479-501) asks the engine for suggestions over the edit's
  timed words and maps them with `_order` (:504-534). Only six kinds pass: `chart` (variant counter), `rank_card`,
  `url_card`, `deadline_chip`, `price_tag`, `callout`. Everything else returns `None` and is dropped without a message (:523-524).
  They are merged AFTER the owner's and the legacy planners' orders; a suggestion within 2.5 s of an order of the same kind
  is discarded (`_merged`, :414-425).
- Path B, scene parts: `opportunity_scenes` (layer4_inputs.py:428-476, called at :335) turns the composer's cues
  (`opportunity_engine/domain/scenes.py`, `SceneComposer` :175) into `GraphicKind.SCENE` orders. A cue that needs a picture
  the run does not have is skipped (:454-456).
- Not applied: footage suggestions, edit moves, sound, the screen plan. `docs/opportunity-engine/final-report.md:28` says the
  same ("Footage, edit moves and the screen plan are still not applied") and that no finished video exists from this path
  (Resolve render failed). The code agrees with the doc.

**What the suggestion mapping contains (SAW, `opportunity_engine/application/suggestions.py`)**

- `chart/counter` with the fixed title "Warenkorb" and a running total (:111). That is the shopping-cart counter of the
  earlier Lidl project, not a "new counter 0-5".
- `rank_card` from a block number (:113), `url_card` (:115), `deadline_chip` (:119), `price_tag` with the fixed label "NUR"
  (:160), `callout` for a spoken number with the fact's attribute as label (:163).

**What the scene composer contains (SAW, `opportunity_engine/domain/scenes.py`)**

Parts: url, date, redaction, stamp, cart_total, lineup, matrix, scatter, leaderboard, spectrum, question, waterfall,
example_sum, two_lane, clock, toast, source, stat_number (:700-1338). Two of them sound like the ALDI needs, but:

- `_stamp` (:814-833) fires only on the regex `maximal\s+(\w+)\s+(Stück|Batterien|Artikel)` together with `pro\s+(\w+)` and
  prints "MAX. n PRO x". It is the Lidl purchase-limit stamp. It cannot print NEU?, ÄHNLICH, SCHON DA or UMBENANNT.
- `_source` (:1320-1336) fires only on the literal phrases "direkt von Lidl", "laut Lidl", "von Lidl bekommen" and prints
  "Infos direkt von Lidl". It is not a source credit for a third-party picture.

**For the ALDI script (THINK, from the code above)**

| Script's core device | Graphic kind that exists | Verdict |
| --- | --- | --- |
| Neu-Zähler "WIRKLICH NEU: 0 VON 5", updated after each product | `chart/counter` (one value, title fixed) | No. No persistent counter with state across scenes, no trigger tied to a verdict. |
| Four stamps (NEU?, ÄHNLICH, SCHON DA, UMBENANNT + "SEHR WAHRSCHEINLICH") | scene part `stamp`, Lidl-rule only | No. The verdict per product is in the facts table column "Vorbild und Stempel (Beleg)"; nothing reads it as a verdict. |
| Evidence sheet (label left, model right, data rows converge, differences red) | `comparison`, `comparison_matrix`, scene part `matrix`/`two_lane` | Partly. A two-product comparison kind exists, but no code pairs "Power Circus" with "Starboy" (the pairing lives in one table cell and in the asset table, both unread). |
| Ruler gag on "80m Brenndauer" | none | No. |
| Magnifier on the label | none (`arrow`, `highlight_panel` exist; need a region on a still) | No. |
| Source credit on third-party pictures | none | No. |
| Rank card "NEUHEIT 1/5", data card | `rank_card` intro + `spec_card` showcase (legacy `card_orders`) | Yes, with errors (see Q5, L3-006). |
| Timeline "Vitrine -> Prospekt -> Verkauf" | `timeline` kind exists; nothing orders it | No order. |

So even with `--opportunities` on, the three devices the owner calls the heart of the video (counter, stamps, evidence
sheet) have no producer. The engine as built is fitted to the previous benchmark (literal "Lidl", "Warenkorb", "NUR BIS",
"maximal ... pro"). `docs/opportunity-engine/gap_report.md` lists missing parts in general; it does not name this fitting.

Could not verify: whether v0 ran with `--opportunities` (24 graphics planned, v0 report `graphics`), and what the engine's
number ledger would mark verified on this script.

### Q5. B-roll and cover: how clips and stills get over speech

**Three separate mechanisms (SAW)**

1. `broll_intelligence` (Layer 3 module): searches VIDEO shots of the library that have a shot index
   (`application/pool.py:1-11`: "every usable video of the library, as shot facts"), judges evidence by read text, objects,
   names/tags, then description, then embedding similarity (`domain/match.py:1-21`; thresholds "are design choices, not
   calibrated values"). Stills are not in the pool. In v0: `searched_assets 17, recommendations 0, covered 0, gaps 0`
   (v0 report, task `broll`, 90.8 s). `video_analysis` was not run (v0 log: `video_analysis skipped_disabled`), so no clip
   had shot facts. The module contributed nothing and reported no gap.
2. Automatic brief cover (`media_pipeline/domain/auto_brief.py:765-875`): candidates are video files that do not "speak" and
   sit in an archive/screen folder or are a camera file with fewer than 5 spoken words (:768-779). A clip goes over the
   sentence that says words of its FILE NAME:
   - name -> letter runs of 3+ letters, minus a stop list (`_STOP` :204-207), minus words common to a third of all files,
     minus brand-logo words (:299-311, :768);
   - word match `_hit` (:226-235): equal, or a shared prefix of 5+ letters covering all but 2 letters of the shorter word;
   - aliases: a fixed table of 4 entries (`wecker`, `ansturm`, `handy`, `letztes`, :211-218; marked `shortcut:` in the code);
   - with 1-2 name words ONE hit is enough, with 3+ two hits (:815); the best line is "most hits, then earliest" (:823);
   - length: 4 s cap for clips (`_CLIP_SECONDS` :220), 20 s for screen recordings; two clips on the same sentence split it.
3. Owner's `cover:` entries in the config (`run_pipeline.py:1054-1088`): exact phrase -> footage file. Reliable, manual.

Stills: a still is never a cover shot. It reaches the picture only as a graphic: a product card (packshot folder + a fact
row), a product sticker (packshot named in speech), or a sticker "gallery" when 2+ archive stills share a file-name stem
(`_galleries` :649-727). A single archive still has no path into the video. Movement of a still is whatever the graphic
skin animates; no Ken Burns / parallax shot is ordered from the editorial side.

**Confirmed precision failures in v0 (v0 log:396-415, `auto_brief.json`)**

- `effekt_hyperion.mp4 over GX011992.MP4 419.9-420.7s` and `effekt_prisma_weco-2015.mp4 over GX011992.MP4 420.7-421.5s`:
  two different products on ONE sentence, 0.8 s each. Per v0 log:358 GX01 holds S01-S05, S07, S09; Hyperion is S10 and
  Prisma S08. Mechanism (THINK, from :299-303, :226-235, :815-823): the name word "effekt" is not filtered (13 of ~108
  files, below the one-third rule), it prefix-matches any spoken "Effekt...", "Effektladung", "Effekthöhe"; one hit is
  enough; ties go to the earliest line. The clips sit where the word "Effekt" is first said, not where the product is.
- `effekt_golden-phoenix_aldi-2026.mp4 ... 204.7-205.2s` and `..._weco-2019.mp4 ... 205.2-205.7s`: 0.5 s each. A
  half-second cover is a flash frame, not a shot. No minimum cover length exists in `_cover` (:860 only drops `<= 0`).
- Gallery `vorbild_weco-golden-phoenix_shop-produktbild (2 pictures)` over "Moin Leute und damit herzlich willkommen beim":
  the Golden Phoenix shop pictures are shown over the greeting. Mechanism: a gallery goes to the FIRST line that hits ANY
  one word of the stem (:664), here presumably "shop" or "vorbild".
- Galleries of 8 brochure pages each (`prospekt-nord-2526_seite`, `prospekt-sued-2526_seite`) at min(5 s, 3 + 0.4 x 8) = 5 s
  (:685), i.e. about 0.6 s per full page. The script's rule is "Prospektseiten nur als kurze Ausschnitte"; nothing crops.
- `deadline_chip over 'Verkauft wird dieses' [the date 31.12. is said with 'vom 29 bis']`: the rule "a day+month with 'bis'
  in the three words before it" (:571-573) labels it "NUR BIS 31.12." The sentence is the sale period ("voraussichtlich vom
  29. bis 31. Dezember"). The chip states a deadline the script does not state and drops "voraussichtlich".
- Unused and silent: the label close-up `etikett_plasma-pulse_80m-brenndauer.png` (the cold-open picture), all 7 `vitrine_*`
  photos, 3 news screenshots, all `vorjahr_*` and single `vorbild_*` stills. They are single stills with no series stem, so
  no rule can place them, and `unused` lists only video candidates (:874), so the run does not even say they were left out.
  `auto_brief.json` has no entry for any of them.
- `effekt_colour-beast_aldi-2026` and `effekt_night-hawk`: "no sentence names it" (v0 log:414-415), although Colour Beast is
  the climax scene. THINK: the recognizer wrote the name differently ("Color Beast", "Kala Biest"); exact/prefix match fails.

**Product cards (`layer4_inputs.py:640-728`, legacy path, always on with a packshot folder)**

- Placement: where the exact product name is first said in the edit (:652-662). Exact word match on the recognizer's
  spelling; a misheard name means no card.
- Label: `BATTERIE {n/m}` when a table cell looks like "1/5" (`_RANK` :637, :666), else `NR. {index+1}` where the index is
  the ALPHABETICAL position of the picture file (:651, :665). v0 log:393 lists 16 cards in alphabetical order, so Camelot
  would be "NR. 1", Double Power "NR. 3", Hornito "NR. 6". "BATTERIE" is a fixed word; Colour Beast is a fountain combination.
- Price: only a table column whose name starts with "preis" (:671); otherwise the spoken price of that product (:675-677).
  The ALDI table has "Vorjahrespreis (gerundet)", so a card can take the spoken LAST-YEAR price ("rund 20 Euro") as the
  product's price. The script says: no prices exist for 2026/27.
- Data rows: only cells of 12 characters or fewer after removing "ca." (:701-703). "ca. 80 s (Etikett druckt „80m")" is
  dropped, so the Plasma Pulse card loses the burn time the whole gag is about; "offen" passes and is shown as a value.

### Q4. Pacing and cut rhythm

**What decides cuts (SAW)**

- Cuts come from the edit plan: one piece per kept sentence run, cut at removed speech and at trimmed pauses. Profile
  `creator_ranking` (`editing_intelligence/domain/profile.py:256-273`): `pause_max 0.3`, `pause_keep 0.12`, `lead_in 0.08`,
  `tail_out 0.15`, `cut_threshold 0.6`, `cover_appetite 0.8`, `static_seconds 2.5`, `max_cover_seconds 3.0`,
  `emphasis_reframe True`, `effects_per_minute 12`. Its description promises "a cut or punch-in every 1.5-3 s".
- `static_seconds` is a limit for asking for cover on a static stretch (`domain/coverage.py:323`), not a cut rule.
  `effects_per_minute` is a BUDGET for emphasis effects (`domain/effects.py:102`), not a target.
- `pacing_intelligence` produces recommendations (v0: profile `top_10_ranking`, 273 recommendations). The editing module's
  own text: "Baseline pacing notes ... Not a pacing engine ... rhythm is reported, never imposed"
  (`editing_intelligence/domain/pacing.py:1-8`). I found no code that turns a pacing recommendation into a cut.
- Punch-ins: for format `ranking` the automatic brief sets `vfx_overrides: punch_in.apply = never`
  (`media_pipeline/domain/auto_brief.py:160-166`, "camera moves replace punch-ins"); v0 log:413 shows it applied.
- No code computes "cut events per minute". `grep per_minute|cuts_per|cut_rate` finds only emoji, word and effect budgets.
  No run report states the edit's duration or its cut rate (v0 `report.json` has neither).

**Why earlier runs had about 5 cuts/min against 10-14 (THINK, from the above)**

1. The only cut source is speech editing. A fluent 10 s sentence is one piece; nothing splits it. Cuts/min therefore equals
   pauses and removals per minute, which depends on the speaker, not on the target.
2. The second source of "events" the owner counts (punch-in 105-115 % on emphasis) is switched off by the format default,
   and the replacement ("camera moves") is a VFX treatment, counted nowhere against a target.
3. Cover shots are the third source. In v0 there are 7 covers (4 s cap, several under 1 s) and 0 B-roll recommendations
   for the whole video.
4. There is no controller: no measured rate, no target value in any profile, no gate that fails a slow minute.

v0 numbers: 244 picture clips, 212 cut boundaries, 5 transition events, 219 VFX treatments, 25 overlays. The duration is
not in the report, so the rate cannot be computed here. If the cut is near the 32-minute take minus retakes (likely, see
L3-002), 212 cuts is about 7 per minute; if it were 9 minutes it would be 23. This must be read off the render.

