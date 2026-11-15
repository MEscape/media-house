# Open questions (state 2026-11-15)

## For the owner

1. **Rate the baseline.** Watch `C:\Users\L14\mh-aldi-out\v0\ALDI_baseline_v0.mp4` and score the seven checklist items of
   `pipeline-context.md` 1-5. Without it the baseline has only machine numbers.
2. **Reference clips.** 13 effect clips from `12_yt-referenz` were copied to `04_arc` so the pipeline can use them as B-roll.
   Keep them in the benchmark (muted, credited, never as story), or take them out? They are third-party; a test render is not a release.
3. **Brand kit.** Intro, outro, fire plate and background fireworks are not in the folder and not in Media House. Put them into
   `Documents\MediaHouseAssets\brand` so Media House owns them? The baseline has none.
4. **"Cut event".** The checklist asks for 10-14 per minute. Does a slow zoom count, or only a cut, a punch-in, a graphic
   entering, a cover shot? The metric needs one definition.
5. **Remote AI for this material.** The video is not sponsored. May transcript text or audio go to a hosted model
   (transcription, take selection), or stay local as for Lidl?
6. **Model download.** The face model was never downloaded (`--allow-model-download`). Allow it once?
7. **Missing material.** No screen recording, no packshot for Heavy Metal Reloaded and Time Machine. Supply, or accept the gap?
8. **Approval.** May E1 and E2 of the backlog be built on a branch? Production code is untouched until you say so.
9. **Audit depth against the usage limit.** The remaining investigations cost allowance. Order them, or drop some:
   Layer 1-2 (transcription, picture), timeline and delivery, wiring map, formats, model inventory and research.

## Technical, not yet answered

- What the two "unfilled slot" cuts removed (GX01 483.2-486.0 s, GX03 436.4-438.1 s).
- Whether `--opportunities` produced anything in E0 (no trace in the log).
- Why inspecting a 4 GB file takes 19 minutes.
- Whether a sentence is cut at a chapter boundary in E0.
- Whether the mix sounds right (bed level, three genres); nobody listened.
- Whether Resolve's playback rate warning ("wanted 29.97, Resolve has 24") has any effect; the delivered file is 29.97.
- Run-to-run stability of the same command.
