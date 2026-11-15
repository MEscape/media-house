# Optimization experiment plan

This plan is reviewable work for the requested first-priority initiative. Production changes,
model/dependency installation, new downloads, schema changes and expensive processing remain
unapproved. No future experiment is described as already successful.

## Execution state and gates

| Priority | Status | Evidence or dependency |
| --- | --- | --- |
| 1. Discover | Source inventory and real call paths documented | Inventory, pipeline map and source-search evidence |
| 2. Understand | Conflicting policies reproduced; perceptual error prevalence unknown | Current tests and synthetic characterization |
| 3. Evaluate Reference Project 001 | Identity confirmed by owner; human ground truth pending | Review candidates prepared from existing diagnostics; they cannot replace labels |
| 4. Research | Primary-source comparison completed as conditional design work | Does not select a measured winner |
| 5. Design | Proposed architecture, review policy and acceptance conditions documented | No production changes |
| 6. Benchmark | Real cut-quality benchmark pending | Need frozen labels, permitted models and listening review |
| 7. Improve | Awaiting explicit approval | User's execution order and strict change control |
| 8. Validate complete media | Pending approved implementation and human audition | Unit tests alone do not satisfy this gate |
| 9. Iterate | Pending measured comparison | Stop by marginal accepted benefit/cost, not elapsed effort |

Research/design proceeded on independently observable code while project/annotation clarification
was pending. The owner subsequently confirmed the project identity; annotations remain missing.
This does not skip the reference-evaluation gate for implementation or claim it passed.

## Completed bounded characterization

`scripts/speech_quality/characterize_current.py` invokes current production functions and existing
test fixtures. It changes no production behavior. Default mode runs three editing-policy and three
feature-level activity cases. Optional reference mode decodes only:

- `01_cam/lidlnico_talking_1.MP4`, 45–75 s.
- `01_cam/lidlnico_talking_2.MP4`, 23–38 s.

The two windows total at most 45 s. It runs installed Praat/NumPy/SciPy acoustic analysis and the
existing quality split, without ASR/neural VAD, downloads, external APIs, rendering or actual cuts.
Temporary WAVs are removed by their managed temporary-directory lifetime. Originals are read only.
Decoded excerpt SHA-256, source size/mtime, package versions, relevant source hashes and stage
times make the diagnostic reproducible. Source stat equality is not a full original-file hash.

The owner has now confirmed this source directory as Reference Project 001. These excerpts use
their own percentile context, unlike a whole-file analysis. They cannot be
called full-recording baseline decisions. Activity-definition differences do not establish which
method is correct. Detailed client-derived diagnostics belong outside the repository:
`%LOCALAPPDATA%\media-house-audits\speech-quality-20261114\current-characterization.json`.

Reproduce synthetic characterization from the repository root:

```powershell
uv run --no-sync --offline python -m scripts.speech_quality.characterize_current
```

Reproduce the optional bounded source diagnostic, saving private output outside the repository:

```powershell
$auditDirectory = Join-Path $env:LOCALAPPDATA 'media-house-audits\speech-quality-20261114'
New-Item -ItemType Directory -Path $auditDirectory -Force | Out-Null
uv run --no-sync --offline python -m scripts.speech_quality.characterize_current `
  --reference-dir 'C:\Users\L14\Downloads\yt-video' |
  Set-Content -LiteralPath (Join-Path $auditDirectory 'current-characterization.json') -Encoding utf8
```

This reproduction depends on the confirmed source path still existing and installed FFmpeg/Praat.
It never auto-installs missing requirements. Do not pass a different project without documenting
its source manifest and windows.

After confirmation, the five measured inactive spans were organized into a private review manifest
and CSV, with empty human-label fields and explicit censoring for excerpt-edge spans. This reused
the existing diagnostic JSON and decoded no additional media. Review instructions identify both
the need for independent full-context annotation and the risk of anchoring labels to detector
boundaries. No candidate was accepted and no cut was performed.

## Controlled comparisons to perform after prerequisites

| Run | Candidate | Controlled inputs | Question and limits |
| --- | --- | --- | --- |
| E0 | Unchanged current implementation | Frozen source/stream/preparation/config and label split | Establish actual detection, cut policy, boundary and rendered-output baseline |
| E1 | Deterministic local floor, hysteresis and minimum durations | Same decoded waveform and protected word/intent evidence | Improve robustness without replacing semantics; compare floor transitions and quiet phonemes |
| E2 | VAD challenger | Same source; explicit existing pyannote, Silero and optionally WebRTC identities | Compare speech false negatives and removal safety at matched coverage; model availability requires approval |
| E3 | ASR/alignment-assisted protection | Same transcript revisions or separately declared recognition experiment | Preserve speech/uncertainty and measure boundary errors; do not confound transcription changes with VAD changes |
| E4 | Context-aware classification | Same timed candidates; explicit speaker/style/intent preferences | Reduce editorial false removals; human intent remains authoritative; no remote model by default |
| E5 | Hybrid pipeline | Same held-out labels, budget and review workflow | Compare accepted naturalness, cleanup, correction time, artifacts, sync and total cost |
| Safety control | Preserve all source | Same original material | Establish unprocessed content/sync/naturalness reference; does not count as successful cleanup |

For E0 first record decisions without executing them. Audition/render only approved candidates in
an isolated environment. Run all methods on identical reference intervals; preserve original
sample rate/channels for restoration and render testing even if analysis uses mono 16 kHz.

## Experiment manifest

Record run ID/time; repository commit plus dirty-file hashes; reference dataset/label revision;
source content hashes, library IDs and clock metadata; exact excerpt mapping; source profile;
package/FFmpeg/model/checkpoint revisions; prompts if any; VAD thresholds and all padding/hysteresis
settings; ASR/alignment/fallback policy; random seeds/deterministic settings; hardware/threads/load;
cache state; confidence/calibration version; complete cut decisions and protected spans; retained
source map; renderer/encoder versions; metrics and uncertainty; listening reviewer; correction time;
direct and human cost assumptions; acceptance and rejection reasons.

Do not silently mix raw and snapped word times. Record optional stage absence rather than treating
it as a negative event. Separate cold model load from warm inference and retained-cache runs.
Never claim exact hardware-independent determinism for an untested GPU/provider stack.

## Bounded budget and stopping rules

Start with small approved excerpts, not all 11.66 GB of media. Suggested first comparison budget:
the existing approximately 255 s ASR sample set plus enough reviewed context to cover protected
pauses and boundaries. This is a proposal, not authorization to process those clips now.

No default LLM pass, cloud job, new package or model download is needed for policy enforcement or
initial deterministic scoring. Any later model experiment names its weights, dependency changes,
maximum input minutes, compute/API limit and output path before execution.

Reject any candidate with unapproved content removal or failed synchronization. Tune on calibration
takes only. Freeze a candidate, score held-out takes, perform blind level-matched context listening,
then inspect complete video. Report ties and inconclusive results honestly. Continue only when a
measured residual problem warrants complexity and the expected reduction in correction cost exceeds
the added processing/review cost under explicitly stated rates.

## First proposed implementation slice

After the reference baseline and controlled comparison gates are complete, and only with explicit
approval, use an isolated branch/worktree to:

1. Preserve full meaningful/protected pauses unless a current explicit user decision authorizes
   a particular adjustment.
2. Keep unapproved trims as review candidates; preserve source in the accepted/executable timeline
   and refuse compilation/execution if unresolved required decisions are lost.
3. Add focused cross-contract regression checks for both rules, then run architecture and affected
   unit suites. Change existing tests that intentionally assert the unsafe policy only as part of
   that approved behavior change.

No model, threshold tuning, enhancement rewrite or schema migration belongs in that first slice.
The current working tree is dirty; isolation must preserve the relevant reviewed working changes
without discarding unrelated edits. Do not reset or automatically commit the owner's work.
