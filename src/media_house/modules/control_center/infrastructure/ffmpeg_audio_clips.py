"""``AudioClips`` with FFmpeg through the ``ProcessRunner`` port, and numpy for the samples.

FFmpeg seeks to the window (``-ss`` before ``-i`` is sample-exact for audio) and decodes the first
audio stream, down-mixed to mono float32, into a temporary raw file that numpy reads. The proposed
join and the waveform peaks are computed from those float samples. Preview WAVs are 16-bit PCM:
they are only listened to, never processed further. A missing FFmpeg or an unreadable file is an
explicit ``Err``, never an empty preview.
"""

import tempfile
import wave
from itertools import pairwise
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from media_house.core.application.ports import ProcessRunner, ProcessSpec
from media_house.modules.control_center.application.cut_review import (
    PreviewWindow,
    RenderedPreview,
)
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import Err, MediaHouseError, Ok, Result

#: Mono, at a rate any system player plays; the waveform is drawn from the same samples.
PREVIEW_RATE = 48_000
#: Long enough to avoid a click at the join, short enough not to smear a consonant.
CROSSFADE_SECONDS = 0.010
#: Waveform resolution; the widget scales it to its width.
PEAK_BUCKETS = 1_000
_TIMEOUT_SECONDS = 120.0


def peaks(samples: NDArray[np.float32], buckets: int) -> tuple[tuple[float, float], ...]:
    """Min and max per bucket: the shape of the sound at any width without drawing samples."""
    if not len(samples) or buckets <= 0:
        return ()
    edges = np.linspace(0, len(samples), min(buckets, len(samples)) + 1).astype(np.int64)
    return tuple(
        (float(np.min(samples[a:b])), float(np.max(samples[a:b]))) for a, b in pairwise(edges)
    )


def splice(
    samples: NDArray[np.float32], cut_from: int, cut_to: int, fade: int
) -> NDArray[np.float32]:
    """``samples`` without ``[cut_from, cut_to)``; the sides overlap by ``fade`` samples with an
    equal-power crossfade (sound on either side of a cut is not correlated)."""
    cut_from = max(0, min(cut_from, len(samples)))
    cut_to = max(cut_from, min(cut_to, len(samples)))
    before, after = samples[:cut_from], samples[cut_to:]
    n = max(0, min(fade, len(before), len(after)))
    if n == 0:
        return np.concatenate([before, after]).astype(np.float32)
    t = np.linspace(0.0, np.pi / 2, n, dtype=np.float64)
    joined = before[-n:] * np.cos(t) + after[:n] * np.sin(t)
    return np.concatenate([before[:-n], joined.astype(np.float32), after[n:]]).astype(np.float32)


class FfmpegAudioClips:
    def __init__(self, runner: ProcessRunner, *, ffmpeg: str = "ffmpeg") -> None:
        self._runner = runner
        self._ffmpeg = ffmpeg

    def render(
        self,
        source: Path,
        window: PreviewWindow,
        *,
        original: Path,
        proposed: Path,
        cancellation: CancellationToken,
    ) -> Result[RenderedPreview, str]:
        decoded = self.decode(
            source, window.start, window.end - window.start, PREVIEW_RATE, cancellation
        )
        if isinstance(decoded, Err):
            return decoded
        samples = decoded.value
        joined = splice(
            samples,
            round((window.cut_start - window.start) * PREVIEW_RATE),
            round((window.cut_end - window.start) * PREVIEW_RATE),
            round(CROSSFADE_SECONDS * PREVIEW_RATE),
        )
        for path, audio in ((original, samples), (proposed, joined)):
            written = self.write_wav(path, audio, PREVIEW_RATE)
            if isinstance(written, Err):
                return written
        return Ok(RenderedPreview(len(samples) / PREVIEW_RATE, peaks(samples, PEAK_BUCKETS)))

    def decode(
        self,
        source: Path,
        start: float,
        seconds: float,
        rate: int,
        cancellation: CancellationToken,
    ) -> Result[NDArray[np.float32], str]:
        """Mono float samples of ``[start, start + seconds)``; fewer at the end of the file."""
        with tempfile.TemporaryDirectory(prefix="mh-cut-review-") as tmp:
            raw = Path(tmp) / "window.f32"
            try:
                result = self._runner.run(
                    ProcessSpec(
                        self._ffmpeg,
                        [
                            "-hide_banner", "-nostdin", "-y", "-loglevel", "error",
                            "-ss", f"{max(0.0, start):.6f}", "-t", f"{max(0.0, seconds):.6f}",
                            "-i", str(source), "-map", "0:a:0", "-ac", "1", "-ar", str(rate),
                            "-f", "f32le", "-c:a", "pcm_f32le", str(raw),
                        ],
                        timeout_seconds=_TIMEOUT_SECONDS,
                    ),
                    cancellation=cancellation,
                )  # fmt: skip
            except MediaHouseError as exc:
                return Err(f"The sound cannot be decoded: {exc.user_message}")
            if not result.succeeded or not raw.exists():
                lines = result.stderr.strip().splitlines() or ["no audio stream"]
                return Err(f"The sound cannot be decoded: {lines[-1]}")
            return Ok(np.fromfile(raw, dtype="<f4").astype(np.float32))

    def write_wav(self, path: Path, samples: NDArray[np.float32], rate: int) -> Result[Path, str]:
        pcm = (np.clip(samples, -1.0, 1.0) * 32767.0).round().astype("<i2")
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with wave.open(str(path), "wb") as out:
                out.setnchannels(1)
                out.setsampwidth(2)
                out.setframerate(rate)
                out.writeframes(pcm.tobytes())
        except OSError as exc:
            return Err(f"The preview cannot be written: {exc.strerror or exc}")
        return Ok(path)
