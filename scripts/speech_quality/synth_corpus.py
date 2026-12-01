"""Deterministic synthetic speech-like clips with KNOWN word times (ground truth for silence tests).

Speech is NOT real phonemes: a voiced harmonic source with an f0 contour and formant-shaped
spectral envelope, in syllable bursts, optional fricative (high-passed noise) onsets/tails,
grouped into words and phrases. Phrase gaps last 0.2-4 s. A condition then adds room noise,
hum, a music bed, breaths, a level step, a quiet speaker or low-volume trailing words.

    from scripts.speech_quality.synth_corpus import CONDITIONS, synthesize, write_wav
"""

import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from numpy.typing import NDArray
from scipy import signal as dsp

type Floats = NDArray[np.float64]

SAMPLE_RATE = 16_000
#: RMS (dBFS) of the speech while a word is sounding, before any condition gain.
REFERENCE_DB = -22.0
#: Low-level broadband floor present in every clip (real recordings are never digital zero).
DITHER_DB = -75.0
_LEAD_S = 0.6
_TAIL_S = 1.0


@dataclass(frozen=True, slots=True)
class Condition:
    name: str
    noise: str | None = None  # "white" | "pink"
    snr_db: float = 0.0
    hum: bool = False
    gain_db: float = 0.0
    level_step_db: float = 0.0  # speech level change halfway through (negative = quieter)
    breaths: bool = False
    edge_breaths: bool = False  # pre-speech inhales placed 40-80 ms before the next word
    music: bool = False
    harmonic_music: bool = False  # harmonic tonal bed strong enough to voice silent gaps
    low_trailing: bool = False
    short_vs_long: bool = False  # balanced 0.20-0.35 s natural pauses vs 1.0-3.5 s long pauses


CONDITIONS: tuple[Condition, ...] = (
    Condition("clean"),
    Condition("white_snr30", noise="white", snr_db=30.0),
    Condition("white_snr20", noise="white", snr_db=20.0),
    Condition("white_snr10", noise="white", snr_db=10.0),
    Condition("pink_snr30", noise="pink", snr_db=30.0),
    Condition("pink_snr20", noise="pink", snr_db=20.0),
    Condition("pink_snr10", noise="pink", snr_db=10.0),
    Condition("hum_50hz", hum=True),
    Condition("quiet_speaker", gain_db=-30.0),
    Condition("level_step", level_step_db=-12.0, noise="pink", snr_db=30.0),
    Condition("breaths", breaths=True),
    Condition("breaths_edge", edge_breaths=True),
    Condition("music_bed", music=True),
    Condition("harmonic_music", harmonic_music=True),
    Condition("low_trailing", low_trailing=True, noise="pink", snr_db=30.0),
    Condition("short_vs_long", short_vs_long=True, noise="pink", snr_db=25.0),
)


@dataclass(frozen=True, slots=True)
class Truth:
    """Ground truth of one clip, in seconds."""

    words: tuple[tuple[float, float], ...]
    duration: float

    @property
    def gaps(self) -> tuple[tuple[float, float], ...]:
        """Every silence between speech (including before the first and after the last word)."""
        found = [(0.0, self.words[0][0])]
        found += [(a[1], b[0]) for a, b in zip(self.words, self.words[1:], strict=False)]
        found.append((self.words[-1][1], self.duration))
        return tuple(found)


def db(value: float) -> float:
    return 10.0 ** (value / 20.0)


def _rms(x: Floats) -> float:
    return float(np.sqrt(np.mean(x**2))) if len(x) else 0.0


def _envelope(n: int, attack: int, release: int) -> Floats:
    env = np.ones(n)
    attack, release = min(attack, n // 2), min(release, n // 2)
    env[:attack] = np.sin(np.linspace(0, np.pi / 2, attack, endpoint=False)) ** 2
    env[n - release :] *= np.cos(np.linspace(0, np.pi / 2, release, endpoint=False)) ** 2
    return env


def _syllable(rng: np.random.Generator, seconds: float, f0: float) -> Floats:
    n = round(seconds * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    contour = np.linspace(f0 * rng.uniform(0.9, 1.1), f0 * rng.uniform(0.85, 1.05), n)
    contour *= 1.0 + 0.01 * np.sin(2 * np.pi * 5.0 * t)
    phase = 2 * np.pi * np.cumsum(contour) / SAMPLE_RATE
    formants = (rng.uniform(300, 800), rng.uniform(900, 2200), rng.uniform(2300, 3000))
    out = np.zeros(n)
    for k in range(1, 40):
        freq = k * f0
        if freq > 4500:
            break
        weight = sum(np.exp(-0.5 * ((freq - fc) / (0.15 * fc + 60)) ** 2) for fc in formants)
        out += (weight + 0.05) / k**0.5 * np.sin(k * phase)
    return out * _envelope(n, round(0.02 * SAMPLE_RATE), round(0.04 * SAMPLE_RATE))


def _fricative(rng: np.random.Generator, seconds: float) -> Floats:
    n = round(seconds * SAMPLE_RATE)
    sos = dsp.butter(4, 3000, btype="highpass", fs=SAMPLE_RATE, output="sos")
    noise = dsp.sosfilt(sos, rng.standard_normal(n))
    return noise * _envelope(n, round(0.02 * SAMPLE_RATE), round(0.02 * SAMPLE_RATE))


def _word(rng: np.random.Generator, f0: float) -> Floats:
    parts: list[Floats] = []
    voiced_len = 0
    for _ in range(int(rng.integers(1, 4))):
        parts.append(_syllable(rng, rng.uniform(0.11, 0.2), f0))
    voiced = np.concatenate(parts)
    voiced_len = len(voiced)
    voiced *= 0.25 / max(_rms(voiced), 1e-9)
    pieces = [voiced]
    if rng.random() < 0.4:
        pieces.insert(0, _fricative(rng, rng.uniform(0.06, 0.1)) * db(-12) * 0.25 / 0.7)
    if rng.random() < 0.3:
        pieces.append(_fricative(rng, rng.uniform(0.06, 0.1)) * db(-12) * 0.25 / 0.7)
    _ = voiced_len
    return np.concatenate(pieces)


def _colored(rng: np.random.Generator, n: int, kind: str) -> Floats:
    white = rng.standard_normal(n)
    if kind == "white":
        return white
    spectrum = np.fft.rfft(white)
    freqs = np.fft.rfftfreq(n, 1 / SAMPLE_RATE)
    freqs[0] = freqs[1]
    return np.fft.irfft(spectrum / np.sqrt(freqs), n)


def _breath(rng: np.random.Generator, seconds: float) -> Floats:
    n = round(seconds * SAMPLE_RATE)
    sos = dsp.butter(2, [400, 2500], btype="bandpass", fs=SAMPLE_RATE, output="sos")
    return dsp.sosfilt(sos, rng.standard_normal(n)) * np.hanning(n)


def _music(n: int, rng: np.random.Generator) -> Floats:
    t = np.arange(n) / SAMPLE_RATE
    chords = ((220.0, 277.2, 329.6), (196.0, 246.9, 293.7), (174.6, 220.0, 261.6))
    out = np.zeros(n)
    block = 2 * SAMPLE_RATE
    for index, start in enumerate(range(0, n, block)):
        chord = chords[(index + int(rng.integers(0, 3))) % 3]
        sl = slice(start, min(n, start + block))
        out[sl] = sum((np.sin(2 * np.pi * f * t[sl]) for f in chord), np.zeros(len(t[sl])))
    return out * (1.0 + 0.2 * np.sin(2 * np.pi * 0.5 * t))


def _harmonic_music(n: int, rng: np.random.Generator) -> Floats:
    """Harmonic tonal pad whose periodicity triggers autocorrelation pitch trackers in gaps."""
    t = np.arange(n) / SAMPLE_RATE
    roots = (196.0, 220.0, 174.6)
    out = np.zeros(n)
    block = 3 * SAMPLE_RATE
    for index, start in enumerate(range(0, n, block)):
        root = roots[(index + int(rng.integers(0, 3))) % len(roots)]
        sl = slice(start, min(n, start + block))
        out[sl] = sum(
            (np.sin(2 * np.pi * root * k * t[sl]) / k for k in (1, 2, 3, 4)),
            np.zeros(len(t[sl])),
        )
    return out


def synthesize(
    condition: Condition, seed: int, phrases: int = 8
) -> tuple[NDArray[np.float32], Truth]:
    """One clip: float32 mono at ``SAMPLE_RATE`` and its ground truth. Deterministic per args."""
    rng = np.random.default_rng(seed)
    f0 = float(rng.uniform(100, 180))
    pieces: list[tuple[float, Floats]] = []
    cursor = _LEAD_S
    for phrase in range(phrases):
        count = int(rng.integers(3, 7))
        for index in range(count):
            word = _word(rng, f0)
            pieces.append((cursor, word))
            cursor += len(word) / SAMPLE_RATE
            if index < count - 1:
                step = float(rng.uniform(0.06, 0.25))
                cursor += step
        if phrase < phrases - 1:
            if condition.short_vs_long:
                gap = float(rng.uniform(0.20, 0.35) if phrase % 2 == 0 else rng.uniform(1.0, 3.5))
            else:
                gap = float(
                    rng.uniform(0.5, 4.0) if rng.random() < 0.8 else rng.uniform(0.20, 0.35)
                )
            cursor += gap
    duration = cursor + _TAIL_S
    total = round(duration * SAMPLE_RATE)
    speech = np.zeros(total)
    words: list[tuple[float, float]] = []
    for index, (start, word) in enumerate(pieces):
        begin = round(start * SAMPLE_RATE)
        gain = db(rng.uniform(-2, 2))
        following = pieces[index + 1][0] if index + 1 < len(pieces) else duration
        gap = following - (start + len(word) / SAMPLE_RATE)
        if condition.low_trailing and gap >= 0.5:
            gain *= db(-15)
        if condition.level_step_db and start > duration / 2:
            gain *= db(condition.level_step_db)
        speech[begin : begin + len(word)] = word * gain
        words.append((begin / SAMPLE_RATE, (begin + len(word)) / SAMPLE_RATE))
    truth = Truth(tuple(words), total / SAMPLE_RATE)
    inside = np.zeros(total, dtype=bool)
    for start, end in words:
        inside[round(start * SAMPLE_RATE) : round(end * SAMPLE_RATE)] = True
    # reference scaling: the loud (unattenuated) speech sits at REFERENCE_DB
    scale = db(REFERENCE_DB) / max(_rms(speech[inside]), 1e-9)
    speech *= scale
    mix = speech * db(condition.gain_db)
    mix += rng.standard_normal(total) * db(DITHER_DB)
    if condition.noise is not None:
        noise = _colored(rng, total, condition.noise)
        mix += noise / max(_rms(noise), 1e-9) * db(REFERENCE_DB - condition.snr_db)
    if condition.hum:
        t = np.arange(total) / SAMPLE_RATE
        hum = sum((np.sin(2 * np.pi * 50 * k * t) / k for k in (1, 2, 3, 4)), np.zeros(total))
        mix += hum / _rms(hum) * db(REFERENCE_DB - 28)
    if condition.music:
        music = _music(total, rng)
        mix += music / _rms(music) * db(REFERENCE_DB - 22)
    if condition.harmonic_music:
        hmusic = _harmonic_music(total, rng)
        mix += hmusic / _rms(hmusic) * db(REFERENCE_DB - 15)
    if condition.breaths:
        for start, end in truth.gaps:
            if end - start >= 0.9 and rng.random() < 0.7:
                length = float(rng.uniform(0.3, 0.5))
                at = float(rng.uniform(start + 0.2, end - 0.2 - length))
                begin = round(at * SAMPLE_RATE)
                breath = _breath(rng, length)
                mix[begin : begin + len(breath)] += (
                    breath / max(_rms(breath), 1e-9) * db(REFERENCE_DB - 26)
                )
    if condition.edge_breaths:
        for start, end in truth.gaps[:-1]:
            if end - start >= 0.9:
                length = float(rng.uniform(0.3, 0.45))
                lead = float(rng.uniform(0.04, 0.08))
                at = end - lead - length
                if at > start + 0.15:
                    begin = round(at * SAMPLE_RATE)
                    breath = _breath(rng, length)
                    mix[begin : begin + len(breath)] += (
                        breath / max(_rms(breath), 1e-9) * db(REFERENCE_DB - 25)
                    )
    return np.clip(mix, -1.0, 1.0).astype(np.float32), truth


def write_wav(path: Path, samples: NDArray[np.float32]) -> None:
    pcm = np.round(samples.astype(np.float64) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(pcm.tobytes())
