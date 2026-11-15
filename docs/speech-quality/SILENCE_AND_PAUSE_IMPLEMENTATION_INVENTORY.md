# Silence and pause implementation inventory

Audit date: 2026-11-14. Base commit: `dc881796d790d1ee52ca7fb632e346613e1c5765`.
The working tree already contained substantial unrelated changes. This audit describes the
working files, not an assumed clean commit. Additional unrelated edits continued during the audit;
tests therefore describe the files loaded at execution time, not a frozen repository-wide snapshot.
The characterization records hashes of its directly relevant source files.
No production code, settings, prompts, dependencies,
database schemas, original media, or Resolve projects were changed.

## Reading this audit

This document indexes the other twelve required reports in this directory:

1. [Processing pipeline](AUDIO_PROCESSING_PIPELINE_MAP.md)
2. [Problem taxonomy](SPEECH_AND_RECORDING_PROBLEM_TAXONOMY.md)
3. [Current algorithms](CURRENT_DETECTION_ALGORITHM_AUDIT.md)
4. [Boundary precision](CUTTING_AND_BOUNDARY_PRECISION_AUDIT.md)
5. [Synchronization](AUDIO_VIDEO_SYNCHRONIZATION_AUDIT.md)
6. [Method comparison](DETECTION_METHOD_COMPARISON.md)
7. [False positives and negatives](FALSE_POSITIVE_AND_FALSE_NEGATIVE_ANALYSIS.md)
8. [Reference dataset status](REFERENCE_AUDIO_EVALUATION_DATASET.md)
9. [Metrics and verification](SILENCE_AND_SPEECH_QUALITY_METRICS.md)
10. [Experiments](OPTIMIZATION_EXPERIMENT_PLAN.md)
11. [Proposed architecture](IMPROVED_AUDIO_EDITING_ARCHITECTURE.md)
12. [Prioritized backlog](AUDIO_EDITING_IMPROVEMENT_BACKLOG.md)

Evidence notation: repository paths are relative to the repository root; `:N` identifies the
observed line. **Observed** means read in source or reproduced. **Risk** means a plausible failure
mechanism without a measured reference failure rate. **Proposed** means not implemented.
Passing synthetic tests does not prove perceptual audio quality. No human listening result is
claimed. Research sources and project measurements are kept distinct.

Broad lexical discovery covered source, tests, scripts, benchmarks and documentation. The
[Python search index](evidence/source-search-index.tsv) records 8,832 matching lines in 933 files
from 1,863 scanned Python files. It is a reproducible localization aid, not proof that each hit
runs. Actual wiring is separately traced below. `jg --help` showed searches use an external model
provider; local `rg` avoided sending source to a provider or triggering unapproved search cost.

## Highest-priority observations

| ID | Observation | Consequence |
| --- | --- | --- |
| S01 | `editing_intelligence/domain/assemble.py:382` deliberately shortens long pauses marked meaningful | Conflicts with the requested preservation policy; changing VAD alone cannot fix this |
| S02 | `media_pipeline/application/compile_source.py:74` forwards placements without cut executability | Review-required trims already affect the timeline; metadata is not an execution gate |
| S03 | `media_pipeline/application/executors.py:800` states enhancement outputs are not consumed downstream | Existing enhancement is not proof that exported dialogue uses improved audio |
| S04 | Default acoustic event registration includes impulse detection only | Breath/laughter/music vocabulary does not establish working classifiers |
| S05 | Frame/sample rounding differs across editor, compiler, mixer and Resolve | Exact source boundaries can move during translation |
| S06 | Dialogue crossfade instructions become fades on existing clips | Nonoverlapping clips do not acquire overlapping room tone |
| S07 | Reference identity is now owner-confirmed; manually reviewed silence labels remain unavailable | Accuracy, speech damage and listening improvements cannot yet be scored honestly |

Paths in the first six rows are under `src/media_house/modules/`.

## Implementations and actual consumers

All paths below are under `src/media_house/` unless explicitly stated. Seconds are source-relative
unless a row says otherwise. Tables describe the default wiring; optional paths are identified.

| Source and callable | Input / output | Algorithm and settings | Caller, usage and failure behavior |
| --- | --- | --- | --- |
| `modules/media_inspection/application/inspect_media.py:75`, `InspectMedia.execute` | Library asset ID / persisted inspection | Probe or packet-depth inspection; fingerprint includes prober/config | Pipeline inspection stage and standalone callers; cached full inspection can satisfy probe request; source immutable |
| `modules/media_inspection/domain/timing.py:95`, video timing; `:154`, audio timing | Packet timestamps / gap, overlap, duration facts | Rational timebase calculations | Inspection rules consume findings; timestamp discontinuity is not waveform-dropout proof |
| `modules/media_inspection/domain/rules.py:705`, timing rules | Inspection / warnings | Timestamp gaps/overlaps | Inspection report; no speech editing |
| `modules/audio_intelligence/application/prior_inspection.py:16` | Library metadata / known duration and offset | Reuse stored inspection, fallback probe only when unavailable | Shared preparation; negative relative offsets clamped to zero |
| `modules/audio_intelligence/application/transcribe_audio.py:102`, `TranscribeAudio.execute` | Registered source and configuration / transcript JSON derived asset | Fingerprinted transcript and prepared-audio caches | Pipeline/content analysis; invalid source and model errors become failures |
| `modules/audio_intelligence/application/transcribe_audio.py:204`, shared preparation | Source / prepared audio asset | Reuse preparation by source, config, version | Transcription and acoustic analysis; originals untouched |
| `modules/audio_intelligence/infrastructure/ffmpeg_audio.py:66`, preparer | Media stream / mono 16 kHz PCM16 WAV | Stream 0 default, normalization off | Shared preparation; inspection timing reused; FFmpeg errors wrapped, WAV verified |
| `modules/audio_intelligence/infrastructure/whisperx_engine.py:82`, `WhisperXEngine.transcribe` | Prepared waveform / raw segments and words | large-v3; batch 16; chunks 30 s; forced alignment on; downloads forbidden by default | Default engine from `audio_intelligence/module.py:54`; serialized inference, cached loaded models |
| Same engine `:134` / `:186` | Language and alignment config / aligned words or explicit fallback | ERROR default for unavailable aligner; optional segment estimates | No silent alignment downgrade; `load_model` does not explicitly pin VAD settings |
| Installed `.venv/Lib/site-packages/whisperx/asr.py:323`, `load_model` | ASR audio / VAD-based ASR chunks | Installed default pyannote; onset .500, offset .363; packaged VAD minimum on/off .1 s | Inside WhisperX only; neural VAD output is not exposed as application acoustic evidence |
| `modules/audio_intelligence/infrastructure/groq_transcription.py:68`, optional engine | FLAC windows / provider transcript | whisper-large-v3-turbo; 600 s windows, 10 s overlap, 25 MB cap, temperature 0 | Explicit remote configuration only; four attempts; selected retry statuses; 300 s timeout; not run in audit |
| Same `:146` / `:174` | Overlapping provider windows / midpoint-owned segments | Provider word timestamps, no forced aligner | Reports segment alignment method; does not establish phoneme accuracy |
| `modules/audio_intelligence/domain/builder.py:111` | Raw transcription / immutable Transcript | Supplied times marked ALIGNED; missing times interpolated or character-weighted | Transcription build/validation; ALIGNED enum is ambiguous for provider timestamps |
| `modules/audio_intelligence/application/analyze_audio.py:145` | Source / acoustic timeline derived asset | Independent timeline, measurement, transcript and diarization caches | Pipeline/content/alignment resolver; transcribe and measure concurrently at `:262` |
| `modules/audio_intelligence/infrastructure/acoustic_extractor.py:328`, `measure_energy` | Shared float waveform / RMS and K-weighted loudness arrays | 20 ms hop, approximately 40 ms centered RMS, 400 ms loudness window | AcousticExtractor; no API cost; detector errors wrapped |
| Same `:347`, `measure_activity` | RMS, Praat F0, confidence / binary mask | Global p10/p95, 6 dB contrast, +10 dB energy or +3 dB voiced margin; .45 voicing | Acoustic timeline, snapping, pause confirmation, pacing and editing; not neural VAD probability |
| Same `:371`, `_smooth_runs` | Binary mask / smoothed mask | Fill enclosed gaps ≤60 ms; drop enclosed activity ≤40 ms | Activity measurement; endpoints remain as measured |
| Same `:115`, `ImpulseDetector.detect` | Waveform / impulse events | 5 ms RMS, 300 ms background median, +20 dB rise, +12 dB attack, rapid decay | Only default nonverbal detector; intended bangs/slams, not validated mouth-click diagnosis |
| `modules/audio_intelligence/domain/analysis/snap.py:27`, `snap_to_speech` | Transcript and acoustic mask / revised word times | 300 ms inactivity, 60 ms hangover, 300 ms lead, 150 ms minimum change | Always called by `fusion.py:75`; adjusted timeline copy, raw transcript separately retained |
| `modules/audio_intelligence/domain/analysis/pauses.py:40` | Word gaps, duration, activity / pause records | ≥150 ms pause; short <400 ms; long ≥900 ms; inactive-frame fraction | Editor, pacing, continuity; empty transcript produces no word-gap pauses |
| `modules/audio_intelligence/domain/analysis/detection.py:114` | Acoustic track / SILENCE events | Inactive runs ≥300 ms | Timeline evidence; independent of word-gap pause existence |
| `modules/audio_intelligence/domain/analysis/scoring.py:401` | Features/events / editing and break scores | Weighted deterministic heuristics | Downstream suggestions; scores are not calibrated probability of safe removal |
| `modules/pacing_intelligence/domain/speech.py:314` | Speech, sections, pauses, events / pause verdicts | Duration plus emphasis/question/payoff/reaction context | Editor consumes advice; meaningful verdict supplies no shortening request |
| `modules/editing_intelligence/domain/speech.py:25` | Recognized lexical units / filler and extent facts | English/German filler lists, including meaningful possible responses | Judge and assembler; transcription cannot by itself decide intent |
| `modules/editing_intelligence/domain/judge.py:233`, `_false_start` | Edit units and context / removal signal | Lexical/context heuristic | Decision scoring; not pronunciation assessment |
| `modules/editing_intelligence/domain/assemble.py:368`, `_pause_cut` | Adjacent words, profile, pacing and audio / removed range and Trim | Default max .9 s, keep .4 s, silence confirmation .8; meaningful beat hold formula | Actual assembly splits source pieces; NEEDS_REVIEW attached when unsafe, but removal remains in proposal |
| Same `:472` / `:507`, filler/stumble cuts | Words and safe boundaries / cut proposals | Filler lexicons; doubled words/pairs/prefixes; numeric exclusion | Assembly when `cut_fillers=True`; no reliable emotional/stutter-intent classifier |
| Same `:593`, restated figure | Digit token and untranscribed activity / first-attempt cut | Activity-run inference, 50 ms lead | Assembly; does not transcribe and verify the purported restatement |
| `modules/editing_intelligence/domain/condense.py:254` | Leading gaps and pause facts / condensed extent | Sounding-gap protection | Editor condensation; distinct from interword pause policy |
| `modules/editing_intelligence/domain/cutpoints.py:87`, `cut_in/out`; `:131`, `cut_pair` | Word extents, source rate, shots / CutPoints | 120/200 ms lead/tail; 40/100 ms guards; at most 1 s reach; CFR snap | Assembly; heuristic confidence, no phoneme/sample-waveform refinement |
| `modules/editing_intelligence/domain/assemble.py:848`, `build_timeline` | Retained pieces / linked picture/sound placements | Shared rational cursor; 12 ms edge fades | Compiler source; corresponding picture ripples with speech |
| `modules/spoken_truth/domain/build.py:60`, `build_spoken_truth` | Words, optional script/facts / divergence and pause document | Gap labels .25/.6/1.5 s; midpoint cut points ≥.5 s; script alignment, retake and number conflicts | `opportunity_engine/application/from_words.py:83` calls builder; labels BREATH by gap duration, not detected respiration; no editor consumer of exported `cut_points` found |
| `modules/opportunity_engine/domain/plan.py:49`, `_silences`; `:63`, `coverage` | Timed Speech and selected visual opportunities / coverage statistics | Word gaps ≥1.5 s excluded from voiced duration and visual coverage denominators | Opportunity planning through `SuggestFromWords.suggest`; computes statistics, does not cut media; assumes long gaps are removed upstream |
| `modules/opportunity_engine/domain/signals.py:506`, silence-gag signals | Adjacent timed words / creative signal | Gap .9–<1.6 s emits `silence_gag` with .5 strength | Optional opportunity/graphics planning through `media_pipeline/application/layer4_inputs.py:413`; not acoustic classification or proof of intended comedy |
| `modules/production_project/domain/conform.py:307`, `retakes` | Timed sentences/script / conform exclusions | Short false-start prefix and repeated-line rules | `production_project/application/material_step.py:180` calls conform during material assignment; separate from editor stumble logic |
| `modules/audio_improvement/infrastructure/quality_metrics.py:92`, `measure_signal` | Decoded samples / global SignalMetrics | 50 ms energy frames, p10/p95, +10 dB activity; no pitch rescue | Quality analyzer, stage planning/guards; separate activity definition |
| Same `:173`, clipping; `:244`, spectral metrics | Samples / clipping, hum, balance, sibilance, reverb estimates | Flat-top detection requires peak ≥.5 full scale; global heuristics | Enhancement decisions; no localized speech/recording-defect report |
| `modules/audio_improvement/application/improve_audio.py:174` | Source/profile / enhanced derived audio and provenance | Float32 decode; measure, plan, stage, remeasure/rollback, master, 24-bit delivery | Standalone and pipeline optional stage; final failed checks become warnings at `:225` |
| `modules/audio_improvement/domain/planning.py:45` | Quality and source profile / ordered stages | Declip, denoise, dereverb, EQ, dynamics, de-ess | Skips clean/unmeasurable stages; source-specific ambience-preserving profile exists |
| `modules/audio_improvement/infrastructure/ffmpeg_stages.py:76` | Working WAV / new working WAV | adeclip, afftdn/notch, EQ, compression, de-ess, mastering | Stage guards; denoiser assumes 25 ms latency compensation at `:90` |
| `modules/audio_improvement/infrastructure/spectral_dereverb.py:42` | Working float audio / restored derived audio | 32 ms spectral processing; maximum 12 dB attenuation | Optional planned stage; deterministic, not reconstruction of missing words |
| `modules/transition_engine/domain/planner.py:659`; `timing.py:133` | Edit/audio boundaries / transition instructions | Default 10 ms click guard, 300 ms repair, 80 ms J/L bridge; speech-safe shortening | Compiler/audio mix; instructions do not themselves render sound |
| `modules/caption_engine/domain/hearing.py:68` | Transcript and retained audio spans / timeline words | Source-to-edited-time mapping | Captions and sidecars; cut words excluded, clipped words flagged |
| `modules/audio_mix_engine/domain/build.py:304` | Timeline automation / mix clip fades | Equal-power fades on existing clips | FFmpeg graph; no automatic overlapping dialogue handles |
| `modules/audio_mix_engine/infrastructure/ffmpeg_graph.py:140`, `clip_chain` | Rational source/timeline clip / filter graph | Sample trim if rate known, float processing, resample, fades, sample delay | Stem render; time trim fallback when rate unknown |
| `modules/audio_mix_engine/infrastructure/ffmpeg_backend.py:198`, `silences` | Rendered mix / silence spans | FFmpeg silencedetect; mix criteria −60 dB, ≥1 s | Mix validation, not editorial pause classification |
| `core/infrastructure/ffmpeg_media_analyzer.py:171`, `silent_spans` | Media path and threshold / exact span tuple | Separate FFmpeg silencedetect adapter | QC and export validation; malformed reports/errors wrapped |
| `modules/quality_control/application/measure.py:69`; `domain/checks_render.py:297` | Timeline/render / measured and skipped checks | Silence −50 dB, ≥.75 s; expected-sound overlap | QC report; failures may become explicit skipped checks; not human listening |
| `modules/export_validation/application/validate.py:326`; `domain/rules.py:593` | Delivered file / export report | Silence −50 dB, ≥1 s; intentional-span exemptions | Post-export validation; silence measurement nonmandatory when unavailable |
| `modules/resolve_adapter/application/views.py:219`; `domain/translate.py:346` | Exact audio items / frame-based Resolve operations | Audio positions quantized to frames; fades/ducking reported NOT_APPLIED | Live Resolve execution; baked final mix needed to carry rendered fades |
| `scripts/layer5/reference_metrics.py:62` / `:210` | Existing finished recording / loudness and transients | EBU R128; 10 ms transient detector | Historical diagnostic tooling, not cut-accuracy scorer |
| `scripts/layer5/sync_check.py:5` | Graphics and audio transients / coincidence statistics | Transient matching | Historical event-sync evidence; explicitly not proof of lip sync |

## Duplicated or disconnected behavior

The 20 ms energy/pitch activity mask, 50 ms energy-only quality split, ASR pyannote VAD, and two
FFmpeg silence adapters serve different contracts. They are not interchangeable observations.
Their thresholds, time grids and channel handling can disagree. Consolidation should share
evidence/provenance without forcing editorial and delivery QC to use the same definition.

Word-gap labels are also independently created by Audio Intelligence, Spoken Truth and pacing.
Spoken Truth's duration-based BREATH is not proof of an inhalation. Editor false-start, filler,
stumble and restated-number rules coexist with production conform and script divergence rules.
No single authoritative preservation decision currently spans those paths.

Opportunity planning additionally treats ≥1.5 s word gaps as excluded voiced time for visual
coverage and proposes a silence gag for .9–<1.6 s gaps. Those are planning heuristics, not waveform
analysis or executed removals. They can hide retained intentional pauses from a coverage denominator
or attach a creative interpretation without intent evidence. The observed builder caller is the
optional opportunity-suggestion path, not a replacement for the editor's actual CutPoints.

Enhancement produces real derived assets, but the standard pipeline analyzes the original asset.
Optional chained integration tests demonstrate a possible connection, not that the production
orchestrator exports the enhanced dialogue. Generic review/history and preview ports exist;
the default revision preview is `NoPreview`. Dedicated waveform/audio cut review is absent in
the inspected current UI.

No relevant implementation was proven obsolete or unreachable solely from its name. The audit
does not label code dead merely because no default registration exists. Optional adapters,
protocols, historical scripts and test fakes are explicitly distinguished from default execution.
