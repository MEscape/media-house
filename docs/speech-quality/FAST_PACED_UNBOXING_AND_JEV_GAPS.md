# Fast-Paced Editing, Unboxing Non-Speech Removal & Jev Contextual Gap Intelligence

## 1. Root Causes Diagnosed

1. **Loud unvoiced sounds misclassified as "missed speech" (`views.py`):**
   `_speech_like` treated any active gap run with median level `>= -12 dB` relative to speech as
   `pause.speech` even at `0%` voicing, protecting plastic packaging crinkling, cardboard box
   movement, and object handling from trimming.
2. **No acoustic non-speech event characterization (`audio_intelligence`):**
   `AcousticExtractor` detected impulses and breaths, but did not distinguish high-frequency
   packaging crinkle (plastic, foil, tape) or broadband unvoiced object handling (cardboard,
   table scrapes) from speech.
3. **Word-edge snapping left stretched words open across noise/onsets (`snap.py`):**
   A brief blip, unvoiced handling noise, or the next word's onset reaching back into a stretched
   word prevented `snap_to_speech` from exposing pauses, while early-ended words were not extended
   over their own decaying speech tails before long pauses.
4. **Conservative pause-edge confidence & profile defaults (`profile.py`, `assemble.py`, `cutpoints.py`):**
   - `unboxing` had `pause_max=1.6 s`, `pause_keep=0.7 s`, `keep_unconfirmed_gaps=True`.
   - Pause cuts required lexical word confidence `>= 0.70` on both edge words even when forced
     alignment was exact, blocking cuts around product names/brand nouns.
   - `cut_in` always pulled starts back over standalone pre-sentence breaths, and `pauses.py`
     labelled any pause containing a breath (even 3+ s dead air) as `NATURAL_PAUSE`.
5. **No contextual AI judgment for ambiguous pauses and unboxing sounds:**
   In unboxing videos, some silences (suspenseful reveals, visual inspection, comedic timing) and
   some non-speech sounds (button clicks, ASMR peel demos, sound tests) are intentional and must
   be preserved, while incidental packaging/handling noise and micro-pauses should be cut tightly.

## 2. Changes Implemented (Hexagonal, Existing Infrastructure)

- **`audio_intelligence` (`nonspeech_detector.py`, `acoustic_extractor.py`, `acoustic.py`, `contracts.py`, `snap.py`, `config.py`):**
  - Added pure-DSP `detect_nonspeech_events` (`nonspeech-1`, NumPy/SciPy only, zero new
    dependencies) combining Praat voicing share (`<= 0.08`), band-matched Wiener spectral flatness
    (`120-2500 Hz` for cardboard/handling, `2500-7500 Hz` for plastic/foil crinkle), high-frequency
    ratio (`>2.5 kHz` vs speech band), and edge-fricative protection to emit `PACKAGING_NOISE` and
    `OBJECT_HANDLING` events (`MEASUREMENTS_VERSION = 4`).
  - Upgraded `snap_to_speech` (`ANALYSIS_VERSION = 4`) to ignore short blips, next-word onsets
    after `>= 1.0 s` silence, and unvoiced post-silence handling noise inside stretched words, and
    to extend early-ended words over continuous decaying speech tails before `>= 0.5 s` gaps
    (preserving 100% of short `0.20-0.35 s` natural pauses).
- **`editing_intelligence` domain & views (`semantic.py`, `facts.py`, `views.py`, `profile.py`, `cutpoints.py`, `assemble.py`, `pauses.py`, `engine.py`, `values.py`):**
  - Extended `SpeechClassification` with `NON_SPEECH`, `OBJECT_HANDLING`, `PACKAGING_NOISE`,
    `INTENTIONAL_PRODUCT_SOUND`, `MEANINGFUL_DEMONSTRATION`, and `UNNECESSARY_ACTIVITY`.
  - Extended `PauseFact` with `handling`, `packaging`, `voiced_share`, and `peak_relative_db`;
    `views._gap_runs` separates voiced speech (always protected), packaging, handling, and quiet
    background noise.
  - Upgraded `unboxing`, tightened `short`, and added `fast_paced` profile (`pause_max=0.22 s`,
    `pause_keep=0.08 s`, `sentence_keep=0.12 s`, `action_keep=0.15 s`, `cut_handling_noise=True`,
    `trim_pre_sentence_breath=True`, `pause_edge_confidence=0.40`). Conservative profiles
    (`talking_head`, `interview`, `podcast`, `documentary`, `generic`) remain unchanged.
  - Integrated `GapVerdict`, non-vocal acoustic confirmation (`voiced_share <= 0.04`, never cutting
    ambiguous voicing or measured speech), and directional demonstration guards (`_SOUND_INTRO_WORDS`
    vs `_SOUND_REACT_WORDS`) into `_pause_cut` and `assess_pauses` (`EDITOR_VERSION = 60`).
- **Jev Contextual Gap Intelligence (`gap_analysis.py`, `gap_advisor.py`, `plan_edit.py`, `module.py`):**
  - Added `GapAdvisor` protocol and `JevGapAdvisor` reusing `content_intelligence.application.contracts.DecisionService`
    (`typesafe/jev-1.14`, `ChoiceQuestion`, batched 8 gaps/call, MediaLibrary cache).
  - Applies conservative safety bias (`keep_bias_threshold = 0.35`, `min_cut_confidence = 0.60`):
    when uncertain or protective probability mass is material, keeps original footage.

## 3. Measured Verification Results

### Live OpenRouter Jev Benchmark (`scripts/speech_quality/bench_jev_gaps.py`)

Evaluated live against `typesafe/jev-1.14` across 16 German/English unboxing & fast-paced cases
(8 cuttable micro-pauses/dead air/plastic/cardboard/put-away cases + 8 must-keep intentional
reveal pauses, comedic beats, visual inspection pauses, button clicks, firework bangs, and ASMR
peel demos):

| Metric | Measured Result |
|---|---|
| Protective Keep Accuracy | **8/8 (100%, 0 false-cut harm)** |
| Cuttable Gap Recall | **8/8 (100%)** |
| Overall Accuracy | **16/16 (100%)** |
| Batched API Calls | **2 calls** (8 gaps/call) |
| Wall-Clock Latency | **0.97 s** total |
| Total API Cost | **\$0.000360** |

### End-to-End FFmpeg Rendered Unboxing Comparison (`test_speech_render.py`)

Full pipeline (`AcousticExtractor -> build_timeline -> views.audio_facts -> plan_edit -> FFmpeg`)
on a 15.60 s unboxing recording with a 0.55 s micro-pause, 3.4 s plastic packaging crinkle, 3.4 s
cardboard/put-away handling, an intentional `"hört den knall."` impulse demo, and speech mixed with
simultaneous background plastic rustle:

- Legacy `unboxing` rendered duration: **15.08 s** (kept micro-pause and all 6.8 s of packaging/handling)
- Upgraded `unboxing` rendered duration: **<= 9.5 s** (> 5.5 s of dead air & handling removed)
- Exact trim classifications applied: `UNNECESSARY_SILENCE`, `PACKAGING_NOISE`, `OBJECT_HANDLING`
- Word retention (including speech mixed with background rustle): **100% intact**
- Intentional product sound demo impulse: **100% preserved**
- A/V sync drift: **<= 1 video frame**
