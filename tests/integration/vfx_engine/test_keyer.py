"""Green-screen keying with the real FFmpeg (``FfmpegKeyer``): a synthetic element on green."""

import shutil
import subprocess
from pathlib import Path

import pytest

from media_house.core.infrastructure.process.subprocess_runner import SubprocessRunner
from media_house.modules.vfx_engine.domain.keying import key_settings, verdict
from media_house.modules.vfx_engine.infrastructure.ffmpeg_keyer import FfmpegKeyer

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")


def _clip(path: Path, colour: str) -> None:
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={colour}:s=640x360:r=25:d=1",
         "-vf", "drawbox=x=220:y=110:w=200:h=140:color=white@1:t=fill,format=yuv420p",
         "-c:v", "libx264", "-crf", "18", str(path)],
        check=True,
    )  # fmt: skip


def test_a_white_box_on_green_keys_to_the_box(tmp_path: Path) -> None:
    src = tmp_path / "gs.mp4"
    _clip(src, "0x22F21C")
    res = FfmpegKeyer(SubprocessRunner()).key(src, tmp_path / "keyed.mov")
    assert res.settings is not None and res.settings.despill == "green"
    assert res.verdict is not None and res.verdict.usable
    # the box is 200x140 of 640x360: about 88 % of the frame must be keyed out
    assert 0.83 < res.verdict.transparent < 0.92


def test_footage_without_a_screen_is_not_keyed(tmp_path: Path) -> None:
    src = tmp_path / "grey.mp4"
    _clip(src, "0x808080")
    res = FfmpegKeyer(SubprocessRunner()).key(src, tmp_path / "keyed.mov")
    assert res.settings is None and "not a green or blue screen" in res.reason


def test_key_colour_is_measured_and_noisy_mattes_are_refused() -> None:
    s = key_settings([(0, 177, 64)] * 50 + [(10, 190, 70)] * 50)
    assert s is not None and s.despill == "green"
    assert key_settings([(30, 60, 220)] * 20) is not None
    assert key_settings([(200, 200, 200)] * 20) is None
    assert not verdict(0.1, 0.0).usable
    assert not verdict(0.8, 0.3).usable
