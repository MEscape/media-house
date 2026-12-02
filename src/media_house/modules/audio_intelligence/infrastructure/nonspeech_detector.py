"""Acoustic non-speech sound detector (packaging crinkle & object handling).

Pure signal processing on the decoded audio + already-measured frame tracks (NumPy/SciPy only,
zero extra dependencies, deterministic).

Distinguishes loud unvoiced non-speech activity (plastic bags, foil crinkling, cardboard box
opening/closing, objects placed on a table, scraping, mechanical noises) from human speech using:

* **voicing strength (Praat F0 + autocorrelation)**: spoken words contain harmonic voiced vowels
  (typically 35-75% voiced frames); packaging and handling noise is almost completely unvoiced;
* **spectral flatness (Wiener entropy)**: noise-like broadband crinkling/friction has high
  spectral flatness (0.20-0.85), whereas harmonic speech and tonal beds have low flatness;
* **high-frequency crinkle ratio** (``>2.5 kHz`` band minus ``120-4500 Hz`` speech band): plastic
  bags, foil and tape peeling concentrate energy in the upper band; cardboard thuds and object
  movement sit lower in the spectrum.

Conservative by design: short unvoiced bursts adjacent to voiced speech (fricatives/plosives) and
any run with non-trivial voicing are NEVER flagged. Changing any constant here changes measured
events: bump ``NONSPEECH_VERSION``.
"""

import math

import numpy as np
from numpy.typing import NDArray

from media_house.modules.audio_intelligence.domain.analysis.acoustic import (
    OBJECT_HANDLING,
    PACKAGING_NOISE,
    AudioEvent,
)
from media_house.modules.audio_intelligence.domain.analysis.config import AcousticConfig
from media_house.modules.audio_intelligence.infrastructure.local_activity import (
    runs,
    speech_aware_floor,
)

type Floats = NDArray[np.float64]

NONSPEECH_VERSION = "nonspeech-1"

_EPSILON = 1e-12
#: Minimum duration (s) for an unvoiced active run to be classified as non-speech noise
#: (protects short unvoiced consonant bursts /p/, /t/, /k/, /s/).
_NONSPEECH_MIN_S = 0.14
#: Maximum voiced-frame share allowed inside a non-speech run (real speech is 35-75% voiced).
_NONSPEECH_MAX_VOICED_SHARE = 0.08
#: Short unvoiced runs touching voiced speech within this margin (s) may be word-edge fricatives.
_NONSPEECH_EDGE_GUARD_S = 0.06
_NONSPEECH_EDGE_MAX_S = 0.35
#: Minimum peak energy rise (dB) above local noise floor and absolute peak floor (dBFS).
_NONSPEECH_MIN_RISE_DB = 8.0
_NONSPEECH_MIN_PEAK_DBFS = -55.0
#: Spectral flatness (geometric/arithmetic mean of power spectrum in 120-7500 Hz).
_NONSPEECH_MIN_FLATNESS = 0.20
_NONSPEECH_FLATNESS_LOW_HZ = 120.0
_NONSPEECH_FLATNESS_HIGH_HZ = 7500.0
#: Packaging crinkle signature (plastic, foil, cellophane, tape): elevated >2.5 kHz band & flatter.
_PACKAGING_HF_RATIO_DB = -6.0
_PACKAGING_MIN_FLATNESS = 0.28


def measure_spectral_flatness(
    samples: NDArray[np.float32],
    sample_rate: int,
    hop: float,
    frames: int,
    *,
    low_hz: float = _NONSPEECH_FLATNESS_LOW_HZ,
    high_hz: float = _NONSPEECH_FLATNESS_HIGH_HZ,
) -> Floats:
    """Per-frame Wiener entropy (spectral flatness in [0, 1]) over ``[low_hz, high_hz]``."""
    if frames == 0 or len(samples) == 0:
        return np.zeros(frames, dtype=np.float64)
    hop_samples = max(1, round(hop * sample_rate))
    win_samples = max(64, 2 * hop_samples)
    nfft = 1 << (win_samples - 1).bit_length()
    window = np.hanning(win_samples).astype(np.float64)
    freqs = np.fft.rfftfreq(nfft, d=1.0 / sample_rate)
    upper = min(high_hz, 0.48 * sample_rate)
    band = (freqs >= low_hz) & (freqs <= upper)
    if not band.any():
        return np.zeros(frames, dtype=np.float64)

    padded = np.pad(samples.astype(np.float64), (win_samples // 2, win_samples))
    centres = (np.arange(frames) * hop_samples) + (hop_samples // 2)
    flatness = np.zeros(frames, dtype=np.float64)
    # Process in vectorized chunks to bound memory on hour-long recordings.
    chunk = 4096
    offsets = np.arange(win_samples, dtype=np.intp)
    for start in range(0, frames, chunk):
        stop = min(frames, start + chunk)
        idx = centres[start:stop, None] + offsets[None, :]
        segs = padded[idx] * window[None, :]
        power = np.abs(np.fft.rfft(segs, n=nfft, axis=1))[:, band] ** 2 + _EPSILON
        geo = np.exp(np.mean(np.log(power), axis=1))
        arith = np.mean(power, axis=1)
        flatness[start:stop] = np.clip(geo / np.maximum(arith, _EPSILON), 0.0, 1.0)
    return flatness


def detect_nonspeech_events(
    samples: NDArray[np.float32],
    sample_rate: int,
    *,
    rms_db: Floats,
    speech_band_db: Floats,
    band_db: Floats,
    f0: Floats,
    pitch_confidence: Floats,
    speech_activity: Floats,
    config: AcousticConfig,
) -> list[AudioEvent]:
    """Detect packaging crinkling and object-handling runs inside active audio frames."""
    n = len(rms_db)
    if n == 0:
        return []
    hop = config.hop
    voiced = np.isfinite(f0) & (np.nan_to_num(pitch_confidence) >= config.voicing_threshold)
    levels = speech_band_db if np.isfinite(speech_band_db).all() else rms_db
    floor = speech_aware_floor(levels, voiced, hop)
    has_hf = np.isfinite(band_db).all()
    hf_floor = speech_aware_floor(band_db, voiced, hop) if has_hf else floor
    active = speech_activity >= 0.5
    if has_hf:
        hf_active = (band_db > hf_floor + _NONSPEECH_MIN_RISE_DB) & (
            band_db > _NONSPEECH_MIN_PEAK_DBFS
        )
        active = active | hf_active
    if not active.any():
        return []
    flatness_lowmid = measure_spectral_flatness(
        samples, sample_rate, hop, n, low_hz=_NONSPEECH_FLATNESS_LOW_HZ, high_hz=2500.0
    )
    flatness_hf = (
        measure_spectral_flatness(
            samples, sample_rate, hop, n, low_hz=2500.0, high_hz=_NONSPEECH_FLATNESS_HIGH_HZ
        )
        if has_hf
        else flatness_lowmid
    )

    min_frames = max(1, round(_NONSPEECH_MIN_S / hop))
    edge_guard = max(1, round(_NONSPEECH_EDGE_GUARD_S / hop))
    edge_max = max(min_frames, round(_NONSPEECH_EDGE_MAX_S / hop))

    events: list[AudioEvent] = []
    for start, end in runs(active):
        length = end - start
        if length < min_frames:
            continue
        voiced_share = float(voiced[start:end].mean())
        if voiced_share > _NONSPEECH_MAX_VOICED_SHARE:
            continue
        # Protect short unvoiced consonant onsets/tails touching voiced speech.
        if length <= edge_max:
            lo = max(0, start - edge_guard)
            hi = min(n, end + edge_guard)
            if voiced[lo:start].any() or voiced[end:hi].any():
                continue
        peak_db = float(max(levels[start:end].max(), rms_db[start:end].max()))
        base_db = float(np.median(floor[start:end]))
        rise_db = peak_db - base_db
        if has_hf:
            hf_peak = float(band_db[start:end].max())
            hf_rise = hf_peak - float(np.median(hf_floor[start:end]))
            peak_db = max(peak_db, hf_peak)
            rise_db = max(rise_db, hf_rise)
        if peak_db < _NONSPEECH_MIN_PEAK_DBFS or rise_db < _NONSPEECH_MIN_RISE_DB:
            continue
        hf_ratio_db = (
            float(np.median(band_db[start:end] - levels[start:end])) if has_hf else -20.0
        )
        med_flat_lowmid = float(np.median(flatness_lowmid[start:end]))
        med_flat_hf = float(np.median(flatness_hf[start:end]))
        is_hf_dominant = has_hf and hf_ratio_db >= _PACKAGING_HF_RATIO_DB
        med_flat = med_flat_hf if is_hf_dominant else med_flat_lowmid
        if med_flat < _NONSPEECH_MIN_FLATNESS:
            continue
        is_packaging = is_hf_dominant and med_flat >= _PACKAGING_MIN_FLATNESS
        kind = PACKAGING_NOISE if is_packaging else OBJECT_HANDLING
        voiceless_score = 1.0 - min(1.0, voiced_share / _NONSPEECH_MAX_VOICED_SHARE)
        flat_score = min(1.0, (med_flat - _NONSPEECH_MIN_FLATNESS) / 0.40)
        confidence = round(0.55 + 0.25 * voiceless_score + 0.15 * flat_score, 4)
        strength = round(min(1.0, max(0.0, rise_db / 30.0)), 4)
        events.append(
            AudioEvent(
                kind=kind,
                start=round(start * hop, 4),
                end=round(end * hop, 4),
                strength=strength,
                confidence=confidence,
                source=f"{kind}/{NONSPEECH_VERSION}",
                details={
                    "peak_dbfs": round(peak_db, 2),
                    "rise_db": round(rise_db, 2),
                    "voiced_share": round(voiced_share, 4),
                    "flatness": round(med_flat, 4),
                    "hf_ratio_db": round(hf_ratio_db, 2) if math.isfinite(hf_ratio_db) else -20.0,
                },
            )
        )
    return events
