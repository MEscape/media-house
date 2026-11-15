# Reference audio evaluation dataset

Status on 2026-11-14: **Reference Project 001 confirmed by the owner** as
`C:\Users\L14\Downloads\yt-video`. The owner's affirmative reply answered the source-identity
question. It did not approve production implementation or supply reviewed labels.
There are still **zero human-reviewed silence/cut labels**. No human judgment or category coverage
is fabricated below. Confirmation is recorded in [verification evidence](evidence/verification.json).

## Located source material and prior artifacts

| Material | Observed status | Interpretation |
| --- | --- | --- |
| `C:\Users\L14\Downloads\yt-video` | Exists; 52 files, 11,660,253,568 bytes at inventory time | Confirmed Reference Project 001; originals preserved |
| `01_cam` | 20 MP4 files: 14 talking takes, two reactions, four alarm gag clips | Filenames describe roles, not verified acoustic categories |
| Other source folders | Two screen recordings, archive footage, background fireworks, intro/outro MOVs and graphics | Potential sync/ambience cases; unreviewed |
| `C:\Users\L14\Videos\MediaHouse\lidl-nico-craft-final.mp4` | Exists, 1,871,038,869 bytes | Historical finished output, not approved silence ground truth |
| `...\lidl-nico-craft-final_proxy.mp4` | Exists, 38,001,003 bytes | Historical proxy, subject to its own encode timing |
| `...\lidl-nico-before-after.mp4` | Exists, 10,468,516 bytes | Comparison artifact; does not establish listening quality |
| Current desktop Media Library | Read-only SQLite inspection found zero media assets | No cached reference timeline to reuse from this library |
| `C:\Users\L14\.media_house_scratch` | Absent | Historical analysis/benchmark homes unavailable |

`docs/brief-to-cut.md:28` names the source project.
`docs/layer5/final-report.md:107` documents cleanup of analysis homes and test Resolve projects.
Its sound limitation at `:88` explicitly says nobody listened to the mix. Historical reports are
evidence of prior work, not fresh evaluation against today's dirty working tree.

## Existing samples and historical candidate windows

`benchmarks/model_audit/asr/bench_asr.py:47` uses the following ASR samples. They are possible
annotation starting points, not accepted labels:

| File in `01_cam` | Requested source interval | Purpose/status |
| --- | --- | --- |
| `lidlnico_talking_6.MP4` | 0–80 s | Prior number-dense ASR sample |
| `lidlnico_talking_9.MP4` | 0–58 s | Prior number-dense ASR sample |
| `lidlnico_talking_13.MP4` | 0–57 s | Prior number-dense ASR sample |
| `lidlnico_talking_12.MP4` | 110–170 s | Prior number-dense ASR sample |
| `lidlnico_talking_1.MP4` | Review around 55.3 s | Historical report described a 16.98 s retained pause; exact ground truth not supplied |
| `lidlnico_talking_2.MP4` | Review around 28.3 s | Historical report described a 4.74 s retained pause; exact ground truth not supplied |
| `lidlnico_talking_1.MP4` | Review around 11 s | Historical possible one-word false start; not newly adjudicated |

The first four request 255 s; the historical README reports 254.8 s actually extracted. Do not
substitute requested duration for decoded sample length. The script text is a proxy, not a
verbatim recording transcript. `benchmarks/model_audit/asr/README.md:63` concludes proxy WER cannot
reliably rank the heavily paraphrased material and disfluency recall remains unknown.

`benchmarks/lidl_kw46/gold_plan.json` contains authored pause/breath/intentional-silence instructions.
Creative instructions are not measured waveform annotations. They may become intent evidence
after a reviewer confirms their relationship to the actual recordings.

## Coverage ledger

Each row currently has **missing reviewed examples**. Presence in the underlying recordings is
unassessed unless separately noted. A filename, historical comment or synthetic test cannot
establish represented coverage.

| Required category | Human-reviewed examples | Material status |
| --- | --- | --- |
| Clear/digital silence | 0 | Unassessed; historical pause windows available |
| Room tone | 0 | Unassessed |
| Natural sentence pauses | 0 | Unassessed |
| Long intentional/emotional pauses | 0 | Unassessed; creative instructions available |
| Breathing | 0 | Unassessed; BREATH labels in code are not labels for these recordings |
| Filler words | 0 | Unassessed |
| Hesitation | 0 | Unassessed |
| False starts | 0 | Historical candidate near talking_1 11 s, unverified |
| Repeated speech | 0 | Unassessed |
| Background noise | 0 | Unassessed |
| Recording defects | 0 | Unassessed; do not manufacture defects and call them reference examples |
| Speech with music underneath | 0 | Unassessed; finished mix must not be mistaken for raw source |
| Different speaking speeds | 0 | Unassessed; annotate per excerpt |
| Different noise levels | 0 | Unassessed; measure with reviewed speech/nonspeech regions |
| Different recording quality | 0 | Unassessed; preserve device/profile provenance |

If human inspection finds a category absent, mark `missing_in_source` and obtain approved additional
material. Synthetic robustness probes may supplement that category but cannot replace real labels.

## Proposed label schema

The following is an empty template, not an example with invented timestamps:

```json
{
  "schema_version": 1,
  "project_identity_confirmed": true,
  "dataset_status": "awaiting_human_annotation",
  "sources": [],
  "segments": [],
  "reviewed_segment_count": 0
}
```

Each source record must include immutable source identity/content fingerprint, Media Library ID
where registered, chosen stream/channel, sample rate, timebase, duration, stream origin and any
proxy/conform mapping. Keep client media, transcripts and raw diagnostics outside version control;
use existing Media Library contracts for actual application assets. Evaluation manifests must
reference originals or derived excerpts without introducing a competing media store.

Each reviewed segment requires source start/end, earliest/latest acceptable boundary ranges,
physical class, intent class, recommended action, retained-gap interval if relevant, human reason,
reviewer identity, review timestamp, certainty/uncertainty, adjacent speech references and affected
picture/captions/story anchors. Multiple physical labels may overlap. Explicitly mark unsupported
or ambiguous cases; they must not default to removable.

## Human review and split protocol

1. Use the owner-confirmed project above; establish preferred delivery style for annotation.
2. Prepare bounded derived review excerpts with at least enough preceding/following phrase context;
   keep exact source offset/sample mapping and hashes. Never overwrite originals.
3. A human listens to original audio and inspects waveform/video, then labels safe boundary ranges,
   intent and action. Record breathing and uncertainty explicitly.
4. A second reviewer checks high-risk removals and disagreements where feasible. If only one
   reviewer is available, report that limitation; do not claim inter-rater agreement.
5. Separate calibration and held-out evaluation by take/session, not adjacent windows of the same
   utterance. Freeze labels/configurations before comparison.
6. Blind and level-match rendered A/B comparisons. Rate naturalness, content, artifacts and sync;
   preserve rejected proposals and time spent correcting them.

This agent can supply review candidates and reproducible diagnostics, but cannot honestly create
human-reviewed ground truth or claim to have performed a human listening session.

## Prepared detection review candidates

The existing two-excerpt diagnostic yielded five inactive-mask runs of at least 300 ms. Two runs
have both boundaries inside their excerpts; three touch an excerpt boundary and are censored.
These are model/rule observations, not human labels or proposed automatic cuts. Inactivity does
not establish digital silence, intent, safe word boundaries or expendability.

The review manifest and worksheet are kept with private diagnostic artifacts at:

```text
%LOCALAPPDATA%\media-house-audits\speech-quality-20261114\review-candidates.json
%LOCALAPPDATA%\media-house-audits\speech-quality-20261114\review-candidates.csv
%LOCALAPPDATA%\media-house-audits\speech-quality-20261114\review-instructions.txt
```

The manifest references original files without copying, trimming or changing them. It records the
diagnostic artifact hash, prepared-WAV hash, 20 ms grid, source size/mtime, review context and
boundary censoring. Ground-truth classification, action, boundaries, reasoning and reviewer remain
empty. All candidates default to preservation pending review. The CSV is an annotation input,
not an accepted edit decision list or an alternative application media store.

Review complete interior runs first. Censored runs need original-source context beyond the
diagnostic window before either boundary can be accepted. Do not infer absence of speech from
an inactive mask or treat three-decimal timestamps as sample-accurate measurements.
