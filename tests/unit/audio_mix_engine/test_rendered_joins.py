"""A08 end to end on real FFmpeg renders: a hard cut between two pieces of one tone clicks, the
same join planned as an overlapping crossfade does not, and the decoded samples say so."""

import shutil
import sys
from array import array
from pathlib import Path

import pytest

from media_house.modules.audio_mix_engine.domain.joins import JoinMeasure, measure_join, plan_joins
from media_house.modules.audio_mix_engine.domain.profile import JoinPolicy
from media_house.modules.audio_mix_engine.domain.spec import MixClip
from media_house.modules.audio_mix_engine.domain.values import JoinKind
from tests.support.media_factories import ffmpeg
from tests.unit.audio_mix_engine import audio_support as a

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs FFmpeg")

#: 5.25 periods of 440 Hz are cut away: the kept tone jumps a quarter period at the join.
REMOVED = 5.25 / 440
MARGIN = a.RATE // 20


def pieces() -> tuple[MixClip, MixClip]:
    return (
        a.clip("out", "s", 0.0, 1.0, src_in=0.0),
        a.clip("in", "s", 1.0, 1.0, src_in=1.0 + REMOVED),
    )


def judged(tmp: Path, clips: tuple[MixClip, ...], name: str) -> JoinMeasure | None:
    tone = a.tone(tmp / "tone.wav", 4.0, volume=0.5)
    path = a.stem(tmp, clips, {"s": tone}, seconds=2.0, name=name)
    samples = a.backend().excerpt(path, a.RATE - MARGIN, 2 * MARGIN, a.RATE, a.CANCEL)
    assert samples is not None and len(samples) == 2 * MARGIN
    return measure_join(samples, MARGIN, a.RATE)


def test_a_hard_cut_between_pieces_of_a_tone_is_found_as_a_click(tmp_path: Path) -> None:
    found = judged(tmp_path, pieces(), "cut.wav")

    assert found is not None and not found.passed, found


def test_the_planned_crossfade_renders_without_a_click(tmp_path: Path) -> None:
    placed, [join] = plan_joins(list(pieces()), {"T"}, JoinPolicy(), a.RATE, 2 * a.RATE, None)

    found = judged(tmp_path, tuple(placed), "xfade.wav")

    assert join.kind is JoinKind.CROSSFADE and join.overlap_samples > 0
    assert found is not None and found.passed, found


def test_an_excerpt_outside_the_file_is_not_decodable(tmp_path: Path) -> None:
    tone = a.tone(tmp_path / "short.wav", 0.1)

    assert a.backend().excerpt(tone, a.RATE, 100, a.RATE, a.CANCEL) is None


def decoded_from_the_start(path: Path, start: int, count: int, tmp: Path) -> tuple[float, ...]:
    """The former excerpt: the whole file decoded from its first sample, then cut (exact)."""
    raw = tmp / f"old_{start}.f32"
    ffmpeg(
        "-i", str(path), "-vn",
        "-af", f"atrim=start_sample={start}:end_sample={start + count},"
        "aformat=sample_fmts=flt:channel_layouts=mono",
        "-f", "f32le", str(raw),
    )  # fmt: skip
    values = array("f")
    values.frombytes(raw.read_bytes())
    if sys.byteorder != "little":
        values.byteswap()
    return tuple(values)


@pytest.mark.parametrize(("rate", "codec"), [(48000, "pcm_s24le"), (44100, "pcm_s16le")])
def test_a_seeked_excerpt_is_sample_identical_to_decoding_from_the_start(
    tmp_path: Path, rate: int, codec: str
) -> None:
    # noise: any one-sample shift changes every value; a mix is 24-bit WAV
    path = tmp_path / "noise.wav"
    ffmpeg(
        "-f", "lavfi", "-i", f"anoisesrc=d=7:c=pink:a=0.3:r={rate}:seed=7",
        "-ac", "2", "-c:a", codec, str(path),
    )  # fmt: skip
    count = rate // 10
    starts = [0, 1, rate - 1, rate, rate + 1, 3 * rate + 12345, 6 * rate - count]

    for start in starts:
        new = a.backend().excerpt(path, start, count, rate, a.CANCEL)
        assert new == decoded_from_the_start(path, start, count, tmp_path), start
