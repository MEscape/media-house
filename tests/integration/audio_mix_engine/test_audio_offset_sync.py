"""A recording whose audio stream starts after its container's origin, mixed by the real backend.

Timeline source ranges are on the container clock (the audio offset already added); FFmpeg's
decoder counts samples from the stream's first one. A clip placed by container time must play the
sound heard at that container time, on the sample-exact path and on the timestamp path alike.
"""

import shutil
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest
from scipy.io import wavfile

from tests.support.media_factories import ffmpeg
from tests.unit.audio_mix_engine import audio_support as a

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs FFmpeg"),
]

RATE = a.RATE
#: The audio stream starts this late on the container clock.
LATE = 0.5
#: The tone starts this far into the audio stream: at 1.5 s on the container clock.
ONSET_IN_STREAM = 1.0


@pytest.fixture
def late_recording(tmp_path: Path) -> Path:
    path = tmp_path / "late.mov"
    ffmpeg(
        "-f", "lavfi", "-i", "color=c=black:s=64x64:r=25:d=3",
        "-itsoffset", str(LATE),
        "-f", "lavfi", "-i",
        f"aevalsrc='if(gte(t,{ONSET_IN_STREAM}),0.5*cos(2*PI*440*t),0)':s={RATE}:d=2.5",
        "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-c:a", "pcm_s16le", str(path),
    )  # fmt: skip
    return path


def onset(path: Path) -> int:
    _, data = wavfile.read(path)
    mono = np.abs(np.asarray(data, dtype=np.float64)).max(axis=1)
    return int(np.argmax(mono > 0.05))


def render(tmp: Path, source: Path, *, rate: int | None, offset: Fraction | None) -> Path:
    # container 1.0-2.0 s placed at 0.5 s: the tone (container 1.5 s) is heard at 1.0 s
    clip = a.clip("c", "s", 0.5, 1.0, src_in=1.0)
    return a.stem(
        tmp, (clip,), {"s": source}, seconds=3.0, rates={"s": rate}, offsets={"s": offset},
        name=f"stem_{rate}.wav",
    )  # fmt: skip


def test_the_backend_finds_where_the_audio_stream_starts(late_recording: Path) -> None:
    found = a.backend().audio_start(late_recording, a.CANCEL)

    assert found == pytest.approx(LATE, abs=1 / RATE)


def test_a_clip_placed_by_container_time_plays_that_moment_to_the_sample(
    tmp_path: Path, late_recording: Path
) -> None:
    probed = a.backend().audio_start(late_recording, a.CANCEL)
    assert probed is not None
    offset = Fraction(probed).limit_denominator(1_000_000)

    exact = onset(render(tmp_path, late_recording, rate=RATE, offset=offset))
    by_time = onset(render(tmp_path, late_recording, rate=None, offset=None))

    assert abs(exact - RATE) <= 1, exact  # 1.0 s on the timeline
    assert abs(by_time - exact) <= 1, (by_time, exact)
