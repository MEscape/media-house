"""The channel's intro or outro in the shape of a Short (9:16), with a mosaic at its opening
and/or closing.

The 16:9 clip is shown across the width (``zoom`` 1: whole, so a handle at its edge is never cut
off; larger: enlarged around its centre, for a logo in the middle) over a
darkened, blurred, enlarged copy of itself that fills the tall frame. The mosaic resolves out of
big blocks into the picture at the start (``mosaic_in``) and/or breaks into blocks again at the end
(``mosaic_out``), the way the hook's teaser does. The source is never touched; the sound is kept
(faded out at the end) when the clip has any.
"""

from pathlib import Path

from media_house.core.application.ports import ProcessRunner, ProcessSpec

_FPS = "30000/1001"
#: Block sizes in output pixels, coarse to fine; each is on screen for an equal share of the span.
BLOCKS = (160, 80, 40, 20, 10)
#: Seconds one block size of a veil stays.
_PULSE = 0.16


def bookend_graph(
    seconds: float,
    mosaic_in: float,
    mosaic_out: float,
    width: int = 1080,
    height: int = 1920,
    zoom: float = 1.0,
    veil: tuple[int, int] | None = None,
) -> str:
    """The filter graph: blurred filler + the clip fitted to the width, then the mosaic stages."""
    stages: list[tuple[int, float, float]] = []
    for span, rising in ((mosaic_in, False), (mosaic_out, True)):
        if span <= 0:
            continue
        step = span / len(BLOCKS)
        start = seconds - span if rising else 0.0
        order = BLOCKS if rising is False else tuple(reversed(BLOCKS))
        # opening: coarse first; closing: fine first, coarse last
        for i, block in enumerate(order):
            stages.append((block, start + i * step, start + (i + 1) * step))
    if veil is not None:  # the picture is only ever a mosaic, pulsing between two block sizes
        stages = [
            (veil[i % 2], i * _PULSE, min(seconds, (i + 1) * _PULSE))
            for i in range(int(seconds / _PULSE) + 1)
            if i * _PULSE < seconds
        ]
    parts = [
        "[0:v]split=2[a][b]",
        f"[a]scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},"
        "gblur=sigma=42,eq=brightness=-0.28:saturation=1.15[bg]",
        f"[b]scale={round(width * zoom / 2) * 2}:-2:flags=lanczos"
        + (f",crop={width}:ih" if zoom > 1 else "")
        + "[fg]",
        "[bg][fg]overlay=(W-w)/2:(H-h)/2:shortest=1,format=yuv422p10le[c0]",
    ]
    last = "c0"
    if stages:
        splits = "".join(f"[s{i}]" for i in range(len(stages)))
        parts.append(f"[c0]split={len(stages) + 1}[base]{splits}")
        last = "base"
        for i, (block, a, b) in enumerate(stages):
            parts.append(
                f"[s{i}]scale=iw/{block}:ih/{block}:flags=area,"
                f"scale={width}:{height}:flags=neighbor[p{i}]"
            )
            parts.append(f"[{last}][p{i}]overlay=enable='between(t,{a:.3f},{b:.3f})'[o{i}]")
            last = f"o{i}"
    parts.append(f"[{last}]fps={_FPS},trim=duration={seconds:.3f},setpts=PTS-STARTPTS[v]")
    return ";".join(parts)


def render_bookend(
    *,
    runner: ProcessRunner,
    source: Path,
    out: Path,
    seconds: float,
    mosaic_in: float = 0.0,
    mosaic_out: float = 0.0,
    start: float = 0.0,
    zoom: float = 1.0,
    veil: tuple[int, int] | None = None,
    ffmpeg: str = "ffmpeg",
) -> Path:
    """``seconds`` of ``source`` from ``start`` as a 1080x1920 ProRes clip with the mosaics."""
    if seconds <= 0 or (veil is None and mosaic_in + mosaic_out > seconds):
        raise ValueError("the mosaics must fit into the clip")
    graph = bookend_graph(seconds, mosaic_in, mosaic_out, zoom=zoom, veil=veil)
    out.parent.mkdir(parents=True, exist_ok=True)
    runner.run(
        ProcessSpec(
            ffmpeg,
            ["-y", "-loglevel", "error", "-ss", f"{start:.3f}", "-t", f"{seconds:.3f}",
             "-i", str(source), "-filter_complex", graph, "-map", "[v]", "-map", "0:a?",
             "-af", f"afade=t=out:st={max(0.0, seconds - 0.35):.3f}:d=0.35",
             "-c:v", "prores_ks", "-profile:v", "3", "-pix_fmt", "yuv422p10le",
             "-c:a", "pcm_s24le", str(out)],
            check=True,
            timeout_seconds=900,
        )
    )  # fmt: skip
    return out
