"""A08 end to end on real FFmpeg renders: a hard cut between two pieces of one tone clicks, the
same join planned as an overlapping crossfade does not, and the decoded samples say so."""

import shutil
from pathlib import Path

import pytest

from media_house.modules.audio_mix_engine.domain.joins import JoinMeasure, measure_join, plan_joins
from media_house.modules.audio_mix_engine.domain.profile import JoinPolicy
from media_house.modules.audio_mix_engine.domain.spec import MixClip
from media_house.modules.audio_mix_engine.domain.values import JoinKind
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
    samples = a.backend().excerpt(path, a.RATE - MARGIN, 2 * MARGIN, a.CANCEL)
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

    assert a.backend().excerpt(tone, a.RATE, 100, a.CANCEL) is None
