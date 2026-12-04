"""Render the showcase composite (``domain/showcase``) with FFmpeg into one derived clip.

The main recording's sound is carried over untouched; the picture is the main picture with a calmed
backdrop, a rounded window and the second recording resolving from a mosaic inside it. Output:
ProRes 422 HQ, ``yuv422p10le``, like every vfx_engine render. The sources are never touched; a
``<out>.json`` beside the clip records how it was made (sources and their hashes, layout, tool).
"""

import hashlib
import json
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

from media_house.core.application.ports import ProcessRunner, ProcessSpec
from media_house.modules.vfx_engine.domain.showcase import ShowcaseLayout, ShowcaseSound

RENDER_VERSION = "showcase-2"
_FPS = "30000/1001"
_FMT = "yuv422p10le"
_OVERLAY_FMT = "yuv422p10"


def _even(value: float) -> int:
    return max(2, round(value / 2) * 2)


def _rounded_mask(radius: float) -> str:
    """A white rounded rectangle on black, anti-aliased by one pixel."""
    return (
        f"geq=lum='255*clip(({radius:.2f}+0.5)-hypot(max(abs(X-W/2)-(W/2-{radius:.2f}),0),"
        f"max(abs(Y-H/2)-(H/2-{radius:.2f}),0)),0,1)'"
    )


def _ring_mask(radius: float, thickness: float) -> str:
    """A white rounded ring (the border) on black: the outer rounded rectangle minus the inner."""
    inner = radius - thickness
    outer = (
        f"clip(({radius:.2f}+0.5)-hypot(max(abs(X-W/2)-(W/2-{radius:.2f}),0),"
        f"max(abs(Y-H/2)-(H/2-{radius:.2f}),0)),0,1)"
    )
    hole = (
        f"clip(({inner:.2f}+0.5)-hypot(max(abs(X-W/2)-(W/2-{thickness:.2f}-{inner:.2f}),0),"
        f"max(abs(Y-H/2)-(H/2-{thickness:.2f}-{inner:.2f}),0)),0,1)"
    )
    return f"geq=lum='255*{outer}*(1-{hole})'"


def _ease(layout: ShowcaseLayout) -> str:
    """0 -> 1 (smoothstep) over the shrink, as an FFmpeg expression of ``t``."""
    if not layout.moves:
        return "0"
    p = f"clip((t-{layout.shrink_at})/{layout.shrink_s},0,1)"
    return f"({p}*{p}*(3-2*{p}))"


def showcase_graph(
    layout: ShowcaseLayout, width: int, height: int, frames: int, *, matte: bool = False
) -> str:
    """The FFmpeg filter graph (inputs: 0 main, 1 showcase, 2 the person matte when ``matte``) for
    ``frames`` output frames. With a matte the person stays sharp inside the mosaic."""
    problem = layout.problem()
    if problem:
        raise ValueError(problem)
    first = layout.big if layout.moves else layout.small
    ww = _even(first.width * width)
    wh = _even(ww * 9 / 16)
    bw = max(1, round(layout.border * width))
    radius = layout.radius * width
    window_s = layout.end - layout.start
    cx, cy, rx, ry = layout.keep
    ramp = layout.backdrop_ramp
    ease = _ease(layout)
    # growth factor of the window's size over time, and its top-left corner
    grow = f"(1+({layout.small.width / first.width}-1)*{ease})"
    left = f"({first.x * width}+({layout.small.x * width}-{first.x * width})*{ease})"
    top = f"({first.y * height}+({layout.small.y * height}-{first.y * height})*{ease})"
    one = f"color=c=black:s={{w}}x{{h}}:r={_FPS}:d=0.04,format=gray"
    loop = f"loop=loop=-1:size=1,trim=end_frame={frames},setpts=N/(({_FPS})*TB)"
    shift = f"setpts=PTS+{layout.start}/TB"
    g: list[str] = []
    # the main picture, sharp and calmed
    g.append(
        f"[0:v]fps={_FPS},scale={width}:{height}:flags=lanczos,format={_FMT},split=2[sharp][pre]"
    )
    g.append(
        # blurred at half size: the result is smooth anyway and costs a quarter
        f"[pre]scale={width // 2}:{height // 2}:flags=area,"
        f"gblur=sigma={layout.backdrop_blur / 2:.2f}:steps=2,scale={width}:{height}:flags=bicubic,"
        f"eq=brightness={layout.backdrop_dim:.3f}[calm]"
    )
    g.append(
        f"{one.format(w=width, h=height)},"
        f"geq=lum='255*clip((1.25-hypot((X-{cx * width:.1f})/{rx * width:.1f},"
        f"(Y-{cy * height:.1f})/{ry * height:.1f}))/0.5,0,1)',{loop}[keep]"
    )
    # calm while the window is big; lift as it settles in its corner (or when it closes)
    opening = f"(T-({layout.start}-{ramp}))/{ramp}"
    closing = (
        f"1-(T-{layout.shrink_at})/{layout.shrink_s}"
        if layout.moves
        else f"({layout.end}+{ramp}-T)/{ramp}"
    )
    amount = f"clip(min({opening},{closing}),0,1)"
    g.append("[sharp]split=2[s1][s2]")
    g.append(f"[s1][calm]blend=all_expr='A*(1-{amount})+B*{amount}'[soft]")
    g.append("[soft][s2][keep]maskedmerge[base]")
    # the window: the second recording; opening mosaic stages, then sharp or a pulsing veil
    crop = ""
    if layout.source_crop is not None:
        x, y, w = layout.source_crop
        crop = f",crop=iw*{w}:iw*{w}*9/16:iw*{x}:ih*{y}"
    grade = f",eq={layout.source_eq}" if layout.source_eq else ""
    stages = len(layout.mosaic)
    sources = 1 + stages + len(layout.veil) + (1 if matte else 0)
    labels = "".join(f"[w{i}]" for i in range(sources))
    g.append(
        f"[1:v]fps={_FPS}{crop},scale={ww}:{wh}:flags=lanczos{grade},format={_FMT},split={sources}{labels}"
    )

    def pixelate(label: str, block: int, out: str) -> None:
        small_w, small_h = _even(ww / block), _even(wh / block)
        g.append(
            f"[{label}]scale={small_w}:{small_h}:flags=area,scale={ww}:{wh}:flags=neighbor[{out}]"
        )

    current = "[w0]"
    for i, block in enumerate(layout.mosaic):
        pixelate(f"w{i + 1}", block, f"m{i}")
        a = i * layout.mosaic_step
        b = (i + 1) * layout.mosaic_step
        g.append(
            f"{current}[m{i}]overlay=enable='between(t,{a:.3f},{b:.3f})':eof_action=repeat[o{i}]"
        )
        current = f"[o{i}]"
    opened = stages * layout.mosaic_step
    for j, block in enumerate(layout.veil):
        pixelate(f"w{1 + stages + j}", block, f"v{j}")
        if len(layout.veil) == 1:
            on = f"gte(t,{opened:.3f})"
        else:
            phase = f"mod(t-{opened:.3f},{layout.pulse * len(layout.veil):.3f})"
            on = (
                f"gte(t,{opened:.3f})*between({phase},{layout.pulse * j:.3f},"
                f"{layout.pulse * (j + 1):.3f})"
            )
        g.append(f"{current}[v{j}]overlay=enable='{on}':eof_action=repeat[q{j}]")
        current = f"[q{j}]"
    if matte:  # the person is not what the teaser hides: sharp where the matte is white
        g.append(f"[2:v]fps={_FPS}{crop},scale={ww}:{wh}:flags=bicubic,format=gray[pm]")
        g.append(f"{current}[w{sources - 1}][pm]maskedmerge[person]")
        current = "[person]"
    # rounded corners and a ring border (alpha), faded, placed at the window's time
    g.append(f"{one.format(w=ww, h=wh)},{_rounded_mask(radius)},{loop},{shift}[rm]")
    g.append(f"{current}format={_FMT},{shift}[wv]")
    g.append("[wv][rm]alphamerge,format=yuva422p10le[wa]")
    bww, bwh = ww + 2 * bw, wh + 2 * bw
    g.append(
        f"color=c={layout.border_color}:s={bww}x{bwh}:r={_FPS}:d={window_s:.3f},format={_FMT},{shift}[bc]"
    )
    g.append(f"{one.format(w=bww, h=bwh)},{_ring_mask(radius + bw, bw)},{loop},{shift}[bm]")
    g.append("[bc][bm]alphamerge,format=yuva422p10le[ba]")
    size = (
        f"w='trunc({{base}}*{grow}/2)*2':h='trunc({{height}}*{grow}/2)*2':eval=frame:flags=bicubic"
    )
    # fade in/out first (stream time), then size and place by the clock of the clip
    g.append(
        f"[wa]fade=t=in:st={layout.start}:d={layout.fade_in}:alpha=1,"
        f"fade=t=out:st={layout.end - layout.fade_out:.3f}:d={layout.fade_out}:alpha=1,"
        f"scale={size.format(base=ww, height=wh)}[win]"
    )
    g.append(
        f"[ba]fade=t=in:st={layout.start}:d={layout.fade_in}:alpha=1,"
        f"fade=t=out:st={layout.end - layout.fade_out:.3f}:d={layout.fade_out}:alpha=1,"
        f"scale={size.format(base=bww, height=bwh)}[border]"
    )
    ov = f"format={_OVERLAY_FMT}:eof_action=repeat:eval=frame:enable='gte(t,{layout.start})'"
    g.append(f"[base][border]overlay=x='{left}-{bw}*{grow}':y='{top}-{bw}*{grow}':{ov}[withborder]")
    g.append(f"[withborder][win]overlay=x='{left}':y='{top}':{ov},format={_FMT}[out]")
    return ";\n".join(g)


def _length(runner: ProcessRunner, path: Path, ffmpeg: str) -> float:
    """A sound file's length in seconds (ffprobe next to ffmpeg)."""
    probe = ffmpeg.replace("ffmpeg", "ffprobe")
    done = runner.run(
        ProcessSpec(
            probe,
            ["-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
            check=True,
        )
    )
    return float(done.stdout.strip())


def sound_graph(sounds: Sequence[tuple[ShowcaseSound, float]], first: int) -> str:
    """The audio graph: the take's own sound (input 0) with each sound delayed to its moment
    (``sounds``: the sound and its length; its input index starts at ``first``)."""
    stereo = "aresample=48000,aformat=channel_layouts=stereo"
    g = [f"[0:a]{stereo}[a0]"]
    for k, (s, length) in enumerate(sounds):
        delay = max(0, round(((s.at - length) if s.ends_at else s.at) * 1000))
        g.append(f"[{first + k}:a]{stereo},volume={s.gain_db}dB,adelay={delay}|{delay}[s{k}]")
    labels = "[a0]" + "".join(f"[s{k}]" for k in range(len(sounds)))
    mix = f"amix=inputs={len(sounds) + 1}:normalize=0:duration=first"
    g.append(f"{labels}{mix},alimiter=limit=0.89[aout]")
    return ";\n".join(g)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def render_showcase(
    *,
    runner: ProcessRunner,
    main: Path,
    main_start: float,
    duration: float,
    show: Path,
    show_start: float,
    out: Path,
    layout: ShowcaseLayout,
    person_matte: Path | None = None,
    sounds: Sequence[ShowcaseSound] = (),
    width: int = 1920,
    height: int = 1080,
    ffmpeg: str = "ffmpeg",
) -> Path:
    """Cut ``duration`` s of ``main`` from ``main_start`` and composite ``show`` (from
    ``show_start``) into it. Returns ``out``; the clip's sound is the main recording's."""
    frames = round(duration * 30000 / 1001)
    graph = showcase_graph(layout, width, height, frames, matte=person_matte is not None)
    first_sound = 2 + (1 if person_matte is not None else 0)
    lengths = [_length(runner, Path(s.file), ffmpeg) for s in sounds]
    if sounds:
        graph += ";\n" + sound_graph(list(zip(sounds, lengths, strict=True)), first_sound)
    out.parent.mkdir(parents=True, exist_ok=True)
    script = out.with_suffix(".graph.txt")
    script.write_text(graph, encoding="utf-8")
    window = [
        "-stream_loop",
        "-1",
        "-ss",
        f"{show_start:.3f}",
        "-t",
        f"{layout.end - layout.start + 0.5:.3f}",
    ]
    matte_input = (
        ["-stream_loop", "-1", "-t", window[-1], "-i", str(person_matte)]
        if person_matte is not None
        else []
    )
    args = [
        "-y", "-hide_banner", "-loglevel", "error",
        "-ss", f"{main_start:.3f}", "-t", f"{duration:.3f}", "-i", str(main),
        *window, "-i", str(show),
        *matte_input,
        *(a for s in sounds for a in ("-i", s.file)),
        "-/filter_complex", str(script),
        "-map", "[out]", "-map", "[aout]" if sounds else "0:a:0",
        "-frames:v", str(frames),
        "-c:v", "prores_ks", "-profile:v", "3", "-vendor", "apl0", "-pix_fmt", _FMT,
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-c:a", "pcm_s16le", "-ar", "48000",
        str(out),
    ]  # fmt: skip
    done = runner.run(ProcessSpec(ffmpeg, args, max_captured_lines=200))
    if done.exit_code != 0 or not out.exists():
        raise RuntimeError(f"showcase render failed: {done.stderr[-2000:]}")
    out.with_suffix(".json").write_text(
        json.dumps(
            {
                "render_version": RENDER_VERSION,
                "main": {"path": str(main), "start": main_start, "sha256": _sha256(main)},
                "showcase": {"path": str(show), "start": show_start, "sha256": _sha256(show)},
                "person_matte": None if person_matte is None else str(person_matte),
                "sounds": [asdict(x) for x in sounds],
                "duration": duration,
                "layout": asdict(layout),
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return out
