# Cutting and boundary precision audit

Finding: exact rational bookkeeping and useful word guards exist. They do not establish phoneme
safety, overlapping crossfades, or preserved sample timing in Resolve.

## Current path and units

| Layer | Evidence | Precision and limitation |
| --- | --- | --- |
| Analysis preparation | `audio_intelligence/infrastructure/ffmpeg_audio.py:66` | Mono 16 kHz PCM16; adequate analysis representation, not final restoration format |
| Acoustic measurement | `audio_intelligence/infrastructure/acoustic_extractor.py:328` | 20 ms hop; approximately 40 ms RMS support; adjacent samples are not independent timing evidence |
| Word snapping | `audio_intelligence/domain/analysis/snap.py:27` | 300 ms silence, 60 ms hangover; refines inferred boundaries, no phoneme guarantee |
| Candidate source range | `editing_intelligence/domain/ranges.py`; `timing.py:26` | Rational seconds from bounded-denominator float conversion; samples and CFR frames derived |
| Boundary selection | `editing_intelligence/domain/cutpoints.py:87`, `:131`, `:193` | 120 ms lead/200 ms tail, 40 ms aligned/100 ms estimated guards, shot/frame preference |
| Actual audio render | `audio_mix_engine/infrastructure/ffmpeg_graph.py:140` | Source sample trim if rate known; PTS reset, resampling, float, target-length trim, fades, sample delay |
| Resolve placement | `resolve_adapter/application/views.py:219` | Exact audio converted to frames; no subframe preservation in raw clip placement |

Paths are under `src/media_house/modules/`.

`cut_pair` splits retained gap across the outgoing/incoming sides and searches at most one second
from their words. Shot boundaries are preferred only inside the selected window. Known constant
frame rates permit snapping; variable or unknown frame rates do not receive source frame indices
at the editor range layer. This is a useful existing distinction that later Resolve mapping does
not consistently retain.

## Precision versus correctness

At 48 kHz, one sample is approximately 20.833 microseconds. At 25 fps, one video frame is 40 ms;
at 30000/1001 fps, approximately 33.367 ms. A 20 ms activity grid cannot establish which sample
ends a soft consonant. Storing a rational timestamp more precisely does not improve uncertain
acoustic evidence. A forced-aligned word may still have an incorrect boundary.

Current cutpoint confidence multiplies heuristic alignment, silence, available-window and word
confidence terms (`cutpoints.py:258`). Missing word confidence can avoid a penalty. It has not
been calibrated against false removals. Neither ALIGNED timing nor a heuristic .6 threshold is
permission to execute.

## Concrete discrepancies

1. Editor frame/sample rounding uses half-up (`editing_intelligence/domain/timing.py:54`). Compiler
   and timeline builder use half-even (`edit_plan_compiler/domain/timing.py:31`,
   `timeline_builder/domain/timing.py:27`). At exactly half a 30 fps frame, one rule chooses frame
   1 and the other frame 0. This is a deterministic edge case, not a measured late-video drift.
2. Mixer rescales timeline start and length separately using floating-point division
   (`ffmpeg_graph.py:149`). Its length is not always `rounded_end - rounded_start`. Nonmatching
   timebase/output rates can differ by a sample. Quantize endpoints once and derive lengths.
3. Raw Resolve audio placement is frame-based and reports fades/ducking NOT_APPLIED. Validate a
   baked-mix delivery, not just a timeline that contains fade instructions.
4. Restated-figure cuts bypass normal CutPoints and use activity boundaries/50 ms lead
   (`assemble.py:593`). They deserve the same boundary validation as other cuts.
5. Snapping keeps the old confidence/timing label after changing times. Per-boundary provenance
   and uncertainty must survive into the candidate and review screen.

## Fades, crossfades and room tone

Editor assembly adds 12 ms fades to cut audio. Transition planning adds speech-safe click guards
and larger crossfade requests. `audio_mix_engine/domain/build.py:304` converts automation into
fades on existing clips; `ffmpeg_graph.py:168` renders the envelopes. Adjacent clips that do not
overlap remain adjacent. Fading each to zero can soften a discontinuity while creating a level
hole; it does not synthesize continuous room tone.

An actual overlap requires verified non-speech handles and an explicit source/timeline mapping.
Equal-power curves are appropriate for some uncorrelated ambience; correlated signals can
produce a gain bump or phase interaction. Curve choice and duration need listening, not a universal
rule. Never overlap neighboring spoken words merely to make the waveform appear continuous.

## Proposed editing strategy, pending approval

Keep half-open source intervals `[start, end)` and exact rational seconds through the decision and
timeline layers. Use original sample indices where available. Choose one documented endpoint
rounding policy and test negative origins, half ties, mixed rates and long timelines.

Protect complete words, their uncertainty margins, necessary breaths and intentional pauses.
Generate a candidate only outside the union of protected spans. Refine safe nonspeech handles
using per-channel waveform level/slope and local spectral continuity. A nearby zero crossing can
help a join but does not establish a safe phoneme boundary, especially across channels.

Search pre/post-roll experimentally rather than adopting VAD timestamps verbatim. Initial
experiment ranges can bracket existing 40–200 ms guards; these are tuning candidates, not shipping
thresholds. Reject any proposed boundary that intersects uncertainty/protected speech.

Preserve picture on actual decoded PTS boundaries for VFR. Use existing proxy/conform facilities
only if their mapping back to source is retained and verified. For CFR, snap picture within a safe
speech window while retaining exact sample audio where the backend supports it. Explicit J/L
offsets must be intentional, represented and validated.

Render derived audition excerpts with original context, proposed join, and level-matched bypass.
Check sample length, repeated/missing content, per-channel discontinuities and local sync; listen
for consonants, breaths, level holes and ambience steps. No audible-artifact count is reported
until a person performs that evaluation.

## Existing verification and missing proof

`tests/unit/editing_intelligence/test_timing_and_cutpoints.py` covers rational timing, CFR/VFR
range distinction and synthetic word-safe windows. `test_pacing_input.py` demonstrates current
meaningful-pause shortening and review metadata behavior. Mix graph tests verify filter commands;
they do not prove a particular person's consonants survive.

Required future proof: annotated soft onsets/tails, sibilants/plosives, breaths, stereo phase
differences, 44.1/48/96 kHz, 25/29.97/30 fps, actual VFR, encoder priming, positive/negative origins,
J/L cuts, repeated trims, and final rendered video. Missing categories remain unmeasured.

FFmpeg supports separate sample-count and timestamp trimming; `atrim` itself does not reset PTS.
The current graph correctly follows trimming with `asetpts`.
[FFmpeg filter documentation](https://ffmpeg.org/ffmpeg-filters.html#atrim).
