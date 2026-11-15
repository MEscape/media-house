# Silence and speech quality metrics

Status: definitions and current verification evidence. Unmeasured outcomes are `null`/not measured,
never zero or a passing result. The evaluation unit and denominators must accompany every score.

## Required measurement contract

| Metric | Definition | Reporting requirements |
| --- | --- | --- |
| Precision | `TP / (TP + FP)` for proposed removable events | Undefined with no proposals; report event and duration-weighted variants separately |
| Recall | `TP / (TP + FN)` for reference removable events | Undefined if no removable reference events; report per category |
| F1 | `2TP / (2TP + FP + FN)` | Report abstention/coverage and protected-material errors alongside it |
| False removal rate | Count of executed removals that overlap protected/nonremovable reference material divided by executed removals | Also report protected duration lost / protected reference duration; proposal errors and executed errors are distinct |
| Missed unwanted-segment rate | `FN / (TP + FN)` | Count and removable-duration variants; exact denominator |
| Boundary error | Distance of predicted boundary to reviewer-accepted boundary interval; zero if inside | Signed offset to nominated boundary plus absolute p50/p95/max; exclude unmatched events from timing summary but report them separately |
| Speech damaged | Removed or audibly damaged meaningful reference speech duration / total meaningful reference speech duration | Structural removal and audible alteration measured separately; latter requires listening |
| Audible editing artifacts | Human-confirmed clicks, level holes, ambience steps or unnatural joins | Unique artifact count, per join and per minute; blind original/processed listening |
| Human correction time | Active review/adjust/restore time until accepted result | Separate annotation setup, playback, corrections and waiting; report rejected runs too |
| Processing time | Monotonic wall/CPU seconds by stage, plus total | Cold/warm caches; real-time factor `wall_seconds / decoded_audio_seconds`; hardware/load |
| Cost per processed minute | Total compute/API/energy cost / decoded input minutes | Publish rate assumptions, currency/date; no invented electricity or hardware price |
| Cost per accepted recording | All attempted processing and human review cost / accepted recordings | Undefined before any acceptance; includes rejected retries and rework |

TP/FP/FN refer to matching labeled removable events, not speech VAD frames. VAD frame confusion
metrics are a separate diagnostic task. A correctly detected intentional pause is not a TP for
removal. Uncertain labels are excluded from binary scores and reported as a separate coverage
denominator; excluding them must not hide where the system abstains or fails.

## Matching and statistical protocol

Proposed initial event matching: chronological one-to-one maximum-IoU matching with an IoU cutoff
of .5, fixed before scoring. This is a candidate evaluation rule, not a production threshold.
Partially shorten-able pauses additionally use reviewer-approved removable cores and retained-gap
constraints. A proposal touching protected speech is a preservation failure even if its IoU matches
a removable gap. Report onset and offset errors separately.

Use take/session-level bootstrap intervals for rate comparisons when enough independent sources
exist. Do not treat neighboring frames as independent trials. Publish counts when sample size is
too small for a credible interval. For zero observed failures, report the sample size and upper
uncertainty bound; zero observed failures is not proof of zero risk.

Record classifier calibration, selective precision versus automation coverage, preservation
violations and review load. Freeze tuning before held-out evaluation. A detector that predicts
all speech or an editor that preserves everything provides useful bounds, not a successful
optimization. Compare at similar accepted cleanup coverage or clearly state the tradeoff.

## Current measurements and limits

The following checks were run with the existing environment using `uv run --no-sync --offline`;
they do not install packages. Commands avoid real-model/download tests.

```powershell
uv run --no-sync --offline pytest tests/architecture -q -p no:cacheprovider

uv run --no-sync --offline pytest tests/unit/audio_intelligence tests/unit/audio_improvement `
  tests/unit/audio_mix_engine tests/unit/pacing_intelligence tests/unit/editing_intelligence `
  tests/unit/audio_visual_alignment tests/unit/spoken_truth tests/unit/transition_engine `
  tests/unit/resolve_adapter tests/unit/quality_control tests/unit/export_validation `
  -q -p no:cacheprovider

uv run --no-sync --offline pytest tests/unit/media_inspection tests/unit/media_library `
  tests/unit/review_orchestrator tests/unit/revision_engine tests/unit/caption_engine `
  tests/unit/resolve_export -q -p no:cacheprovider
```

The runs passed **385 architecture tests**, **1,282 audio/editing tests**, and **391 inspection,
library, review, revision, caption and export tests**: **2,058 total**. The architecture run took
1,044.23 s; the two unit runs took 133.31 s and 129.31 s respectively under concurrent machine load.
Ruff lint/format and strict mypy passed for the new diagnostic script. Detailed results and the
bounded characterization are recorded in [verification evidence](evidence/verification.json).
Tests run against the pre-existing dirty working tree; they do not isolate unrelated changes.

Repository-wide `git diff --check` also reported whitespace in an unrelated concurrently modified
motion-graphics file. This audit did not edit it; no repository-wide clean-diff claim is made.

The characterization script calls current functions and records current settings/versions. Its
synthetic results establish policy behavior. Optional real diagnostics compare the existing
acoustic and quality activity definitions on two excerpts, 45 s total. They do not score pause
intent, damaged phonemes, actual cut rendering or human preference. Excerpt analysis also changes
whole-file percentile context, so its output must not be called the full-recording baseline.

The completed bounded diagnostic processed two reference excerpts, 30 s and 15 s, and
confirmed unchanged source size/mtime. Detailed source-derived measurements remain in the private
report identified by the experiment plan. An initial harness call supplied 1-D samples to a
samples-by-channels API and failed after the first excerpt's acoustic analysis. The harness was
corrected and rerun; total decoded input including that failed attempt was 75 s. This was not a
production defect or a failed speech-quality test. No source cut or rendered edit was made.

The owner subsequently confirmed the source as Reference Project 001. Five detected inactive spans
were prepared for review from the existing report without further decoding; their human fields
remain empty. Project confirmation does not change the unmeasured accuracy or listening results.

[Synthetic characterization evidence](evidence/synthetic-characterization.json) reproduces 1.92 s
removed from the generic 2.5 s meaningful pause and .52 s removed from an unconfirmed .8 s gap
whose trim is marked `needs_review`. Both become two audio placements. These numbers characterize
current policy and frame rounding, not real speech damage or listening preference.

| Required quality outcome | Current result |
| --- | --- |
| Reference precision / recall / F1 | Not measured: no human-reviewed removable labels |
| Reference false removal / missed unwanted rate | Not measured |
| Reference boundary timing error | Not measured: no reviewed boundary intervals |
| Real meaningful speech damaged | Not measured |
| Audible editing artifacts | Not measured: no human audition |
| Human correction time | Not measured |
| Current end-to-end reference processing cost/minute | Not measured |
| Cost per accepted edited recording | Undefined: no newly accepted recording |
| External media/model API operations initiated by audit | 0; public technical documentation was browsed |
| Packages/models installed or downloaded | 0 |
| Production code/threshold/prompt/schema changes | 0 |

Historical ASR timings and RAM are described in the method comparison with their thread, alignment
and contention caveats. They are not new speech-edit quality measurements. Historical loudness,
transient and stream-offset measurements cannot fill the missing listening/false-removal fields.

## Proposed release gates

Hard requirements: no unapproved semantic cut; protected intentional material preserved; no
undeclared duplicate or missing meaningful word; no silent backend downgrade; current dependent-plan versions;
source originals unchanged; exact retained map and declared A/V offsets; passing architecture
checks. Any failed/unknown required check blocks automatic execution rather than implying success.

Numeric confidence, allowed boundary errors, human preference margins and automation coverage
targets must be selected after reviewing calibration data. Until then, context-sensitive removal
remains review-only. Final acceptance requires human listening and the complete delivered video,
not a shorter duration or a larger count of detected pauses.
