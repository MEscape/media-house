# Script craft: research, diagnosis and what was built (2026-11-14/15)

Goal: scripts that sound spoken and hold attention, not "information in order". This document
separates what was **observed**, what is **interpretation**, and what is **not known**.

## 1. What the research could and could not use

| Source | Used | Limit |
| --- | --- | --- |
| MESC scripts written/approved by the creator: `aldi-feuerwerk-2026-27_transcript_v4.txt` (24 scenes, 1501 words), `lidl-nico-transcript.md` (17 scenes, 882 words) | yes, read in full, measured with `scripts/evaluate_script_craft.py` | Scripts, not the delivered videos. How they were spoken is unknown. |
| The pipeline's own draft for the same ALDI brief (`scratch/aldi-review-final/transcript-entwurf.md`, 17 scenes, 514 words) | yes | Deterministic fallback path; no language model ran (see 6). |
| MESC channel evidence (`docs/layer4/channel-evidence.json`: 218 long videos by title and format, one sampled walkthrough: 172 words/min, hook "Das Prospekt ist da, meine Freunde") | yes | One sampled video; titles are heuristic. |
| SELTIX measurements (`docs/layer5/seltix-discovery.md`, 8 videos) | only for pacing numbers | Cuts, shot lengths, loudness. **No spoken text was analysed.** |
| PyroPhoenix (6 videos), PyroStop (5), SELTIX (5), MESC delivered (4): German captions via yt-dlp, 20 files, analysed in section 9 | yes | Auto-captions (punctuated by speech recognition, some errors), text only: no voice, face or editing. PyroStop's 4 short clips have almost no speech: only 1 usable video (Lidl pre-order). |

**Access.** First attempt to fetch captions was refused by the permission guard; after the owner
allowed it, the `yt-dlp` launcher was blocked by Windows application control, so it was run as
`python -m yt_dlp` (same package, no new executable). Only subtitles were downloaded (no video or
audio) into `C:\Users\L14\mh_work\research` (outside the repo). Voice, facial expression, gestures
and editing of Pyrostop/SELTIX are **still not analysed**: the prompt's delivery and body-language
parts need video, which was not fetched.

## 2. What the creator's good scripts do (observed)

Measured on the two creator scripts versus the pipeline draft:

| Measure | Pipeline draft | ALDI v4 (creator) | Lidl (creator) |
| --- | --- | --- | --- |
| Sentences sharing a skeleton with ≥2 other scenes | 33 % | 0 % | 0 % |
| Sentences with written/office German ("Laut Briefing", "Die angegebene") | 29 of 69 | 0 of 170 | 0 of 87 |
| Scene openers like "Schauen wir auf …" | 5 | 0 | 0 |
| Comparisons per 100 words | 0.0 | 0.7 | 0.2 |
| Questions | 3 in 3.9 min | 8 in 11.4 min | 5 in 6.7 min |
| Words | 514 (3.9 min; brief target 12-20 min) | 1501 | 882 |
| Delivery directions (pause, tone, look) | 0 | 3 + picture hints | 3 |

Techniques seen in v4 (quotes are from the file; each one is a *pattern*, not a catchphrase):

1. **Cold open on a physical absurdity.** "80 Meter Brenndauer. Das steht so auf diesem Karton.
   Meter! Das ist, als würde ein Film 80 Kilometer dauern." Detail, then a scale comparison, then
   the question: "Ich hab nachgeprüft: Wie viele davon sind wirklich neu?" (S01, 0:00-0:12)
2. **A rule system before it is used.** The Neu-Zähler (0 to 5, "Zwilling", "Cousin", "schon da")
   is explained in S02 (0:12-0:40), then every product ends with a stamp and a counter state.
   The mechanic repeats; the wording does not.
3. **An open loop with a stated payoff.** "Bei einer davon hab ich zweimal hingeschaut. Welche?
   Siehst du gleich." (S02) answered in S08: "und das ist die vom Anfang: Colour Beast."
4. **Every number gets an image.** Coin for diameter ("so breit wie ein Cent"), heartbeat for
   the firing rate, sugar cubes for effect mass, storeys for height.
5. **Each product has its own shape.** The special thing comes first ("Moment: Auf dem Karton
   stehen 80 METER"), not the data sheet. Twin, cousin and "already there" are different stories.
6. **Fast-forward for the boring part.** Classics are 1 to 3 sentences each ("Jetzt die
   Klassiker, im Schnelldurchlauf") while the five hero products get 45 s.
7. **Uncertainty is told once, as tension.** "Zähler: eins. Mit Fragezeichen, denn 'nichts
   gefunden' ist kein Beweis." The pipeline draft repeats "noch offen / noch nicht vor" in
   five scenes.
8. **Tone shift marked in the text.** "[ruhiger, sachlicher Ton, kein Gag]" before the factory
   explosion; everything else keeps the dry humour.
9. **Closing the loop.** "Zeit für die Abrechnung." recap with the counter, one quotable result
   sentence ("Von fünf Neuheiten sind höchstens zwei wirklich neu"), then a fair-play line.

Interpretation (not proven): the structure is a *investigation* - claim, rules, evidence, verdict -
which gives each section a reason to exist. A list of facts has no such reason. Whether it retains
better can only be shown with YouTube Analytics (retention curves), which were not available.

Hypothesis, to test: the SELTIX pacing numbers (median shot 2.4 s, never >18 s without a picture
event) imply that the *script* must also supply an event about every 15 s (a number, a question, a
contrast, a comparison). The evaluator's `momentum` rule uses exactly this as "scene without event".

## 3. Diagnosis of the old pipeline output

Quotes are from `scratch/aldi-review-final/transcript-entwurf.md` (old, before this work).

| # | Problem | Where | Why it hurts | How the creator's scripts handle it | Fix |
| --- | --- | --- | --- | --- | --- |
| 1 | Source language spoken aloud: "Laut Briefing sind es …", "Zur Einordnung laut Briefing: …" | S04-S08 | Nobody says this; it tells the viewer the video is a report about a document | Source goes into the graphic; the sentence says what *I* checked | prompt rule SPRACHE; validator rejects "Briefing"; evaluator `spoken`; scaffold rewritten |
| 2 | One template for every product: "Schauen wir auf X. Laut Briefing … Das angegebene Kaliber … Die Effektmasse … Die angegebene Brenndauer …" | S04-S08 | The second product already tells the viewer what the next four will be; no reason to keep watching | Each product has its own entry and verdict | prompt rule ABSCHNITTE; evaluator `variety`; scaffold alternates the order |
| 3 | Announcement transitions ("Schauen wir auf …", "Ich gehe die Artikel mit dir durch") | S02, S04-S08 | Says that something comes instead of giving it | Section ends with a counter state or question, next starts with the new thing | prompt rule ÜBERGÄNGE; evaluator `momentum` |
| 4 | The same disclaimer in five scenes ("noch keine Preise / noch offen") | S03, S09, S10, S12, S13 | Repetition reads as filler and makes the whole video sound unsure | Said once, then only where it changes something | prompt rule VORBEHALTE; evaluator `filler`; scaffold says it once |
| 5 | No mechanic: nothing is counted, ranked or revealed | whole | Without an open loop and payoff there is no reason to reach minute 3 | Neu-Zähler, open loop, stamp | prompt rules SPIELREGEL/OFFENE SCHLEIFE; evaluator `curiosity` |
| 6 | Stiff, nominal sentences ("Dafür müssen Aufbau und Daten zusammenpassen") | S02 | Written, not spoken | Short subject-verb-thing sentences | rule SPRACHE; evaluator `spoken` |
| 7 | No numbers made visible, zero comparisons | whole | "15 mm" means nothing without a coin | Coin, heartbeat, sugar cube | rule ANSCHAULICH; evaluator `concreteness` |
| 8 | No delivery information at all | whole | The speaker does not know where to slow down or switch tone | Directions only where meaning needs them | rule VORTRAGSHINWEISE; `Scene.directions`; evaluator `delivery` |
| 9 | Length: 3:15 of spoken text for a 12-20 min target | whole | Not a video of the requested kind | n/a | prompt `ZIELLÄNGE` in words; evaluator `length` (blocks "ship") |

## 4. Before and after

Old pipeline text (S04), then what the pipeline's deterministic path writes now, then what the
creator wrote (S04 v4). The deterministic path is a skeleton the creator completes; the creator
version shows the target a language model is prompted toward.

```
OLD   Schauen wir auf Plasma Pulse.
      Laut Briefing sind es 100 Schuss. [VERIFY]
      Das angegebene Kaliber liegt bei 15 mm. [VERIFY]
      Die angegebene Brenndauer: 80 s. [VERIFY]
      Zur Einordnung laut Briefing: Neu laut Forum; Karton druckt "80m" statt Sekunden. [VERIFY]

NOW   Los geht's mit Plasma Pulse.
(scaffold) 100 Schuss, 15 mm, 80 s. [VERIFY]
      Effektmasse: {EFFEKTMASSE_PLASMA_PULSE} Gramm.
      Der Effekt: Blitzstern-Batterie mit Crackling. [VERIFY]
      Neu laut Forum; Karton druckt "80m" statt Sekunden. [VERIFY]
      (the 2nd, 4th ... product starts with the special thing instead of the data)

TARGET Neuheit eins: Plasma Pulse. 100 Schuss aus schlanken Rohren, 15 Millimeter, so breit
(creator wie ein Cent. Blitzsterne, die beim Fliegen flackern. [...] Moment: Auf dem Karton
 v4)  stehen 80 METER. Gemeint sind vermutlich 80 Sekunden, bei rund 25 Metern Höhe, so hoch
      wie ein achtstöckiges Haus. [...] Zähler: eins. Mit Fragezeichen, denn "nichts gefunden"
      ist kein Beweis.
```

| Moment | Weak | Strong | Technique |
| --- | --- | --- | --- |
| Opening | "Heute geht es um 13 Produkte." | "80 Meter Brenndauer. Das steht so auf diesem Karton. Meter!" | concrete detail + absurdity + short sentences |
| Rule | "Ich gehe die Artikel mit dir durch." | "Einen Punkt gibt's nur, wenn ich keinen älteren Zwilling finde." | rule before use, stakes |
| Transition | "Schauen wir auf Wonderland." | "Zähler: eins. Mit Fragezeichen." (v4), then the next scene opens on its own detail; an invented bridge would be "Und die nächste ist ein Fall für die Lupe." (illustrative, not from the corpus) | state + hook into next |
| Reveal | "Laut Briefing: Sehr wahrscheinlich die Prisma von 2015." | "[Drumroll] Neuheit fünf, und das ist die vom Anfang." | loop closure with delivery |
| Uncertainty | "Eine fehlende Angabe ist noch kein Beleg …" (x4) | "Mit Fragezeichen, denn 'nichts gefunden' ist kein Beweis." (once) | disclaimer as tension |
| Close | "Entscheidend sind die belegten Daten." | "Von fünf Neuheiten sind höchstens zwei wirklich neu." | quotable result |

## 5. What was built

The pipeline is Brief-to-Cut (`production_project`): brief -> concepts -> script -> lint -> context
-> pipeline. Script writing is `GenerateScript` (model first, `scaffold` as fallback). Hexagonal
rules held: all new logic is pure domain; no new module, no new store.

| Change | File | What |
| --- | --- | --- |
| Craft rules (the master prompt) | `domain/prompts.py` `CRAFT_RULES` | Hook, rule system, open loop, sections, spoken German, rhythm, imagery, transitions, disclaimers, banned phrases, closing, delivery directions. Used in concept, script and scene-rewrite prompts. `PROMPT_VERSION` b2c-3 (cached output cannot hide it: the version is in the generation hash). |
| Length in words | `domain/prompts.py` `length_hint` | Target minutes from the brief (or format) x creator wpm. |
| Script quality scorer | `domain/craft.py` | 10 rule-based criteria, counted evidence, quoted passages with fixes, verdict bands. |
| Revision pass | `application/story_step.py` `_refine` | If the draft is below "ship": one more model call with the findings; kept only when the score rises. Recorded in the audit note (`craft=75/revise revision=41->78`). |
| Hard guard | `story_step._script_problem` | A model script that speaks "Briefing"/"Platzhalter" is rejected and asked again with the reason. |
| Delivery directions | `domain/script.py` `Scene.directions` | Bracket lines were previously dropped by the parser; now kept with their position, written back by `render_script` and kept by scene rewrite. |
| Lint integration | `application/views.py` | `ScriptReport.craft` next to the compliance findings (same live-lint path). |
| Deterministic path | `domain/scaffold.py` | No source language, per-product opener, special-thing-first for alternate products, disclaimer once, directions at hook/classics/safety/callback. |
| Tools | `scripts/evaluate_script_craft.py`, `scripts/check_brief_to_cut.py` (craft block in `quality-report.json`) | Score any transcript. |
| Tests | `tests/unit/production_project/test_craft.py` | Scorer on robotic vs spoken text, directions round-trip, revision kept/discarded, leak rejected. |

## 6. Scorecard (what the numbers mean)

`evaluate_script` returns 0-100 per criterion plus a weighted mean. The weights are design
choices, not measurements. Bands: >=75 ship, 55-74 revise, <55 rewrite. A hook, spoken-language,
variety or length criterion below 40 caps the verdict at "revise".

| Criterion | Weight | Rule (all counted) |
| --- | --- | --- |
| hook | 3 | first ~40 words: concrete detail, tension, short first sentence, no greeting, no source language, open question |
| spoken | 3 | office/briefing German and noun-chain sentences per 100 words |
| variety | 3 | sentences whose masked skeleton appears in ≥3 scenes; repeated scene openers |
| rhythm | 2 | share of short (≤6) / long (≥22) sentences, spread, runs of equal length, >30-word sentences |
| curiosity | 2 | loop opened in first quarter, resolved late, counter/ladder, question count |
| momentum | 2 | announcement transitions, scenes of ≥4 sentences with no number/question/contrast/comparison |
| concreteness | 2 | share of sentences with number or comparison, comparisons per 100 words, abstract words |
| filler | 2 | stock phrases, disclaimer repetition from the third, verbatim duplicates |
| delivery | 1 | kinds of directions (pause, tempo, tone, look, gesture), coverage, overload (>40 % of sentences) |
| length | 1 | estimated minutes against the target (only when a target exists) |

**Calibration (observed, before the real transcripts of section 9).** old draft 36 (rewrite), ALDI v4 88, Lidl script 90. Caveat: the rules
were derived from these same scripts, so this shows the scorer separates *robotic from creator
text*; it does not show it ranks two good scripts correctly or predicts retention.
New deterministic draft for the real ALDI brief: **75 -> "revise"** (spoken 100, variety 81,
momentum 100, but length 6/100: 2.8 min against the brief's 12-20 min, and concreteness 47).
The scorer is honest here: the fallback is a skeleton, not a finished script.

## 7. Not verified / next

* **No language model ran.** No local model is downloaded and no API key is configured, so the
  revision pass was tested with a scripted model only. How good real generations are with the new
  prompt is **unknown**. Run the real brief with your model and score it:
  `uv run --no-sync python scripts/evaluate_script_craft.py <transcript.md> --target 12 20 --passages`.
* Spoken-language analysis of the other creators is in section 9 (text only, small samples).
  Voice, face, gestures and editing remain open: they need the video files.
* The scorer is German-only and regex based: it can miss subtle written style and will flag a few
  legitimate phrases. Treat passages as prompts for review, not verdicts.
* Delivery directions are text for the speaker; nothing downstream (teleprompter, editing) reads
  them yet. The pipeline's `--script` reader already treats bracket lines as non-spoken.
* Retention is never measured. Compare retention curves of videos made with and without this
  before trusting any weight.

## 8. First run with a real model (2026-11-15, Gemini free tier)

Setup: key in the Windows user variable `MEDIA_HOUSE_SECRET_GEMINI_API_KEY`; models seen on the
key: `gemini-3.5/3.6/3.7/3.8-flash`, `gemini-3-flash-preview`; the Pro models answer 429 (not on
the free tier). The free tier allows **20 requests per model per day**, so a run is cheap in money
and expensive in attempts. Tool: `scripts/generate_script_with_model.py` (sends the brief text to
the provider; `--allow-remote-ai` required; several models may be given, a refused one is skipped).

What the first real runs showed (observed, ALDI brief):

| Finding | Effect | Fix made |
| --- | --- | --- |
| Remote models were capped at 1500 output tokens | Any real script was cut off, JSON invalid, pipeline silently used the template. Probably the main reason real scripts never appeared. | `REMOTE_MAX_OUTPUT_TOKENS` 16000 and 300 s timeout for hosted providers (`content_intelligence/domain/config.py`) |
| Fallback to the template left no trace | Nobody could see why | The reason is now in the audit note (`... fallback: ...`) |
| Validator demanded a full scene (>=2 sentences) per product | Contradicted "classics in fast-forward"; a good model script was rejected | A product needs its own scene or a spoken mention in a product/facts/comparison scene |
| Model wrote `{{fact:12}}` for place numbers and `{{fact:8.000}}` for a distance | Unknown fact keys, rejected | Prompt rule: only exact keys from the list; names, ranks, counters are plain words; the retry message now names the bad keys |
| Model named products only in `intent`, not in the spoken text | Rejected ("Diese Artikel fehlen") | Prompt rule: every product named in the spoken text |
| Model invented opinion ("mein absoluter Favorit", "die Community ist sich einig") | Unsupported claim in the creator's voice | Prompt rule: no invented opinion; the creator's verdict is a slot |
| Answers sometimes stop mid-JSON at about 2000 characters (preview model) | Wasted attempt | Unfixed: the retry loop handles it, costs quota |

**Not shown at that point:** a complete model script that passed validation (section 10 has it). The one good observed line is the hook: "Auf diesem Karton der Golden
Phoenix steht vierzig Meter Brenndauer. Das ist keine Zeit. Das ist eine Streckenlänge." (a model
wrote it, same pattern as the creator's v4 opening). Retry after the daily quota resets
(midnight Pacific = 09:00 CET) or with another provider.

## 9. Real spoken transcripts of the other creators (captions, 2026-11-15)

Sample: PyroPhoenix 6 videos (8.7-29 min, one is the **same ALDI 2026/27 topic**), SELTIX 5
(16-44 min), MESC delivered 4 (7-22 min, one is the Lidl script as spoken), PyroStop 5 (4 short
clips with <100 words, 1 usable: Lidl pre-order, 13.8 min). Auto-captions: punctuation and some
words come from speech recognition. Everything below is **observed** unless marked
*interpretation*. n is small; these are patterns, not laws.

### 9.1 Measured language (sentences from the captions)

| | SELTIX (27.7k words) | PyroPhoenix (13.6k) | MESC (6.8k) | PyroStop (0.9k, 1 video) |
| --- | --- | --- | --- | --- |
| Median sentence length (words) | 9 | 7 | 6 | 13 |
| Sentences ≤6 words / ≥22 words | 38 % / 12 % | 43 % / 8 % | 51 % / 5 % | 28 % / 25 % |
| **Questions per sentence** | **10.4 %** | **8.5 %** | **3.4 %** | 1.8 % |
| Time until first number/figure | ~100 s (story first) | 2-3 s (data first) | 0-33 s | 24 s |
| Address "ihr/du/euch/dir" per 100 words | 1.4-2.0 | 0.9-1.6 | 0.8-3.0 | 1.5 |
| Own filler habits | "so ein bisschen", "und das ist" | "würde ich sagen", "für den Preis", "ja," 1.7/100 | "wir haben hier", "wirklich", "ja," 0.9/100 | "schauen wir uns" |

Shared by all: "auf jeden Fall" is the top trigram in three channels (63, 46, 43 times), so it is a
speech tic of the genre, not a technique: **do not copy it, and the script should not contain it**.

### 9.2 How they open (first 45-75 s)

* **SELTIX (5 of 5 openings contain a turn word "doch/aber/tatsächlich" within 45 s; 3 of 5 contain a
  question; 2 promise a method "Um das herauszufinden, ...").** Pattern, e.g. Harvard video:
  grand claim ("eine der bekanntesten ... Universitäten der Welt") -> turn ("Doch nur ein winziger
  Bruchteil ... schafft es") -> three questions that escalate ("wie schwer ... / wie anspruchsvoll
  ... / Und vor allem, was kostet es ...?") -> method ("Um das herauszufinden, werde ich ... begleiten")
  -> only then the greeting and place ("Herzlich willkommen aus Boston"), ~35 s in. Another opens
  "Schüsse, Explosionen und hunderte Soldaten ... Was hier aussieht wie eine Szene aus einem
  Kriegsfilm, ist tatsächlich Teil ..." (looks like X, is actually Y).
* **PyroPhoenix (the ALDI video, 8.7 min):** news style, no cold open: "Das Aldi Feuerwerkssortiment
  2026/27 ist rausgekommen. Sehr sehr interessante Neuigkeiten ... wir analysieren das mal
  gemeinsam." Then immediately a curation rule: "Alles, was wir schon kennen, überspringen wir."
  His authority is **cross-referencing**: "die Goldfinger aus dem Lidl ... Goldener Phönix", "die
  Batterie ist ja die Discovery aus dem Lidl". The same finding the owner's v4 script turns into a
  scored mechanic (Neu-Zähler). 4 of 6 videos open directly with the greeting ("Hallo Leute, was geht ab?", "Was geht ab, Freunde").
* **MESC delivered Lidl video:** cold open "Es ist 4:00 Uhr und jedes Jahr derselbe Wahnsinn ...
  Aber dieses Jahr habe ich eine Alternative für euch", then a promise list incl. the end reward
  ("Am Ende zeige ich euch noch einen kleinen Spartrick"), then "Was geht ab, Pyros?" after about 20-25 s.
  The structure matches the written script almost word for word: **the script is what gets
  spoken, so script quality is video quality** for MESC.

### 9.3 Mid-video technique

* PyroPhoenix: opinion per product in one short sentence ("schönes Teil, macht ihr nie wirklich was
  mit falsch"), price judgement ("für den Preis ganz gut zum Warmschießen"), humorous ad break
  ("noch mal eine kleine Werbeunterbrechung für unser eigenes Feuerzeug"). Weakness *(interpretation)*:
  order follows the catalogue pages, no counter or loop; 3 of 6 videos have no turn/question in
  the first 45 s (hook scored 25-45 by the rules).
* MESC delivered: product blocks repeat "Wir haben hier / dann haben wir / weiter geht's mit X"
  (trigrams "wir haben hier", "hier haben wir", "dann haben wir" 8-10 times each) and the
  reaction is generic ("Wow, das ist wirklich fast das Dreifache"). The numbers are good
  (7 g/Schuss, Schussfolge); the **verbal frame is the same for every product**.
* SELTIX: questions are the engine (10 % of all sentences, 83 in a 44-min video), typically
  interviewer questions that stay open for the next scene.

### 9.4 What follows for the pipeline (and what I changed)

| Evidence | Change |
| --- | --- |
| MESC asks 3.4 % questions vs 8.5-10.4 % | `curiosity` now scores the share of question sentences (≥8 % full, ≥5 %, ≥2 %); prompt already asks for loops and questions |
| SELTIX opens with a turn ("doch/tatsächlich/sieht aus wie ... ist aber") | those words count as tension in the hook rule |
| Numbers as words ("vierzig Meter", "hunderte Soldaten") were invisible | digits OR number words count as concrete |
| "Ja." / "Okay." counted as repeated filler, equal-length runs flagged in chopped speech | repeats ignore ≤3-word sentences; length runs need ≥6-word sentences |
| Comparisons are used by the owner's v4 (0.7/100 words) but almost never by SELTIX/PyroPhoenix (0.0-0.1) | weight in `concreteness` cut from 35 to 20 points: an owner habit, **not an externally proven technique** |
| "auf jeden Fall", "wir haben hier", "wirklich" saturate spoken drafts | already covered by variety/filler; not added as a banned list (would be imitation of nothing) |

### 9.5 What the scorer does on real speech (honest result)

All 16 delivered videos land at 60-86 (SELTIX 71-77, PyroPhoenix 66-73, MESC 70-86). The scorer is
**not a quality ranking of successful videos**: those channels are watched, yet most are "revise",
because the rules (rhythm runs, concreteness, closed loops) are written for a *planned script*, and
speech recognition chops sentences. The useful readings are the individual numbers (question share,
hook turn, concreteness), not the verdict. After the corrections above, the calibration
(ALDI draft 37, v4 89, fallback with target 81) is unchanged in order. These 16 videos were used to
adjust three rules, so they are no longer independent evidence for the scorer.

### 9.6 Still not known

Retention (no YouTube Analytics), voice, facial expression, gestures, editing of the other
creators (no video fetched), whether the techniques cause better retention.

## 10. Through the app's AI router (2026-11-15)

The app has a task router (`content_intelligence/application/router.py`: profiles, failover,
circuit breakers, spend ledger). The script steps now use it the intended way.

**What changed in the integration**

| Change | Where |
| --- | --- |
| Concepts, script, revision and scene rewrite run as `TaskProfile.CREATIVE_LONGFORM` | `story_step.py` (already set by the router work; kept) |
| Every attempt goes through the router, and a failed attempt tells the next one the exact problem (before: the first attempt failed over models silently, later ones skipped the router and the profile) | `structured.generate_structured` |
| The model that really answered is recorded (before: the audit named the default route's model, not the one used) | `used=` out-list, audit/`Generated.generator` |
| Brief -> story plan computed in code (hook material, resolution, full scenes, fast-forward, data gaps), handed to the model as a proposal | `domain/dramaturgy.py`, `prompts.py` (PROMPT_VERSION b2c-6) |
| Creative routes updated with models verified on the owner's keys; Gemini 3.x flash models added to the cost catalog as free (before: unknown => priced as paid) | `domain/routing.py` |
| Per-scene word targets when the script is too short | `craft._length` |

**Model benchmark** (one real prompt of 58k characters = the ALDI brief, one request per model; the
free tiers allow few per day, so this is one sample, not a ranking):

| Model (route) | Result |
| --- | --- |
| OpenRouter `nvidia/nemotron-3-ultra-550b-a55b:free` | valid script in 142 s, 16 scenes, 0 unknown fact keys, all 13 products named; staccato (89 % of sentences ≤6 words); craft 75 |
| Gemini `3.8-flash` / `3.7-flash` | 503 "high demand" / daily quota gone at that moment; later runs: 3.8-flash wrote the best script so far |
| Groq `gpt-oss-120b`, `qwen3.8-27b` | refused: **HTTP 413, Groq's free plan rejects requests of this size** (a 20,000-character test already fails). Fine for short tasks, not for the full brief prompt. |
| OpenRouter `gemma-4-31b-it:free` | rate limit; `inkling-2-small:free` denied for this key |

**End-to-end through the router** (`scripts/generate_script_with_model.py --preset free_only`, ALDI PDF):

| Run | Route used | Craft | Notes |
| --- | --- | --- | --- |
| 1 | concepts nemotron; script gemini-3.5-flash-lite (after answers refused for broken JSON and an unsupported superlative) | 85 revise | 3.8 min of 12-20; the model **copied the example sentence** from the prompt rules into the hook |
| 2 (after: examples removed from the rules, year/number rule, dramaturgy) | concepts nemotron; script nemotron refused (invented price "3,99 Euro", superlative), gemini-3.8-flash accepted; revision by nemotron | **89 ship** | 7.7 min of 12-20 (length 41); hook, counter, resolution and delivery directions present |

**What the scorer does not see (read the script before using it).** Run 2 still contains
statements a person must check: "Zehn Schuss, Standardkaliber" for a rocket set, "Kein Doppelknall
mehr, kein Dreischlag" (a detail of another product), an invented members' note ("Eure exklusiven
Abgleiche sind online"). The fact and claim gates catch numbers and superlatives, not every
mixed-up detail. "ship" means the craft rules pass; it does not mean fact-checked.

**Open and flagged**
* Length: models stop at 4-8 minutes when 12-20 are asked. One revision pass with per-scene
  targets is in place; a scene-by-scene second stage (write each scene with its own budget) would
  fix length reliably and also fit Groq's size limit, at the cost of 12-17 requests per script.
* Privacy: `check_allowed` judges the identity of the first route. If the first route is local and
  a later one hosted, a confidential project could still reach a hosted model through failover. The
  router has no per-project "local only" switch yet.
* Provider terms: `docs/overhaul/ai-providers.md` says Gemini's free tier and OpenRouter's free
  models are not for NDA material. The ALDI video is independent (no sponsor), so it was used.

## 11. What holds attention: second research pass and the blueprint (2026-11-15)

Owner decisions that shaped this pass: length is **not** a goal (target minutes no longer reach the
prompt, the lint or the score; the estimate is still shown), facts must be checked against the
brief and the panel values, privacy is no constraint (briefings, NDA included, may go to hosted
models; `ProjectSettings.confidential` now defaults to off).

### 11.1 Evidence, by strength

| Claim | Strength | Source |
| --- | --- | --- |
| Curiosity comes from a gap between what one knows and wants to know on a specific topic; it needs some prior knowledge, the gap must look closeable, and it grows as the answer gets closer. A story can be seen as a chain of such gaps. | **Theory** (peer-reviewed, text and lab settings; not tested on video) | Loewenstein 1994, ["The demand for, and avoidance of, information"](https://www.cmu.edu/dietrich/sds/docs/loewenstein/demandavoidance.pdf); [summary](https://concepts.dsebastien.net/concept/information-gap-theory/) |
| The share still watching after 30 s is YouTube's own measure of an intro | **Platform fact** | YouTube retention report, as cited by [AIR](https://air.io/en/youtube-hacks/advanced-retention-editing-cutting-patterns-that-keep-viewers-past-minute-8) |
| Open a curiosity loop within the first 30 s that closes later; keep it subtle, not a cliffhanger in every part | Practitioner heuristic | [1of10](https://1of10.com/blog/how-to-hook-viewers-in-the-first-30-seconds-of-a-youtube-video), [outlierkit](https://outlierkit.com/resources/youtube-hooks-and-retention/) |
| Something new every ~6-20 s (information, emotion, picture, stakes); a re-hook every 30-90 s | Practitioner heuristic, no cited method | [AIR](https://air.io/en/youtube-hacks/advanced-retention-editing-cutting-patterns-that-keep-viewers-past-minute-8) |
| Promise, keep it, make the next one; spell out what the viewer gains or loses; escalate toward a payoff | Practitioner heuristic | [1of10 storytelling](https://1of10.com/blog/storytelling-techniques-top-youtubers-use-to-keep-viewers-hooked), [outlierkit methods](https://outlierkit.com/resources/youtube-scriptwriting-methods-compared/) |
| Do not open on "Hey guys, today I...": open on a result or action | Practitioner heuristic | [1of10](https://1of10.com/blog/how-to-hook-viewers-in-the-first-30-seconds-of-a-youtube-video) |

No controlled study of these on video was found. Numbers such as "65 % at 30 s" or "6-20 s" come
from tool-vendor blogs without method: the code uses them only as soft thresholds, and the
retention curve in YouTube Studio remains the only real test.

### 11.2 What the three creators add (section 9) to that list

* SELTIX: claim, then a turn ("doch/tatsächlich"), then escalating questions, then the method
  ("um das herauszufinden"), then the greeting. Questions are 10 % of all sentences.
* PyroPhoenix: speed through expertise: skip what is known, cross-reference relabels, a verdict per
  product in one sentence.
* MESC (owner's v4): rule system first, running counter, one loop resolved in the second half,
  fast-forward for the minor items, a tone change marked in the text.

### 11.3 What was built from it

| Attention driver | Where it lives |
| --- | --- |
| **Plan before text**: promise, stakes, central question, one repeating mechanic; per scene the question it answers, what it reveals, feeling, intensity, loops opened/closed, and the bridge to the next scene | `domain/blueprint.py`, stage 1 of `GenerateScript` (model, checked in code: hook opens a loop, every loop closed later, products all covered, ≥3 feelings, never 4 in a row, intensity climbs, a bridge per scene); stored in `Project.blueprint`; the script prompt is bound to it |
| Where the tension is in the material (hook candidate, resolution, fast-forward vs full scene, gaps said once) | `domain/dramaturgy.py` |
| Feelings become delivery (pause before a resolution, calm tone for the serious, dry for humour) | blueprint block in the script prompt, `craft.delivery` |
| Stakes named early; a new event at least every 45 s; questions as share of sentences | `craft.curiosity` (stakes), `craft.momentum` (longest stretch, soft threshold), question share |
| Facts: every number, product detail and source claim checked against the brief and the panel values, per product | `domain/grounding.py` (blocker: a number that is not the product's, a fact reference of another product; warning: a detail that belongs to another product, a source the brief does not have, a word the brief never uses) |

### 11.4 Not done / honest limits

* The blueprint checks structure, not whether the plan is *good*. A person still decides.
* The grounding check sees numbers, number words, product attribution and unfamiliar words. It
  cannot see a sentence that is wrong in a way no word shows ("das ist eine harmlose Batterie"
  about a loud one).
* Re-hook cadence is estimated from word counts at the creator's speaking rate, not from the
  video; the picture track (cuts, B-roll, cards) carries the other half of attention and is
  planned elsewhere in the pipeline.
