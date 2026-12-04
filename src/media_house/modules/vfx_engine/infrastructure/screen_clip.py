"""A screen recording as a clip that sits in a window (for the ``window_card`` graphic).

The page is cut out of the recording (``crop``: the content rectangle the screen recording
analysis found, normalised: no tab strip, address bar or taskbar), scaled into ``window`` on a
black 1920x1080 frame and given a silent track (the pipeline wants every recording to have a
sound stream). The recording is never touched.
"""

from pathlib import Path

from media_house.core.application.ports import ProcessRunner, ProcessSpec

_FPS = "30000/1001"


def render_screen_clip(
    *,
    runner: ProcessRunner,
    recording: Path,
    start: float,
    seconds: float,
    crop: tuple[float, float, float, float],
    window: tuple[int, int, int, int],
    out: Path,
    canvas: tuple[int, int] = (1920, 1080),
    ffmpeg: str = "ffmpeg",
) -> Path:
    """``seconds`` of ``recording`` from ``start``, cropped to ``crop`` (x0, y0, x1, y1 as
    fractions) and scaled into ``window`` (x, y, w, h) of a black ``canvas`` frame."""
    x0, y0, x1, y1 = crop
    x, y, w, h = window
    vf = (
        f"crop=iw*{x1 - x0:.5f}:ih*{y1 - y0:.5f}:iw*{x0:.5f}:ih*{y0:.5f},"
        f"scale={w}:{h}:flags=lanczos,pad={canvas[0]}:{canvas[1]}:{x}:{y}:black,fps={_FPS},format=yuv420p"
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    runner.run(
        ProcessSpec(
            ffmpeg,
            ["-y", "-loglevel", "error", "-ss", f"{start:.3f}", "-t", f"{seconds:.3f}",
             "-i", str(recording), "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
             "-vf", vf, "-shortest", "-c:v", "libx264", "-crf", "14", "-preset", "slow",
             "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
             str(out)],
            check=True,
            timeout_seconds=600,
        )
    )  # fmt: skip
    return out
