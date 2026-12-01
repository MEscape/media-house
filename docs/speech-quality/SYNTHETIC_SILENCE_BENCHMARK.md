# Synthetic silence detection benchmark

Deterministic synthetic audio benchmark evaluating acoustic speech-activity detection and pause
confirmation in `audio_intelligence`. Built to expose DSP failure modes that block automatic
pause cutting (`Pause.silence_ratio >= 0.8`) or damage word boundaries, and to verify fixes
quantitatively before real-recording human-label evaluation.

## Method

* **Corpus generator:** `scripts/speech_quality/synth_corpus.py` synthesizes deterministic 16 kHz
  mono PCM16 WAV clips (seeded `numpy.random.default_rng`) using a voiced harmonic source with an
  f0 contour and 3-formant spectral envelope in syllable bursts, optional high-pass (>3 kHz)
  fricative onsets/tails, grouped into words and phrases with exact ground-truth word and gap
  intervals (0.20–4.0 s).
* **Conditions (16):**
  * `clean` — voiced + fricative speech over −75 dBFS dither.
  * `white_snr30`, `white_snr20`, `white_snr10` — white room noise at 30 / 20 / 10 dB SNR.
  * `pink_snr30`, `pink_snr20`, `pink_snr10` — 1/f pink room noise at 30 / 20 / 10 dB SNR.
  * `hum_50hz` — 50 Hz mains hum with harmonics (50–200 Hz) at −28 dB under speech.
  * `quiet_speaker` — −30 dB overall speech gain (−52 dBFS speech RMS).
  * `level_step` — −12 dB speech level drop halfway through the clip (pink noise SNR 30 dB).
  * `breaths` — soft 400–2500 Hz broadband inhales (0.3–0.5 s, −26 dB) placed inside gaps ≥ 0.9 s.
  * `breaths_edge` — pre-speech inhales (0.3–0.45 s, −25 dB) ending 40–80 ms before the next word.
  * `music_bed` — multi-tone chord bed at −22 dB under speech.
  * `harmonic_music` — harmonic tonal bed (fundamental + 4 harmonics at −15 dB under speech)
    strong enough to trigger Praat autocorrelation voicing inside silent gaps.
  * `low_trailing` — −15 dB trailing words before gaps ≥ 0.5 s (pink noise SNR 30 dB).
  * `short_vs_long` — balanced alternation of short natural pauses (0.20–0.35 s) and long
    unnecessary pauses (1.0–3.5 s) in pink noise (SNR 25 dB).
* **Evaluator:** `scripts/speech_quality/bench_silence.py` reuses production
  `AcousticExtractor`, `detect_pauses`, and `snap_to_speech` directly (no reimplementation).
  Full run below uses `--seeds 3 --phrases 8` (48 clips, 1,475 s audio, 1,823 words, 330 gaps
  ≥ 0.5 s, 412 short pauses 0.20–0.35 s, 204 stretched ≥ 1.0 s gaps).
* **Metrics:**
  * `silence recall`: share of true gap time (gaps ≥ 0.5 s, shrunk 80 ms each side) marked inactive.
  * `word time lost`: share of true word duration marked inactive.
  * `onsets / tails clipped`: count of words whose detected start/end is clipped by > 40 ms.
  * `gap confirm`: share of true gaps ≥ 0.5 s where production `detect_pauses` (fed true word
    times) reports `silence_ratio >= 0.8` — the production gate for automatic pause trimming.
  * `short pause preserve`: share of true short natural pauses (0.20–0.35 s) that survive
    `snap_to_speech` + `detect_pauses` with `< 0.5 s` duration, `≤ 60 ms` duration error, and
    `≥ 50%` inactive interior (shrunk 40 ms each side).
  * `snap confirm`: share of inter-word gaps ≥ 1.0 s artificially swallowed by stretched word ends
    that production `snap_to_speech` + `detect_pauses` recover to `≥ 0.5 s` with
    `silence_ratio >= 0.8`.
  * `wall s` / `RTF`: wall-clock processing time and real-time factor (`wall_s / audio_s`).

## Honest limitations

* **Synthetic, not human speech:** Harmonic formant bursts lack real human coarticulation,
  whispered/breathy phonation, plosive bursts, room reverberation, laughter, coughs, and
  overlapping talkers. Passing this benchmark proves DSP robustness, not human editorial quality.
* **Neural VAD mismatch:** Silero VAD (`silero-vad-6.2.3`) is trained on real human speech and
  rejects synthetic formant waveforms (~50.1% word time lost on this corpus). Its numbers below are
  reported for transparency and timing only, not as a claim about Silero's real-speech accuracy.
* **Extreme 10 dB white noise physics:** In `white_snr10`, synthetic fricative onsets/tails are
  synthesized at −12 dB below voiced speech, placing them at −2 dB local SNR (physically quieter
  than the white noise floor). Clipping of those buried fricatives is an SNR ceiling, not a
  hysteresis defect.
* **Human listening still required:** Final acceptance of silence cutting on real footage still
  depends on labelled real clips (`scripts/speech_quality/bench_detectors.py` + `score.py`) and
  listening verification.

## Baseline vs After

Overall summary across all 16 conditions (`--seeds 3 --phrases 8`, 1,823 words, 330 long gaps,
412 short pauses, 204 stretched snap gaps):

| Detector | Silence recall | Word time lost | Onsets clipped | Tails clipped | Gap confirm | Short pause preserve | Snap confirm | Wall s | RTF |
|---|---|---|---|---|---|---|---|---|---|
| Baseline default (`adaptive-2`) | 92.1% | 4.1% | 135/1823 | 88/1823 | 90.9% (330) | 93.9% (412) | 82.3% (204) | 11.01 | 0.0075 |
| Prior challenger (`local-hysteresis-2`) | 92.4% | 1.6% | 61/1823 | 48/1823 | 90.6% (330) | 93.9% (412) | 84.3% (204) | 13.39 | 0.0091 |
| Silero VAD (`silero-vad-6.2.3`, synthetic caveat) | 98.3% | 50.1% | 1057/1823 | 911/1823 | 95.5% (330) | 68.0% (412) | 60.8% (204) | 93.30 | 0.0632 |
| **After default (`local-hysteresis-3`)** | **100.0%** | **1.3%** | **49/1823** | **39/1823** | **100.0% (330)** | **100.0% (412)** | **100.0% (204)** | **19.87** | **0.0135** |

Per-condition comparison — Baseline default (`adaptive-2`) vs After default (`local-hysteresis-3`):

| Condition | Recall (Before -> After) | Word lost (Before -> After) | Clipped ons/tail (Before -> After) | Gap confirm (Before -> After) | Short preserve (Before -> After) | Snap confirm (Before -> After) |
|---|---|---|---|---|---|---|
| `clean` | 100.0% -> **100.0%** | 0.0% -> **0.0%** | 0/0 -> **0/0** | 100.0% -> **100.0%** | 100.0% -> **100.0%** | 100.0% -> **100.0%** |
| `white_snr30` | 100.0% -> **100.0%** | 0.1% -> **0.0%** | 0/0 -> **0/0** | 100.0% -> **100.0%** | 100.0% -> **100.0%** | 100.0% -> **100.0%** |
| `white_snr20` | 100.0% -> **100.0%** | 10.6% -> **0.6%** | 25/16 -> **0/0** | 100.0% -> **100.0%** | 100.0% -> **100.0%** | 100.0% -> **100.0%** |
| `white_snr10` | 100.0% -> **100.0%** | 20.9% -> **16.6%** | 48/32 -> **48/32** | 100.0% -> **100.0%** | 100.0% -> **100.0%** | 100.0% -> **100.0%** |
| `pink_snr30` | 100.0% -> **100.0%** | 0.0% -> **0.0%** | 0/0 -> **0/0** | 100.0% -> **100.0%** | 100.0% -> **100.0%** | 92.3% -> **100.0%** |
| `pink_snr20` | 100.0% -> **100.0%** | 4.0% -> **0.0%** | 5/3 -> **0/0** | 100.0% -> **100.0%** | 100.0% -> **100.0%** | 92.3% -> **100.0%** |
| `pink_snr10` | 100.0% -> **100.0%** | 19.0% -> **2.8%** | 46/32 -> **1/7** | 100.0% -> **100.0%** | 100.0% -> **100.0%** | 92.3% -> **100.0%** |
| `hum_50hz` | 100.0% -> **100.0%** | 0.5% -> **0.0%** | 0/0 -> **0/0** | 100.0% -> **100.0%** | 100.0% -> **100.0%** | 100.0% -> **100.0%** |
| `quiet_speaker` | 100.0% -> **100.0%** | 2.9% -> **0.3%** | 1/0 -> **0/0** | 100.0% -> **100.0%** | 100.0% -> **100.0%** | 100.0% -> **100.0%** |
| `level_step` | 100.0% -> **100.0%** | 1.2% -> **0.0%** | 1/0 -> **0/0** | 100.0% -> **100.0%** | 100.0% -> **100.0%** | 92.3% -> **100.0%** |
| `breaths` | 87.3% -> **100.0%** | 0.0% -> **0.0%** | 0/0 -> **0/0** | 76.2% -> **100.0%** | 100.0% -> **100.0%** | 61.5% -> **100.0%** |
| `breaths_edge` | 88.5% -> **100.0%** | 0.0% -> **0.0%** | 0/0 -> **0/0** | 81.0% -> **100.0%** | 100.0% -> **100.0%** | 0.0% -> **100.0%** |
| `music_bed` | 100.0% -> **100.0%** | 3.8% -> **0.0%** | 2/3 -> **0/0** | 100.0% -> **100.0%** | 100.0% -> **100.0%** | 100.0% -> **100.0%** |
| `harmonic_music` | 0.0% -> **100.0%** | 0.0% -> **0.0%** | 0/0 -> **0/0** | 0.0% -> **100.0%** | 0.0% -> **100.0%** | 0.0% -> **100.0%** |
| `low_trailing` | 100.0% -> **100.0%** | 2.3% -> **0.0%** | 7/2 -> **0/0** | 100.0% -> **100.0%** | 100.0% -> **100.0%** | 92.3% -> **100.0%** |
| `short_vs_long` | 100.0% -> **100.0%** | 0.3% -> **0.0%** | 0/0 -> **0/0** | 100.0% -> **100.0%** | 100.0% -> **100.0%** | 100.0% -> **100.0%** |
| **overall** | **92.1% -> 100.0%** | **4.1% -> 1.3%** | **135/88 -> 49/39** | **90.9% -> 100.0%** | **93.9% -> 100.0%** | **82.3% -> 100.0%** |

## Root causes diagnosed and fixed

1. **Voiced tonal backgrounds (`harmonic_music`, harmonic hum) collapsed pause detection to 0%:**
   * *Baseline cause:* `adaptive-2` clamped its noise floor 6 dB below the 10th percentile of
     voiced frames (which included voiced background frames); prior `local_hysteresis` had an
     unguarded `| voiced` term in its hysteresis `hold` mask, holding speech active across entire
     silent gaps.
   * *Fix:* `local_activity.py` (`local-hysteresis-3`) requires voiced `hold` frames to exceed
     `floor + _VOICED_EXIT_MARGIN_DB` (+2.0 dB), so steady tonal beds at the floor immediately
     release at word boundaries (`harmonic_music` gap confirm: `0.0% -> 100.0%`).
2. **Pre-speech breaths near word edges broke both pause confirmation and word-edge snapping:**
   * *Baseline cause:* `adaptive-2` flagged breaths as speech (`breaths` gap confirm 76.2%,
     `breaths_edge` snap confirm 0.0%). Prior `local-hysteresis-2` dropped breaths only *after*
     100 ms gap bridging (`smooth_runs`), so inhales 40–80 ms before a word merged into the word
     and were never dropped (`breaths_edge` gap confirm 76.2%, snap confirm 0.0%).
   * *Fix:* `_drop_breaths` runs both before and after `smooth_runs` with a minimum breath duration
     `_BREATH_MIN_S = 0.16 s` (preserving short unvoiced consonant bursts while dropping inhales
     before they merge into the following word). Result: `breaths` and `breaths_edge` reach 100.0%
     gap confirm and 100.0% snap confirm.
3. **Broadband RMS was degraded by <120 Hz rumble/hum and >4.5 kHz hiss:**
   * *Baseline cause:* Pink-noise low-frequency wander created occasional false-speech specks in
     pauses (breaking `snap_to_speech` on stretched words: 92.3% snap confirm), and white noise
     clipped soft word onsets/tails (`white_snr20` 25/16 clipped; `pink_snr10` 46/32 clipped).
   * *Fix:* `acoustic_extractor.py` measures a 120–4500 Hz speech-band RMS
     (`measure_speech_band_level`) for `local_activity` while keeping broadband `track.rms_db`
     unchanged, paired with `_RESCUE_MARGIN_DB = 6.0` high-band (>2.5 kHz) fricative rescue.
     Result: 0/0 clipped edges on `white_snr20` and `pink_snr20`, `pink_snr10` word loss dropped
     from 19.0% to 2.8%, and `snap confirm` rose to 100.0%.
4. **Local floor contamination during continuous speech and abrupt noise steps, plus steady-voice
   fallback:**
   * *Baseline cause:* Naive centered sliding p10 climbed into continuous speech > 3 s, produced
     a transient false-speech spike at abrupt background steps, and returned 0% active on pure
     constant voiced audio with no pauses (`p95 - p10 < 6 dB`).
   * *Fix:* `speech_aware_floor` excludes voiced frames (+ 0.10 s guard) and uses the maximum of
     trailing and leading 3 s window p10 estimates (edge-preserving on noise steps); low dynamic
     range (`< 6 dB`) falls back to `voiced & (rms_db > -60 dBFS)`.
5. **Default promotion & cache invalidation:**
   * Promoted `AcousticConfig.activity_detector = "local_hysteresis"` as the production default
     (`domain/analysis/config.py`), bumped `LOCAL_ACTIVITY_VERSION = "local-hysteresis-3"`, and
     bumped `MEASUREMENTS_VERSION = 3` so stored measurements and timelines invalidate cleanly.

## How to rerun

From the repository root (PowerShell):

```powershell
$env:PYTHONPATH="src;."
uv run --offline --no-sync python -m scripts.speech_quality.bench_silence `
  --seeds 3 --phrases 8 --detectors current adaptive silero `
  --out "$env:TEMP\silence_bench.json"
```

Fast reduced regression test (<15 s):

```powershell
$env:PYTHONPATH="src;."
uv run --offline --no-sync python -m pytest tests/integration/speech_quality/test_synthetic_silence.py -q -p no:cacheprovider
```
