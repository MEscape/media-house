# Independent evaluation: Short B (v10) against Short A (v7), pyroteam-store

Files judged (read-only, nothing in the repo or in Resolve was touched, the pipeline was not run):

* A = `.../scratchpad/base/v7.mp4`, 1080x1920, 58.89 s, 29.97 fps.
* B = `.../scratchpad/v10/v10.mp4`, 1080x1920, 56.19 s, 29.97 fps.

How I looked: contact sheets every 1 s and 0.25-0.5 s over the whole of both files, full-resolution frames for the screen strip, plate, coupon badge and ending; MediaPipe BlazeFace on every 0.5 s frame of both files (the same detector the v7 baseline used); ffmpeg scene detection and loudness; a fresh faster-whisper large-v3 transcription of the audio of A and B (analysis only, not the production pipeline); the stored word transcripts of the four takes; and, for B, the stored timeline specification `timeline_specification.json` (asset `c8db79f58ef94b318675c159ebdc2e2b` in the media library). That specification is B's: its duration is 56.2173 s and its subtitle text equals the captions on the frames. It gives exact source ranges, cover and overlay times. Short timestamps below are seconds in the Short. "Src" = source take and seconds (whisper times of the long takes drift by up to about 5 s; see limits).

Note on the takes: the real durations are GX012002 532.5 s, GX012003 431.0 s, GX022002 532.5 s, GX032002 138.1 s (the brief listed them in another order).

## Summary (10 lines)

1. B is a modest, mostly cosmetic improvement over A, not a different Short: it is built from 14 source fragments (14 camera clips) of the same three takes (GX012002, GX022002, GX012003; GX032002 unused), 3.4 % of the 27 min of raw footage. The story problems of A are unchanged.
2. Better in B: hook captioned from 1.50 s (A: first caption at 3.5 s, hook uncaptioned); the sentence at the end is completed ("Ihr bekommt 5% Rabatt", 53.6-56.2 s) instead of cutting off at "spart ihr maximal"; the undefined "unsere finale Batterie plus diese Böller ... Guthabens" sentence is gone; the article counter now counts 20 -> 36 (9.0 s) instead of starting at 27; full-screen product plate time fell from 5.0 s (8.5 %) to about 2.4 s (4 %); graphics land on key words more often (36 at 9.0 s, ca. 490 at 13.3 s, "Super Böller 2" at 29.9 s, code at 48.1 s).
3. Not fixed: the hook question "Reichen 500 Euro?" is only implicitly answered at 15 s ("genau 487,02") with no reason for the number (the discount code is explained nowhere before it); there is still no finale, verdict or CTA; the best moments of the raw footage are all absent (section 1).
4. Worse or new in B: the screen recording is now a 6.9 s strip (29.3-36.2 s, 12 % of the Short, A: about 4.5 s, 8 %) over the speaker's eyes and mouth, with browser tab bar and Windows taskbar visible, text unreadable; the first 0.75 s of B show the speaker leaning into the frame, blurred, head cut at the top edge, then a hand wave across the face until 3.0 s.
5. New continuity error: 31.7-37.6 s reads "Super Böller 2 von Funke, mit einem Kaliber von 38 Millimetern, die kosten 18,95 Euro" and sounds as if the Superböller has a 38 mm calibre and costs 18,95 EUR; the Shellrockets are never named in speech (price per rocket at 39.5 s has no picture of rockets).
6. Wrong or partial product graphics remain: Asoka page over "Albert Alpha" (15.85-16.2 s), an "ALPHA" plate over "Aion" and "Eidos" (16.7-18.6 s), an "Asoka 4,50" chip over a price that belongs to four products (20.9-23.7 s).
7. Dead air of about 1.3-1.5 s remains (38.25-39.7 s, speaker reaches to the laptop, head at the right edge of the frame, "18,95 EURO" caption stuck on screen 36.4-40.1 s). A has the same (43.5-44.9 s).
8. Editing density is about the same: 26.7 measured visible changes per minute in B against 24.5 in A; longest stretch without a change 4.4 s in B (4.2-8.6 s) against 4.7 s in A.
9. Ending: no CTA, no "Favorit?" question, no Teil-2 line, no end card; the last frames show the speaker turning away (55.3-56.2 s); the channel's end-screen assets (`wolf_mascot`, `fire_plate`) are reported missing in the timeline specification.
10. Verdict: better in details, not clearly better as a Short. It would not be published as it is; the largest remaining causes are story selection (`editing_intelligence`, narrative excerpt) and the unchanged strip and plate layouts (`edit_plan_compiler`, `motion_graphics_engine`).

## 1. Content and recall

### What B says, mapped to sources (from the timeline specification, checked against the new ASR and the captions)

| Short time | Source | Words |
|---|---|---|
| 0.0-12.78 | GX012002 0.0-12.8 | (0-1.1 s no speech) Reichen 500 Euro für einen perfekten Silvesterabend, wir haben einen kompletten Warenkorb voll mit Artikeln. Wir haben über 36 Artikel, 29 verschiedene davon. |
| 12.78-15.85 | GX012002 229.6-232.6 | Wir landen bei ca. 490 Euro bzw. genau gesagt 487,02 Euro. |
| 15.85-20.12 | GX012002 287.2-288.3, 290.0-292.2, 294.6-295.6 | Albert Alpha, Aion, Eidos und Ahsoka (three fragments) |
| 20.12-22.79 | GX012002 296.6-299.2 | die kosten je 4,50 Euro. |
| 22.79-25.83 | GX012002 302.9-306.0 | Richtig billige Biester, die es in sich haben. |
| 25.83-33.37 | GX022002 105.7-112.0 and 112.5-113.7 | die 75 Euro haben wir hier einen kompletten Schinken, 80 Böller, Super Böller 2 von Funke |
| 33.37-36.24 | GX022002 272.8-275.7 | mit einem Kaliber von 38 Millimetern |
| 36.24-39.97 | GX022002 309.8-313.5 | die kosten 18,95 Euro. (then 1.3 s of pause) |
| 39.97-46.88 | GX022002 322.4-329.3 | Pro Rakete sind wir dabei fast 3 Euro, also deutlich teurer als die meisten Batterien, wenn man es auf den Schuss runterrechnet. |
| 46.88-53.62 | GX012003 388.4-395.1 | Und mit dem Gutscheincode 5MESCYT spart ihr maximal. |
| 53.62-56.22 | GX012003 396.9-399.5 | Ihr bekommt 5% Rabatt. |

A used the same ranges with two differences: A had the "unsere finale Batterie plus diese Böller sind fast ein Drittel unseres gesamten Guthabens" sentence (A 31.4-37.6 s, GX022002 139-146) and ended at "spart ihr maximal". Of the 15 scenes of the intended script, B touches S01 (hook, loosely), S02 (the code and the 487,02 figure, in reverse order), S03 (Albert minis, 4 fragments), S05 (Superböller), S07 (rocket price) and S15 (code); S04, S06, S08-S14 contribute nothing.

### Valuable moments still missing from B (source, approximate range, why it would work)

Ranges come from the stored word transcripts; they are good to about +-5 s for "where to look" and must be re-snapped to word boundaries. I verified on source frames only that the speaker is on camera and gesturing in these ranges; I did not verify facial reactions.

| # | Source and range | What is said | Why it would work |
|---|---|---|---|
| 1 | GX012002 201-232 | "Jetzt kommt der Cheatcode für euch. Ich habe nämlich einen Rabattcode ... 5 % auf den gesamten Warenwert ... dann kommen wir um die 20 Euro billiger ... genau 487,02." | The one real turn of the budget story and the commercial point. B shows 487,02 (12.8-15.85 s) without its cause and the code (46.9 s) without its effect on the price; the viewer cannot connect them. Caution: this take says "5MESKYOUTUBE", the others "5MESCYT" (B correctly shows 5MESCYT); the owner should confirm the valid code. |
| 2 | GX012003 194-272 | "Unter allen Artikeln jetzt die Batterie, das Finale mit dem höchsten Preis ... King of Bling für 79,95, fast 80 Euro ... rasante Schussfolge, einfach geisteskrank ... Brenndauer 35 Sekunden ... Aber meine Freunde, 100 Schuss. Stellt euch das mal vor, der Himmel brennt." | The natural climax: a big number (100 Schuss for about 80 EUR), a superlative, a visual (product video on the page). A Short without its finale has no payoff. Source frames at 205-260 s show him gesturing and reaching to the laptop, so there is on-camera action. |
| 3 | GX022002 139-170 | "fast ein Drittel unseres gesamten Guthabens ... Zwei Artikel gegen den Rest. Ob das ein Fehlkauf war oder kompletter Jackpot, wird sich an Silvester zeigen, aber ich bin da relativ zuversichtlich." | Open verdict with a strong phrase ("zwei Artikel gegen den Rest") and a reason to follow the channel. B dropped even the half of it that A had. |
| 4 | GX022002 364-379 | "10 Schuss für unter 6 Euro. Klingt erstmal nach einem Tippfehler, aber wir kennen ja alle, Argento haut immer ein paar richtig geile, billige Batterien raus." | Price shock with an instant claim, the best early beat for a price-driven Short. Not used in A or B. |
| 5 | GX012002 502-530 | Tweet Tweet Boom: "eine harmlose Fontäne, denkt man zumindest ... hohes Pfeifen und am Ende, bam, riesige Cracklingwolke ... bist du schon echt erschrocken und baff." | Calm-then-bang surprise structure with a personal reaction line; classic retention mini story. |
| 6 | GX022002 51-73 | Tape Match: "quasi einfach Klebeband mit Schwarzpulver drin, um die Batterien miteinander zu verleiten ... ich baue mir um 0 Uhr immer ein Verbundsfeuerwerk zusammen ... pro Packung 17,95, auch ein guter Preis." | A fact most viewers do not know, explains a 36 EUR line item, gives the creator's personal ritual. |
| 7 | GX012003 405-427 | "Und was ist euer Favorit? Schreibt es mal in die Kommentare ... in Teil 2 ... packen wir die Bestellung aus." | Ready-made comment prompt and series teaser. B ends at src 399.5 and has no CTA (the video is marked WERBUNG, so a closing call is also expected). |
| 8 | GX012003 1-48 | "Also ich muss mich korrigieren, wir haben noch eine fünfte 13-Schüsser. Die Hysteria ist auch die teuerste, 19,95 Euro ... Lohnt sich da der Aufpreis? Ich würde sagen, auf jeden Fall." | A question plus an opinion: a natural verdict beat and comment trigger; the self-correction is also a human, funny moment. |
| 9 | GX012003 106-115 | "ey Leute, es tut mir leid, wir müssen doch noch einen 13-Schüsser einpacken. Die Veronika, fast vergessen. Richtig geiles Teil." | Spontaneous, funny, short (about 8 s). |
| 10 | GX012002 127-132 | "Wir kommen bei einer Zwischensumme von 512 Euro ungefähr raus." | The missing "before" number: 512 -> code -> 487 explains the whole price story in one line; with it the "490 / 487,02" at 12.8 s would make sense. |
| 11 | GX012003 351-374 | "Feuerwerk der Klasse F2 ... nur an Silvester und am Neujahr erlaubt ... für Leute über 18 Jahre. Haltet Abstand ..." | The age and safety statement; B has none (a firework ad with a code and "WERBUNG" but without the age line). |

## 2. Continuity (read from start to end)

What B says in order is listed in section 1. Findings, with what A had:

| Short time | Finding | A had it? |
|---|---|---|
| 0.0-1.1 | Opens on 1.1 s without speech: speaker leans into the frame, torso only at 0.0 s, head blurred and cut by the top edge at 0.25 s, face first clear at about 0.75 s. | New (A began on the first word, with a hand wave). |
| 1.7-3.0 | The hook words "Reichen 500 Euro" are spoken while his hand sweeps across the face and the mouth (frames 1.75-2.75 s). | Yes (A 0.5-1.5 s). |
| 1.1-12.7 | Hook promise is never paid off in words. The teaser "am Ende steht ein Finale von Albert, das hat's in sich" (GX012002 ~19.6-22.7) is not in B, so the viewer is not told that anything is coming. | Yes. |
| 12.4-15.7 | "Wir landen bei ca. 490 Euro bzw. genau gesagt 487,02 Euro." has no antecedent: no "Zwischensumme", no "Rabatt", no "Guthaben". It implicitly answers the 500 EUR question at 15 s, but without a "ja" and without a reason to stay. The discount code, the cause of 487, is introduced only at 46.6 s, after the answer. The card reads "CA. EURO 490" and keeps showing 490 while the caption says 487,02 (14.5-15.5 s). | Yes (same hole). |
| 15.7-19.8 | "Albert Alpha, Aion, Eidos und Ahsoka": the names come with no lead-in ("Miniserie von Albert, vier kleine Batterien", GX012002 ~279-284, not taken). Four fragments in 4.3 s. | Yes. |
| 15.9-23.7 | Spelling: captions and subtitle file say "Aion", "Eidos", "Ahsoka"; the chip and plate say "Asoka"; the real names are Aeon, Aidos, Asoka. | Yes. |
| 22.8-25.3 | "Richtig billige Biester, die es in sich haben" is the only descriptor of the minis; no per-shot price or number of shots; 4,50 EUR is a gross price while the script uses net (the creator speaks gross throughout; consistent within the Short). | Yes. |
| 25.83 | Cut in mid-sentence: "die 75 Euro haben wir hier einen kompletten Schinken" (the "Um" is cut, source: "Um die 75 Euro ..."). Hard topic jump from the mini batteries to the Superböller; "die 75 Euro" can be read as a price of the batteries just mentioned. The planned graphic for this chapter change (`chapter-cut:sec_1_s00001`, "böller, batterien, pro") was not rendered (timeline issue `graphic_not_rendered`, about 25.4 s), so it is a bare cut. "Schinken" is a pronoun without referent until "Super Böller 2" at 29.9 s. | Yes (same cut), graphic also missing in A. |
| 31.7-37.6 | "Super Böller 2 von Funke, mit einem Kaliber von 38 Millimetern, die kosten 18,95 Euro." Joined without a pause, it says the Superböller has a calibre of 38 mm and costs 18,95 EUR (it costs 74,95; the 38 mm and 18,95 EUR belong to the Shellrockets, which are never named). The picture helps only for 2.9 s (33.4-36.2 s, Shellrockets page). | Partly: in A the "Drittel" sentence stood between "Funke" and "Kaliber". B made the binding worse. |
| 36.4-39.97 | Price 18,95 with no product on screen (camera only), caption "18,95 EURO" held for 3.7 s, 1.3 s of pause at the end of the clip. | Yes. |
| 39.5-46.8 | "Pro Rakete sind wir dabei fast 3 Euro": first time the word "Rakete" is heard, no rocket on screen (only a rocket emoji at 40.2 s). 18,95 / 6 = 3,16, so "fast 3 Euro" understates (creator's own rounding). | Yes. |
| 46.6-53.6 | "Und mit dem Gutscheincode 5MESCYT" follows "auf den Schuss runterrechnet": a non sequitur ("Und mit dem" ties the code to the unit-price remark). The code is stated three times at once: speech 48.1 s, caption 48.1-51.6 s, badge 48.25-51.45 s. | Yes. |
| 53.6-56.2 | Sentence is now complete ("Ihr bekommt 5% Rabatt"), but this is the whole ending: no CTA, no payoff, no "Favorit?" line, no end card. Audio fades out 55.5-56.2 s. | Fixed in part (A cut at "spart ihr maximal" with a fade at 58.2-58.9 s). |
| whole | Counts: counter "ARTIKEL 36" with speech "über 36 Artikel, 29 verschiedene davon"; no card or word explains 36 against 29 (the shop table in the script folder says 28 different articles and 36 packs; the creator and the script say 29; unverified which is right). | Yes. |

What B fixed from A: caption for the hook; the cut-off ending; the unreferenced "finale Batterie / Guthabens" sentence; the counter starting at 27. What B introduced: the lean-in opening (0-0.75 s); the stronger wrong binding "Funke -> 38 mm -> 18,95"; and a larger share of the strip.

## 3. Composition (9:16)

Method: BlazeFace on 112 frames of B and 118 of A (every 0.5 s, min score 0.3 for detection, statistics use score >= 0.7; lower-score hits on screen frames were false positives on the product picture and are discarded). Coordinates are normalised, 0 = left/top. Face centre x:

| | A | B |
|---|---|---|
| frames with a confident face | 95 of 118 | 91 of 112 |
| centre x min / p10 / median / p90 / max | 0.32 / 0.48 / 0.55 / 0.60 / 0.68 | 0.41 / 0.47 / 0.52 / 0.57 / 0.79 |
| share of those frames with centre x within 0.45-0.60 | 84 % | 89 % |
| head top y (min-median-max) | 0.18 / 0.26 / 0.31 | 0.17 / 0.25 / 0.30 |
| face width (min-median-max) | 0.23 / 0.31 / 0.38 | 0.22 / 0.31 / 0.39 |

Face position per 2 s of B (centre x, centre y, width; "--" = no confident face because a strip or plate covers it or he moves): 0 s -- (lean-in), 2 s 0.58/0.29/0.36, 4 s 0.49/0.33/0.26, 6 s 0.53/0.37/0.33, 8 s 0.52/0.37/0.33, 10 s 0.53/0.33/0.27, 12 s 0.53/0.36/0.33, 14 s 0.53/0.33/0.28, 16 s -- (plate), 18 s -- (strip crossfade), 20 s 0.50/0.28/0.32, 22 s 0.51/0.33/0.32, 24 s 0.50/0.33/0.31, 26 s 0.55/0.35/0.27, 28 s 0.51/0.32/0.38, 30 s -- (strip), 32 s -- (strip), 34 s -- (strip), 36 s 0.45/0.33/0.29, 38 s 0.44/0.39/0.36, 40 s 0.50/0.35/0.32, 42 s 0.48/0.38/0.36, 44 s 0.55/0.33/0.31, 46 s 0.54/0.36/0.32, 48 s 0.56/0.35/0.36, 50 s 0.46/0.34/0.34, 52 s 0.56/0.31/0.24, 54 s 0.53/0.32/0.32. The 2 s table of A is in the same file `eval_v10/faces.json` in the scratchpad; A's range is 0.32-0.68.

* No cut-off faces at the left/right/bottom edge in either Short. Top: B at 0.25 s (head blurred, touching the top edge), none in A. Headroom is fine afterwards (head top 0.17-0.30).
* Outliers in B: 36.5-37.5 s centre x 0.41 (head near left edge, left edge of box 0.23-0.27); 38.5-39.5 s centre x 0.66 -> 0.77 -> 0.79, right edge of the box at 0.97, i.e. the head is almost out of the frame for about 1 s (he reaches to the laptop; the crop window is held per clip and does not follow, as the README of this folder says in section 5); 53.5 s centre x 0.71. Outliers in A: 41.5-43.0 s (x 0.32), 44.5-45.0 s (x 0.66-0.68), 55.0-55.5 s (x 0.39-0.41). B has fewer and shorter outliers than A (about 2.5 s against about 4 s), no wandering within a shot otherwise.
* Screen recording: B has one block of covers, 29.30-36.24 s (6.94 s = 12.3 % of the Short) as a 16:9 strip at y 0.33-0.66 (about 635 px of 1920 = 33 %), page 1 (Superböller) 29.3-33.4 s, page 2 (Shellrockets) 33.4-36.2 s, plus the short strip flashes 15.85-16.2 s and 18.6-19.2 s (Asoka page). A had strips at 28.0-28.5, 31.0-32.0, 38.5-41.5 s plus the Alpha strips: about 4.5 s (7.6 % by frame classification). The strip hides the speaker's eyes, nose and mouth in every frame (only hair and forehead remain at 30.5 s). The strip is the whole 1280x720 recording with browser tab bar, URL bar and Windows taskbar (frames 30.5 s and 34.5 s): in the specification the cover reframe keys are the full frame (x 0, y 0, w 1.0, h 1.0 -> 0.926), i.e. no page crop was applied although the compiler has a "page" style. Page text is 22-30 px headings and 12-18 px body at 1080 px width: not readable on a phone (title borderline, price and shop text no). The "Super Böller 2 / 1/1" counter card (29.83-33.43 s) sits on top of the page text and hides part of the page.
* Plate (full-screen product card): B 16.2-18.6 s (2.4 s; 0.5 s of it is completely blank, packshot appears at 16.75 s), A 14.75-17.3 and 28.6-30.8 s (5.0 s, two plates). Layout unchanged: the packshot and the name occupy y 0.07-0.36, the remaining 64 % of the frame is empty dark grid, the speaker is hidden. No price on the plate.
* Cards that work: article counter (8.75-12.25 s, right side at y about 0.50, number about 45 px, readable) and the "CA. EURO 490" stat card (13.3-15.5 s, number readable, label about 10 px not). The "Asoka 4,50 EURO" chip (20.9-23.7 s, left edge over the torso) has text of about 14-20 px: not readable. The coupon badge (48.25-51.45 s) is readable (about 30 px code text) but sits at y 0.85-0.89, in the lower platform UI zone, and repeats the caption above it. The WERBUNG tag (whole video, top right, y 0.02-0.04) is in the top UI zone (in-app overlap not verified).
* Captions: word by word, white/yellow, about 75 px cap height, centred at y 0.58-0.67, readable. On strip frames the caption sits across the bottom edge of the strip and the taskbar (29.3-36 s).
* Dead/empty area: about 2.4 s x 64 % of the frame on the plate (B) against 5.0 s x 64 % (A): 2.7 % of all frame-area-time in B against 5.4 % in A. No other empty areas.

## 4. Editing density and retention

Method: ffmpeg scene score > 0.07 on 270x480 frames, hits merged within 0.35 s, cross-checked against B's timeline specification (camera cuts, covers, overlays) and the frames. This counts cuts, cover on/off, overlay starts and some framing steps; I did not view each hit.

| 10 s window | A | B |
|---|---|---|
| 0-10 | 3 | 3 |
| 10-20 | 5 | 5 |
| 20-30 | 5 | 7 |
| 30-40 | 4 | 4 |
| 40-50 | 4 | 4 |
| 50-end | 3 (to 58.9) | 2 (to 56.2) |
| total / per minute | 24 / 24.5 | 25 / 26.7 |

* Camera cuts in B (specification): 12.78, 19.19 (cover off), 20.12, 22.79, 25.83, 36.24, 39.97, 46.88, 53.62 s; cover on/off at 15.85, 19.19, 29.30, 36.24 s. Overlays: money rain about 2.5-4.7 s, counter 8.64-12.25 s, stat card 13.31-15.55 s, plate 16.15-18.85 s, chip 20.92-23.69 s, counter card 29.83-33.43 s, coupon badge 48.25-51.45 s. B has 14 camera clips (A 14).
* Longest stretch without a hit: B 4.44 s (4.2-8.64 s, talking head, captions, money rain at its start), 3.87 s (36.1-39.97 s, the pause and the stuck 18,95 caption); A 4.71 s (4.3-9.0 s) and 4.70 s (45.3-50.0 s). The v7 baseline listed 6.7-6.9 s stretches by hand count; my detector finds additional hits (framing steps) in A at 49.98 s, so the two counts are not comparable. The better statement is: B's rhythm is as dense as A's, and slightly more even (no 8-event window, but also no empty one).
* Do cuts, punch-ins and graphics land on spoken emphasis? With 2.06 words per second any time is close to a word onset, so I judged by meaning. B hits: counter lands on "über 36" (8.75 s); the 490 card on "ca. 490" (13.3 s); the "Super Böller 2" card on the product name (29.9 s); the coupon badge on "5MESCYT" (48.1 s); the cut at 46.88 s opens on "Und mit dem Gutscheincode"; framing steps (hits with no cut or overlay in the specification) at 10.44 s ("29 verschiedene"), 27.63 s ("kompletten Schinken"), 41.78 s ("fast 3 Euro"), 44.28 s ("meisten Batterien"), 50.75 s ("spart"). B misses: money rain starts about 0.5 s after "500 Euro" (2.2 s); the ALPHA label lands 0.75 s after "Alpha" and then stays while "Aion" and "Eidos" are said; nothing lands on "75 Euro" (25.8 s), "80 Böller" (28.8 s), "18,95 Euro" (36.4 s, caption only), "fast 3 Euro" (41.4 s, caption plus emoji only) or "5%" (54.1 s, caption only). The best expressive moment ("kompletten Schinken", 27.5-28.3 s, both hands moving) has no accent. This is clearly better than the v7 baseline's verdict "nothing lands", but still thin.
* Graphics naming a different product than the one spoken: (1) 15.85-16.2 s Asoka page while "Albert Alpha" is said (same as A at 14.4-14.8 s); (2) 16.7-18.6 s plate "ALPHA" while "Aion" (16.7 s) and "Eidos" (17.8 s) are said; (3) 20.9-23.7 s chip "Asoka 4,50 EURO" while the price is for four products; (4) 33.4-36.2 s Shellrockets page under a sentence that grammatically continues the Superböller (31.7-33.4 s). B has no wrong-product graphic that is purely wrong for more than 0.4 s; items 2 and 3 are partial.
* Captions: first caption 1.50 s (ASR hears the first word at 1.14 s, the stored word time is 1.71 s; so the caption is on time to 0.4 s late); A 3.5 s with the hook uncaptioned. Captions are continuous after that, except 16.2-18.6 s where the plate covers them (the three product names are not captioned for 2.4 s).
* Dead air: speech gaps over 0.5 s in B: one, 38.22-39.48 s (audio level -31 to -35 dB against -14 to -19 dB for speech, i.e. about 1.3-1.5 s until "Pro" at 39.5 s). A: 43.5-44.9 s (about 1.4 s) and 16.18-16.72 s (0.5 s). The v7 baseline reported 2.5-3 s for A; I measure about 1.4 s. Words per second: B 2.06 (112 words over 54.4 s), A 2.21 (128 over 58.0 s).
* Audio ending: B fades out 55.5-56.2 s after "Rabatt!" (-16 dB at 55.25 s, -54 dB at 56.0 s): no mid-word cut. Peak -1.5 dBFS both.

## 5. What an experienced short-form editor would still change in B (ranked)

1. **Rebuild the arc from different material (whole Short, 0-56 s).** Hook "Reichen 500 Euro?" -> Zwischensumme 512 (GX012002 ~127-132) -> Cheatcode and 5 % (GX012002 ~201-232) -> "Tippfehler" price shock (GX022002 ~364-379) -> one surprise (Tweet Tweet Boom, GX012002 ~502-530) -> finale King of Bling, 100 Schuss (GX012003 ~194-272) -> verdict and "Favorit?" (GX012003 ~405-427). B is 14 fragments of the same cart tour as A. Cause: narrative excerpt selection in `editing_intelligence/domain/condense.py` (`excerpt_mode=narrative`, set in `media_pipeline/application/executors.py` line 494 and 1312) picks locally fluent sentences, not the strongest moments or a payoff structure.
2. **Remove the wrong binding at 31.7-39.97 s.** Either name the product ("die Shellrockets, Kaliber 38 Millimeter, kosten 18,95 Euro") from GX022002 ~264-275 and ~309-313, or cut the 38 mm and 18,95 fragments and keep only "Pro Rakete ...". Cause: fragments with unresolved referents ("mit einem Kaliber", "die kosten") are kept; a referent check against spoken product names is missing (`spoken_truth`, `continuity_intelligence`, `script_grounding.py`).
3. **Replace the screen strip (29.3-36.2 s, also 15.85-16.2 and 18.6-19.2 s).** Speaker on top, page below with the product title and the price cropped and enlarged to at least 60 px text height, or the product picture instead of the page; no browser chrome or taskbar. Cause: the covers carry the full-frame crop (`camera_move` keys 0,0,1,1 -> 0.926 in B's specification); `screen_windows` is empty in this run (`media_pipeline/application/executors.py` line 1924), so `frame_screens` in `edit_plan_compiler/domain/punch.py` returns the clip unchanged and the "page" style never runs. The layout decision itself is the open item 1 in the README of this folder (needs OCR regions from `screen_recording_intelligence` and a placement in the Resolve adapter).
4. **Fix the product plate at 16.2-18.6 s.** One card per spoken name in sync (Alpha 16.0 s, Aion 16.7 s, Eidos 17.8 s, Asoka 19.3 s) or one four-up card with the shared price, product at 50-60 % of the frame height, no blank 0.5 s, no price missing. Cause: `motion_graphics_engine/domain/layout.py` (product_sticker plate layout) and `_product_sticker` in `media_pipeline/application/executors.py` (line 1545) make one plate per scene with the first named product; the layout is unchanged since v7 (65 % empty).
5. **Clean opening, 0-3 s.** Start at the first word with the face settled (no lean-in blur, no head cut by the top edge), and use a take without the hand wave across the mouth (1.7-3.0 s). Cause: B's first clip starts at source 0.0 s while the first word is at about 1.1 s; `hook_lead_in` in `editing_intelligence/domain/condense.py` (line 532) opens the piece up to 4 s earlier when audible non-speech precedes the first word (the sit-down noise counts), and nothing checks the picture of that lead-in. This is a likely cause; I did not run it.
6. **Cut the pause at 38.2-39.7 s and the reach to the laptop.** Trim the clip end after "Euro" and drop the stuck "18,95 EURO" caption when speech stops. Cause: clip 010 (GX022002 309.8-313.5) keeps the tail after the last word (`editing_intelligence/domain/cutpoints.py` `tail_out`); the held crop per clip cannot follow a speaker who leans out of the window (README section 5 and 7).
7. **Give it an ending (53.6-56.2 s).** Add the "Favorit? Kommentare / Teil 2" lines (GX012003 ~405-427) or a 1.5 s end card with the code and the shop, and the age/safety line; do not end on the speaker turning away. Cause: the channel's end-screen assets `wolf_mascot` and `fire_plate` are unbound (`brand_asset_missing` in B's specification), and the narrative excerpt ends on the last selected sentence, with no closing beat requirement.
8. **Fix names and spellings.** Captions "Aion / Eidos / Ahsoka" -> Aeon / Aidos / Asoka (same as the chip), so one product does not have two spellings (15.9-23.7 s). Cause: caption words come from the ASR transcript; the product table of `script_grounding.py` is not applied to captions (`caption_engine`).
9. **Show the number when it is spoken.** "75 Euro" (25.8 s), "18,95" (36.4 s), "fast 3 Euro" per rocket (41.4 s) each need a price card with the product name; today only 4,50 and 490 get a graphic. Remove the duplicated code (speech, caption and badge at 48.1-51.6 s) and lift the badge to about y 0.70. Cause: figure cards are generated for few number types (`motion_graphics_engine`); the badge zone is not checked against the platform UI zones.
10. **Add the missing chapter cue and accents.** Render the planned chapter-change graphic at 25.4 s (reported `graphic_not_rendered`, fallback) and put a hard punch plus sound hit on "kompletten Schinken" (27.5-28.3 s), "80 Böller" (28.8 s) and "5%" (54.1 s). Cause: `edit_plan_compiler/domain/punch.py` `camera_arcs` snaps framing steps to landing graphics, so words with no graphic get no step.

## 6. Is B clearly better than A?

No, not clearly. B is better in a handful of measurable details (hook captioned 2 s earlier, complete last sentence, no undefined "Guthaben" sentence, a counter that does not show a wrong number, half the full-screen plate time, graphics that land on 36, 490, the product name and the code, a tighter face-centre distribution of 89 % against 84 % inside 0.45-0.60, fewer and shorter wandering moments), and these are real, so B is the better of the two files by a small margin. On the dimensions that decide a Short, it is the same: the same fragments, the hook answered implicitly at 15 s, no finale, no verdict, no CTA, the same missing moments, the same strip and plate layouts, the same dead air of about 1.4 s, a similar change rate (26.7 against 24.5 per minute). It is worse on three points: the lean-in blur at the opening (0-0.75 s), the larger strip (6.9 s, 12 % against 4.5 s, 8 %), and the stronger wrong binding "Funke ... 38 Millimetern ... 18,95 Euro" at 31.7-37.6 s, which now misleads about a price. A viewer would experience B as the same unfinished cart tour, slightly cleaner; the structural problems named in section 5 (items 1-4) must be fixed before the Short can be called good.

## Table of measured numbers

| Metric | A (v7) | B (v10) | How measured |
|---|---|---|---|
| Duration, video / audio | 58.89 / 58.92 s | 56.19 / 56.22 s | ffprobe |
| Camera clips | 14 | 14 (plus 5 cover clips) | B: timeline specification; A: baseline |
| First caption | 3.5 s (hook uncaptioned) | 1.50 s (hook captioned) | frames, specification |
| First spoken word (ASR) | 0.0 s | 1.14 s | faster-whisper large-v3 |
| Words / words per second | 128 / 2.21 | 112 / 2.06 | faster-whisper |
| Speech gaps over 0.5 s | 16.18-16.72 s, 43.5-44.9 s (about 1.4 s) | 38.22-39.48 s (about 1.3-1.5 s) | ASR plus level per 0.25 s |
| Measured visible changes (scene > 0.07, merged) | 24 (24.5 per min) | 25 (26.7 per min) | ffmpeg |
| Changes per 10 s window | 3/5/5/4/4/3 | 3/5/7/4/4/2 | ffmpeg |
| Longest stretch without a change | 4.71 s (4.3-9.0 s), 4.70 s (45.3-50.0 s) | 4.44 s (4.2-8.64 s), 3.87 s (36.1-39.97 s) | ffmpeg |
| Face centre x (score >= 0.7): min / p10 / median / p90 / max | 0.32 / 0.48 / 0.55 / 0.60 / 0.68 | 0.41 / 0.47 / 0.52 / 0.57 / 0.79 | BlazeFace on 0.5 s frames (A 95 and B 91 confident frames) |
| Share of confident frames with x within 0.45-0.60 | 84 % | 89 % | same |
| Head top y (min / median / max) | 0.18 / 0.26 / 0.31 | 0.17 / 0.25 / 0.30 | same |
| Face width (min / median / max) | 0.23 / 0.31 / 0.38 | 0.22 / 0.31 / 0.39 | same |
| Frames without a confident face | 23 of 118 (19.5 %) | 21 of 112 (18.8 %) | same |
| Time with screen strip | about 4.5 s (7.6 %) | 6.94 s (12.3 %) by specification; 6.5 s (11.6 %) by frames | specification, brightness classifier |
| Time with full-screen plate | 5.0 s (8.5 %) | about 2.4 s (4 %); 3.0 s counting crossfades | frames |
| Time with speaker covered (strip or plate, 15.85-19.19 s plus 29.3-36.24 s in B) | 9.5 s (16 %) by frames (baseline: 10.3 s, 17.5 %) | 10.28 s (18.3 %) | frames, specification |
| Strip height | 27-33 % of frame | 33 % (y 0.33-0.66, about 635 px) | frames |
| Empty area on the plate | about 64 % of frame (y 0.36-1.0) | about 64 % | bright-pixel bounding box |
| Wrong-product graphics | 1 clear, 2 partial | 1 short (0.35 s), 2 partial, 1 grammatical (33.4-36.2 s) | frames plus speech |
| Source takes used | GX012002, GX022002, GX012003 | same; GX032002 unused | specification |
| Share of raw footage used | about 3.6 % | about 3.4 % (56.2 s of 1633 s) | arithmetic |
| Loudness range / true peak | 2.6 LU / -1.5 dBFS | 2.7 LU / -1.5 dBFS | ffmpeg ebur128 |

## Limits of this evaluation

* I did not listen to either file. Speech comes from a new faster-whisper large-v3 run on the audio (spelling errors such as "FUNKE" before 5MESCYT in A are ASR errors) and from B's stored subtitle text; both agree with the burned-in captions on the frames I looked at.
* The recall time ranges (section 1) come from whisperx word times of the long takes, which drift (the transcript metadata itself warns of words lasting 5-22 s); read them as "within about +-5 s". I verified only that the speaker is on camera and gesturing there; creator reactions and the content of the product videos shown on the pages were not verified.
* The mapping of B's clips uses the specification `c8db79f5...`. I identified it as B's by duration (56.2173 s) and by identical subtitle text, not by a run identifier.
* The scene detector hits are not all individually viewed; some are framing steps, some overlays. Counts are comparable between A and B (same method) but are not a count of "cuts". The v7 baseline counted by hand and got 23 events per minute for A, which is consistent.
* Face detection is a heuristic (BlazeFace), the detector fails on small or turned faces and gives false positives on product pictures, so frames with a strip or plate have no confident face by design; I discarded hits below 0.7.
* The platform UI zones (WERBUNG tag, coupon badge) are judged from typical overlay areas, not checked in the app.
* Causes named in section 5 come from reading the repo and the specification; I did not run the pipeline, so the cause of the lean-in opening (`hook_lead_in`) and of the empty `screen_windows` are likely, not proven.
* No check of music, sound effects, mix balance or the Resolve timeline.
