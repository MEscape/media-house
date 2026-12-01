"""Stage engines built from FFmpeg filters. Each maps engine-neutral parameters to one filter graph.

A stage engine knows HOW (filter names, units) and nothing about WHEN or HOW MUCH: planners
decide that. Replacing an engine (a neural denoiser, another de-esser) means writing a class like
these for the same stage and registering it in ``module.py``; revision strings are part of the
processing identity, so changing a mapping here retires results made with the old one.
"""

import math
from abc import ABC, abstractmethod
from collections.abc import Mapping
from pathlib import Path
from typing import ClassVar

import numpy as np
from scipy.io import wavfile

from media_house.modules.audio_improvement.application.ports import EngineIdentity
from media_house.modules.audio_improvement.domain.values import Parameter, ProcessingStage
from media_house.modules.audio_improvement.infrastructure.alignment import impulse_latency
from media_house.modules.audio_improvement.infrastructure.ffmpeg_tool import FfmpegTool
from media_house.modules.audio_improvement.infrastructure.ffmpeg_transcoder import read_wav
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import ExternalSystemError
from media_house.shared.logging import get_logger

_log = get_logger(__name__)

#: Mains harmonics notched out when hum is reported (all sit below the Nyquist of 16 kHz audio).
_HUM_HARMONICS = 3
_HUM_NOTCH_Q = 30
#: afftdn reduction range (dB): strength 0..1 maps linearly onto it.
_NR_MIN_DB, _NR_MAX_DB = 6.0, 30.0
#: afftdn's processing delay when it cannot be measured (FFmpeg 6-9: 25 ms at 8-96 kHz).
_AFFTDN_FALLBACK_LATENCY_SECONDS = 0.025
#: The latency probe: one second with impulses at irregular times (no spacing mimics a lag).
_PROBE_SECONDS = 1.0
_PROBE_IMPULSES = (0.05, 0.13, 0.22, 0.31, 0.43)
_PROBE_AMPLITUDE = 0.5
_PROBE_MAX_LAG_SECONDS = 0.5
#: Measured latencies (samples) by (FFmpeg version, filter chain, sample rate).
#: shortcut: kept per process (a probe costs one short FFmpeg run); persist it in the Media
#: Library if probing ever shows up in profiles.
_LATENCY: dict[tuple[str, str, int], int] = {}
#: afftdn accepts a noise floor in this range (dB).
_NF_LIMITS = (-80.0, -20.0)
#: acompressor accepts a linear threshold in this range.
_THRESHOLD_LIMITS = (0.000976563, 1.0)
#: alimiter accepts a linear ceiling in this range.
_LIMIT_LIMITS = (0.0625, 1.0)
_LIMITER_ATTACK_MS = 5.0


def _number(params: Mapping[str, Parameter], key: str) -> float:
    value = params[key]
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise TypeError(f"parameter {key!r} must be a number, got {value!r}")
    return float(value)


def _linear(db: float, limits: tuple[float, float]) -> float:
    return min(limits[1], max(limits[0], 10 ** (db / 20)))


class FfmpegFilterStage(ABC):
    """Base of the FFmpeg engines: one stage, one filter graph, float WAV in and out."""

    stage: ClassVar[ProcessingStage]
    #: Short engine name and the revision of its parameter mapping.
    engine: ClassVar[str]
    revision: ClassVar[str] = "1"

    def __init__(self, tool: FfmpegTool) -> None:
        self._tool = tool

    @property
    def identity(self) -> EngineIdentity:
        return EngineIdentity(self.engine, f"{self._tool.version}+r{self.revision}")

    @abstractmethod
    def graph(self, params: Mapping[str, Parameter], sample_rate: int) -> str: ...

    def process(
        self,
        source: Path,
        destination: Path,
        params: Mapping[str, Parameter],
        cancellation: CancellationToken,
    ) -> Mapping[str, Parameter] | None:
        rate = self._tool.probe_audio(source, cancellation).sample_rate
        self._tool.filter_audio(source, destination, self.graph(params, rate), cancellation)
        return None


class FfmpegDeclipper(FfmpegFilterStage):
    stage = ProcessingStage.CLIPPING_REPAIR
    engine = "ffmpeg-adeclip"

    def graph(self, params: Mapping[str, Parameter], sample_rate: int) -> str:
        return "adeclip"


class FfmpegNoiseReducer(FfmpegFilterStage):
    """Broadband spectral denoising (``afftdn``) and notch filters for mains hum."""

    stage = ProcessingStage.NOISE_REDUCTION
    engine = "ffmpeg-afftdn"
    #: 2: the latency is measured on the installed FFmpeg (fixed 25 ms only as a fallback).
    revision = "2"

    def process(
        self,
        source: Path,
        destination: Path,
        params: Mapping[str, Parameter],
        cancellation: CancellationToken,
    ) -> Mapping[str, Parameter] | None:
        rate = self._tool.probe_audio(source, cancellation).sample_rate
        if not params.get("broadband"):
            self._tool.filter_audio(source, destination, self.graph(params, rate), cancellation)
            return None
        delay, how = self.latency(params, rate, destination.parent, cancellation)
        self._tool.filter_audio(source, destination, self.graph(params, rate, delay), cancellation)
        return {"latency_samples": float(delay), "latency_source": how}

    def graph(
        self, params: Mapping[str, Parameter], sample_rate: int, delay: int | None = None
    ) -> str:
        """The filter graph; ``delay`` is afftdn's latency in samples (``None``: the fallback)."""
        parts = self._chain(params)
        if params.get("broadband"):
            if delay is None:
                delay = int(_AFFTDN_FALLBACK_LATENCY_SECONDS * sample_rate)
            # afftdn delays its output and would cut the end of the audio: feed it that much
            # silence and drop the delayed start, so every sample stays in place.
            *notches, denoiser = parts
            parts = [*notches, f"apad=pad_len={delay}", denoiser, f"atrim=start_sample={delay}"]
        return ",".join(parts) or "anull"

    def latency(
        self,
        params: Mapping[str, Parameter],
        sample_rate: int,
        workdir: Path,
        cancellation: CancellationToken,
    ) -> tuple[int, str]:
        """``(afftdn latency in samples, "probe" | "fallback")``: an impulse train run through the
        exact chain on the installed FFmpeg, cached per FFmpeg version, chain and sample rate."""
        chain = ",".join(self._chain(params))
        key = (self._tool.version, chain, sample_rate)
        if key in _LATENCY:
            return _LATENCY[key], "probe"
        stimulus = np.zeros(int(_PROBE_SECONDS * sample_rate), dtype=np.float32)
        for at in _PROBE_IMPULSES:
            stimulus[int(at * sample_rate)] = _PROBE_AMPLITUDE
        probe_in, probe_out = workdir / "latency_probe_in.wav", workdir / "latency_probe_out.wav"
        try:
            wavfile.write(probe_in, sample_rate, stimulus)
            self._tool.filter_audio(probe_in, probe_out, chain, cancellation)
            response, _ = read_wav(probe_out)
            lag = impulse_latency(
                stimulus.astype(np.float64),
                response.mean(axis=1),
                int(_PROBE_MAX_LAG_SECONDS * sample_rate),
            )
        except (ExternalSystemError, OSError, ValueError) as exc:
            _log.warning("afftdn latency probe failed; fixed fallback used", reason=str(exc))
            lag = None
        finally:
            probe_in.unlink(missing_ok=True)
            probe_out.unlink(missing_ok=True)
        if lag is None:
            return int(_AFFTDN_FALLBACK_LATENCY_SECONDS * sample_rate), "fallback"
        _LATENCY[key] = lag
        return lag, "probe"

    def _chain(self, params: Mapping[str, Parameter]) -> list[str]:
        """Hum notches and the broadband denoiser, without the latency compensation."""
        parts: list[str] = []
        if "hum_hz" in params:
            hum = _number(params, "hum_hz")
            parts += [
                f"bandreject=f={hum * k:g}:width_type=q:w={_HUM_NOTCH_Q}"
                for k in range(1, _HUM_HARMONICS + 1)
            ]
        if params.get("broadband"):
            reduction = _NR_MIN_DB + (_NR_MAX_DB - _NR_MIN_DB) * _number(params, "strength")
            parts.append(f"afftdn=nr={reduction:.1f}:{self._noise_model(params)}")
        return parts

    @staticmethod
    def _noise_model(params: Mapping[str, Parameter]) -> str:
        """The measured noise floor as a fixed model (deterministic); tracking only as a fallback.

        With the floor measured by the analyzer, ``nr`` dB of reduction yields about two thirds of
        that as SNR gain at every noise level (measured on synthetic recordings).
        """
        if "noise_floor_dbfs" in params:
            floor = min(_NF_LIMITS[1], max(_NF_LIMITS[0], _number(params, "noise_floor_dbfs")))
            return f"nf={floor:.1f}:tn=0"
        return "nf=-50:tn=1:tr=1"


class FfmpegEqualizer(FfmpegFilterStage):
    stage = ProcessingStage.EQUALIZATION
    engine = "ffmpeg-equalizer"

    def graph(self, params: Mapping[str, Parameter], sample_rate: int) -> str:
        parts: list[str] = []
        if "highpass_hz" in params:
            parts.append(f"highpass=f={_number(params, 'highpass_hz'):g}")
        for band in ("mud", "harshness"):
            if f"{band}_gain_db" in params:
                centre, gain = (
                    _number(params, f"{band}_center_hz"),
                    _number(params, f"{band}_gain_db"),
                )
                parts.append(f"equalizer=f={centre:g}:t=q:w=1:g={gain:.2f}")
        return ",".join(parts) or "anull"


class FfmpegCompressor(FfmpegFilterStage):
    """Gentle feed-forward compression; make-up gain is left to mastering."""

    stage = ProcessingStage.DYNAMICS
    engine = "ffmpeg-acompressor"

    def graph(self, params: Mapping[str, Parameter], sample_rate: int) -> str:
        threshold = _linear(_number(params, "threshold_dbfs"), _THRESHOLD_LIMITS)
        return (
            f"acompressor=threshold={threshold:.6f}:ratio={_number(params, 'ratio'):g}"
            f":attack={_number(params, 'attack_ms'):g}"
            f":release={_number(params, 'release_ms'):g}:makeup=1"
        )


class FfmpegDeEsser(FfmpegFilterStage):
    stage = ProcessingStage.DE_ESSING
    engine = "ffmpeg-deesser"

    def graph(self, params: Mapping[str, Parameter], sample_rate: int) -> str:
        return (
            f"deesser=i={_number(params, 'intensity'):.2f}"
            f":m={_number(params, 'max_reduction'):.2f}:f=0.5:s=o"
        )


class FfmpegMastering(FfmpegFilterStage):
    """Gain to the loudness target followed by a look-ahead limiter at the peak ceiling.

    ``alimiter`` limits sample peaks; the mastering loop re-measures the true peak and lowers the
    ceiling if the limiter overshoots, so the verified result honours the true-peak target.
    ``latency=1`` keeps the output sample-aligned with the input.
    """

    stage = ProcessingStage.MASTERING
    engine = "ffmpeg-gain-limiter"

    def graph(self, params: Mapping[str, Parameter], sample_rate: int) -> str:
        gain, ceiling = _number(params, "gain_db"), _number(params, "ceiling_dbtp")
        limit = _linear(ceiling, _LIMIT_LIMITS)
        if not math.isfinite(gain):
            raise ValueError("mastering gain must be finite")
        return (
            f"volume={gain:.3f}dB,alimiter=limit={limit:.5f}:attack={_LIMITER_ATTACK_MS:g}"
            f":release={_number(params, 'release_ms'):g}:level=disabled:latency=1"
        )
