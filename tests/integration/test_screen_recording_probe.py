"""The recording probe on a synthetic capture with a known layout, events and a scroll."""

from pathlib import Path

import numpy as np
import pytest

from media_house.core.application.ports import ProcessSpec
from media_house.core.infrastructure.process.subprocess_runner import SubprocessRunner
from media_house.modules.screen_recording_intelligence.domain.events import (
    EventConfig,
    derive_events,
)
from media_house.modules.screen_recording_intelligence.domain.model import EventKind
from media_house.modules.screen_recording_intelligence.infrastructure.ffmpeg_probe import (
    FfmpegRecordingProbe,
)

pytestmark = pytest.mark.integration

W, H, FPS = 320, 180, 10


def _page(seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    img = np.full((H * 3, W), 230, dtype=np.uint8)
    for _ in range(60):
        y = int(rng.integers(0, H * 3 - 10))
        x = int(rng.integers(0, W - 60))
        img[y : y + int(rng.integers(3, 9)), x : x + int(rng.integers(20, 60))] = int(
            rng.integers(0, 150)
        )
    return img


def _capture(path: Path) -> None:
    frames: list[np.ndarray] = []
    p1, p2 = _page(1), _page(2)
    rec = np.random.default_rng(9).integers(0, 255, (H, W), dtype=np.uint8)  # recorder UI
    for k in range(160):
        t = k / FPS
        f = np.full((H, W), 128, dtype=np.uint8)
        if t < 1.5:
            f = rec.copy()
        else:
            f[:20] = 200
            f[165:] = 50
            if t < 6.0:
                off = 0
                page = p1
            elif t < 9.0:
                off, page = 0, p2
            else:
                off, page = int(min((t - 9.0) * 90, 120)), p2
            f[20:165] = page[off : off + 145]
        frames.append(f)
    raw = path.with_suffix(".gray")
    raw.write_bytes(np.stack(frames).tobytes())
    SubprocessRunner().run(
        ProcessSpec(
            "ffmpeg",
            [
                "-v",
                "error",
                "-y",
                "-f",
                "rawvideo",
                "-pix_fmt",
                "gray",
                "-s",
                f"{W}x{H}",
                "-r",
                str(FPS),
                "-i",
                str(raw),
                "-c:v",
                "libx264",
                "-crf",
                "0",
                "-pix_fmt",
                "yuv444p",
                str(path),
            ],
            timeout_seconds=120.0,
            check=True,
        )
    )


def test_probe_finds_page_start_navigation_scroll_and_chrome(tmp_path: Path) -> None:
    rec = tmp_path / "capture.mp4"
    _capture(rec)
    m = FfmpegRecordingProbe(SubprocessRunner(), tmp_path / "scratch").measure(
        rec, sample_rate=5.0, width=320
    )
    first_page = next(s.t for s in m.samples if s.content is not None)
    assert 1.4 <= first_page <= 2.0
    rect = next(s.content for s in m.samples if s.content is not None)
    assert rect is not None and 0.08 <= rect.y0 <= 0.15 and 0.88 <= rect.y1 <= 0.93
    events = derive_events(m, EventConfig(navigate=0.04))
    navs = [e for e in events if e.kind == EventKind.NAVIGATE and e.t0 > 2.0]
    scrolls = [e for e in events if e.kind == EventKind.SCROLL]
    assert any(abs(e.t1 - 6.0) <= 0.8 for e in navs)
    assert scrolls and 8.5 <= scrolls[0].t0 <= 9.8
