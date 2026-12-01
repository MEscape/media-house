"""``AudioClips`` with FFmpeg through the ``ProcessRunner`` port, and numpy for the samples.

FFmpeg seeks to the window (``-ss`` before ``-i`` is sample-exact for audio) and decodes the first
audio stream, down-mixed to mono float32, into a temporary raw file that numpy reads. The proposed
join is computed from those float samples. Preview WAVs are 16-bit PCM: they are only listened
to, never processed further, and the waveform peaks are taken from the same 16-bit samples, so a
preview read back from its files looks exactly like a freshly rendered one. The caller names the
files by the removal and the window: a preview whose files exist is read back, not decoded again.
Writing a new preview deletes the previews older than ``KEEP_SECONDS`` and all but the newest
``KEEP_PREVIEWS``. A missing FFmpeg or an unreadable file is an explicit ``Err``, never an empty
preview.
"""

import os
import tempfile
import time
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
#: Previews kept in the preview folder (two WAVs each), and for how long at most.
KEEP_PREVIEWS = 200
KEEP_SECONDS = 7 * 24 * 3600.0
_FULL_SCALE = 32767.0


def peaks(samples: NDArray[np.float32], buckets: int) -> tuple[tuple[float, float], ...]:
    """Min and max per bucket: the shape of the sound at any width without drawing samples."""
    if not len(samples) or buckets <= 0:
        return ()
    edges = np.linspace(0, len(samples), min(buckets, len(samples)) + 1).astype(np.int64)
    return tuple(
        (float(np.min(samples[a:b])), float(np.max(samples[a:b]))) for a, b in pairwise(edges)
    )


def prune(
    folder: Path,
    *,
    keep_files: int = 2 * KEEP_PREVIEWS,
    max_age: float = KEEP_SECONDS,
    now: float | None = None,
) -> int:
    """Delete the WAVs of ``folder`` older than ``max_age`` seconds and all but the newest
    ``keep_files``; returns how many went. A file that cannot be deleted (open in a player)
    stays."""
    try:
        found = sorted(((p.stat().st_mtime, p) for p in folder.glob("*.wav")), reverse=True)
    except OSError:
        return 0
    now = time.time() if now is None else now
    removed = 0
    for i, (mtime, path) in enumerate(found):
        if i >= keep_files or now - mtime > max_age:
            try:
                path.unlink(missing_ok=True)
                removed += 1
            except OSError:
                continue
    return removed


def _pcm(samples: NDArray[np.float32]) -> NDArray[np.int16]:
    return (np.clip(samples, -1.0, 1.0) * _FULL_SCALE).round().astype("<i2")


def _peaks(pcm: NDArray[np.int16]) -> tuple[tuple[float, float], ...]:
    return peaks((pcm.astype(np.float32) / _FULL_SCALE).astype(np.float32), PEAK_BUCKETS)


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
        stored = self._stored(original, proposed)
        if stored is not None:
            return Ok(stored)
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
        prune(original.parent)
        return Ok(RenderedPreview(len(samples) / PREVIEW_RATE, _peaks(_pcm(samples))))

    @staticmethod
    def _stored(original: Path, proposed: Path) -> RenderedPreview | None:
        """The preview read back from its files when both are whole previews; else ``None``."""
        try:
            with wave.open(str(proposed)) as joined:
                whole = (joined.getnchannels(), joined.getsampwidth()) == (1, 2)
            with wave.open(str(original)) as wav:
                if not whole or (wav.getnchannels(), wav.getsampwidth()) != (1, 2):
                    return None
                rate, pcm = wav.getframerate(), np.frombuffer(wav.readframes(-1), dtype="<i2")
            if rate != PREVIEW_RATE or not len(pcm):
                return None
            for path in (original, proposed):
                os.utime(path)  # a preview listened to again is a recent one
        except (OSError, EOFError, wave.Error):
            return None
        return RenderedPreview(len(pcm) / rate, _peaks(pcm))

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
        pcm = _pcm(samples)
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
