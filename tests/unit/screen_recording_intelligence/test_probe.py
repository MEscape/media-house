"""The probe finds the page of a short capture that starts and ends in the recorder window."""

import subprocess
from pathlib import Path

import numpy as np

from media_house.core.infrastructure.process import SubprocessRunner
from media_house.modules.screen_recording_intelligence.infrastructure.ffmpeg_probe import (
    FfmpegRecordingProbe,
)

W, H, FPS = 320, 180, 10


def _capture(path: Path) -> None:
    """2 s of a recorder window, 8 s of a browser (tab strip and address bar on top, a taskbar at
    the bottom, a scrolling page between), 3 s of the recorder again: 23 % recorder."""
    rng = np.random.default_rng(1)
    frames = []
    for k in range(13 * FPS):
        if k < 2 * FPS or k >= 10 * FPS:
            f = rng.integers(110, 190, (H, W), dtype=np.uint8)
        else:
            f = np.zeros((H, W), np.uint8)
            f[:16] = 40  # tab strip and address bar
            f[-12:] = 30  # taskbar
            page = (np.arange(H)[:, None] // 6 + k // 2) % 2 * 120 + 100
            f[16:-12] = page[16:-12]
        frames.append(f)
    subprocess.run(  # noqa: S603, S607 - fixed arguments, a test fixture
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "gray",
         "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-pix_fmt", "yuv420p", str(path)],
        input=np.stack(frames).tobytes(),
        check=True,
    )  # fmt: skip


def test_the_page_is_found_without_the_recorder_window(tmp_path: Path) -> None:
    video = tmp_path / "capture.mp4"
    _capture(video)
    probe = FfmpegRecordingProbe(SubprocessRunner(), tmp_path / "scratch")

    m = probe.measure(video, sample_rate=5.0, width=320)

    paged = [s for s in m.samples if s.content is not None]
    assert paged and 1.8 <= paged[0].t <= 2.4  # the page first shows after the recorder
    rect = paged[0].content
    assert rect is not None and rect.y0 >= 0.07 and rect.y1 <= 0.95  # tab strip and taskbar out
    assert m.samples[0].content is None  # the recorder window is not the page
