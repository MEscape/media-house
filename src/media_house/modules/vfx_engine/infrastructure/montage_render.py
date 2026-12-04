"""Measure a recording's best moments and render a montage from them (``domain/montage``).

Measuring: one FFmpeg pass writes colour (``signalstats``) and sharpness (``blurdetect``) per
sampled frame; windows are scored from those. Rendering: one FFmpeg run per slice (an input seek,
a speed change, a push-in or pull-out with a drift, an optional white flash), then the slices are
joined and graded in one pass: ProRes 422 HQ, ``yuv422p10le``, a silent track (music is the sound
design's job; the pipeline wants every recording to have a sound stream). A ``<out>.json``
beside the clip records how it was made. The source is never touched.
"""

import hashlib
import json
import re
import tempfile
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

from media_house.core.application.ports import ProcessRunner, ProcessSpec
from media_house.modules.vfx_engine.domain.montage import Cut, Moment, unsteadiness

RENDER_VERSION = "montage-2"
_FPS = "30000/1001"
_FRAME = 1001 / 30000
_SAMPLE_FPS = 5
_FRAME_LINE = re.compile(r"pts_time:([\d.]+)")
_VALUE = re.compile(r"lavfi\.(signalstats\.(?:SATAVG|YAVG)|blur)=([\d.]+)")
#: The look of the montage, for low-light footage: cleaned, lifted, a soft bloom over the lights
#: (it also hides the blocks of a dark recording), a warm top and cool shadows, a vignette and
#: grain that dithers the banding.
GRADE = (
    "hqdn3d=6:4:6:5,eq=gamma=1.55:contrast=1.1:saturation=1.35,"
    "colorbalance=rs=-.03:bs=.04:rh=.05:bh=-.03,split=2[g0][g1];"
    "[g1]gblur=sigma=20,eq=brightness=-0.02[bloom];"
    "[g0][bloom]blend=all_mode=screen:all_opacity=0.4,vignette=PI/5,noise=alls=9:allf=t+u"
)


def measure_moments(
    runner: ProcessRunner,
    footage: Path,
    *,
    start: float,
    end: float,
    window: float = 1.2,
    step: float = 0.6,
    motion: Sequence[float] | None = None,
    motion_rate: float = 0.0,
    skip_head: float = 1.5,
    source: int = 0,
    ffmpeg: str = "ffmpeg",
) -> list[Moment]:
    """Windows of ``window`` s every ``step`` s inside [start, end], each scored 0..1: colour,
    sharpness, a light level that is neither dark nor blown out and, when the footage's motion
    curve is given (the video analysis' ``motion_energy`` at ``motion_rate`` samples per second),
    how steady the camera is. The first ``skip_head`` s of the stretch are never used: a hand
    that has only just started filming shakes."""
    with tempfile.TemporaryDirectory() as tmp:
        log = Path(tmp) / "stats.txt"
        vf = (
            f"fps={_SAMPLE_FPS},scale=480:-2,signalstats,blurdetect,"
            f"metadata=print:file={log.name}:direct=1"
        )
        runner.run(
            ProcessSpec(
                ffmpeg,
                ["-y", "-loglevel", "error", "-ss", f"{start:.3f}", "-t", f"{end - start:.3f}",
                 "-i", str(footage), "-an", "-vf", vf, "-f", "null", "-"],
                cwd=Path(tmp),
                check=True,
                timeout_seconds=900,
            )
        )  # fmt: skip
        frames: list[tuple[float, float, float, float]] = []
        sat = light = blur = None
        t = 0.0
        for line in log.read_text(encoding="utf-8").splitlines():
            if m := _FRAME_LINE.search(line):
                if sat is not None and light is not None and blur is not None:
                    frames.append((t, sat, light, blur))
                t, sat, light, blur = float(m.group(1)), None, None, None
            elif m := _VALUE.search(line):
                key, value = m.group(1), float(m.group(2))
                if key.endswith("SATAVG"):
                    sat = value
                elif key.endswith("YAVG"):
                    light = value
                else:
                    blur = value
        if sat is not None and light is not None and blur is not None:
            frames.append((t, sat, light, blur))
    raw: list[tuple[float, float, float, float]] = []
    steady: dict[float, float] = {}
    at = skip_head
    while at + window <= end - start + 1e-6:
        part = [f for f in frames if at <= f[0] < at + window]
        if part:
            if motion is not None and motion_rate > 0:
                unsteady = unsteadiness(motion, motion_rate, start + at, start + at + window)
                if unsteady is None:
                    at += step
                    continue
                steady[start + at] = unsteady
            n = len(part)
            raw.append(
                (
                    start + at,
                    sum(f[1] for f in part) / n,
                    1.0 - min(1.0, abs(sum(f[2] for f in part) / n - 110.0) / 110.0),
                    1.0 / (1.0 + sum(f[3] for f in part) / n),
                )
            )
        at += step

    def norm(values: list[float]) -> list[float]:
        lo, hi = min(values), max(values)
        return [0.5 if hi - lo < 1e-9 else (v - lo) / (hi - lo) for v in values]

    if not raw:
        return []
    if steady:
        # a shaky stretch is not used at all (not just scored low: the calm opening would take it)
        order = sorted(steady.values())
        limit = max(order[min(len(order) - 1, max(11, int(len(order) * 0.6)))], order[0])
        raw = [r for r in raw if steady[r[0]] <= limit]
    s, lt, sh = norm([r[1] for r in raw]), norm([r[2] for r in raw]), norm([r[3] for r in raw])
    if steady:
        calm = [1.0 - v for v in norm([steady[r[0]] for r in raw])]
        weights = (0.30, 0.20, 0.25, 0.25)
    else:
        calm, weights = [0.0] * len(raw), (0.40, 0.25, 0.35, 0.0)
    scored = [
        Moment(
            start=r[0],
            length=window,
            source=source,
            score=round(
                weights[0] * s[i] + weights[1] * lt[i] + weights[2] * sh[i] + weights[3] * calm[i],
                4,
            ),
        )
        for i, r in enumerate(raw)
    ]
    # the planner opens the montage with the lowest scores ("calm"): a soft or shaking stretch
    # must not be among them, so the worst fifth is dropped (enough are always kept)
    keep = max(14, int(len(scored) * 0.8))
    best = sorted(scored, key=lambda m: (-m.score, m.start))[:keep]
    return sorted(best, key=lambda m: m.start)


def _slice_filter(cut: Cut, width: int, height: int) -> tuple[str, int]:
    frames = max(2, round(cut.length / _FRAME))
    speed = cut.used / cut.length
    grow = f"{cut.zoom_from}+({cut.zoom_to}-{cut.zoom_from})*on/{max(1, frames - 1)}"
    ax, ay = cut.anchor
    dx, dy = cut.drift
    run = f"on/{max(1, frames - 1)}"
    # the framing sits at its anchor (a close-up left, a low angle ...) and drifts along `drift`
    vf = (
        f"crop='min(iw,ih*{width}/{height})':'min(ih,iw*{height}/{width})',"
        f"scale={width * 2}:{height * 2}:flags=bicubic,setpts=PTS/{speed:.5f},fps={_FPS},"
        f"zoompan=z='{grow}':x='(iw-iw/zoom)/2*(1+({ax})+({dx})*({run}-0.5))':"
        f"y='(ih-ih/zoom)/2*(1+({ay})+({dy})*({run}-0.5))':"
        f"d=1:s={width}x{height}:fps={_FPS},setsar=1,format=yuv422p10le"
    )
    if cut.flash:
        vf += ",fade=t=in:st=0:d=0.1:color=white"
    return vf, frames


def render_montage(
    *,
    runner: ProcessRunner,
    footage: Path | Sequence[Path],
    cuts: list[Cut],
    out: Path,
    width: int = 1920,
    height: int = 1080,
    ffmpeg: str = "ffmpeg",
) -> Path:
    """Render ``cuts`` into ``out``: each cut from the recording its ``source`` names (``footage``
    is one recording or several, in that order). Silent track only."""
    sources = [footage] if isinstance(footage, Path) else list(footage)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        work = Path(tmp)
        listing: list[str] = []
        for i, cut in enumerate(cuts):
            vf, frames = _slice_filter(cut, width, height)
            piece = work / f"s{i:03d}.mov"
            runner.run(
                ProcessSpec(
                    ffmpeg,
                    ["-y", "-loglevel", "error", "-ss", f"{cut.start:.3f}", "-t", f"{cut.used:.3f}",
                     "-i", str(sources[cut.source]), "-an", "-vf", vf, "-frames:v", str(frames),
                     "-c:v", "prores_ks", "-profile:v", "3", "-pix_fmt", "yuv422p10le", str(piece)],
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
                 str(work / "list.txt"), "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                 "-filter_complex", f"[0:v]{GRADE},format=yuv422p10le[out]", "-map", "[out]",
                 "-map", "1:a", "-shortest", "-c:a", "pcm_s16le",
                 "-c:v", "prores_ks", "-profile:v", "3", "-vendor", "apl0",
                 "-pix_fmt", "yuv422p10le", "-color_primaries", "bt709", "-color_trc", "bt709",
                 "-colorspace", "bt709", str(out)],
                check=True,
                timeout_seconds=1800,
            )
        )  # fmt: skip
    recordings = []
    for path in sources:
        digest = hashlib.sha256()
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                digest.update(chunk)
        recordings.append({"path": str(path), "sha256": digest.hexdigest()})
    out.with_suffix(".json").write_text(
        json.dumps(
            {
                "render_version": RENDER_VERSION,
                "footage": recordings,
                "cuts": [asdict(c) for c in cuts],
                "grade": GRADE,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return out
