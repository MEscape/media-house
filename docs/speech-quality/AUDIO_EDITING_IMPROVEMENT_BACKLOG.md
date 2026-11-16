# Audio editing improvement backlog

This is the first-priority production-quality initiative. Entries are proposals, not completed
production fixes. All implementation requires the explicit approval requested by the user.
Avoid detector replacement before preservation/approval safety and reference labels exist.

## Ordered backlog

| ID / priority | Concrete problem and proposed change | Evidence / owner | Acceptance and dependencies |
| --- | --- | --- | --- |
| A01 / P0 | Preserve full meaningful/protected pauses unless a current explicit decision authorizes adjustment. **Revised 2026-11-16 (I-204):** the owner's chosen edit style is that decision. Shorten pauses to per-class targets; keep only truly protected classes whole (laughter, unheard speech, explicit manual/brief hold); give reveal/payoff/figure beats a fixed beat | `editing_intelligence/domain/assemble.py:382`; pacing/editor semantics; [register](INVESTIGATION_REGISTER.md) | Protected classes intact; reveal beat honored under tight style; manual SHORTEN can authorize; no detector tuning |
| A02 / P0 | Separate review candidates from accepted retained pieces; enforce approval through compile/execution | `assemble.py:427`, `:746`; `media_pipeline/application/compile_source.py:74` | Unconfirmed/low-confidence trim changes preview only; accepted timeline unchanged; missing/stale approval blocks execution; approve/reject/adjust covered end-to-end |
| A03 / P0 | Obtain human boundary/intent labels for the owner-confirmed Reference Project 001 | Confirmed source folder and missing-label ledger; unlabelled review worksheet prepared | Reviewed removable/protected/uncertain intervals, category coverage and held-out split; requires human annotation |
| A04 / P0 | Guard lexical and restated-number cleanup against meaningful speech loss | `editing_intelligence/domain/speech.py:25`; `assemble.py:507`, `:593` | Intentional emphasis/stuttering/responses retained; number retake verified by actual words or reviewed; no inference of expendability from activity alone |
| A05 / P0 | Carry trustworthy per-word timing provenance/uncertainty | `audio_intelligence/domain/builder.py:124`; Groq `:174`; `snap.py:27` | Provider times never misrepresented as forced alignment; raw/refined times retained; unsafe interpolation cannot pass automatic boundary gate |
| A06 / P1 | Unify exact endpoint rounding and prove VFR/source-clock mapping | Editor/compiler/builder/mixer/Resolve timing audits | Half ties, negative origins, 44.1/48/96 kHz, NTSC and actual VFR fixtures; lengths from quantized endpoints; no cumulative gap/overlap |
| A07 / P1 | Make selected enhanced dialogue actually reach delivery with exact lineage | `media_pipeline/application/executors.py:800`, `:838` | Explicit source selection, unchanged source originals, timestamp/stream mapping, cache reuse; test final audible content comes from chosen derived asset |
| A08 / P1 | Implement real speech-safe join/room-tone validation and backend capability gate | Mixer fades existing clips; Resolve NOT_APPLIED | No claim of crossfade without overlap; rendered join/sample checks and human listening; raw versus baked delivery explicitly distinguished |
| A09 / P1 | Add cut-specific waveform/context A/B review and complete reversible history | Global review exists; default `NoPreview`; rollback incomplete | Original/proposed playback, accept/reject/adjust/restore; exact versions; restore dependent captions/tracks/transitions/specification; check playback availability before dependencies |
| A10 / P1 | Build reproducible scorer and experiment records on reviewed data | Metrics/reporting contract | Event matching, protected overlap, boundaries, speech damage, artifacts, time/cost/coverage; missing values remain unknown; no script-WER substitution |
| A11 / P1 | Compare deterministic local floor/hysteresis/duration challenger | Current global p10/p95 and 20/50 ms disagreement | Frozen calibration/held-out takes; same input and budget; lower false removal at useful accepted cleanup; production settings unchanged until result accepted |
| A12 / P2 | Compare neural VAD and alignment-assisted protection | Existing pyannote; Silero/WebRTC research | Explicit approved dependencies/weights/revisions; CPU/RAM/RTF; per-category speech misses and boundary uncertainty; no automatic VAD-to-cut conversion |
| A13 / P2 | Localize recording defects with conservative deterministic features | Current global quality proxies and impulse-only events | Time-local clipped/attenuated clipping, hum, level changes, dropouts and transient candidates; actual source category labels; consonants/ambience preserved |
| A14 / P2 | Verify restoration guards/latency and make required final checks binding | `audio_improvement/application/improve_audio.py:225`; ffmpeg latency assumption | Required failed/unknown checks block automatic accepted output; installed filter latency tested; bypass/rollback and clean-media behavior preserved |
| A15 / P2 | Fingerprint implicit VAD/snap/model and selected-source identities | WhisperX package-only identity; snapping defaults | Reuse correct existing library assets; config/model changes invalidate only necessary layers; no second store |
| A16 / P2 | Add local rendered lip/content-sync and caption/music integrity validation | Current QC global offsets/duration | Source landmarks at joins and late timeline; declared J/L exceptions; complete final video review; no graphics-transient score treated as lip sync |
| A17 / P3 | Evaluate contextual/ML review assistance for residual ambiguous cases | Intent taxonomy and held-out errors | Evidence-linked suggestions only; no speech rewriting; explicit budgets/privacy; measurable reduction in correction time over deterministic review |

Source paths are under `src/media_house/modules/`.

## Implementation status (2026-11-16, branch `speech-quality/integration`)

The owner approved implementing the whole backlog. Each slice was built by a specialist on its
own branch, merged and re-tested. "Done" means implemented with automated tests on synthetic
fixtures. Human listening, rendered review and the A03 label benchmark are still outstanding
(see the end of this section).

| ID | Status | Where |
| --- | --- | --- |
| A01 | Done (revised policy) | Protected gaps: laughter, unheard speech, manual KEEP; manual SHORTEN authorizes; beats stay the authorized style (`sq/w1a`) |
| A02 | Done | `Trim.applied`, per-trim/per-decision approve, reject, adjust and restore; stale detection; compile refuses unsettled removals; `EditConfig.accept_review_trims` run policy (`sq/w1a`); exact request replay `PlanRequest` (`sq/w3a`) |
| A03 | Waiting on owner | 21 private clips prepared; labels missing |
| A04 | Done | Intensifier/emphasis repeats, answer words, emphasised fillers to review; restated figures auto only on matching digits (`sq/w2a`) |
| A05 | Done | `WordTiming` FORCED_ALIGNED/PROVIDER/INTERPOLATED/SEGMENT_ESTIMATE, raw and refined times, per-word guards and confidence (`sq/w1b`, `sq/w2a`) |
| A06 | Done | `shared/types/rounding.py` half-up on exact fractions everywhere; lengths from quantized endpoints; VFR trims flagged "needs conform" (`sq/w1c`) |
| A07 | Done | `dialogue_source` auto/original/enhanced with sample-alignment proof and lineage; the mix plays the selected derived file (`sq/w1d`) |
| A08 | Done | Crossfade only with real overlap, per-end fade curves, room-tone beds from confirmed silences, NOT_APPLIED for raw Resolve audio, rendered-join click check (`sq/w1c`, `sq/w2d`) |
| A09 | Done | Cut review page: queue, waveform, original/proposed previews (system player; no QtMultimedia in Essentials), accept/reject/adjust/restore, history, stale and inexact warnings (`sq/w2b`, `sq/w3a`) |
| A10 | Done | `scripts/speech_quality/score.py`, `bench_detectors.py` (private output only) (`sq/w1e`) |
| A11 | Done, not default | `local_hysteresis` activity challenger, selectable by `AcousticConfig.activity_detector` (`sq/w1e`) |
| A12 | Done, not default | Silero VAD adapter behind `VoiceActivityDetector`, optional extra `vad` (`sq/w1e`) |
| A13 | Done | Time-local clipping, hum, level steps, dropouts and clicks in `AcousticMeasurements.defects` (`sq/w1e`) |
| A14 | Done | Binding delivery gate, clean-media bypass, `sample_aligned` check, measured denoiser latency (`sq/w1d`) |
| A15 | Done | Snap and VAD settings in fingerprints; analysis versions bumped. The default alignment weights revision is not pinned (follows the WhisperX version) (`sq/w1b`) |
| A16 | Done | Per-join A/V offset, caption-over-removed-audio, stale sidecar, soundtrack version and ducking checks (`sq/w2c`); pipeline wiring (`sq/w3b`) |
| A17 | Deferred | Needs residual errors from A03 labels before any ML assistance is justified |
| A18 | Done | `0024e49` |
| A19 | Done | `0024e49` |
| A20 | Done | Pause classes intra/sentence/question/reveal, asymmetric `min_tail`/`min_lead`, breath rule (`sq/w2a`) |
| A21 | Done | Typed `RetakeKind` EXACT (auto) / POSSIBLE (review) (`sq/w2a`, `sq/w3a`) |

Pre-existing defects found and fixed on the way: missed speech between two sentences was dropped
(`sq/w1a`); a restored verdict came back on the next replan (`sq/w2b`); the mixer cut sources
by stream samples while ranges are on the container clock, shifting late-starting audio (`sq/w3b`).
Two failing mix tests and one sync test were out of date, not the code (`sq/w2c`, `sq/w2d`).

Still required before claiming quality: owner labels (A03) and the benchmark run, then
promotion or rejection of A11/A12; a rendered video judged by the owner; human listening to
joins and room tone.

## Added 2026-11-16 (round 2, see [register](INVESTIGATION_REGISTER.md))

| ID / priority | Concrete problem and proposed change | Evidence | Acceptance and dependencies |
| --- | --- | --- | --- |
| A18 / P0 | Pacing advice can lengthen a pause beyond the edit profile's own keep. Advice may only shorten: `keep = min(keep, advised.keep)` | `editing_intelligence/domain/assemble.py:407`; `pacing_intelligence/domain/speech.py:384`; `top_10_ranking` sets only `dead_air` | Under `creator_ranking`, a 1.0 s confirmed-silent gap keeps no more than a 0.7 s one; existing pacing-advice tests updated |
| A19 / P1 | Automatic path never selects the tight style. Map video type to edit profile (ranking to `creator_ranking` numbers), add `edit_profile` to `AUTO_KEYS`, add a brochure profile | `media_pipeline/application/executors.py:382`; `media_pipeline/domain/auto_brief.py:44-55`; `editing_intelligence/domain/profile.py:357` | An auto-briefed ranking video gets the tight profile with no hand setting; recorded in plan fingerprint |
| A20 / P1 | Per-class pause targets and asymmetric word guards replace the single `hold`/`keep/2` | `assemble.py:385`; `cutpoints.py:131-176` | Proposed tight targets: intra-sentence 100 ms, sentence end 150 ms, after question 250 ms, before rank/price/payoff 350 ms; at least 60 ms after a word end and 40 ms before an onset; 12 ms fade kept. Thresholds stay proposals until A03 labels and listening confirm |
| A21 / P1 | Script-conform retakes become manual CUT overrides with no review; `spoken_truth` retakes unused by the editor | `production_project/domain/conform.py:307-353`; `media_pipeline/application/executors.py:328` | Exact retakes auto; partial or low-overlap retakes review; one retake source of truth |

A02 update: `editing_intelligence/domain/wishes.py:293` (`_kept_span`) now makes covers follow
retained pieces too, so an unapproved trim also moves B-roll. The 2026-11-14 draft patch
(private, `speech-preservation-implementation\speech-preservation.patch`) is reusable only in
part: keep `Trim.applied` and applied-only cutting; rewrite protection, CUT handling and the
version gate (I-203).

## First approval request: bounded implementation

Reference Project 001 is confirmed. Remaining prerequisites: review labels and complete
unchanged-baseline and controlled-comparison gates. Proposed branch/worktree: `audit/speech-preservation`.
Scope: **A01 and A02 only**, with focused
regression tests and architecture verification. Preserve current raw/derived media and all unrelated
dirty workspace changes. Use existing contract/history structures where possible; if enforcing the
boundary requires a broader contract change, make that concrete and review it before expanding scope.

Expected behavior change: meaningful/protected silence remains complete; review-required cuts can
be previewed but cannot silently alter executable placements. Existing tests that explicitly expect
meaningful shortening must be changed to the new approved preservation behavior. No new detector,
model, threshold sweep, prompt, dependency, database schema or mass processing belongs in this patch.

Validation: low/unknown confidence; missing silence evidence; meaningful gap of .8/1.5/2.5 s; explicit
approved adjustment; stale approval; reject/restore; compile/build integration; linked A/V and caption
mapping; existing unaffected behavior; architecture and affected unit suites. Human acceptance of
rendered speech remains a separate required stage after labels/audition material exist.

The user requires approval in execution-order priority 7 and strict-change-control section 14.
The initial audit and this concrete proposal do not grant implementation permission.

## Sequencing and definition of done

Complete A03 reference confirmation/annotation and the baseline/comparison gates first, without
changing originals. A01/A02 are then the first implementation slice, after explicit approval.
A04/A05 follow with reviewed content cases. A06–A10 make actual rendering and review trustworthy.
Only then promote a winner from A11/A12. Add A13/A14 restoration work where observed defects justify
it; A15/A16 support reproducibility and final verification. A17 is optional and last.

For each accepted patch: respect hexagonal layer imports; use other modules only through
`application.contracts`; reuse inspection and Media Library; preserve original media; record
provenance; pass `uv run --no-sync --offline pytest tests/architecture` and affected checks. Test
modules independently with fakes and together through real contracts. Numeric confidence thresholds
remain experimental until held-out false-removal and listening evidence supports them.

Initiative completion requires an accepted reference dataset, comparable experiments, useful cleanup
with preserved content/delivery, artifact and local-sync evaluation, complete-video review, reduced
human correction effort and documented total cost. This investigation alone does not satisfy those
production-quality success criteria.
