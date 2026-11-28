# Evaluation: Pyroteam Short v19 (vs v13)

Read-only, visual and measured. 1080x1920, 58.6 s, 29.97 fps. Basis: 1 fps contact sheets, full-res frames at the times cited, ffmpeg scene and silence detection, and the raw whisper transcripts of the long takes. I did NOT run ASR on v19's own audio. Speech is inferred from burned-in captions plus the raw transcripts, so it is not verified on the audio. Times are seconds in the Short. Pixel values are in 1080x1920 coordinates, taken from 540x960 frames and doubled, so they are accurate to about 10 px.

## The five complaints

| # | Complaint | Verdict | Evidence |
|---|---|---|---|
| 1 | Not all important moments | **Not fixed** | The Short holds 3 products (Superböller 15.8-19.5, Shellrockets 28.8-30.7, King of Bling 43.6-45.5), the 512,65 counter (~46-50) and the code (~50-52). Missing: the cart size (the "36 Artikel / 29 verschiedene" line is gone), the finale hook, the mini batteries, the fun items, Candy Mountain, the Medusa add-on, and any answer to "do 500 EUR suffice". v13 had the batteries and the cart counter and v19 dropped them. King of Bling is the only addition. |
| 2 | VFX not full frame height | **Fixed** | Money rain (~1.0-3.5 s): notes touch y=0 and y=1920 (frames 1.2 s, 2.0 s, 2.6 s), 100-230 px notes across the full width. In v13 it was a small cluster at the head. |
| 3 | Screen recordings not full height | **Fixed, but they are useless as content** | Cuts at 15.78/16.48/19.49, 28.83/29.96/30.70, 43.64/44.78/45.51. Each recording is full-bleed, 1080x1920 (100 % of height). But each is a landscape page cropped to a vertical slice, and each is on screen for only 0.7-1.2 s. The slice cuts text: "Für dieses Produkt bekommst Du 1…" and "In den Warenk…" (30.3 s); "…Ro", "79,95 pro 1" (44.6 s). The price is readable in the frame but gone in about 1 s. The Shellrockets price frame is covered by caption and lower third (30.3 s: "DIE ARGENTO SHELL ROCKETS" sits on the "3,16 € pro…" line). Total screen-rec time is about 3.5 s of 58.6 s. |
| 4 | Motion graphics not centred | **Fixed horizontally, partly overall** | Shellrockets card x 320-760 (centre 540), y 980-1170. King of Bling card x 320-760, same. Counter card x 150-930 (centre 540), y 830-1110. Studio product card (17.2 s) centred. Code chip (~50-52 s): x ~350-770, y ~1650-1700, which is in the bottom UI zone of YouTube Shorts and small. Cards are small (41 % of width) and sit on the chest at 56 % height, so they are centred but not prominent. |
| 5 | Never said it is Pyroteam Store | **Fixed, with a weak spot** | "PYROTEAM STORE / pyroteam-store.de" title at 0-3 s and again ~55-57 s. Captions "UNTER PYRO-TEAM-STORE.DE ERREICHBAR" (~9-13 s). The raw source has "Bestellt wird bei Pyro Team Store" and "pyro-team-store.de". The title at 0-3 s is partly hidden by the rain and sits on the speaker's neck. The closing title (56 s) lies over his chin and mouth while he looks away. Captions spell it "PYRO-TEAM-STORE.DE", the title "PYROTEAM STORE": the spelling is inconsistent. |

## Facts check (fakten.md)

- 5MESCYT, 5 % rabatt, Shellrockets 18,95 EUR, King of Bling about 80 EUR (79,95), Superböller "75 Euro" (74,95): correct.
- **Wrong:** the counter reads "NETTO-WARENWERT 512,65 Cent" (about 47-50 s). 512,65 is the GROSS cart subtotal before the code (fakten.md: Zwischensumme inkl. USt.), so "Netto" is false, and the unit "Cent" is wrong. The creator misspoke it in the raw take ("512,65 Cent", GX012003 310-323) and the system copied the slip onto a graphic. It also counts up through "456,05" on screen first (~46 s), a number that appears nowhere in the facts.
- The code card types "5MESC" then "5MESCYT"; the final text is right. The "5MESCYT" caption duplicates the card.
- "Pyro Team Store" in speech: the raw take has it; I could not confirm it in v19's own audio.

## Top 10 remaining problems, ranked by harm to a viewer

1. **No payoff, no story.** The hook asks "Reichen 500 Euro?" and the Short never answers. It ends on "5 % Rabatt" with no verdict. The "512,65" shown has no relation to 500.
2. **Product coverage is thin and loosely joined.** Three products in 58 s, no cart overview, the mini batteries are gone, and "Schinken" is never explained. A viewer cannot tell what the 36 packs are. The word "Feuerwerk" appears in no caption.
3. **The first 15.8 s are only a talking head.** The first product visual comes at 15.8 s, the Short's first cut (the rain only decorates the speaker). The hook is "Reichen 500 …" and then shop and URL talk (~8-13 s). A Shorts viewer decides in 2-3 s, and nothing happens between 4 s and 15 s except captions.
4. **Dangling reference.** "Ob das Budget **bis dahin** durchhält, rechnen wir zusammen durch" (~6-8 s). "Dahin" pointed at the cut finale, so it points at nothing. "Die 75 Euro … einen kompletten Schinken" (14-16 s) starts mid-sentence: raw "Um die 75 Euro" lost "Um".
5. **Wrong graphic: "Netto-Warenwert 512,65 Cent"**, a factual and labelling error on the most important number in the video (see above).
6. **Screen-recording crops are not legible.** 0.7-1.2 s each, slices cut mid-sentence, text overlaid by captions and lower third. The King of Bling recording shows a black YouTube embed, and the card and caption cover its only product image (44.6 s). The studio card at 16.5-18.4 shows the box but no price.
7. **Ending is flat.** The last 3 s (~55.5-58.6): the speaker looks away and reaches for the camera, with the title across his chin and mouth. No spoken "Link in der Beschreibung", no comment prompt. The code chip sits low in the platform UI zone.
8. **Captions wander.** The x position changes per phrase (70-300 px from the left in the sheets, "REICHEN", "UNTER", "WO WIR" left; "KALIBER" etc. off-centre), y 55-75 % of height, and some cover hands and the card region. "UNTER" shows 3 times in a row (~9-11 s), which reads as a stutter. They are readable (yellow/white with outline), but not consistent.
9. **Graphics over the speaker.** The rain covers his face at 2.0 s and 2.6 s and the WERBUNG tag. At 36-37 s he leans out of the centre (face at x ~130-400 of 540) and the card stays put on the chest. The Shellrockets card has a glitch: an empty card with a clipped label (~35.6 s, "Shellrockets" cut at the bottom edge).
10. **Joins.** Every cut is hard and un-bridged; the speaker's position jumps at 19.5, 30.7, 45.5 (distance from camera and head size change). No dead air (no silence over 0.35 s at -35 dB; loudness -14.0 LUFS, range 2.7 LU), so pace is fine.

## What makes a viewer swipe away

Seconds 4-15: a man talking about a shop and a URL, with no product, no number and no stakes. A second swipe point follows at the end, when the question is never answered.

## Would I publish it?

**No.** Mechanically the engine got complaints 2, 3, 4 and 5 right, and the frames are cleaner than v13. But as a viewer-facing video it is worse than v13 on story (it lost the cart, the batteries and the item count) and it carries a visible numeric error (Netto / Cent). Before publishing: fix the label (Brutto/Zwischensumme, €), restore a spoken "500 EUR for a full cart" bridge and a verdict line, hold each screen recording at least 2.5 s without caption collision, and end before the speaker turns away.

Frames: scratchpad/eval_v19/ (f/ = 1 fps sheets, h/ = full-res frames).
