# Evaluation: Pyroteam Short B (v13) against Short A (v7)

Independent, read-only evaluation. I did not read the earlier evaluations (`eval-baseline-v7.md`, `eval-v10.md`), and I did not run the pipeline or Resolve. Short A = `scratchpad/base/v7.mp4` (58.9 s). Short B = `scratchpad/v13/v13.mp4` (56.2 s). Both 1080x1920, 29.97 fps. All timestamps are seconds in the Short unless a take name is given.

## Summary (10 lines)

1. B is a modest, real improvement on A, not a clear step to "publishable". Same skeleton, same material, several of A's flaws fixed or reduced, the worst one kept.
2. Better in B: the orphan sentence "unsere finale Batterie plus diese Böller ... Drittel unseres Guthabens" is gone; the 487,02 total moved from the start to a payoff position (43.6-46.1 s); first caption at 1.6 s instead of 3.6 s (A leaves its hook line uncaptioned); page windows no longer show browser bar and taskbar and no longer cover the speaker's eyes; the last sentence is complete ("Ihr bekommt 5 % Rabatt").
3. Worst remaining story fault in B (30.0-35.1 s): "Mit einem Kaliber von 38 Millimetern. Die kosten 18,95 Euro." The product (Argento Shellrockets) is never named in speech or on a card, and the sentence directly follows "80 Böller, Super Böller 2 von Funke" (25.7-29.5 s), so the viewer reads 38 mm and 18,95 EUR as attributes of the Superböller, which just cost "75 Euro". The caption "FUNKE" is still on screen at 30.0 s while the rockets page is already up.
4. The payoff is weak and stale: "Aber wir landen bei ca. 490 Euro ... genau 487,02" (43.6-46.1 s) follows a rocket price comparison, never says yes or no to the 500-euro question, and `fakten.md` gives the final cart as 503,12 EUR (487,02 + 2 Medusa), so the figure is an earlier, superseded one.
5. The ending cannot be acted on fully: the code 5MESCYT is spoken and shown (46.3-55.6 s), but the shop name or URL is never said or shown as text, there is no comment prompt, no "Teil 2", and the Short stops while the speaker turns his head away (56.0-56.2 s, face centre x 0.81).
6. Recall: the finale item (King of Bling, 100 Schuss), the hook promise "Finale von Albert, das hat's in sich", the Superböller tension ("zwei Artikel gegen den Rest, Fehlkauf oder Jackpot"), Hysteria "lohnt sich der Aufpreis", Tape Match, Tweet Tweet Boom and the real CTA are all missing from both Shorts (section 2).
7. Composition: face centre x median 0.525 in B (p10-p90 0.481-0.577, 89 % of measured frames inside 0.45-0.60) against 0.556 in A (0.485-0.594, 87 %); B has the worse outliers (0.75-0.79 at 36.0-36.5 s, 0.81 at 56.1 s).
8. Screen pages in B fill the full width but only 32 % of the height (y 34-66 %), the speaker is fully blurred behind them (about 10 s without a visible face), and the page crop cuts the product headline at the top and right edge (28.6 s, 31.6 s).
9. Editing density is the same as A by my proxy (about 4.4 visible changes per 10 s for B, 4.1 for A, many of them speaker gestures); no dead air; but the "18,95 EURO" caption sits still for about 3 s while the speaker looks down (34.0-37.0 s).
10. I would not publish B as is (reasons in section 6).

## 1. Story

### What B says, start to end (fresh faster-whisper large-v3 on the Short's audio, cross-checked against the burned-in captions)

| B time | Spoken | Source take (matched by text against the repo's raw transcripts; sync not verified on frames) |
| --- | --- | --- |
| 1.1-4.5 | "Reichen 500 Euro für einen perfekten Silvesterabend." | GX012002 1.7-5.0 |
| 4.5-12.2 | "Wir haben einen kompletten Warenkorb voll mit Artikeln. Wir haben über 36 Artikel, 29 verschiedene davon." | GX012002 5.0-12.5 |
| 12.5-16.6 | "Albert Alpha, Ion, Eidos und Ahsoka." (ASR spelling; creator means Alpha, Aeon, Aidos, Asoka) | GX012002 287.2-296.9 |
| 17.3-22.2 | "Die kosten je 4,50 Euro. Richtig billige Biester, die es in sich haben." | GX012002 296.9-308.6 |
| 22.5-29.5 | "75 Euro haben wir hier einen kompletten Schinken. 80 Böller, Super Böller 2 von Funke." | GX022002 ~105-120 |
| 30.0-33.0 | "Mit einem Kaliber von 38 Millimetern." | GX022002 272.9-274.0 |
| 33.0-35.1 | "Die kosten 18,95 Euro." | GX022002 ~309.9-322.6 |
| 36.5-43.5 | "Pro Rakete sind wir dabei fast 3 Euro. Also deutlich teurer als die meisten Batterien, wenn man es auf den Schuss runterrechnet." | GX022002 322.6-329.3 |
| 43.6-46.1 | "Aber wir landen bei ca. 490 Euro." (captions: "Wir landen bei ca. 490 bzw. genau 487,02 Euro") | GX012002 229.6-232.2 |
| 46.3-55.6 | "Und mit dem Gutscheincode 5MESCYT spart ihr maximal. Ihr bekommt 5 % Rabatt." | GX012003 388.4-405.2 |

### Does B have the four parts?

* **Hook (1.1-12.2 s): yes, but thin.** A real question with a number, a cart counter that ticks 28 to 29 on "29" (11.0-12.0 s). It does not promise anything beyond the question (the raw line "Und am Ende steht ein Finale von Albert. Das hat's in sich." GX012002 19.6-22.7 is not used).
* **Development (12.5-43.5 s): three items, not connected.** Mini batteries, then Superböller, then rockets. There is no bridge between them; "75 Euro haben wir hier einen kompletten Schinken" starts mid-sentence (raw: "Um die 75 Euro ..."; "Um die" is missing, so the sentence is ungrammatical) and "Schinken" is jargon that is never explained (the page title at 28.6 s says "Schinken", which helps only a viewer who can read a 28 px title).
* **Payoff (43.6-46.1 s): present but not an answer.** It states a total; it does not say "yes, it fits" or "no". It is introduced with "Aber", which in context (right after "deutlich teurer als die meisten Batterien") reads as a non-sequitur. The word "Aber" is what Whisper heard; the captions show "WIR LANDEN", so I cannot confirm from the audio that the creator said "Aber" and not the join. Either way the sentence is joined to the rocket line without a signal that the topic changed.
* **Ending (46.3-56.2 s): partial.** Code and 5 % are clear. Missing: where (the shop name is never spoken or written as text in B; it is visible only as a small logo in the page windows at 13.0 s and, cut, at 28.6 s), "Link in der Beschreibung", a comment prompt, the Teil-2 hook. The last frame (56.0-56.2 s) is the speaker turning away mid-gesture, with the caption still up.

### Specific faults in B (each with a timestamp)

| B time | Fault | Type |
| --- | --- | --- |
| 30.0-35.1 | 38 mm and 18,95 EUR have no named product; they follow the Superböller line (25.7-29.5) and read as the Superböller's data. "Funke" caption still up at 30.0 s, but the product is Argento. The rockets page (31-33 s) has its title cut off, so the name is not readable either. The word "Rakete" first appears at 36.5 s. | price without product, pronoun without referent, wrong claim by joining |
| 22.5 | "75 Euro haben wir hier einen kompletten Schinken": ungrammatical start (missing "Um die"); first mention of the item, no transition from batteries | broken sentence, abrupt jump |
| 43.6-46.1 | "Aber wir landen bei ca. 490": non-sequitur after the rocket comparison; no verdict | abrupt jump, weak payoff |
| 45.0-47.0 | Counter says "ZWISCHENSUMME MIT RABATTCODE 487,02" (label about 15 px high, not readable on a phone), then at 46.3-48 s the viewer hears "Und mit dem Gutscheincode 5MESCYT spart ihr maximal." The 487,02 already contains the code (`fakten.md`: 512,65 -> 487,02 with the 5 % code), so the order implies a second saving. | wrong claim by joining |
| 43.6-46.1 | 487,02 is an earlier cart state. `fakten.md` gives 503,12 EUR as the final cart (after "Medusa dann auch zweimal eingeladen", GX032002 1:41; the raw GX012003 at 297-322 s says "512,65" for the full cart before the code). The Short answers the hook with a number that the same footage supersedes. | stale figure |
| 12.5-16.2 | Four product names spoken, no caption on any of them until "UND AHSOKA" (16.5 s); card shows "ALPHA" only. Caption spells "AHSOKA", the card at 19.6 s spells "Asoka". | names not matching what is said |
| 17.3-22.2 | "Die kosten je 4,50 Euro": card at 18-22 s shows only Asoka (4,50 EUR); fine as a sticker, but it reads as "Asoka costs 4,50" while the sentence covers four. | minor |

### Comparison with A

| Point | A | B |
| --- | --- | --- |
| Hook | 0-3.1 s question, **no caption** until 3.6 s | caption from 1.6 s |
| Hook answer | 487,02 at 12-14 s (before any item), nothing at the end | at 43.6-46.1 s, in payoff position (still implicit, still stale) |
| Jump after the total | 14-18 s "Wir landen bei ca. 490 Euro, beziehungsweise [genau 487,02 only in caption] / Albert Alpha ..." directly joined | the jump is gone (the total moved) |
| Orphan sentence | 31.4-38.2 s "Unsere finale Batterie plus diese Böller sind fast ein Drittel unseres gesamten Guthabens": "finale Batterie" and "Guthaben" never introduced | removed |
| Rockets | 38.3-51.3 s same unnamed "38 mm / 18,95 / fast 3 Euro" | same fault, shorter (30.0-43.5 s) |
| Ending | ends 58.9 s on "spart ihr maximal" (no "5 %", no object); Whisper heard "Gutscheincode FUNKE" before "5MESCYT" (captions show 5MESCYT; I could not confirm what was said) | "Ihr bekommt 5 % Rabatt" complete |
| Cards | "ALPHA" card 15-17 s and "SUPERBÖLLER" card 30-31 s, both mostly empty | one ALPHA card 13.2-15.5 s |

## 2. Recall: strongest moments of the raw footage that are still missing

Times are from the repo's whisperx transcripts of each take (checked: the file durations are GX012002 532.5 s, GX012003 430.9 s, GX022002 532.5 s, GX032002 138.0 s; the brief lists GX022002 as about 138 s and GX032002 as about 431 s, which is swapped). The creator calls the finale "King of Bling"; the briefing script calls it "Candy Mountain".

| # | Moment (take, time) | What is said / shown | Why it beats what B contains |
| --- | --- | --- | --- |
| 1 | GX012003 194-273 s, King of Bling finale | "Das Finale mit dem höchsten Preis ... Verbund von Albert ... fast 80 Euro ... Rasante Schussfolge. Einfach geisteskrank. Schaut euch das Video an ... um die 80 Cent pro Schuss ... Brenndauer 35 Sekunden ... 100 Schuss ... stellt euch das vor, der Himmel brennt." | Biggest item, the actual climax, and the only one with a number that is quotable (100 Schuss, 0,80 EUR per shot). The screen recording `02_scr` at about 1081-1106 s plays the real firework preview video of that page (verified on frames: dark frame with a burst at about 1086 s), the only moving firework image in the material. It would replace 30.0-43.5 s (unnamed rockets). |
| 2 | GX012002 19.6-22.7 s | "Und am Ende steht ein Finale von Albert. Das hat's in sich." | Turns the hook into a promise the Short can pay off (item 1). B spends 8.3-12.2 s on "36 Artikel, 29 verschiedene" instead. |
| 3 | GX022002 139.3-169.9 s (Superböller verdict) | "fast ein Drittel unseres gesamten Guthabens ... Zwei Artikel gegen den Rest ... Fehlkauf oder kompletter Jackpot, wird sich an Silvester zeigen" | The only line in the material with tension and a personal stake; B takes only the price and "80 Böller" (22.5-29.5 s), a fact without a point. A used a fragment of it without its referent. |
| 4 | GX012003 7.6-47.9 s (Hysteria) | "die teuerste ... 19,95 Euro ... silberne Crackling Schweife mit Goldcracker ... knisternde Palmen ... Lohnt sich da der Aufpreis? Ich würde sagen, auf jeden Fall." | A self-contained question and answer in 40 s (cut to 8 s) and the best "value detective" beat; better than reading four names without pictures (12.5-16.6 s). |
| 5 | GX022002 51.1-73.0 s (Tape Match) | "Klebeband mit Schwarzpulver ... baue ich um 0 Uhr ein Verbundfeuerwerk zusammen aus vielen Batterien ... Pro Packung 17,95 Euro" | Insider detail, unique to this creator, and tells the viewer what he will do with the whole cart; nothing in B gives a reason for the purchase. |
| 6 | GX012002 512.7-530.1 s (Tweet Tweet Boom) and 423-431 s (Schreckschrauben) | "harmlose Fontäne, denkt man zumindest ... hohes Pfeifen ... bam, riesige Cracklingwolke ... bist du echt erschrocken und baff"; "Fette Moskitos, die in den Himmel fliegen" | Reaction and personality; B has no moment where the creator reacts. |
| 7 | GX012003 405.3-427.0 s (real CTA) | "Und was ist euer Favorit? Schreibt es mal in die Kommentare ... in Teil 2 ... packen wir die Bestellung aus" | An ending a viewer can act on (comment, come back). B ends after the code. |
| 8 | GX012003 380.6-388.4 s | "Den Shop findet ihr wie gesagt unter pyro-team-store.de, Link in der Videobeschreibung." | B names a code without naming the shop. |
| 9 | GX022002 364.0-378.9 s | "10 Schuss für unter 6 Euro. Klingt erstmal nach einem Tippfehler" | A price shock in one sentence, better than the rocket price-per-shot comparison (36.5-43.5 s), which has no named product. |
| 10 | `02_scr` about 1111-1126 s | cart page "Zwischensumme 512,65 €" on screen (seen in my 5 s frame grid, not matched to a take) | A real on-screen cart total would replace the small synthetic counter label. |

Caution on the "Cheatcode" segment GX012002 201-224 s: there the creator says the code is "5MESKYOUTUBE" (the later takes and the script say 5MESCYT), so it is not safe to use as is.

## 3. Composition (9:16)

Face detector: MediaPipe BlazeFace (short-range model file `blaze.tflite`) on the rendered frames, one frame per 0.5 s, only detections with score at least 0.7 and width under 0.5 of the frame counted. Positions are normalised to the 1080x1920 frame. B: 88 of 113 sampled frames have a face; A: 98 of 118. Missing frames are cards, page windows with a blurred speaker, and head turns.

### Per 2 s of B (face centre x, y, width as fraction of frame width)

| t | x / y / w | t | x / y / w | t | x / y / w |
| --- | --- | --- | --- | --- | --- |
| 0 | no head (torso only, 0-0.5 s) | 20 | 0.49 / 0.32 / 0.31 | 40 | 0.50 / 0.38 / 0.33 |
| 2 | 0.60 / 0.26 / 0.34 | 22 | 0.50 / 0.36 / 0.35 | 42 | 0.54 / 0.33 / 0.29 |
| 4 | 0.49 / 0.32 / 0.31 | 24 | 0.55 / 0.33 / 0.32 | 44 | 0.53 / 0.31 / 0.27 |
| 6 | 0.53 / 0.35 / 0.30 | 26 | 0.53 / 0.28 / 0.33 | 46 | 0.57 / 0.35 / 0.36 |
| 8 | 0.52 / 0.37 / 0.34 | 28 | page window, speaker blurred | 48 | 0.56 / 0.38 / 0.33 |
| 10 | 0.52 / 0.33 / 0.28 | 30 | page window, speaker blurred | 50 | 0.46 / 0.35 / 0.35 |
| 12 | 0.55 / 0.36 / 0.35 | 32 | page window, speaker blurred | 52 | 0.57 / 0.33 / 0.24 |
| 14 | product card (no face) | 34 | 0.41 / 0.32 / 0.28 | 54 | 0.58 / 0.32 / 0.31 |
| 16 | page window, speaker blurred (16.5 s: face back) | 36 | **0.75** / 0.37 / 0.35 | 56 | **0.81** / 0.38 / 0.35 |
| 18 | 0.48 / 0.27 / 0.23 | 38 | not detected (head turned) | | |

### Range of centre x

| | A | B |
| --- | --- | --- |
| min / max | 0.312 / 0.686 | 0.412 / 0.806 |
| p10 / median / p90 | 0.485 / 0.556 / 0.594 | 0.481 / 0.525 / 0.577 |
| share of measured frames in x 0.45-0.60 | 87 % | 89 % |
| outliers outside 0.45-0.60 | 41.5-43.5 s (0.31-0.37), 44.5-45.0 s (0.68), 55.0-55.6 s (0.40-0.41) | 33.5-35.0 s (0.41-0.44), 35.5-36.5 s (0.62-0.79), 53.5 s (0.68), 56.1 s (0.81) |
| face centre y median | 0.345 | 0.337 |
| face width median (fraction of frame width) | 0.31 | 0.32 |

Reading: the face is large and well placed in both. B is better in the median, worse in the tails. At 36.0-36.5 s (full frame at 36.2 s, viewed) the head fills the right half of the frame, eyes down; at 56.1 s the face box spans about x 0.63-0.98, almost at the edge. In the raw takes he glances down at the laptop to his right, so the reframer follows a real movement; the profile `shorts_talking_head` has a 3 % dead zone per the README, and I could not tell whether the follow is too eager or just too late. The face is an enlargement of about 1.7x of a 1080p source (face about 200 px wide in the raw GoPro frame, about 335 px in the Short); in the full-size frames I viewed (16.5 s, 36.2 s) it looks acceptable, slightly soft.

First frames of B: 0.0-0.5 s shows the speaker's torso and then his head coming into frame (motion blur at 0.2-0.4 s). It is the raw take's start (he sits down). It is a weak first frame and a weak poster frame.

### Screen recordings and cards

* **B page windows (13.0-16.2 s, 26.2-33.1 s):** the page is cut out whole, full width 1080 px, height about 606 px (y 656-1262 = 34-66 %). The browser bar and the taskbar are gone; leftovers: a 4 px dark taskbar sliver and a scroll bar at 12.97 s, a truncated nav item ("Her") at 12.97 s. The speaker is fully blurred behind it, so for about 10 s of 56 s no face is visible. In A (28.3 s, 40.0 s, viewed at half size) the browser bar and the taskbar are inside the strip and the strip covers the speaker's eyes and mouth, so B is clearly better here.
* **Readability on a phone:** price (18,95 EUR, 74,95 EUR) and the page headline are about 20-30 px on a 1080 px frame, readable. Body text ("Für dieses Produkt bekommst Du ...") about 15 px, not readable. The "look closer" zoom cuts the product headline: at 28.6 s the title reads "...unke Superböller 2 Tiger Bom" cut by the top edge, "Schinken" visible; at 31.6 s "Argento Shellrockets Cal. 38mm" is cut by the top edge and the left edge of the video title ("hellrockets Cal. 38mm"); the right column is cut ("im We"). So the crop hides what the page is meant to prove (the product name).
* **Speaker still visible?** No, fully blurred while the page is up (by design: `card_blur`). The voice carries the shot.
* **Cards:** the ALPHA card (13.2-15.5 s, about 2.3 s) is about 70 % empty dark grid; the product picture and the name sit in the top third (picture at about 7-27 % of the height, so it also touches the top 12 % zone), and it names one of four products. The Asoka sticker (18-22 s) is fine. The counter at 45-48 s and 11-12 s is a good element, but its label text is not readable.
* **Names versus speech:** see section 1 (AHSOKA vs Asoka; four names, one card; "FUNKE" caption on a rockets page).
* **Safe zones:** the "WERBUNG" label sits at y 155-210 px (8-11 %), inside the top 12 % in both Shorts (legal label; it may sit under platform UI). The **code card at 49-52 s is at y about 1630-1710 px (85-89 %), inside the bottom 20 %** (same in A, about 87 %), where the platform's caption and buttons sit. Captions sit at y about 60-70 % and the counter at about 46-52 %: fine.

## 4. Editing density and retention

Method: frame-to-frame mean grey difference on a 108x192 version at full frame rate; a "visible change" is a difference above 12 (cut, framing step, page or card in or out, gesture bursts), clustered within 0.5 s. This proxy also counts large speaker gestures, so it overstates editing; I checked a sample of peaks on frames. The stricter count uses a threshold of 20.

| | A (58.9 s) | B (56.2 s) |
| --- | --- | --- |
| visible changes (threshold 12) | 24 | 25 |
| per 10 s block (0-10, 10-20, ...) | 3, 4, 5, 5, 4, 3 | 3, 5, 5, 5, 5, 2 |
| per 10 s, average | 4.1 | 4.4 |
| strong changes (threshold 20) | 12 | 14 |
| longest gap, threshold 12 | 4.7 s (4.3-9.0 and 45.3-50.0 s) | 4.7 s (4.2-8.9 s); 3.9 s (33.0-36.9 s) |
| longest gap, threshold 20 | 11.4 s (0-11.3 s) | 10.0 s (36.9-46.9 s) |
| first caption | 3.6 s ("WIR"); hook line uncaptioned | 1.6 s ("REICHEN") |
| first word | about 0.0 s | 1.08 s |
| pauses over 0.4 s between words (Whisper word times) | 16.2-16.7, 40.9-41.4, 43.5-44.7 (1.24 s), 51.5-51.9 | 13.2-13.6, 29.5-30.0, 35.1-36.5 (1.34 s), 52.7-53.5 |
| speech rate | 2.2 words/s | 2.0 words/s |
| integrated loudness | -17.0 LUFS | -17.1 LUFS |

* **Dead air:** none that is silent (the lowest mean level in a gap, 35.2-36.3 s in B, is -30 dB, so there is some bed or room tone); but 35.1-36.5 s in B is a 1.3 s speech pause with the speaker looking down and a static caption "18,95 EURO" held from 34.0 to 37.0 s. A has the same kind of pause at 43.5-44.7 s. I cannot tell from the file whether music or sound effects are present; I did not listen to the track.
* **Do cuts and graphics land on emphasis?** Some do: the counter ticks to "29" at 11.0-12.0 s while "29" is spoken (10.3 s); the 487,02 counter animates through 203,40 / 447,26 / 484,99 / 486,98 / 487,02 over 44.5-45.8 s during "wir landen bei ca. 490 bzw. genau"; the page enters at 26.2 s on "80 Böller"; the code card types in at about 49.0 s, about 0.9 s after "5MESCYT" (spoken 48.1 s). Some do not: the money rain starts at about 3.0 s while "500 Euro" was spoken at 1.9-2.7 s (about 1 s late, it lands on "perfekten Silvesterabend"); the framing step at 8.9 s lands on "36" (spoken 8.96 s), the one at 10.5 s is about 0.2 s after "29" (10.32 s).
* **Chaotic or repetitive?** Not chaotic. Repetitive: 80 % of the time it is the same frontal medium shot with a bottom-third caption, with the same small punch steps; there is no image of any product being used, no b-roll of fireworks, and one only-partly-readable page effect used three times (13.0, 26-33 s).

## 5. Top 10 changes an experienced short-form editor would still make to B

Module attributions are from reading the file list and the module docstrings; I did not trace the actual run, so treat them as likely, not confirmed.

| # | Second(s) | Change | Likely cause in the repo |
| --- | --- | --- | --- |
| 1 | 30.0-46.1 | Replace the unnamed rockets block and the stale 487,02 with the finale (GX012003 194-273 s, King of Bling, 100 Schuss, 35 s, with the real preview video from `02_scr` at about 1081-1106 s) and a payoff that says yes or no with the final cart (503,12 per `fakten.md`) | `editing_intelligence/domain/narrative.py`: `_assign` (roles), `_by_rules` (item choice by value); there is no check that a figure is the latest in the take set |
| 2 | 30.0-35.1 | Never let a price or caliber sentence play without its product name: name "Argento Shellrockets" in speech, caption or a card | `narrative.py` `_joins`, `_bound`, `_said` exist for this, but the figure sentence was chosen without its naming sentence; `motion_graphics_engine/domain/planner.py` made no product card for the rockets |
| 3 | 43.6-48.0 | Fix the junction "Aber wir landen bei ca. 490" and the order "Zwischensumme mit Rabattcode" before "mit dem Gutscheincode ... spart ihr maximal"; show the counter label large enough to read or drop it | `narrative.py` `judge_junction`, `_skeleton_order` (payoff before cta without a repair of the join) |
| 4 | 46.3-56.2 | Add the real ending: shop name or URL, "Link in der Beschreibung", comment question (GX012003 380-427 s); end on a stable face, not the head turn at 56.0 s | `narrative.py` `_by_rules` takes only one cta thought; the cta share (`_SHARE["cta"] = 0.16`) is about 9 s |
| 5 | 22.5-29.5 | Restore "Um die 75 Euro" and the Superböller tension (GX022002 139-170 s: "zwei Artikel gegen den Rest, Fehlkauf oder Jackpot"); explain "Schinken" or avoid it | `narrative.py` `_essence` / `_trim_to_fit` cut to the figure sentence |
| 6 | 28.6 s, 31.6 s | Page crop: keep the product title and price in view, enlarge the buy box and use more than 32 % of the height (for example 50-55 %) | `edit_plan_compiler/domain/punch.py` `_page` and `_screen_keys` (the look-closer narrows into the headline); `resolve_adapter/infrastructure/scripting.py` `_float_card(page=True)` |
| 7 | 12.5-16.2 | The ALPHA card: show the four minis (Alpha, Aeon, Aidos, Asoka) as a row, or cut the card; caption the four names; use one spelling (AHSOKA vs Asoka) | `motion_graphics_engine/domain/layout.py` (card layout: content in the top third, 70 % dead plate) and caption names from the transcript instead of the catalogue |
| 8 | 49.0-52.0 (and WERBUNG at all times) | Move the code card from 85-89 % height to about 60-70 %; the "WERBUNG" label stays in the top 12 % zone, so shift it down about 4 % or confirm the platform allows it | `motion_graphics_engine/domain/layout.py` zones / `profile.py` |
| 9 | 0.0-0.6, 34.0-37.0, 56.0-56.2 | Trim the headless first 0.6 s (start at the face); hold the reframe when the speaker looks down at the laptop (face at x 0.75-0.79) and when he leans out at the end (0.81) | `reframing_intelligence/domain/profile.py` (`shorts_talking_head`) and the start trim in `editing_intelligence/domain/tighten.py` / `cutpoints.py` |
| 10 | 3.0, 34.0-37.0 | Land the money rain on "500 Euro" (1.9-2.7 s) instead of about 1 s later; shorten the 1.3 s pause and the 3 s static "18,95 EURO" caption | `edit_plan_compiler/domain/punch.py` (`camera_arcs(emphasis=...)` snaps framing, not effect layers); `editing_intelligence/domain/pacing.py` / `tighten.py` |

## 6. Verdict

B is better than A, but not clearly. It is better on the story's seams (no orphan "finale Batterie" sentence, the total moved into a payoff slot, the hook line is captioned from 1.6 s, the ending is a complete sentence), on screen handling (page cut out without browser bar and taskbar, the speaker no longer covered by a strip) and on a slightly tighter face median; it is equal on cut density (4.4 against 4.1 visible changes per 10 s by a crude proxy) and on content (the same five or six fragments, about 56 s, none of the strongest moments from section 2); and it is worse on the face outliers (0.75-0.81 at 36 s and 56 s), on the 0.6 s headless first frame, and on about 10 s with no visible face. Its worst story fault, the unnamed rockets whose caliber and price read as attributes of the Superböller, is as bad as in A, and the payoff answers the hook with a superseded number. I would not publish B as is: a viewer cannot tell which product costs 18,95 EUR, the 500-euro question is answered only by implication and with a figure that the raw material itself overrides (503,12 EUR), the shop is never named in speech or text, and the code card sits in the bottom UI zone. With three changes (name the product at 30-35 s, replace the 30-46 s block with the finale and a clear verdict, add shop name plus comment prompt at the end) it would be publishable; the rest is polish.

## Table of measured numbers

| Measure | A | B |
| --- | --- | --- |
| duration | 58.89 s | 56.19 s |
| resolution / fps | 1080x1920 / 29.97 | 1080x1920 / 29.97 |
| words spoken (Whisper large-v3, int8) / speech rate | 128 / 2.21 per s | 111 / 2.04 per s |
| first caption | 3.6 s | 1.6 s |
| faces found in sampled frames (0.5 s step) | 98 of 118 | 88 of 113 |
| face centre x: min / p10 / median / p90 / max | 0.312 / 0.485 / 0.556 / 0.594 / 0.686 | 0.412 / 0.481 / 0.525 / 0.577 / 0.806 |
| share of faces with x in 0.45-0.60 / 0.40-0.65 | 87 % / 92 % | 89 % / 95 % |
| face centre y: median (min-max) | 0.345 (0.257-0.401) | 0.337 (0.260-0.419) |
| face width median | 0.31 | 0.32 |
| visible changes, threshold 12 / 20 | 24 / 12 | 25 / 14 |
| per 10 s (threshold 12) | 3, 4, 5, 5, 4, 3 | 3, 5, 5, 5, 5, 2 |
| longest gap without a change, threshold 12 / 20 | 4.7 s / 11.4 s | 4.7 s / 10.0 s |
| longest word-to-word pause | 1.24 s (43.5-44.7) | 1.34 s (35.1-36.5) |
| integrated loudness | -17.0 LUFS (LRA 2.7) | -17.1 LUFS (LRA 2.7) |
| page window size | strip with browser bar and taskbar, covers eyes (28.3, 40.0 s) | full width, y 34-66 %, no bar, speaker blurred (13.0, 26.2-33.1 s) |
| samples with no face detected (0.5 s step) | about 9 s (14.5-17.5, 28.5-31.5, 39-41 s: cards and strips covering the face) | about 10 s by design (13.0-16.2, 26.2-33.1 s: card and blurred page) plus about 2.5 s undetected (0-0.5, 37-38, 41 s) |
| code card vertical position | about 87 % | 85-89 % |
| WERBUNG label | y 8-11 % | y 8-11 % |

## Limits of this evaluation

* I did not listen to either Short; speech comes from a fresh Whisper large-v3 run (int8, CPU) and from burned-in captions. Whisper heard "Aber" at 43.6 s in B and "Gutscheincode FUNKE" at 51.9-53.8 s in A; the captions disagree in both places and I could not settle it. The ASR spelled the product names "Ion", "Eidos"; the creator's names (Aeon, Aidos) are from the shop and `fakten.md`.
* Source take and time for each B segment come from matching text against the repo's whisperx transcripts (`scratchpad/eval_baseline/tr_*.json`, produced by the pipeline earlier), not from frame matching, and I did not verify that picture and sound of a segment are from the same take offset. Times are good to a few seconds for the long segments (GX022002 105-120, 309.9-322.6).
* The raw transcripts have long silent gaps (for example GX012002 31-50 s, 335-360 s); I did not check whether speech is missing there or the creator is showing the screen. Moments I list as "missing" are the ones the transcripts contain; I could not judge delivery or facial expression of them except on a few frames.
* The face detector is a short-range BlazeFace model; I filtered low-score and oversize boxes, and false negatives (head turns, blurred frames) mean some outliers may be missing. Face statistics are from half-second samples, not every frame.
* The "visible change" count is a pixel-difference proxy and includes speaker gestures; the counts show relative density, not editor-made cuts. I did not read the edit list of either render.
* `fakten.md` and the briefing script disagree on net or gross figures and on counts (29 "verschiedene" spoken, 28 rows in the facts table, 505,75 against 503,12); I used `fakten.md` (gross, from the screen recording) as the reference for the final cart and flagged it as such. I did not recompute the cart from the screen recording.
* Phone readability is estimated from pixel heights of text on the 1080x1920 frame, not tested on a device. Platform UI safe zones (top 12 %, bottom 20 %) are the ones given in the task.
* Module attributions in section 5 come from reading file names, docstrings and a few function names; I did not run or trace the pipeline.
* I did not view B at full resolution at every second; between the 1 s contact sheets, the 0.25 s sheets (0-2, 12-17, 21.5-26.5, 42-47 s, 53-56 s) and nine full-size frames I looked at the rest only at 216 px width.
