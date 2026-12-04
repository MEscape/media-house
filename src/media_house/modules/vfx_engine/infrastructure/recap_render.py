"""Cut and render a recap clip from an earlier video (``domain/highlights``).

The recap clip is what plays under the ``part_recap`` graphic: a black lead-in while the graphic
shows the earlier part's thumbnail, then fast cuts of the earlier video's best lines, each scaled
into the graphic's window. Cut points are snapped to the quietest instant next to the caption's
time (captions are only approximately timed), so a cut never lands inside a word; each fragment
keeps its own sound, low-passed like a memory, with short fades. Output: H.264 + AAC, 1920x1080.
The earlier video is never touched.
"""

import json
import re
import tempfile
import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from media_house.core.application.ports import ProcessRunner, ProcessSpec
from media_house.modules.vfx_engine.domain.highlights import Line

_FPS = "30000/1001"
_HOP = 0.01
#: A recap fragment is this long (seconds: fast, but a phrase still reads), after its ends are
#: snapped to quiet.
_SHORTEST, _LONGEST = 0.9, 1.4
#: How far a cut may move to find a quiet instant (before the first word / after the last).
_SNAP_BEFORE, _SNAP_AFTER = 0.25, 0.30


@dataclass(frozen=True, slots=True)
class RecapCut:
    start: float
    end: float

    @property
    def length(self) -> float:
        return self.end - self.start


def envelope(runner: ProcessRunner, footage: Path, ffmpeg: str = "ffmpeg") -> np.ndarray:
    """The footage's level in dB per 10 ms (mono, 16 kHz), index = time / 0.01."""
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "a.wav"
        runner.run(
            ProcessSpec(
                ffmpeg,
                ["-y", "-loglevel", "error", "-i", str(footage), "-vn", "-ac", "1", "-ar", "16000",
                 str(wav)],
                check=True,
                timeout_seconds=900,
            )
        )  # fmt: skip
        with wave.open(str(wav), "rb") as w:
            samples = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32)
    hop = int(16000 * _HOP)
    frames = samples[: len(samples) // hop * hop].reshape(-1, hop) / 32768.0
    return 20 * np.log10(np.sqrt((frames**2).mean(axis=1)) + 1e-6)


def _quietest(level: np.ndarray, a: float, b: float) -> float:
    lo, hi = max(0, round(a / _HOP)), min(len(level), round(b / _HOP))
    return a if hi <= lo else (lo + int(np.argmin(level[lo:hi]))) * _HOP


def cut_lines(level: np.ndarray, lines: list[Line], words: list[float]) -> list[RecapCut]:
    """Each line as a fragment from just before its first word to a word boundary 0.9-1.4 s on,
    both ends moved to the quietest instant nearby."""
    cuts = []
    for ln in lines:
        start = _quietest(level, ln.start - _SNAP_BEFORE, ln.start)
        ends = [w for w in words if start + _SHORTEST <= w <= start + _LONGEST]
        end = max(ends) if ends else min(ln.end, start + _LONGEST)
        cuts.append(RecapCut(start, _quietest(level, end - 0.05, end + _SNAP_AFTER)))
    return cuts


def render_recap(
    *,
    runner: ProcessRunner,
    footage: Path,
    cuts: list[RecapCut],
    out: Path,
    window: tuple[int, int, int, int] = (330, 110, 1260, 709),
    lead: float = 3.2,
    ffmpeg: str = "ffmpeg",
) -> Path:
    """``lead`` s of black, then ``cuts`` of ``footage`` scaled into ``window`` (x, y, w, h)."""
    x, y, w, h = window
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        work = Path(tmp)
        listing = []
        black = work / "lead.mkv"
        runner.run(
            ProcessSpec(
                ffmpeg,
                ["-y", "-loglevel", "error", "-f", "lavfi", "-i",
                 f"color=c=black:s=1920x1080:r={_FPS}:d={lead}", "-f", "lavfi", "-i",
                 f"anullsrc=r=48000:cl=stereo:d={lead}", "-c:v", "libx264", "-crf", "14",
                 "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", str(black)],
                check=True,
            )
        )  # fmt: skip
        listing.append(f"file '{black.as_posix()}'")
        for i, cut in enumerate(cuts):
            piece = work / f"c{i:02d}.mkv"
            punch = "scale=iw*1.1:-2,crop=iw/1.1:ih/1.1," if i % 2 else ""
            vf = (
                f"scale={w}:{h}:flags=lanczos,{punch}scale={w}:{h},"
                f"eq=saturation=0.78:contrast=1.06:brightness=-0.02,vignette=PI/5,"
                f"pad=1920:1080:{x}:{y}:black,fps={_FPS},format=yuv420p"
            )
            af = (
                f"lowpass=f=3600,volume=-3dB,afade=t=in:d=0.04,"
                f"afade=t=out:st={cut.length - 0.07:.3f}:d=0.07,aresample=48000,"
                "aformat=channel_layouts=stereo"
            )
            runner.run(
                ProcessSpec(
                    ffmpeg,
                    ["-y", "-loglevel", "error", "-ss", f"{cut.start:.3f}",
                     "-t", f"{cut.length:.3f}",
                     "-i", str(footage), "-vf", vf, "-af", af, "-c:v", "libx264", "-crf", "14",
                     "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", str(piece)],
                    check=True,
                    timeout_seconds=600,
                )
            )  # fmt: skip
            listing.append(f"file '{piece.as_posix()}'")
        (work / "list.txt").write_text("\n".join(listing), encoding="utf-8")
        runner.run(
            ProcessSpec(
                ffmpeg,
                ["-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i",
                 str(work / "list.txt"), "-c:v", "libx264", "-crf", "14", "-preset", "slow",
                 "-pix_fmt", "yuv420p", "-r", _FPS, "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                 "-movflags", "+faststart", str(out)],
                check=True,
                timeout_seconds=900,
            )
        )  # fmt: skip
    return out


def read_json3(path: Path) -> tuple[list[Line], list[float]]:
    """Sentences and every word's start (seconds) from a YouTube ``json3`` caption file."""
    words: list[tuple[float, str]] = []
    for event in json.loads(path.read_text(encoding="utf-8"))["events"]:
        base = event.get("tStartMs", 0) / 1000
        for seg in event.get("segs", ()):
            text = seg.get("utf8", "").replace(chr(10), " ").strip()
            if text and not text.startswith("["):
                words.append((base + seg.get("tOffsetMs", 0) / 1000, text))
    words.sort()
    lines: list[Line] = []
    current: list[tuple[float, str]] = []
    for w in words:
        current.append(w)
        if re.search(r"[.?!]$", w[1]):
            lines.append(Line(current[0][0], w[0] + 0.4, " ".join(t for _, t in current)))
            current = []
    return lines, [t for t, _ in words]
