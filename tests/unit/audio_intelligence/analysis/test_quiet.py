"""Confirmed-silent regions: where the room's own sound can be heard, and how loud it is."""

import pytest

from media_house.modules.audio_intelligence.application.contracts import (
    LAUGHTER,
    AcousticTrack,
    AudioEvent,
    confirmed_silences,
)
from tests.support import analysis_fakes as af

WORDS = [("one", 0.5, 1.0), ("two", 2.0, 2.5)]


def floor(t: float) -> float:
    """Speech at -20 dB, a different room level in each gap."""
    if any(s <= t < e for _, s, e in WORDS):
        return -20.0
    return -65.0 if t < 0.5 else -60.0 if t < 2.0 else -70.0


def track(origin: float = 0.0) -> AcousticTrack:
    return af.make_track(seconds=4.0, db=floor, origin=origin)


def test_every_wordless_silence_is_a_region_with_its_noise_floor() -> None:
    tl = af.timeline([WORDS], track(), duration=4.0)

    found = confirmed_silences(tl)

    assert [round(r.floor_db) for r in found] == [-65, -60, -70]
    # the guard keeps the activity hangover out
    assert found[1].start == pytest.approx(1.05) and found[1].end == pytest.approx(1.95)


def test_a_silence_with_laughter_in_it_is_not_room_tone() -> None:
    laugh = AudioEvent(LAUGHTER, 1.2, 1.6, 0.8, confidence=0.9, source="test")
    tl = af.timeline([WORDS], track(), duration=4.0, events=[laugh])

    found = confirmed_silences(tl)

    assert [round(r.floor_db) for r in found] == [-65, -70]


def test_a_word_inside_a_quiet_stretch_disqualifies_it() -> None:
    # the activity measure missed a whispered word: the transcript still has it
    words = [*WORDS, ("psst", 3.0, 3.2)]
    tl = af.timeline([words], track(), duration=4.0)

    found = confirmed_silences(tl)

    assert [round(r.floor_db) for r in found] == [-65, -60]


def test_regions_are_on_the_media_clock_like_the_words() -> None:
    offset = 0.25
    tl = af.timeline([WORDS], track(), duration=4.0 + offset, offset=offset)

    found = confirmed_silences(tl)

    assert found[1].start == pytest.approx(1.05 + offset)
    assert tl.words[0].end == pytest.approx(1.0 + offset)
