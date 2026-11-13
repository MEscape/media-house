# SELTIX reference measurements (first pass, 2026-11-13)

Scope: a small, measured first pass, not the full Phase-1 discovery of the master prompt. Four
public videos were downloaded at 1080p into a scratch folder (never into the repo), analysed with
`scripts/layer5/reference_metrics.py` (model-free: ffmpeg scene scores, ebur128, audio transients)
and looked at on contact sheets and 2-3 fps frame windows. Our own outputs were measured with the
same script, so every number below is comparable.

Nothing here copies a SELTIX asset. Only numbers and grammar are recorded.

## Videos measured

| id | channel | title (shortened) | length | why chosen |
| --- | --- | --- | --- | --- |
| MOc1yMnR3VU | main | most loved fast food in the USA ("Lohnt sich") | 24.9 min | worth-it test, sponsored, graphic cards |
| _Y1Q-XZFoQ8 | main | VIP luxury holiday New York ("Lohnt sich") | 24.6 min | worth-it test |
| lj0DVKaZGx4 | plus | I buy ALL scam ads | 22.5 min | shopping test, low-budget control group |
| 3-7n-E2B5kQ | plus | lost-and-found items of the railway | 17.9 min | shopping test, low-budget control group |

## Measured (observed) comparison

| metric | SELTIX main (2) | SELTIX+ (2) | our greenfield | our v6 (owner's last render) |
| --- | --- | --- | --- | --- |
| hard cuts / min | 14.0, 13.9 | 4.0, 3.9 | 5.5 | 4.5 |
| soft picture events / min (graphic in, zoom, move) | 30.2, 26.5 | 20.2, 25.9 | 5.3 | 12.7 |
| shot length median (s) | 2.5, 2.3 | 5.3, 5.0 | 3.6 | 5.0 |
| shot length p90 (s) | 10.6, 8.7 | 42, 48 | 22.8 | 23.3 |
| longest single shot (s) | 45, 47 | 170, 102 | 194 | 198 |
| longest stretch without any picture event (s) | 16.4, 8.9 | 15.3, 18.2 | **58.2** | 17.9 |
| integrated loudness (LUFS) | -17.2, -24.2 | -23.3, -16.3 | -14.0 | -12.1 |
| true peak (dBTP) | +2.0, +0.6 | +3.8, +2.1 | -1.4 | +0.4 |
| LRA | 7.1, 9.0 | 11.0, 9.6 | 1.7 | 2.9 |

Notes on reading it:

* Loudness of the downloads is the uploader's own master (YouTube serves the original AAC, no
  normalisation). It is not a target. Our -14 LUFS / -1 dBTP policy stays.
* "Soft events" count picture changes below the cut threshold: a card entering, a camera move, a
  fast handheld move. It over-counts handheld footage, so it favours a handheld reference. It is a
  rhythm proxy, never a quality score.
* Four videos. Survivorship bias applies. Nothing about retention is known.

## What the data says

1. **H10 (main vs plus isolates "premium"): partly confirmed.** The two channels differ in cut
   rate (about 14 against about 4 per minute) and in the long tail of shots (p90 about 10 s against
   about 45 s). Their share of soft events is similar. Our greenfield sits at the SELTIX+ level in
   cut rate and below it in events.
2. **No dead air:** every reference video has no stretch of more than 18 s without a picture
   event. Ours had 58 s. This is the clearest, cheapest gap.
3. **Footage, not graphics, carries most of the variety** (frames: several camera angles, close
   ups, B-roll, handheld motion). Graphics are sparse and restrained: one card template reused for
   each place (phone mock-up, name, rating, photos), a big-number sticker, small location tags.
   A pipeline cannot invent footage. With one fixed camera the variety must come from covers,
   cards and punch-ins made out of the material that exists.
4. **Consistency of the grammar:** the same card template for every item of a list (our "rank
   card + data card" does the same job).

## Not verified (do not treat as fact)

* H1-H9: no transcripts, no beat tagging, no tracked motion, no stem separation were done.
* Easing curves, overshoot, stagger and SFX lead frames of the references were not measured.
* Thumbnails and titles were not analysed.

## Targets this implies for the creator formats (proposed, to be confirmed by the owner)

| metric | proposed band | source |
| --- | --- | --- |
| hard cuts / min (talking + cover footage) | 8-14 | SELTIX main 14, MEsc favourites 4-7, brief 10-14 events |
| longest stretch without any picture event | <= 16 s | all four references <= 18 s |
| shot length p90 | <= 11 s | SELTIX main |
| longest single shot | <= 45 s | SELTIX main |
| integrated loudness / true peak | -14 LUFS / <= -1 dBTP | MEsc policy, unchanged |

## Our output after this pass (greenfield, same footage, same measurement)

| metric | before (greenfield 1) | after (run 6) |
| --- | --- | --- |
| graphics drawn | 29 | 48 (plus 10 as counting figures) |
| graphic requests reaching the edit plan | 8 | 33 |
| sound effects in the mix | 14 (with the owner's library) | 19, one file per slot |
| music cues | 15 | 15 |
| recorder window (OBS, YouTube Studio) in the cut | about 6 s | gone (about 1 s of player chrome stays) |
| speaker blurred under a side figure | n/a | fixed in the compiler (run 7) |
| hard cuts/min, soft events/min (picture analyzer) | 5.5 / 5.3 | 5.3 / 4.7 |
| longest stretch without a graphic | 58 s (3 tags in 90 s) | 50 s |

Reading it honestly:

* The picture analyzer does **not** move: small cards and counters do not change the picture
  enough to count as "soft events". It cannot see this kind of improvement. Do not read its flat
  line as "nothing changed": the graphics plan and the frames show the difference.
* The gap to SELTIX main (14 cuts/min, 26-30 events/min) is **not closed**. The footage is one
  fixed camera and a few packshots. Their rhythm comes from several camera angles, handheld
  motion and B-roll. The pipeline now fills every stretch where a figure, a date or a price is
  spoken, but a stretch of plain talk (the comparison, the legal terms) still has only the slow
  camera move. Closing that needs footage (a second angle, cutaways) or a decision to alternate
  the framing at jump cuts, which conflicts with the smooth-zoom request. It is left as a choice
  for the owner, not made silently.
* Sound sync could not be verified from the rendered audio: speech has about 100 transients a
  minute, so a window of +-0.5 s around any time holds one (chance level 97 %); the measured
  share within 2 frames (31 %) is not above chance (41 %). Sync stays a plan-level property
  (`sfx` cue lands 40 % into the graphic's entry); only a stem of the effects alone could prove it.

## Second pass (2026-11-13): seven main videos, two SELTIX+ controls, v0

Same model-free analyzer, numbers only in `seltix-evidence.json`. Main channel: `_Y1Q-XZFoQ8`,
`MOc1yMnR3VU`, `sHdS5FPh2bA`, `-EA31gcy1Js`, `pc0G_daQVGo`, `SP8u6lz5KgY`, `Ud5vQUyObwM`; control:
`lj0DVKaZGx4`, `3-7n-E2B5kQ` (SELTIX+).

| metric (observed) | SELTIX main (7) | SELTIX+ (2) | v0 (owner's v6) |
| --- | --- | --- | --- |
| cuts / min | 8.1 - 14.0 (median 11.8) | 3.9 - 4.0 | **4.5** |
| soft picture events / min | 18.6 - 40.0 | 20.2 - 25.9 | 12.7 |
| shot length median (s) | 2.3 - 4.5 | 5.0 - 5.3 | **5.0** |
| shot length p90 (s) | 8.7 - 18.9 | 42 - 48 | **23.3** |
| longest single shot (s) | 40 - 70 | 102 - 170 | **198** |
| longest stretch without any event (s) | 8.9 - 30.1 | 15.3 - 18.2 | 17.9 |
| quiet stretches >= 12 s | 0 - 11 | 3 - 6 | 2 |

Reading (observed, medium confidence; 9 videos, survivorship bias, no retention data):

1. **The cut-rate and shot-length gap is real and large**: v0 sits at the SELTIX+ "low-budget"
   level (about 4 cuts/min, 100+ s single shots), the main channel cuts about 2.5x as often and never
   holds one shot longer than about 70 s.
2. **Graphics are not where the main channel's density comes from.** Contact sheets of two videos
   (full length, one frame per 10-12 s): real footage in many places and angles, B-roll, a map opener,
   big kinetic text over black, a scrapbook map, and **one consistent card template** per list item
   (phone mock, name, rating, photo; "Startkapital" counter). Graphics are sparse, designed, consistent.
3. **Quiet stretches are not a discriminator** (main channel up to 30 s without a measurable event).
4. So "crazy amounts of motion graphics" is **not supported by the measurement** as a rate; what is
   supported: footage variety, frequent cuts, consistency of one card grammar, designed type moments.
   Motion quality inside a graphic (easing, overshoot, layers) was not measured on the references
   (needs frame-rate forensics of hit windows; planned, see `iteration-log.md`).

Target bands for a talking-head + cover-footage format (proposed): cuts/min 8-12, shot median
<= 4 s, shot p90 <= 15 s, longest shot <= 60 s. Our single-camera shoot can only reach them with
covers (packshots, screen recordings, archive, background plates) and punch-ins: a decision for the
editor (`editing_intelligence`), not for the graphics.
