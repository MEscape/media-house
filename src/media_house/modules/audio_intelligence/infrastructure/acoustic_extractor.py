"""Acoustic measurement: pitch (Praat), energy, loudness, speech activity, pluggable events.

The prepared audio is decoded ONCE into a shared float array; independent analyzers then run
concurrently on it (NumPy/SciPy/Praat release the GIL for the heavy work). Everything is
measured on a common frame grid (``hop``), in prepared-audio time; the use case maps it onto the
source timeline. Missing measurements stay NaN (``null`` in JSON): an unvoiced frame has no pitch.
"""

import math
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

import numpy as np
from numpy.typing import NDArray
from scipy import signal as dsp

from media_house.modules.audio_intelligence.domain.analysis.acoustic import (
    BREATH,
    IMPULSE,
    SILENCE_FLOOR_DB,
    AcousticMeasurements,
    AcousticTrack,
    AudioEvent,
)
from media_house.modules.audio_intelligence.domain.analysis.config import AcousticConfig
from media_house.modules.audio_intelligence.domain.analysis.serialization import FRAME_PRECISION
from media_house.modules.audio_intelligence.infrastructure.defect_localizer import (
    DEFECTS_VERSION,
    localize_defects,
)
from media_house.modules.audio_intelligence.infrastructure.local_activity import (
    FRICATIVE_BAND_HZ,
    LOCAL_ACTIVITY_VERSION,
    SPEECH_BAND_HIGH_HZ,
    SPEECH_BAND_LOW_HZ,
    measure_local_activity_with_breaths,
    smooth_runs,
)
from media_house.modules.audio_intelligence.infrastructure.nonspeech_detector import (
    NONSPEECH_VERSION,
    detect_nonspeech_events,
)
from media_house.modules.audio_intelligence.infrastructure.wav_io import read_mono_pcm16
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import ExternalSystemError
from media_house.shared.logging import get_logger

_log = get_logger(__name__)

type Floats = NDArray[np.float64]

# Algorithm constants of the analyzers below: not user settings. Changing one changes the measured
# values, so it needs a bump of the analyzer's version string (pinned by a unit test).
ENERGY_VERSION = "rms-1"
LOUDNESS_VERSION = "bs1770-momentary-1"
ACTIVITY_VERSION = "adaptive-2"
_EPSILON = 1e-12
_MIN_PITCH_SECONDS = 0.2
_FIRST_PASS_RANGE = (60.0, 700.0)
_MIN_RANGE_FRAMES = 20
_MIN_DYNAMIC_DB = 6.0
_ABSOLUTE_VOICED_FLOOR_DB = -60.0
_MAX_GAP_FRAMES = 3
_MIN_RUN_FRAMES = 3
#: Voiced frames count as speech this far above the noise floor (a lower bar than pure energy).
_VOICED_ACTIVITY_MARGIN_DB = 3.0
_NOISE_WINDOW_SECONDS = 2.0
_NOISE_GUARD_SECONDS = 0.2
_NOISE_MIN_SECONDS = 0.3
_NOISE_MAX_CHANGE_DB_PER_SECOND = 12.0
IMPULSE_VERSION = "transient-1"
_IMPULSE_WINDOW = 0.005
_IMPULSE_CONTEXT = 0.3
_IMPULSE_RISE_DB = 20.0
_IMPULSE_ATTACK_DB = 12.0
_IMPULSE_FULL_RISE_DB = 40.0
_IMPULSE_RELEASE_DB = 6.0
_IMPULSE_MAX_SECONDS = 1.0
_IMPULSE_FLOOR_DBFS = -50.0
#: The level 40-80 ms after the peak (windows 8-16) must lie this far below it.
_IMPULSE_PEAK_WINDOWS = 6
_IMPULSE_DECAY_FROM = 8
_IMPULSE_DECAY_TO = 16
_IMPULSE_DECAY_DB = 12.0


@dataclass(frozen=True, slots=True)
class AudioSignal:
    """The shared decoded audio every analyzer reads (never modified)."""

    samples: NDArray[np.float32]
    sample_rate: int

    @property
    def duration(self) -> float:
        return len(self.samples) / self.sample_rate


@dataclass(frozen=True, slots=True)
class PitchTrack:
    f0: Floats
    confidence: Floats
    parameters: dict[str, float] = field(default_factory=dict)
    warnings: tuple[str, ...] = ()


class PitchAnalyzer(Protocol):
    """Replaceable F0 tracker. Output is on the frame grid: ``frames`` values, NaN = unvoiced."""

    @property
    def identity(self) -> str: ...

    def analyze(self, signal: AudioSignal, config: AcousticConfig, frames: int) -> PitchTrack: ...


class AudioEventDetector(Protocol):
    """Pluggable non-verbal event detector (laughter, breath, music, ...).

    One ships by default: ``ImpulseDetector`` (bangs, explosions, slams).
    """

    @property
    def name(self) -> str: ...

    @property
    def version(self) -> str: ...

    def detect(self, signal: AudioSignal) -> list[AudioEvent]:
        """Events in seconds from the start of ``signal``. Never invent confidence."""
        ...


class ImpulseDetector:
    """Bangs and explosions: a level jump far above the recent background within ~10 ms.

    Pure signal processing on the decoded audio (no model). The level is the RMS over 5 ms
    windows; an onset must rise ``_IMPULSE_RISE_DB`` above the median of the preceding 300 ms,
    ``_IMPULSE_ATTACK_DB`` within two windows, and die away by ``_IMPULSE_DECAY_DB`` within
    40-80 ms of its peak. Speech onsets pass the first two but not the decay (measured on the
    MEsc samples: bangs decay 16-28 dB, syllables mostly under 12 dB). The event lasts until
    the level falls back near the background (at most ``_IMPULSE_MAX_SECONDS``).
    ``confidence`` grows with how far the jump clears the rise threshold.
    """

    @property
    def name(self) -> str:
        return IMPULSE

    @property
    def version(self) -> str:
        return IMPULSE_VERSION

    def detect(self, signal: AudioSignal) -> list[AudioEvent]:
        width = max(1, round(_IMPULSE_WINDOW * signal.sample_rate))
        count = len(signal.samples) // width
        context = round(_IMPULSE_CONTEXT / _IMPULSE_WINDOW)
        if count <= context + 2:
            return []
        samples = signal.samples[: count * width].astype(np.float64).reshape(count, width)
        level = 10 * np.log10(np.mean(samples**2, axis=1) + _EPSILON)
        # background[i] = median level of the ``context`` windows ending two windows before i
        background = np.full(count, np.inf)
        windows = np.lib.stride_tricks.sliding_window_view(level[: count - 2], context)
        # in blocks: the median copies its input, and an hour of audio is 720k windows
        window_medians = np.concatenate(
            [np.median(windows[i : i + 65_536], axis=1) for i in range(0, len(windows), 65_536)]
        )
        background[context + 1 : count] = window_medians[: count - context - 1]
        attack = np.full(count, -np.inf)
        attack[2:] = level[2:] - level[:-2]
        onsets = np.flatnonzero(
            (level - background >= _IMPULSE_RISE_DB)
            & (attack >= _IMPULSE_ATTACK_DB)
            & (level >= _IMPULSE_FLOOR_DBFS)
        )
        events: list[AudioEvent] = []
        free_from = 0
        longest = round(_IMPULSE_MAX_SECONDS / _IMPULSE_WINDOW)
        for onset in onsets.tolist():
            if onset < free_from:
                continue
            peak = onset + int(np.argmax(level[onset : onset + _IMPULSE_PEAK_WINDOWS]))
            after = level[peak + _IMPULSE_DECAY_FROM : peak + _IMPULSE_DECAY_TO]
            if len(after) == 0 or level[peak] - float(np.median(after)) < _IMPULSE_DECAY_DB:
                continue  # a sustained sound (a spoken syllable, music) does not die away fast
            base = float(background[onset])
            tail = level[onset + 1 : onset + longest]
            fallen = np.flatnonzero(tail < base + _IMPULSE_RELEASE_DB)
            end = onset + 1 + (int(fallen[0]) if len(fallen) else len(tail))
            peak_db = float(level[onset:end].max())
            sample_peak = float(np.abs(samples[onset:end]).max())
            rise = peak_db - base
            excess = (rise - _IMPULSE_RISE_DB) / (_IMPULSE_FULL_RISE_DB - _IMPULSE_RISE_DB)
            events.append(
                AudioEvent(
                    kind=IMPULSE,
                    start=round(onset * width / signal.sample_rate, 4),
                    end=round(end * width / signal.sample_rate, 4),
                    strength=round(min(1.0, max(0.0, rise / _IMPULSE_FULL_RISE_DB)), 4),
                    confidence=round(0.5 + 0.5 * min(1.0, max(0.0, excess)), 4),
                    source=f"{IMPULSE}/{IMPULSE_VERSION}",
                    details={
                        "peak_dbfs": round(20 * math.log10(max(sample_peak, _EPSILON)), 2),
                        "rise_db": round(rise, 2),
                        "background_db": round(base, 2),
                    },
                ),
            )
            free_from = end
        return events


#: The Praat version inside each parselmouth release that has been used here.
_PRAAT_OF = {"0.4.7": "6.1.38"}


class ParselmouthPitchAnalyzer:
    """Praat's autocorrelation pitch tracker with Hirst-style two-pass range estimation.

    Pass one tracks a wide range; the speaker's 25th/75th percentile then set the real range
    (``0.75*q1`` .. ``2.5*q3``) for the final pass, which removes most octave errors. Explicit
    ``pitch_floor``/``pitch_ceiling`` in the config skip pass one.
    """

    @property
    def identity(self) -> str:
        """The engine's version, a cache key. When the operating system refuses to load the native
        library (an application-control policy), the installed package's own metadata names the
        same engine, so a stored analysis can still be reused; measuring needs the library."""
        try:
            import parselmouth
        except ImportError:
            from importlib.metadata import PackageNotFoundError, version

            try:
                found = version("praat-parselmouth")
            except PackageNotFoundError:
                raise
            if (praat := _PRAAT_OF.get(found)) is None:
                raise
            return f"parselmouth-{found}/praat-{praat}"
        return f"parselmouth-{parselmouth.__version__}/praat-{parselmouth.PRAAT_VERSION}"

    def analyze(self, signal: AudioSignal, config: AcousticConfig, frames: int) -> PitchTrack:
        nothing = PitchTrack(np.full(frames, math.nan), np.full(frames, math.nan))
        if signal.duration < _MIN_PITCH_SECONDS or frames == 0:
            return PitchTrack(
                nothing.f0,
                nothing.confidence,
                warnings=("audio too short for pitch analysis",),
            )
        warnings: list[str] = []
        if config.pitch_floor is not None and config.pitch_ceiling is not None:
            floor, ceiling = config.pitch_floor, config.pitch_ceiling
        else:
            first, _ = self._track(signal, config, *_FIRST_PASS_RANGE, frames)
            voiced = first[np.isfinite(first)]
            if len(voiced) >= _MIN_RANGE_FRAMES:
                q1, q3 = np.percentile(voiced, [25, 75])
                floor = config.pitch_floor or max(30.0, 0.75 * float(q1))
                ceiling = config.pitch_ceiling or min(1200.0, 2.5 * float(q3))
            else:
                floor, ceiling = (
                    config.pitch_floor or _FIRST_PASS_RANGE[0],
                    (config.pitch_ceiling or _FIRST_PASS_RANGE[1]),
                )
                warnings.append("too little voiced speech to estimate the speaker's pitch range")
        f0, confidence = self._track(signal, config, floor, ceiling, frames)
        return PitchTrack(
            f0,
            confidence,
            parameters={"pitch_floor": float(floor), "pitch_ceiling": float(ceiling)},
            warnings=tuple(warnings),
        )

    def _track(
        self,
        signal: AudioSignal,
        config: AcousticConfig,
        floor: float,
        ceiling: float,
        frames: int,
    ) -> tuple[Floats, Floats]:
        import parselmouth

        try:
            sound = parselmouth.Sound(signal.samples.astype(np.float64), signal.sample_rate)
            pitch = sound.to_pitch_ac(
                time_step=config.hop,
                pitch_floor=floor,
                pitch_ceiling=ceiling,
                voicing_threshold=config.voicing_threshold,
            )
        except parselmouth.PraatError as exc:
            raise ExternalSystemError(
                f"Praat pitch analysis failed: {exc}",
                user_message="Pitch analysis failed for this audio.",
            ) from exc
        selected = pitch.selected_array
        frequency = np.asarray(selected["frequency"], dtype=np.float64)
        strength = np.clip(np.asarray(selected["strength"], dtype=np.float64), 0.0, 1.0)
        # Praat's frame times are not on our grid (and may sit exactly between two cells), so
        # take for every grid centre the NEAREST pitch frame, if one is within 3/4 of a hop.
        xs = np.asarray(pitch.xs(), dtype=np.float64)
        centres = (np.arange(frames) + 0.5) * config.hop
        upper = np.clip(np.searchsorted(xs, centres), 1, max(1, len(xs) - 1))
        lower = upper - 1
        nearest = np.where(np.abs(xs[lower] - centres) <= np.abs(xs[upper] - centres), lower, upper)
        close = np.abs(xs[nearest] - centres) <= 0.75 * config.hop
        f0 = np.where(close & (frequency[nearest] > 0), frequency[nearest], math.nan)
        confidence = np.where(close, strength[nearest], math.nan)
        return f0, confidence


# --- energy and loudness -------------------------------------------------------------------------
def _k_weighting(rate: int) -> list[tuple[Floats, Floats]]:
    """ITU-R BS.1770 K-weighting as two biquads (shelf + high-pass) designed for ``rate``."""

    def shelf(f0: float, gain_db: float, q: float) -> tuple[Floats, Floats]:
        a = 10 ** (gain_db / 40)
        w0 = 2 * math.pi * f0 / rate
        alpha = math.sin(w0) / (2 * q)
        cos = math.cos(w0)
        root = 2 * math.sqrt(a) * alpha
        b = np.array(
            [
                a * ((a + 1) + (a - 1) * cos + root),
                -2 * a * ((a - 1) + (a + 1) * cos),
                a * ((a + 1) + (a - 1) * cos - root),
            ],
        )
        denominator = np.array(
            [
                (a + 1) - (a - 1) * cos + root,
                2 * ((a - 1) - (a + 1) * cos),
                (a + 1) - (a - 1) * cos - root,
            ],
        )
        return b / denominator[0], denominator / denominator[0]

    def high_pass(f0: float, q: float) -> tuple[Floats, Floats]:
        w0 = 2 * math.pi * f0 / rate
        alpha = math.sin(w0) / (2 * q)
        cos = math.cos(w0)
        b = np.array([(1 + cos) / 2, -(1 + cos), (1 + cos) / 2])
        denominator = np.array([1 + alpha, -2 * cos, 1 - alpha])
        return b / denominator[0], denominator / denominator[0]

    return [
        shelf(1681.974450955533, 3.999843853973347, 0.7071752369554196),
        high_pass(38.13547087602444, 0.5003270373238773),
    ]


def _windowed_mean_square(power: Floats, centres: Floats, half_window: int) -> Floats:
    """Mean of ``power`` over ``centre +/- half_window`` samples (clipped at the edges)."""
    cumulative = np.concatenate(([0.0], np.cumsum(power)))
    lo = np.clip(centres - half_window, 0, len(power)).astype(int)
    hi = np.clip(centres + half_window, 0, len(power)).astype(int)
    return np.asarray((cumulative[hi] - cumulative[lo]) / np.maximum(hi - lo, 1), dtype=np.float64)


def measure_energy(
    signal: AudioSignal, config: AcousticConfig, frames: int
) -> tuple[Floats, Floats]:
    """Per-frame RMS in dBFS and momentary K-weighted loudness (LUFS-style, ungated)."""
    samples = signal.samples.astype(np.float64)
    hop = max(1, round(config.hop * signal.sample_rate))
    centres = ((np.arange(frames) + 0.5) * hop).astype(int)
    rms_ms = _windowed_mean_square(samples**2, centres, hop)
    rms_db = np.maximum(10 * np.log10(rms_ms + _EPSILON), SILENCE_FLOOR_DB)

    weighted = samples
    for b, a in _k_weighting(signal.sample_rate):
        weighted = dsp.lfilter(b, a, weighted)
    half = max(1, round(config.loudness_window * signal.sample_rate / 2))
    loudness_ms = _windowed_mean_square(weighted**2, centres, half)
    loudness = np.maximum(-0.691 + 10 * np.log10(loudness_ms + _EPSILON), SILENCE_FLOOR_DB)
    return rms_db, loudness


def measure_band_level(signal: AudioSignal, config: AcousticConfig, frames: int) -> Floats:
    """Per-frame RMS (dBFS) above the fricative band edge; NaN when the rate cannot carry it."""
    if signal.sample_rate <= 2.2 * FRICATIVE_BAND_HZ:
        return np.full(frames, math.nan)
    sos = dsp.butter(4, FRICATIVE_BAND_HZ, "highpass", fs=signal.sample_rate, output="sos")
    high = dsp.sosfilt(sos, signal.samples.astype(np.float64))
    hop = max(1, round(config.hop * signal.sample_rate))
    centres = ((np.arange(frames) + 0.5) * hop).astype(int)
    level = _windowed_mean_square(high**2, centres, hop)
    return np.asarray(np.maximum(10 * np.log10(level + _EPSILON), SILENCE_FLOOR_DB))


def measure_speech_band_level(signal: AudioSignal, config: AcousticConfig, frames: int) -> Floats:
    """Per-frame RMS (dBFS) in the speech band (120-4500 Hz); NaN if sample rate is too low."""
    upper = min(SPEECH_BAND_HIGH_HZ, 0.45 * signal.sample_rate)
    if upper <= SPEECH_BAND_LOW_HZ * 1.5:
        return np.full(frames, math.nan)
    sos = dsp.butter(
        4, [SPEECH_BAND_LOW_HZ, upper], "bandpass", fs=signal.sample_rate, output="sos"
    )
    filtered = dsp.sosfilt(sos, signal.samples.astype(np.float64))
    hop = max(1, round(config.hop * signal.sample_rate))
    centres = ((np.arange(frames) + 0.5) * hop).astype(int)
    level = _windowed_mean_square(filtered**2, centres, hop)
    return np.asarray(np.maximum(10 * np.log10(level + _EPSILON), SILENCE_FLOOR_DB))


def measure_activity(
    rms_db: Floats,
    f0: Floats,
    confidence: Floats,
    config: AcousticConfig,
) -> Floats:
    """Speech activity: energy well above the noise floor, or clearly voiced; gaps/specks smoothed.

    Audio without enough dynamic range (silence, constant hum) has no activity at all.
    """
    if len(rms_db) == 0:
        return np.zeros(0)
    floor, peak = np.percentile(rms_db, [10, 95])
    voiced = np.isfinite(f0) & (np.nan_to_num(confidence) >= config.voicing_threshold)
    noise = _local_noise_floor(rms_db, voiced, float(floor), config.hop)
    if peak - floor < _MIN_DYNAMIC_DB:
        # No level contrast to separate speech from background: only clear voicing counts.
        active = voiced & (rms_db > _ABSOLUTE_VOICED_FLOOR_DB)
    else:
        active = (rms_db > noise + config.activity_margin_db) | (
            voiced & (rms_db > noise + _VOICED_ACTIVITY_MARGIN_DB)
        )
    return _smooth_runs(active).astype(np.float64)


def _local_noise_floor(
    rms_db: Floats, voiced: NDArray[np.bool_], floor: float, hop: float
) -> Floats:
    """Track changing room noise without learning sustained voiced speech as background.

    Exclude voiced frames and their consonant neighbourhood from noise estimation. A block
    without enough independent background retains the previous estimate. Limit each update
    and cap it below any locally measured voice, so a new quiet speaker remains protected.
    """
    guard = max(1, round(_NOISE_GUARD_SECONDS / hop))
    protected = (
        dsp.convolve(
            voiced.astype(np.float64), np.ones(2 * guard + 1), mode="same", method="direct"
        )
        > 0
    )
    width = max(1, round(_NOISE_WINDOW_SECONDS / hop))
    minimum = max(1, round(_NOISE_MIN_SECONDS / hop))
    noise = np.full(len(rms_db), floor, dtype=np.float64)
    previous = floor
    for start in range(0, len(rms_db), width):
        stop = min(start + width, len(rms_db))
        levels = rms_db[start:stop]
        candidates = levels[~protected[start:stop]]
        if len(candidates) >= minimum:
            estimate = float(np.percentile(candidates, 10))
            change = _NOISE_MAX_CHANGE_DB_PER_SECOND * (stop - start) * hop
            previous = min(previous + change, max(previous - change, estimate))
        voice = levels[voiced[start:stop]]
        if len(voice):
            previous = min(
                previous, float(np.percentile(voice, 10)) - 2 * _VOICED_ACTIVITY_MARGIN_DB
            )
        noise[start:stop] = previous
    return noise


def _smooth_runs(active: NDArray[np.bool_]) -> NDArray[np.bool_]:
    """Fill silent gaps up to 3 frames, then drop active runs of 2 frames or fewer.

    Only runs enclosed by the other state are changed; the start and end of the audio stay as
    measured.
    """
    return smooth_runs(active, _MAX_GAP_FRAMES, _MIN_RUN_FRAMES - 1)


def _round_columns(columns: dict[str, Floats]) -> dict[str, Floats]:
    return {name: np.round(values, FRAME_PRECISION[name]) for name, values in columns.items()}


class AcousticExtractor:
    """Structurally implements ``application.ports.AcousticExtractor``."""

    def __init__(
        self,
        pitch: PitchAnalyzer | None = None,
        detectors: tuple[AudioEventDetector, ...] | None = None,
        *,
        max_workers: int = 3,
    ) -> None:
        self._pitch = pitch or ParselmouthPitchAnalyzer()
        self._detectors = (ImpulseDetector(),) if detectors is None else detectors
        self._max_workers = max_workers

    def identity(self, config: AcousticConfig) -> dict[str, str]:
        found = {
            "pitch": self._pitch.identity,
            "energy": ENERGY_VERSION,
            "loudness": LOUDNESS_VERSION,
            "activity": (
                ACTIVITY_VERSION
                if config.activity_detector == "adaptive"
                else LOCAL_ACTIVITY_VERSION
            ),
            "defects": DEFECTS_VERSION,
            "nonspeech": NONSPEECH_VERSION,
        }
        found.update({f"detector:{d.name}": d.version for d in self._detectors})
        return found

    def measure(
        self,
        audio: Path,
        config: AcousticConfig,
        cancellation: CancellationToken,
    ) -> AcousticMeasurements:
        samples, rate = read_mono_pcm16(audio)
        signal = AudioSignal(samples, rate)
        frames = math.ceil(signal.duration / config.hop)
        cancellation.raise_if_cancelled()

        with ThreadPoolExecutor(
            max_workers=self._max_workers, thread_name_prefix="acoustic"
        ) as pool:
            pitch_job = pool.submit(self._pitch.analyze, signal, config, frames)
            energy_job = pool.submit(measure_energy, signal, config, frames)
            detector_jobs = [pool.submit(_run_detector, d, signal) for d in self._detectors]
            pitch = pitch_job.result()
            rms_db, loudness = energy_job.result()
            detected = [event for job in detector_jobs for event in job.result()]
        cancellation.raise_if_cancelled()

        if config.activity_detector == "adaptive":
            speech = measure_activity(rms_db, pitch.f0, pitch.confidence, config)
            band = measure_band_level(signal, config, frames)
            speech_band = measure_speech_band_level(signal, config, frames)
        else:
            band = measure_band_level(signal, config, frames)
            speech_band = measure_speech_band_level(signal, config, frames)
            speech, breaths = measure_local_activity_with_breaths(
                rms_db, band, pitch.f0, pitch.confidence, config, speech_band_db=speech_band
            )
            detected.extend(
                AudioEvent(
                    kind=BREATH,
                    start=round(b.start, 4),
                    end=round(b.end, 4),
                    strength=round(b.strength, 4),
                    confidence=0.75,
                    source=f"{BREATH}/{LOCAL_ACTIVITY_VERSION}",
                    details={
                        "peak_dbfs": round(b.peak_db, 2),
                        "below_speech_db": round(b.below_speech_db, 2),
                    },
                )
                for b in breaths
            )
        detected.extend(
            detect_nonspeech_events(
                signal.samples,
                signal.sample_rate,
                rms_db=rms_db,
                speech_band_db=speech_band,
                band_db=band,
                f0=pitch.f0,
                pitch_confidence=pitch.confidence,
                speech_activity=speech,
                config=config,
            )
        )
        defects = localize_defects(
            signal.samples,
            signal.sample_rate,
            rms_db,
            speech,
            config.hop,
            transients=[e for e in detected if e.kind == IMPULSE],
        )
        columns = _round_columns(
            {
                "f0": pitch.f0,
                "pitch_confidence": pitch.confidence,
                "rms_db": rms_db,
                "loudness": loudness,
                "speech": speech,
            },
        )
        track = AcousticTrack.of(
            origin=0.0,
            hop=config.hop,
            f0=_values(columns["f0"]),
            pitch_confidence=_values(columns["pitch_confidence"]),
            rms_db=_values(columns["rms_db"]),
            loudness=_values(columns["loudness"]),
            speech=_values(columns["speech"]),
        )
        _log.info(
            "Acoustic measurements done",
            seconds=round(signal.duration, 1),
            frames=frames,
            voiced=int(np.isfinite(pitch.f0).sum()),
            speech=int(speech.sum()),
            defects=len(defects),
            pitch=self._pitch.identity,
        )
        return AcousticMeasurements(
            track=track,
            identity=self.identity(config),
            parameters=pitch.parameters,
            events=tuple(sorted(detected, key=lambda e: (e.start, e.kind))),
            warnings=pitch.warnings,
            defects=tuple(defects),
        )


def _values(values: Floats) -> list[float]:
    return [float(v) for v in values]


def _run_detector(detector: AudioEventDetector, signal: AudioSignal) -> list[AudioEvent]:
    try:
        return detector.detect(signal)
    except Exception as exc:
        raise ExternalSystemError(
            f"Event detector {detector.name!r} failed: {exc}",
            user_message=f"The '{detector.name}' event detector failed.",
        ) from exc
