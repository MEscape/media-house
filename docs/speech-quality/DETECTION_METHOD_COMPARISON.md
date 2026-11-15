# Detection method comparison

Research checked 2026-11-14 against primary sources and installed source. Qualitative rankings
below are engineering hypotheses for this application, not measured accuracy on Reference Project
001. No package or model was installed or downloaded. No proposed alternative has been promoted.

## What each method can establish

| Method | Accuracy hypothesis, false positives and false negatives | Boundary precision | Appropriate role |
| --- | --- | --- | --- |
| Absolute/peak threshold | Reliable digital-zero/peak description; quiet speech becomes false silence; room tone prevents detections | Sample-index measurement possible; no phoneme meaning | Technical defects and waveform refinement, not pause intent |
| RMS / short-time energy | Strong clean level-contrast baseline; noise/music cause false speech, low-energy consonants cause false silence | Window/hop limited; onset smearing must be measured | Cheap candidate generation and local join evidence |
| Local adaptive noise floor + hysteresis + duration | Hypothesis: improves nonstationary noise/level handling over current whole-file floor; drift and speech-contaminated floor remain risks | Frame resolution plus explicit hangover/uncertainty | First deterministic challenger, with protected speech union |
| SNR / speech-band energy / spectral balance | Can reject some out-of-band noise; speech-like noise and whisper remain hard | Window limited | Additional evidence, not independent proof of no speech |
| ZCR / spectral flux / spectrogram | Useful transient/frication/change evidence; music and consonants resemble defects | Feature-window limited | Preserve suspicious speech onsets and localize changes |
| Current RMS + Praat | Already handles voiced low-contrast speech; unvoiced quiet tails and tonal noise remain risks | 20 ms mask with larger RMS support | Baseline to preserve and characterize, not relabel as neural VAD |
| WebRTC VAD | Speech classifier with tunable aggressiveness; stronger aggressiveness increases missed speech; noisy ambience/music need testing | 10/20/30 ms input frames, state/hangover effects | Cheap CPU comparator; no semantic intent |
| Silero VAD | Candidate for noise-robust language-independent speech evidence; published claims do not establish our false-removal rate | Chunk probabilities plus postprocessing/padding; not phoneme boundaries | Practical local neural comparator, after approved model availability |
| Existing pyannote / other neural speech-overlap models | Existing ASR VAD already used; overlap detection can prevent unsafe cuts; specialized model/domain mismatch remains | Model stride and binarization dependent | Reuse available evidence before adding a second model |
| ASR words and segments | Context/repetition/script mismatch evidence; hallucinated or omitted speech remains possible | Segment times coarse; word quality varies by provenance | Lexical context and candidate review, never absence-of-speech proof |
| Forced alignment / phoneme models | Can refine known correct words; wrong text and unsupported tokens fail; overlapping speech remains hard | Model-dependent; empirical boundary error required | Guard/refine transcript timing, retain uncertainty per word |
| Text/multimodal contextual classification | Can flag possible retakes or meaningful scenes; can misread emotion, disability-related delivery and creative intent | Inherits input clocks; does not locate waveform cuts | Optional review assistance with quoted evidence; no autonomous rewriting |
| Hybrid protected-span pipeline | Hypothesis: fewer false removals from disagreement-preserves policy; can miss more unwanted material | Separate semantic, word and sample/frame timing layers | Preferred architecture candidate, pending labeled comparison |

The recommended hybrid uses conservative union for speech/protected evidence: a region any trusted
source marks as meaningful speech is not automatically removed. This trades removal recall for
preservation. Agreement is not proof of independent errors; calibration and human review remain
necessary.

## Resource, language, cost and maintenance comparison

All local methods have zero API fee when run locally; compute, energy, review and maintenance are
not free. Exact peak RAM, GPU VRAM, RTF and cost per minute are unmeasured for new alternatives.

| Method | Speed / CPU / GPU | Memory | Language / noise robustness | Integration and maintenance cost |
| --- | --- | --- | --- | --- |
| Peak / RMS / energy | Linear scans; CPU; no GPU needed | Small windows; full-file arrays optional | Language independent; poor semantic/noise discrimination | Low; existing NumPy/FFmpeg adapters |
| Adaptive floor, hysteresis, durations | Linear/block operations; CPU | Bounded context if streamed | Language independent; noise-floor transitions need care | Low–medium; pin floor updates, edge rules and versions |
| SNR / band energy / ZCR / spectral flux | CPU; FFT adds work; GPU unnecessary initially | Window spectra/context | Language independent; overlapping sources remain difficult | Medium; more correlated features and parameters to validate |
| Current Praat + RMS | CPU; two-pass pitch plus energy | Existing decoded waveform and feature arrays | Voiced languages broadly; tonal/nonstationary noise risk | Existing code; maintain analysis and snapping identities |
| WebRTC | Designed for short CPU frames; no GPU requirement | Small state/frame buffers | Language independent; test actual noise/music/speaker conditions | Medium; wrapper/build/Python 3.13 compatibility and license checks after approval |
| Silero | Maintainer reports <1 ms per 30+ ms chunk on one CPU thread; our timing unknown | Maintainer reports about 2 MB JIT weights; runtime RAM is larger and unmeasured | Broad multilingual training; test whispers/music/overlap | Medium; fixed model revision, runtime/state reset and postprocessing |
| pyannote / other neural | CPU possible; GPU may reduce latency; profile actual configuration | Model/runtime dependent, not inferred from file size | Training-domain and overlap-model dependent | Medium–high; existing WhisperX path first, separate model/license/access requirements |
| ASR | Current local historical CPU RTF available; GPU optional and model dependent | Historical local measurements: several GB; current full path unmeasured | Language/model dependent; noise, disfluency and numbers can be hard | High runtime relative to features; reuse stored transcripts |
| Forced alignment | Extra inference after ASR; CPU/GPU depends on model | Additional aligner/runtime memory | Language-specific model and supported token set | Medium–high; per-word provenance and unsupported-language behavior |
| Contextual text/multimodal model | Highest variable cost/latency; hardware/provider dependent | Model/context dependent | Linguistic/cultural/scene assumptions; hallucination risk | High; strict review contract, privacy policy, prompt/model fingerprints and explicit budgets |
| Hybrid | Reuse existing evidence; invoke neural stages only where justified | Shared waveform/features; bounded optional inference | Disagreement routes to review; not universal robustness | Medium–high initially; maintain separate detection, decision and rendering responsibilities |

Silero's speed/weight sizes are upstream claims, not results from this machine.
[Silero maintainer documentation](https://github.com/snakers4/silero-vad).

WebRTC implementation accepts 8/16/32/48 kHz and checks supported frame lengths. Its header still
lists only the first three rates; pin the exact wrapper and test its runtime API. Aggressiveness
trades more selective speech detection for more missed detections.
[WebRTC implementation](https://webrtc.googlesource.com/src/+/refs/heads/main/common_audio/vad/webrtc_vad.c),
[WebRTC API](https://webrtc.googlesource.com/src/+/refs/heads/main/common_audio/vad/include/webrtc_vad.h).

WhisperX combines VAD with forced phoneme alignment, but unsupported alignment tokens and
overlapping speech remain documented limitations. Language-specific alignment is required.
[WhisperX paper](https://arxiv.org/abs/2303.00747),
[WhisperX limitations](https://github.com/m-bain/whisperX#limitations).

Pyannote offers speech activity, speaker change, overlap and diarization building blocks. Those
capabilities do not mean the application's currently registered pipeline runs each one.
[Pyannote project](https://github.com/pyannote/pyannote-audio).

## Proposed comparison order

1. Confirm the source project and human-reviewed labels, then score the unchanged baseline.
2. Record preservation/review policy failures separately from detection errors. Freeze baseline
   decisions before comparing alternatives; do not modify production policy at this stage.
3. Compare a bounded deterministic adaptive/hysteresis challenger on identical waveforms.
4. Compare existing pyannote evidence and Silero/WebRTC only where dependencies/weights are
   explicitly approved and available. Record exact settings, not package defaults from memory.
5. Add alignment-assisted protection and per-word uncertainty; do not use a recognizer's omissions
   to authorize deletion.
6. Test semantic review assistance only on residual context-sensitive disagreements. Do not send
   audio, transcripts or client details to an external model without authorization.

After baseline evaluation and controlled benchmarking, request explicit approval for preservation
and review enforcement before promoting a detector change. Better detection cannot compensate for
an unsafe editorial policy. This order preserves the user's evaluation-before-improvement gate.

Choose a method by false removal, preservation, listening and human effort at a comparable recall,
then runtime/cost. An all-speech detector has excellent speech recall but solves no editing problem;
an all-preserve policy is a necessary safety reference, not a successful silence optimizer.

## Existing local measurements, not a new benchmark

`benchmarks/model_audit/asr/README.md:70` reports historical large-v3 CPU RTF 1.054 and peak RAM
4.36 GB; turbo .681 and 2.82 GB; German turbo .766 and 2.82 GB. Alignment was excluded, thread
settings differed and contention gave roughly ±30% wall-time uncertainty. Script-WER was later
declared unsuitable for ranking this material. Those measurements do not establish the best
silence detector, current runtime, alignment safety or perceived editing quality.
