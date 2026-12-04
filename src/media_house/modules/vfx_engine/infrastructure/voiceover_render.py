"""The product part of a Short: a fast picture reel under a voice-over of overlapping names.

A take that reads a list aloud ("Smaragd ... Medusa ... Orchid ...") is cut to the words that name
each product; every name starts a little before the one before it has ended (overlapping voices,
a fast creator style) and the picture changes with each name. The recording is never touched.
The result is one clip: the picture reel with the mixed voice-over as its sound.
"""

from collections.abc import Sequence
from pathlib import Path

from media_house.core.application.ports import ProcessRunner, ProcessSpec

_RATE = 48000
#: Soft edges so that no cut clicks.
_FADE_IN = 0.012
_FADE_OUT = 0.05


def voiceover_graph(
    spans: Sequence[tuple[float, float]], starts: Sequence[float], source: int = 1
) -> str:
    """The audio filtergraph: each stretch of input ``source`` placed at its start, all mixed
    (output ``[out]``). A stretch that starts before the one before ends overlaps it; each fades
    out under the next."""
    parts: list[str] = []
    labels: list[str] = []
    for i, ((start, end), at) in enumerate(zip(spans, starts, strict=True)):
        length = end - start
        ms = round(at * 1000)
        parts.append(
            f"[{source}:a:0]atrim=start={start:.4f}:end={end:.4f},asetpts=PTS-STARTPTS,"
            f"aformat=sample_rates={_RATE}:channel_layouts=stereo,"
            f"afade=t=in:d={_FADE_IN},"
            f"afade=t=out:st={max(0.0, length - _FADE_OUT):.4f}:d={_FADE_OUT},"
            f"adelay={ms}|{ms}[a{i}]"
        )
        labels.append(f"[a{i}]")
    parts.append(
        "".join(labels) + f"amix=inputs={len(labels)}:normalize=0:duration=longest,"
        "alimiter=limit=0.97[out]"
    )
    return ";".join(parts)


def render_voiceover(
    *,
    runner: ProcessRunner,
    reel: Path,
    recording: Path,
    spans: Sequence[tuple[float, float]],
    starts: Sequence[float],
    length: float,
    out: Path,
    ffmpeg: str = "ffmpeg",
) -> Path:
    """``reel`` (the picture) with the voice-over cut from ``recording``'s sound as its sound."""
    out.parent.mkdir(parents=True, exist_ok=True)
    runner.run(
        ProcessSpec(
            ffmpeg,
            ["-y", "-loglevel", "error", "-i", str(reel), "-i", str(recording),
             "-filter_complex", voiceover_graph(spans, starts),
             "-map", "0:v", "-map", "[out]", "-t", f"{length:.3f}", "-c:v", "copy",
             "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)],
            check=True,
            timeout_seconds=900,
        )
    )  # fmt: skip
    return out
