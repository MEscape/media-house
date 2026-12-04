"""A fast reel of product shots for a Short: every cut is a stretch of a long recording, cropped
to the tall frame around its middle (where the speaker holds a product up), a push-in on each, a
white flash on each cut, and a silent track (the pipeline wants every clip to carry a sound
stream). The recordings are never touched."""

import re
import tempfile
from dataclasses import dataclass
from pathlib import Path

from media_house.core.application.ports import ProcessRunner, ProcessSpec

_FPS = "30000/1001"


@dataclass(frozen=True, slots=True)
class ReelCut:
    take: Path
    start: float
    length: float
    #: Where the product sits across the frame (0..1); the crop is centred on it.
    centre: float = 0.5
    #: Enlargement of the cropped picture (a product held up by a speaker is small in it); the
    #: window sits at chest height then, where the hands are.
    zoom: float = 1.0
    #: The name shown in the caption band (empty: none).
    caption: str = ""
    #: An exact crop instead of ``centre``/``zoom``: (centre x, centre y, height), all 0..1 of the
    #: picture; the width follows from the tall frame.
    box: tuple[float, float, float] | None = None


_FONT = r"C\:/Windows/Fonts/impact.ttf"


def _caption(text: str) -> str:
    """A bold yellow caption with a black edge in the caption band (60-74 % of the height)."""
    if not text:
        return ""
    size = 96 if len(text) <= 12 else 80 if len(text) <= 18 else 66 if len(text) <= 26 else 54
    safe = text.replace("\\", "").replace("'", "").replace(":", " ").replace("%", " ")
    return (
        f",drawtext=fontfile='{_FONT}':text='{safe}':fontsize={size}:fontcolor=0xFFD400:"
        "borderw=7:bordercolor=black:x=(w-text_w)/2:y=h*0.66"
    )


def cut_filter(cut: ReelCut, width: int, height: int) -> str:
    """Crop the tall frame out of the picture around ``centre``, push in slowly, flash in."""
    frames = max(2, round(cut.length * 29.97))
    if cut.box is not None:
        cx, cy, h = cut.box
        return (
            f"crop=w='ih*{h:.4f}*{width}/{height}':h='ih*{h:.4f}':"
            f"x='min(max({cx:.4f}*iw-ow/2,0),iw-ow)':y='min(max({cy:.4f}*ih-oh/2,0),ih-oh)',"
            f"scale={width * 2}:{height * 2}:flags=bicubic,"
            # the rooms are dim: a mild lift so the box reads (no grade, no clipping)
            "eq=brightness=0.04:contrast=1.1:saturation=1.15,"
            f"zoompan=z='1.0+0.08*on/{frames}':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d=1:"
            f"s={width}x{height}:fps={_FPS},setsar=1,format=yuv420p,"
            "fade=t=in:st=0:d=0.07:color=white" + _caption(cut.caption)
        )
    return (
        f"crop='min(iw,ih*{width}/{height})':ih:'(iw-min(iw,ih*{width}/{height}))*{cut.centre:.3f}':0,"
        f"scale={width * 2}:{height * 2}:flags=bicubic,"
        f"zoompan=z='{cut.zoom}+0.10*on/{frames}':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)*0.62':d=1:"
        f"s={width}x{height}:fps={_FPS},setsar=1,format=yuv420p,"
        "fade=t=in:st=0:d=0.07:color=white" + _caption(cut.caption)
    )


def render_reel(
    *,
    runner: ProcessRunner,
    cuts: list[ReelCut],
    out: Path,
    width: int = 1080,
    height: int = 1920,
    ffmpeg: str = "ffmpeg",
) -> Path:
    """The cuts one after the other as an h264 clip with a silent stereo track."""
    if not cuts:
        raise ValueError("a reel needs shots")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        work = Path(tmp)
        listing: list[str] = []
        for i, cut in enumerate(cuts):
            part = work / f"c{i:03d}.mp4"
            runner.run(
                ProcessSpec(
                    ffmpeg,
                    ["-y", "-loglevel", "error", "-ss", f"{max(0.0, cut.start):.3f}",
                     "-t", f"{cut.length + 0.1:.3f}", "-i", str(cut.take), "-an",
                     "-vf", cut_filter(cut, width, height),
                     "-frames:v", str(max(2, round(cut.length * 29.97))),
                     "-c:v", "libx264", "-crf", "14", "-preset", "fast", str(part)],
                    check=True,
                    timeout_seconds=900,
                )
            )  # fmt: skip
            listing.append(f"file '{part.as_posix()}'")
        (work / "list.txt").write_text("\n".join(listing), encoding="utf-8")
        runner.run(
            ProcessSpec(
                ffmpeg,
                ["-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                 "-i", str(work / "list.txt"), "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                 "-map", "0:v", "-map", "1:a", "-shortest", "-c:v", "copy", "-c:a", "aac",
                 str(out)],
                check=True,
                timeout_seconds=900,
            )
        )  # fmt: skip
    return out


_LUMA = re.compile(r"Parsed_metadata_(\d+) @ \S+\] lavfi\.signalstats\.YAVG=([\d.]+)")


def centre_graph(columns: int) -> str:
    """Per vertical slab of the frame's lower two thirds, the average brightness: the filter
    graph ``product_centre`` runs."""
    cell = 480 // columns
    parts = [
        f"[0:v]fps=3,scale=480:270,crop=480:180:0:90,split={columns}"
        + "".join(f"[c{i}]" for i in range(columns))
    ]
    for i in range(columns):
        sink = "[out]" if i == columns - 1 else ",nullsink"
        parts.append(f"[c{i}]crop={cell}:180:{cell * i}:0,signalstats,metadata=print{sink}")
    return ";".join(parts)


def centre_of(luma: list[float]) -> tuple[float, float]:
    """Where across the frame (0..1) the speaker is: the widest run of slabs clearly darker than
    the room (the speaker wears dark clothes; the room is light), by its centre of darkness. The
    product is held right next to the speaker, so the tall crop is centred on them. Returns the
    centre and the share of the width the speaker takes (0 and 0.5 when no dark mass stands out:
    the product fills the picture)."""
    if not luma:
        return 0.5, 0.0
    typical = sorted(luma)[len(luma) // 2]
    weights = [max(0.0, typical - y - 12.0) for y in luma]
    run: list[int] = []
    runs: list[list[int]] = []
    for i, w in enumerate([*weights, 0.0]):
        if w > 0:
            run.append(i)
            continue
        if run:
            runs.append(run)
        run = []
    if not runs:
        return 0.5, 0.0
    chosen = max(runs, key=lambda r: sum(weights[i] for i in r))
    total = sum(weights[i] for i in chosen)
    n = len(luma)
    return sum((i + 0.5) / n * weights[i] for i in chosen) / total, len(chosen) / n


def product_centre(
    runner: ProcessRunner,
    take: Path,
    start: float,
    length: float,
    *,
    columns: int = 24,
    ffmpeg: str = "ffmpeg",
) -> tuple[float, float]:
    """Where across the picture (0..1) the speaker holds the product and how wide the speaker is
    (share of the width), from ``length`` seconds of ``take`` from ``start``."""
    done = runner.run(
        ProcessSpec(
            ffmpeg,
            ["-hide_banner", "-loglevel", "info", "-ss", f"{max(0.0, start):.3f}",
             "-t", f"{length:.3f}", "-i", str(take), "-an",
             "-filter_complex", centre_graph(columns), "-map", "[out]", "-f", "null", "-"],
            check=True,
            timeout_seconds=300,
        )
    )  # fmt: skip
    found: dict[int, list[float]] = {}
    for index, value in _LUMA.findall(done.stderr):
        found.setdefault(int(index), []).append(float(value))
    slabs = [sum(v) / len(v) for _k, v in sorted(found.items())]
    return centre_of(slabs) if len(slabs) == columns else (0.5, 0.0)
