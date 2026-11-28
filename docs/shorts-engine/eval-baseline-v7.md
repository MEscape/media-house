# Independent evaluation: Short v7 baseline (pyroteam-store)

File judged: `/mnt/c/Users/L14/mh-pyro-out/v7short/short_v7_final.mp4` (1080x1920, 58.89 s, 29.97 fps, -14.0 LUFS integrated, true peak -1.5 dBFS).
Made with `cfg.json`: `edit_excerpt_mode: narrative`, excerpt hint 40-58 s, `pacing_strategy: high_energy`, `fx_style: creator_fun`, `--sponsored`, deterministic policy (no remote AI).
Evaluator did not edit the repo, did not run the pipeline, did not touch Resolve. I did not listen to the audio: speech was verified from the stored word-level transcripts of the takes mapped onto the final timeline, and cross-checked against the burned-in captions on the frames (they agree word for word). Timeline-to-source mapping comes from the timeline specification of run 6 (`timeline_specification` asset 0237764e...). All Short timestamps below are seconds in the final MP4.

## Summary (10 lines)

1. The Short is a 59 s collage of 14 jump-cut fragments from three different takes. It has no consistent story: hook, price teaser, mini batteries, Superböller, a rocket price, and a coupon code are glued together without a through-line.
2. The hook question "Reichen 500 Euro...?" (0.3-2.3 s) has no caption, starts under a hand wave over the face, and is never answered. The false payoff "wir landen bei ca. 490 / genau 487,02" arrives at 11.3-14.4 s before any viewer knows a discount code exists.
3. Four sentences are broken or lack a referent: 24.4 "...die 75 Euro haben wir hier einen kompletten Schinken", 32.0 "Unsere finale Batterie plus diese Böller... Guthabens", 38.7 "Mit einem Kaliber von 38 mm", 41.6 "Die kosten 18,95 Euro". The last spoken line, 57.9 "spart ihr maximal", is cut off mid-thought and fades out at 58.5-58.9 s.
4. The big strongest moments of the long form are absent: the discount-code reveal ("Cheatcode", GX012002 ~201-224 s), the King-of-Bling finale (GX012003 ~194-272 s), the "Fehlkauf oder Jackpot" Superböller verdict, the Tweet-Tweet-Boom scare, the Tape-Match "Klebeband mit Schwarzpulver" fact, and the "Tippfehler" 10-shots-under-6-euro line.
5. Screen recordings are placed as a ~32 % tall horizontal strip in the middle of the frame (y 0.34-0.66), covering the speaker's eyes and mouth; page text is roughly 16-30 px at 1080 px width, not readable on a phone. Two cover shots show the wrong product (Asoka page while the speaker says "Albert Alpha", 14.4-14.8 s).
6. The two full-screen product cards (14.75-17.3 s ALPHA, 28.6-30.8 s SUPERBÖLLER) put a small packshot in the top 25 % and leave roughly 65 % of the vertical frame empty dark grid for 2.2-2.6 s each, while the speaker, who is still talking, disappears. No price on the Superböller card.
7. Speaker framing is mostly good (face centre x 0.50-0.60 in most frames, head top at 18-31 % of frame height) but wanders to x 0.31-0.33 and 0.66-0.68 at 41.7-45.3 s where he looks away from the camera for ~3 s of dead air under a stale "18,95 EURO" caption.
8. Visual change rate is about 27 events per minute (13 camera cuts, plus overlays), but the changes are mostly not tied to spoken emphasis; the longest stretches with only captions on screen are 31.9-38.7 s, 45.3-52.2 s and 52.2-58.9 s (about 6.7-6.9 s each).
9. There is no ending: no CTA, no payoff, no outro; the intended `mesc_outro.mov` is not in the picture.
10. Top fix: re-select the content around one arc (hook question, discount-code reveal, one or two products with price, the verdict) and cut at sentence boundaries; second: stop covering the speaker with tiny horizontal screen strips and empty product plates.

## 1. Content / recall

### What the Short actually says (verified, mapped from word timestamps)

| Short time | Source | Words spoken |
|---|---|---|
| 0.3-10.7 | GX012002 1.4-12.8 | Reichen 500 Euro für einen perfekten Silvesterabend. Wir haben einen kompletten Warenkorb voll mit Artikeln. Wir haben über 36 Artikel, 29 verschiedene davon. |
| 11.4-13.6 | GX012002 229.6-232.6 | Wir landen bei ca. 490 Euro bzw. genau gesagt 487,02 Euro. |
| 14.5-18.0 | GX012002 287-296 (three fragments) | Albert Alpha, Aion, Eidos und Ahsoka. |
| 19.0-20.3 | GX012002 296.6-299.2 | Die kosten je 4,50 Euro. |
| 21.7-23.8 | GX012002 302.9-306.0 | Richtig billige Biester, die es in sich haben. |
| 24.4-31.0 | GX022002 105.7-113.7 | (um) die 75 Euro haben wir hier einen kompletten Schinken. 80 Böller, Super Böller 2 von Funke. |
| 32.0-37.8 | GX022002 139.2-145.9 | Unsere finale Batterie plus diese Böller sind fast ein Drittel unseres gesamten Guthabens. |
| 38.7-39.8 | GX022002 272.8-275.7 | Mit einem Kaliber von 38 mm. |
| 41.6-42.5 | GX022002 309.8-313.6 | Die kosten 18,95 Euro. (then about 3 s of silence) |
| 45.5-51.3 | GX022002 322.4-329.3 | Pro Rakete sind wir dabei fast 3 Euro, also deutlich teurer als die meisten Batterien, wenn man es auf den Schuss runterrechnet. |
| 52.3-58.9 | GX012003 388.4-395.1 | Und mit dem Gutscheincode 5MESCYT spart ihr maximal. |

Note: this is far from the intended script (`pyroteam-transcript.md`). The Short contains none of S01's hook structure, S02's shop/code explanation, S14's final bill or S15's CTA. Only the loose themes of S01, S03, S05, S07 and S15 appear; S04, S06 and S08-S14 contribute nothing (judged by topic).

### Better or missing candidate moments

Caveat: whisper segment times for the long takes drift (the transcript metadata itself warns of words lasting 5-22 s), so the ranges below are good to roughly +-5 s for "where to look" and must be re-snapped to word boundaries before use. Ranges inside the clips the Short already uses were verified against the frames.

| # | Source and time (approx.) | What is said | Why it would work as (part of) a Short |
|---|---|---|---|
| 1 | GX012002 ~201-224 | "Jetzt kommt der Cheatcode für euch. Ich habe nämlich einen Rabattcode... 5 % auf den gesamten Warenwert... Und dann kommen wir um die 20 Euro billiger." then 229-232 "ca. 490 bzw. genau 487,02" | The only real turn in the budget story. It is also the commercial point of the video. The Short shows 487,02 (11.3 s) without the cause, and the code (52 s) without the effect. Together they form a 20 s hook-to-reveal block. Check: this take says "5MESKYOUTUBE", the last take says "5MESCYT"; the Short shows 5MESCYT. The owner should confirm which is valid. |
| 2 | GX012003 ~194-272 | "Unter allen Artikeln jetzt die Batterie, das Finale mit dem höchsten Preis... King of Bling für 79,95, fast 80 Euro... rasante Schussfolge, einfach geisteskrank... Brenndauer 35 Sekunden und 25 mm... Aber meine Freunde, 100 Schuss. Stellt euch das mal vor, der Himmel brennt." | A natural climax with a number (100 Schuss for under 80 EUR) and a visual (the product video). The Short mentions "unsere finale Batterie" at 32.0 s without ever naming or showing it (the viewer cannot know it is King of Bling). Note the script names it "Candy Mountain", the takes say "King of Bling": the script and the shoot disagree. |
| 3 | GX022002 ~96-121 and ~158-170 | "Jetzt tatsächlich schon der zweitgrößte Posten... Um die 75 Euro haben wir hier einen kompletten Schinken. 80 Böller... Zwei Artikel gegen den Rest... Ob das ein Fehlkauf war oder kompletter Jackpot, wird sich an Silvester zeigen, aber ich bin da relativ zuversichtlich." | Setup, number, and open verdict in 20 s, with a strong creator phrase ("Schinken", "zwei Artikel gegen den Rest"). The Short takes the first half sentence (no "Um") and then jumps to the "fast ein Drittel" line, skipping the punchline. |
| 4 | GX022002 ~364-379 | "10 Schuss für unter 6 Euro. Klingt erstmal nach einem Tippfehler, aber wir kennen ja alle, Argento haut immer ein paar richtig geile, billige Batterien raus." | Price-shock claim with an instant reason to keep watching; ideal early beat. |
| 5 | GX012002 ~502-530 | Tweet Tweet Boom: "harmlose Fontäne, denkt man zumindest. Dann hohes Pfeifen und am Ende bam, riesige Cracklingwolke. Wenn du dir das zum ersten Mal erzündest, bist du schon echt erschrocken und baff." | Surprise structure (calm, then bang) plus a personal reaction line; a classic short-form mini-story. Not in the Short. |
| 6 | GX022002 ~51-73 | Tape Match: "Klebeband mit Schwarzpulver drin, um die Batterien miteinander verleiten zu können... ich baue mir um 0 Uhr immer ein Verbundsfeuerwerk zusammen... 17,95 Euro, auch ein guter Preis." | A little-known fact that surprises non-experts and explains a 36 EUR line item. Not in the Short. |
| 7 | GX012003 ~1-8 and ~33-48 | "Also ich muss mich korrigieren, wir haben natürlich noch eine fünfte 13-Schüsser. Die Hysteria ist auch die teuerste. 19,95 Euro... Lohnt sich da der Aufpreis? Ich würde sagen, auf jeden Fall." | An explicit question and an opinion, i.e. a verdict moment. The question-answer pair is a natural comment trigger. |
| 8 | GX012003 ~405-427 | "Und was ist euer Favorit? Schreibt es mal in die Kommentare... in Teil 2 packen wir die Bestellung aus." | The Short has no closing at all; this is the ready-made CTA and series teaser (the Short is explicitly labelled "Werbung" throughout, so a CTA is also needed for the sponsor link). |
| 9 | GX012002 ~127-132 | "Wir kommen bei einer Zwischensumme von 512 Euro ungefähr raus." | Supplies the missing "before" number that makes 487,02 meaningful (512 -> code -> 487). Missing in the Short. |

Reaction/humour moments from the memes list in the script (e.g. "Creator schaut von der Packung hoch") are not evidenced in the cam takes: the creator sits still and talks; I did not find (in the transcripts) a physical product-in-hand moment. Unverified: whether any take contains products in hand; I only checked the transcripts and the frames of the chosen shots.

## 2. Continuity (second by second)

| Second | Problem | Evidence |
|---|---|---|
| 0.0-1.3 | Opens on a hand wave in front of the face (frames at 0.5 and 1.0 s: palm covers the mouth). The hook words start at 0.3 s while the hand still crosses the frame. | frames 0-1.5 s |
| 0.3-3.5 | The hook question has no caption. The caption track starts at 3.5 ("WIR HABEN"). The first 3 s are therefore uncaptioned for sound-off viewers, and the money-rain overlay (0.7-4 s) is the only emphasis on "500 Euro". | frames at 0.5 s steps |
| 0.3-10.7 | The question "Reichen 500 Euro...?" is asked and never answered in the Short. Later "ca. 490 / 487,02" appears but without "Guthaben" or budget framing, so the viewer cannot map 487,02 to the 500. | speech map |
| 7.7-11.3 | Counter card reads "ARTIKEL 27" then "36" while the speaker says "über 36 Artikel, 29 verschiedene davon". Two different article numbers (36 and 29) with no word for the difference (packages vs. distinct articles). The count-up animation starts at 27 on the frame at 8 s, i.e. the viewer sees a wrong-looking number for a moment. | frames 8-10 s |
| 11.3-14.4 | Topic jump: "Wir landen bei ca. 490 Euro bzw. genau gesagt 487,02 Euro." has no antecedent ("landen" after what?). The discount code is not introduced anywhere before this. Stat card at 12.3-14.4 reads "ZWISCHENSUMME MIT RABATTCODE 487,02" (counts up from 484,96): the word "Rabattcode" appears only on the card, never in the speech. | frames 12-14 s |
| 14.4-18.7 | The names "Albert Alpha, Aion, Eidos und Ahsoka" are said with no lead-in such as "Miniserie von Albert / vier kleine Batterien" (that sentence exists at GX012002 ~279-284 but was not taken). Pronoun-like "Die kosten je 4,50 Euro" follows. The speaker is replaced by screen/card for ~3 s (14.4-17.8), so only the voice carries the list. | frames 14.2-18.7 s |
| 18.0 | Caption spells "AHSOKA" (and the speech map "Ahsoka") while the packshot at 19.9 s reads "Asoka": two spellings of the same product on screen. "Aion"/"Eidos" are ASR spellings of Aeon/Aidos: the pipeline's own cards are right, the caption track is not. | frames at 18-19 s |
| 24.4 | The clip begins mid-sentence: first audible word is "die 75 Euro...". The leading "Um" of "um die 75 Euro" is cut. "kompletten Schinken" has no referent and the product is named only at 28.7 s ("Super Böller 2 von Funke"). The price is "75 Euro" (rounded) but no card shows the exact 74,95 EUR. | speech map, frames 24-28 s |
| 31.0-31.9 | "Funke." is a one-word tail (clip 008, 1.2 s) cut away from the previous sentence; the picture shows the screen page for that second. | timeline clip 008 |
| 32.0-37.8 | "Unsere finale Batterie plus diese Böller sind fast ein Drittel unseres gesamten Guthabens." Neither "finale Batterie" (never named or shown) nor "Guthaben" (never introduced; the 500 EUR credit is not stated in the Short) has a referent. This is a mid-story sentence extracted from a story the viewer did not see. | speech map |
| 38.7 | Hard topic jump from Superböller/budget to "Mit einem Kaliber von 38 mm." The product (Shellrockets) is never named in the speech; only the screen strip at 38.7-41.5 s (tiny page text) shows it. | frames 38-42 s |
| 41.6-45.5 | "Die kosten 18,95 Euro." again without noun. Then about 3 s with no speech while the speaker looks down/left (frames 43-45 s) and the caption "18,95 EURO" stays on screen for 3 s. Dead air in a 59 s clip. | frames 42-45 s, word starts "Euro" 42.5 and "Pro" 45.5 |
| 45.5-51.3 | "Pro Rakete ... fast 3 Euro" is a clean sentence, but it refers to rockets that have not been named in the speech (see 38.7). Fact note: 18,95 / 6 = 3,16 EUR per rocket, "fast 3 Euro" is the creator's rounding down; the script has 2,65 netto. | speech map |
| 52.2-58.9 | "Und mit dem Gutscheincode 5MESCYT spart ihr maximal." The "Und" links the code to "auf den Schuss runterrechnet", which is a non sequitur. The code is said at 53.9, the benefit "5 %" (said at GX012003 ~397-405) is not included; "maximal" is left hanging. The audio fades from -4 dB at 58.2 s to -38 dBFS at 58.8 s, so the cut is soft but the sentence is still unfinished. | speech map, loudness curve |
| whole | Repeated information: "4,50" is shown three times at 19-22 s (speech, caption "4,50 EURO", packshot chip "4,50 €"); "18,95" appears as a caption for ~3.2 s (41.6-45.3 s) although said once; "5MESCYT" is said, captioned, and shown as a coupon badge at 53-58 s. Meanwhile real content (the verdict) is absent. | frames |
| whole | There is no payoff and no ending. The viewer does not learn whether 500 EUR suffices, which product is the finale, or what the speaker's verdict is. | all |

## 3. Composition (9:16)

Method: a face detector (MediaPipe BlazeFace, short range) was run on 118 frames (every 0.5 s) of the final video, plus visual checks on contact sheets every 0.5-1 s over the whole Short and full-resolution looks at 12-19 s, 26-32 s, 36-46 s and 48-59 s. Detections with score below 0.4 were discarded as false positives (a few hit the product card or the speaker's hands). Normalised coordinates, 0 = left/top.

- Face centre x (confident detections): median about 0.55; most frames 0.50-0.60. Range 0.31-0.68. Out-of-the-ordinary: 41.75-43.75 s x 0.32-0.45 (head at the left edge), 44.25-45.25 s x 0.62-0.68, 55.25-55.75 s x 0.39-0.41. These are the speaker leaning or turning away, and the crop does not follow (no wandering crop visible, but also no tracking).
- Head top (forehead/hair) at y 0.18-0.31 of the 1920 px height, i.e. 345-595 px of headroom above the head. That is generous but usable because the captions sit at y 0.62-0.66. Slightly high-in-frame during the zoomed-out shots (face width 0.23-0.28 at 1.75 s, 9.25 s, 52.25-52.75 s), larger (0.33-0.38) in the zoomed-in portions. Face width varies 0.23-0.38 within the same shot because of speaker movement plus the slow punch-in keyframes, which makes the apparent scale pump.
- No face cut-off at the frame edge in any camera-only shot. Hair/forehead is slightly cut at the top only in one detection (17.75 s, a false positive on the cover). I found no frame where the face is outside the frame.
- Screen-recording covers (14.41-14.75 s, 17.3-17.9 s, 27.9-28.4 s, 30.8-31.9 s, 38.7-41.5 s): the 1280x720 recording is cropped (window 0.0/0.11/1.0/0.84, as the run log states) and scaled to the full 1080 px width, giving a strip of about 510 px height (27 % of the frame) at y about 0.34-0.66. Consequences:
  - Sits right across the speaker's eyes/nose/mouth (the face is at y 0.25-0.40). Only hair and forehead remain visible (frames at 14.5, 40.0, 40.5 s). Speaker's eyes and mouth are hidden while the speaker is the only other source of visual interest.
  - The page text is tiny: the product title is about 30 px high and prices/body about 16-20 px on a 1080 px canvas. On a phone this is unreadable. The cropped top edge cuts the product title ("Argento Shellrockets Cal. 38mm 6-teiliges" is half cut at 40.0 s, "Funke Superböller 2 Tiger Bomb Schinken" at 29.5-31.5 s).
  - Above and below the strip, the cam image shows an awkward half-hidden speaker (head at top, belly/knees at bottom). It looks like a window pasted onto a person, not a designed split screen.
- Full-screen product cards (14.75-17.3 s ALPHA, 28.6-30.8 s SUPERBÖLLER): the packshot occupies y 0.04-0.27 in the top right-biased position, the name sits at y about 0.33; the remaining 65 % of the frame (y 0.40-1.00) is an empty dark grid with faint particles for 2.2-2.6 s. The first 0.6-0.8 s of each card is a completely blank plate (15.0 s frame: only "WERBUNG" tag visible). Dead area, tiny subject, no price.
- Side packshot card "Asoka 4,50 €" (19.9-22.7 s): about 15 % of frame width, left edge, over the speaker's torso; the text on it is about 14 px, unreadable. It names only Asoka for a price that applies to four products.
- Counter card (7.7-11.3 s) and stat card (12.3-14.4 s): readable, right-hand side at about y 0.50-0.55; these two are the best-composed graphics. They sit on the speaker's shoulder, not on the face.
- Coupon badge 5MESCYT (53.0-58 s): at y about 0.86-0.89, within the YouTube Shorts bottom UI area (title, channel, buttons cover roughly the bottom 15-20 %); likewise the "WERBUNG" tag at the top right sits in the top UI strip. Both are at risk of being covered in the real app. Unverified in-app; judged from the known platform overlay zones.
- Captions: large, bold, white/yellow with an emoji, centred at y 0.60-0.67, word-by-word. Readable. Two issues: the caption track starts at 3.5 s (no caption for the hook) and the caption for 41.6-45.3 s is a static "18,95 EURO" held through silence.

## 4. Editing density / retention

Hand count from the timeline specification and the frames (events = camera cut, cover/card on or off, new overlay graphic; word-by-word captions and emoji are excluded because they run continuously):

| 10 s window | Events (time) | Count |
|---|---|---|
| 0-10 | money rain 0.7; counter card 7.7 | 2 |
| 10-20 | cut 11.3; stat card 12.3; screen cover 14.4; ALPHA card 14.75; screen 17.3; cut back 17.75; jump cut 18.7; packshot chip 19.9 | 8 |
| 20-30 | jump cut 21.35; chip out 22.7; cut 24.4; screen 27.9; SUPERBÖLLER card 28.6 | 5 |
| 30-40 | screen 30.8; cut 31.9; cut 38.7 (screen cover in) | 3 |
| 40-50 | cut 41.5 (screen out); cut 45.3 | 2 |
| 50-59 | cut 52.2; coupon badge 53.0 | 2 |

- Total about 22-24 events in 58.9 s (about 23 per minute), of which 13 are camera cuts (13 per minute; average camera shot 4.2 s, median about 3.1 s). The density is very uneven: 8 events in 10-20 s, 2 in each of the first and the last 10 s windows.
- Longest stretches with only captions (no cut, card or overlay): 45.3-52.2 s (6.9 s), 31.9-38.7 s (6.7 s), 52.2-53.0 s plus 55-58.9 s after the coupon fades (about 4 s), and 0-0.7 s. The first camera shot is 11.3 s long (0-11.3 s) but carries money rain and the counter, so it is not "still". At 6.7-6.9 s the stills are not extreme for talking-head shorts, but they carry the least important content (price per rocket, code).
- Punch-ins: the timeline gives every long shot a two-key reframe (wide, then tighter, 0.905 / 0.78 / 0.86 window) for a slow zoom. The face-width numbers confirm the scale pumps (0.24 -> 0.34 -> 0.24 within 0-10 s), but I found no punch-in that clearly lands on a spoken emphasis (e.g. at "500 Euro" 1.0 s, "487,02" 13.3 s, "Schinken" 27.1 s, "80 Böller" 27.9 s, "fast ein Drittel" 36.2 s). The jump cuts at 14.41/15.58/17.75/18.69 s hit between the product names, which is sensible; the cut at 38.7 s and 52.2 s are topic breaks without a transition cue.
- Emphasis effects: the money rain (0.7 s) is on "500 Euro" and works; the counter and the 487,02 stat card are timed to the numbers (stat count 484,96 -> 487,02 finishes at the spoken "487,02", good). Everything after 20 s has no emphasis graphic at all, except the screen strips and cards which are product pictures, not emphasis.
- Wrong or weak enhancements:
  - 14.4-14.8 s: cover shows the Asoka page while the speaker says "Albert Alpha" (the log: "the line names asoka: its page" for the 287.2-293.2 range; the range actually spans Alpha, Aion, Eidos). Visible product and spoken product differ.
  - 15.0-17.3 s: card says ALPHA for the whole 2.3 s while "Aion" (16.0) and "Eidos" (17.1) are spoken; the "Asoka" page returns at 17.3-17.9 s. Only one of four products is ever shown correctly at the moment of being named.
  - 19.9-22.7 s: chip "Asoka 4,50 €" is the packshot for a sentence about four products. The run log says "Alpha/Aeon/Aidos share the price said at 20.0" but the card shown is Asoka only.
  - 28.6-30.8 s: SUPERBÖLLER card without price/count although "80 Böller" and "75 Euro" were just said (log: "Superböller named at 28.7: no price follows"). The speaker is hidden during this card; the sentence about "Schinken" is the most expressive facial/hand-gesture moment (frames 26.0-27.5 s, speaker gesturing) and is followed by a blank plate.
  - 38.7-41.5 s: Shellrockets page covers the speaker's face for 2.9 s while the speech names no product.
  - Money rain at 0.7-4 s is generic; fine for a "500 Euro" line, but combined with the waving hand and absent caption it makes the first 4 s busy and unreadable.
- Variety: only three visual modes (talking head, screen strip, product plate), no b-roll of the products, no product in hand, no sound-effect/zoom accents that I could verify (the log lists a sound design plan; not audited).
- Branding: "WERBUNG" tag stays top right for the full 59 s (correct for a sponsored video, `--sponsored`), but it competes with the platform UI at the top.

## 5. What an experienced short-form editor would still change (ranked)

1. **Rebuild the story, not the polish (largest harm: viewers leave at 15-25 s because nothing resolves).** Choose one arc, e.g. hook "Reichen 500 Euro?" (0-3 s, captioned) -> "Warenkorb 512 Euro" (GX012002 ~127-132) -> "Cheatcode ... 487,02" (GX012002 ~201-232) -> one price shock (Nobile "Tippfehler", GX022002 ~364-379) -> finale King of Bling 100 Schuss for ~80 EUR (GX012003 ~194-267) -> code + CTA (GX012003 ~388-407). The current selection of 14 unrelated fragments cannot be rescued by effects.
2. **Never end mid-sentence or without a CTA.** Finish "spart ihr maximal" with the 5 % sentence and the "was ist euer Favorit / Teil 2" line (GX012003 ~397-427) and give the last 1-2 s a hold on the code. Currently 58.5-58.9 s fades out mid-thought.
3. **Fix sentence-level cuts.** Snap every cut to a word boundary that starts a complete clause: add "Um" at 24.4 s, drop the dangling "Funke." tail clip (30.76-31.93 s) or merge it, drop "Mit einem Kaliber von 38 mm" without a product name, add the noun before "Die kosten 18,95 Euro".
4. **Remove the horizontal screen strip as the default product shot.** Either show the product image or the page crop at full vertical resolution with the key line (title + price) blown up to at least 60 px text height, or keep the speaker visible and place a lower-third product chip. The mid-frame strip hides the speaker's eyes and mouth and is unreadable.
5. **Redesign the full-screen product cards**: product large (50-60 % of frame height), name and price below it, no blank 0.6-0.8 s plate, and no hiding the speaker's voice-over for 2-3 s unless the card also carries the price. Currently 4.75 s (8 %) of the Short is an almost empty dark plate.
6. **Captions from frame 0**: the hook has none for 3.5 s. Also correct ASR names against the product list ("AHSOKA" -> Asoka, "Aion" -> Aeon, "Eidos" -> Aidos) and do not hold a price caption through silence (41.6-45.3 s).
7. **Cut dead air**: remove the ~2.5-3 s pause at 42.6-45.5 s (speaker looks away) and the hand wave at 0-1.3 s; start on the first word at full face.
8. **Match graphics to what is said at that second**: one card per named product (Alpha/Aeon/Aidos/Asoka at 14.9/16.0/17.1/18.0 s), a price card with the exact number when a price is spoken (Superböller 74,95; Shellrockets 18,95), and an "ARTIKEL 36" counter that does not start at 27 while he says 36. Introduce "Guthaben 500 EUR" and "Rabattcode" before 487,02 appears.
9. **Add emphasis accents on spoken punch words** ("Schinken" 27.1 s, "80 Böller" 27.9 s, "fast ein Drittel" 36.2 s, "Tippfehler"): hard punch-in plus a sound hit, instead of continuous slow zooms with no relation to speech; give the 45-52 s and 31.9-38.7 s stretches a visual (product close-up, counter, price bar).
10. **Safe zones and brand placement**: move the coupon badge (y 0.86-0.89) and the "WERBUNG" tag out of the platform UI zones; keep face x between 0.45 and 0.60 (the crop does not follow the speaker when he leans at 41.7-45.3 s and 55.2-55.8 s); consider a 5-10 % slower zoom cadence to avoid scale pumping.

## 6. Measured numbers

| Metric | Value | How measured |
|---|---|---|
| Duration | 58.89 s video, 58.92 s audio | ffprobe |
| Resolution / fps | 1080x1920, 29.97 | ffprobe |
| Camera clips (hard cuts between source ranges) | 14 clips, 13 cuts (11.34, 14.41, 15.58, 17.75, 18.69, 21.35, 24.39, 30.76, 31.93, 38.67, 41.54, 45.28, 52.19 s) | timeline spec |
| Camera cuts per minute | 13.2 | 13 / 58.9 s * 60 |
| All visible change events per minute | about 23 (22-24, hand count) | frames + timeline |
| Events per 10 s window | 2 / 8 / 5 / 3 / 2 / 2 (last window is 8.9 s) | hand count above |
| Average / median camera shot length | 4.2 s / about 3.1 s | timeline spec (14 clips) |
| Longest single shot | 11.34 s (0-11.34 s, with overlays) | timeline spec |
| Longest caption-only stretch | 6.9 s (45.3-52.2 s); 6.7 s (31.9-38.7 s) | frames |
| Source takes used | GX012002 (7 clips), GX022002 (5), GX012003 (1), GX032002 (0); screen recording (covers) | timeline spec |
| Source jumps | 14 fragments; source positions 1-13 s, 230-233 s, 287-306 s (GX012002), 106-146 s, 273-329 s (GX022002), 388-395 s (GX012003) | timeline spec |
| Share of time with screen-recording strip | about 5.5 s = 9 % (0.3 + 0.6 + 0.5 + 1.1 + 2.9 s) | frames |
| Share of time with full-screen product plate | about 4.75 s = 8 % (14.75-17.3 s, 28.6-30.8 s) | frames |
| Share of time the speaker is not visible or covered below the eyes | about 10.3 s = 17.5 % | frames |
| Empty (dark, no content) area during full-screen cards | about 65 % of the frame | frame measurement |
| Words in the Short | 122 words over 58.6 s, about 125 wpm net (about 2.1 words/s); contains one silent gap of about 2.5-3 s (42.6-45.5 s) | word map |
| Face centre x, confident detections | min 0.31, max 0.68, median about 0.55, 80 % of frames within 0.50-0.60 | BlazeFace on 118 frames |
| Face detection failures | 12 of 118 frames (10 %), all on card/screen-cover frames (about 6 s) plus a few low-score hits | BlazeFace |
| Head top y | 0.18-0.31 of frame height | BlazeFace |
| Face width | 0.23-0.38 of frame width, varying within shots | BlazeFace |
| Caption start | 3.5 s (first 3.5 s uncaptioned); captions continuous afterwards | frames |
| Wrong-product overlays | 1 clear (Asoka page at 14.4-14.8 s during "Albert Alpha"), 2 partial (Alpha-only card for four named products, Asoka chip for four prices) | frames + word map |
| Loudness | -14.0 LUFS integrated, LRA 2.6 LU, true peak -1.5 dBFS; audio fades from -4 dB at 58.2 s to -38 dBFS at 58.8 s | ffmpeg ebur128 |

Limits of this evaluation: no listening test; no check of music/sound-effect content or mix balance; whisper timings of the long takes are coarse (candidate ranges in section 1 are approximate); the frame-based face detector is a heuristic (false positives on cards, discarded); the "UI zone" remarks are based on typical platform overlays, not on an in-app check; the earlier runs (run_full1-5) were not compared.
