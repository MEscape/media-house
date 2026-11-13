# Judge calibration (2026-11-13)

Test: 16 stills (8 SELTIX references, 8 v0 frames), shuffled, labelled A-P, scored by an independent
reviewer (subagent that never saw the origin or the code) on the six still-judgeable dimensions of
`rubric.md`. Key kept outside the repo.

| set | frames | mean score | target |
| --- | --- | --- | --- |
| SELTIX reference | 8 | **2.85** | >= 4.5 |
| v0 baseline | 8 | **2.40** | <= 3.0 |

**Verdict: not calibrated.** The judge ranks the right way (reference above v0) but the gap is small
and the reference does not reach the anchor for "5". Causes found, in order of weight:

1. **The references' graphics are template cards too.** The phone-mock card of the restaurant videos
   (frames F, M) scored 3.0: "standard template, tiny source line, no footage". This is what the
   rubric calls an anti-pattern. Measured fact (see `seltix-discovery.md` and the reference sheets):
   SELTIX's strength is not decorative motion graphics, it is *one consistent template per list item*,
   real footage variety (angles, B-roll, places) and story. A rubric that scores single graphic stills
   cannot rate that.
2. **Stills hide motion.** Motion quality, rhythm and sync are 4 of the 10 dimensions and cannot be
   judged from one frame. The owner's impression of "crazy amounts of motion graphics" may be motion
   that a still does not show.
3. **Frame selection errors of mine:** 6 of 16 frames contained no designed graphic (5 v0 frames show only
   the WERBUNG bug, 2 reference frames are plain footage: wrong time codes). They score about 2.0 by
   construction and dilute both sets.
4. **Not blind in practice:** the WERBUNG bug and the speaker identify v0.

**Consequences (decisions):**

* Absolute scores stay on the scoreboard but are marked *uncalibrated*; iteration decisions use
  **pairwise** calls (A vs B, which is better and why) as the rubric already prescribes.
* The calibration set is rebuilt from **graphic events** (frames at the hit plus filmstrips of the
  motion), not random stills: next step once more renders exist.
* A reference-style dimension is added to the rubric: **consistency of the template across a list**
  (the same card grammar for every item) and **footage variety**, because that is what the measured
  reference does and what a single-camera shoot must replace with covers, packshots, screens and
  archive clips.
* The owner's target ("about 1000") is not a measurable reference quantity; the measured reference is
  documented honestly in `seltix-discovery.md` and the final report.
