"""Words stretched over a measured silence, the cents of a price after a breath, and the dead
time of a speaker who looks at the script instead of the camera."""

from fractions import Fraction
from types import SimpleNamespace
from typing import Any, cast

from media_house.modules.editing_intelligence.domain.assemble import Assembly, _pause_cut
from media_house.modules.editing_intelligence.domain.cutpoints import CutContext, cut_in, cut_out
from media_house.modules.editing_intelligence.domain.facts import (
    AudioFacts,
    PauseFact,
    VideoFacts,
    WordFact,
)
from media_house.modules.editing_intelligence.domain.profile import PROFILES
from media_house.modules.editing_intelligence.domain.speech import (
    AudioIndex,
    Extent,
    clipped_words,
)
from media_house.modules.editing_intelligence.domain.timing import exact, to_fraction
from media_house.modules.editing_intelligence.domain.values import Precision
from tests.support.edit_fakes import S, talk

PROFILE = PROFILES["generic"]


def word(i: int, text: str, start: float, end: float) -> WordFact:
    return WordFact(index=i, start=start, end=end, text=text)


def audio(words: list[WordFact], pauses: list[PauseFact]) -> AudioFacts:
    return AudioFacts(
        asset_id="a",
        duration=400.0,
        alignment_method="forced_alignment",
        words=tuple(words),
        pauses=tuple(pauses),
        events=(),
        identity="t",
    )


def context(a: AudioFacts, away: tuple[tuple[float, float], ...] = ()) -> CutContext:
    source = talk([S("x")]).evidence.source
    video = VideoFacts(asset_id="a", shots=(), identity="v", away=away)
    return CutContext(source, AudioIndex(a), video, PROFILE)


def extent_of(words: list[WordFact]) -> Extent:
    return Extent(exact(words[0].start), exact(words[-1].end), Precision.WORD_ALIGNED, tuple(words))


def test_a_word_stretched_over_a_measured_silence_is_cut_back_to_what_was_spoken() -> None:
    # "bei" lasting ten seconds: the speaker said it, then read the number off the laptop
    words = [
        word(1, "liegt", 311.8, 312.3),
        word(2, "bei", 312.3, 322.2),
        word(3, "512,65", 322.3, 322.6),
    ]
    silence = PauseFact(start=312.78, end=322.08, silence_ratio=0.92)
    clipped = clipped_words(words, [silence])
    assert clipped[1].end == 312.78 and clipped[1].start == 312.3
    assert (clipped[2].start, clipped[2].end) == (322.3, 322.6)  # the next word is untouched
    index = AudioIndex(audio(words, [silence]))
    assert index.next_start(312.78) == 322.3  # the editor now sees the nine seconds


def test_a_word_with_speech_on_both_sides_of_a_silence_is_left_alone() -> None:
    words = [word(1, "unglaublich", 10.0, 12.0)]
    silence = PauseFact(start=10.6, end=11.4, silence_ratio=0.95)
    assert clipped_words(words, [silence]) == tuple(words)


def test_a_cut_waits_for_the_cents_the_transcript_missed() -> None:
    # "512" at the end of the words; "65 Cent" is said after a breath and has no words
    words = [
        word(1, "512,65", 322.3, 322.6),
        word(2, "Cent.", 322.6, 322.8),
        word(3, "Da", 351.2, 351.3),
    ]
    gap = PauseFact(
        start=322.8,
        end=351.2,
        silence_ratio=0.9,
        speech=((322.9, 323.1), (324.8, 325.0), (325.3, 326.1)),
    )
    ctx = context(audio(words, [gap]))
    point = cut_out(ctx, extent_of(words[:2]))
    assert to_fraction(point.time) >= Fraction(326)  # after "65 Cent", not at 323


def test_speech_far_after_a_sentence_is_not_dragged_in() -> None:
    words = [word(1, "genau", 10.0, 10.4), word(2, "und", 30.0, 30.2)]
    gap = PauseFact(start=10.4, end=30.0, silence_ratio=0.9, speech=((14.0, 15.0),))
    point = cut_out(context(audio(words, [gap])), extent_of(words[:1]))
    assert to_fraction(point.time) < Fraction(11)


def test_a_silence_while_looking_away_is_cut_to_a_stub_not_the_usual_breath() -> None:
    left, right = word(1, "bei", 10.0, 10.4), word(2, "fünfhundert", 20.0, 20.8)
    pause = PauseFact(start=10.4, end=20.0, silence_ratio=1.0)
    owner = cast(Any, SimpleNamespace(function="none", decision_id="d"))

    def kept(away: tuple[tuple[float, float], ...]) -> float:
        ctx = context(audio([left, right], [pause]), away)
        cut = _pause_cut(left, right, owner, ctx, PROFILE, Assembly())
        assert cut is not None
        return float(cut.out - cut.in_) + 9.6  # seconds of the gap that remain

    facing = kept(())
    reading = kept(((10.4, 20.0),))
    assert reading < 0.2 < facing  # the usual room stays, the looking away one is a stub


def test_a_sentence_start_after_looking_away_has_no_lead_in() -> None:
    words = [word(1, "und", 5.0, 5.2), word(2, "dann", 20.0, 20.4)]
    index_audio = audio(words, [PauseFact(start=5.2, end=20.0, silence_ratio=1.0)])
    facing = cut_in(context(index_audio), extent_of(words[1:]))
    reading = cut_in(context(index_audio, ((19.0, 20.0),)), extent_of(words[1:]))
    assert to_fraction(reading.time) > to_fraction(facing.time)  # starts closer to the word
    assert Fraction(20) - to_fraction(reading.time) <= Fraction(5, 100)


def test_away_share_is_the_part_of_a_span_that_is_covered() -> None:
    video = VideoFacts(asset_id="a", shots=(), identity="v", away=((10.0, 12.0), (14.0, 15.0)))
    assert video.away_share(10.0, 12.0) == 1.0
    assert video.away_share(11.0, 15.0) == 0.5
    assert video.away_share(0.0, 5.0) == 0.0


def test_a_sentence_does_not_start_inside_the_unheard_end_of_the_one_before() -> None:
    words = [word(1, "genau", 10.0, 10.4), word(2, "ob", 31.4, 31.6)]
    gap = PauseFact(start=10.4, end=31.4, silence_ratio=0.9, speech=((30.6, 31.1),))
    point = cut_in(context(audio(words, [gap])), extent_of(words[1:]))
    assert to_fraction(point.time) >= Fraction(311, 10)  # after the missed "wie", not into it


def test_a_sentence_does_not_end_into_the_unheard_start_of_the_next() -> None:
    words = [word(1, "genau", 10.0, 10.4), word(2, "und", 31.4, 31.6)]
    gap = PauseFact(start=10.4, end=31.4, silence_ratio=0.9, speech=((10.5, 11.5),))
    point = cut_out(context(audio(words, [gap])), extent_of(words[:1]))
    assert to_fraction(point.time) <= Fraction(1050, 100)


def test_a_word_stretched_over_the_time_the_speaker_turned_away_ends_where_they_turned() -> None:
    # "Euro." lasts 5 s: the speaker said it by 376.5 and then reached for the laptop
    words = [
        word(0, "unter", 375.0, 375.5),
        word(1, "Euro.", 375.9, 381.38),
        word(2, "Vorteil", 380.95, 381.4),
    ]
    clipped = clipped_words(words, [], away=[(376.9, 379.9)])
    assert (clipped[1].start, clipped[1].end) == (375.9, 376.9)
    # a stretched word the speaker spent looking at the camera stays as it was
    assert clipped_words(words, [], away=[(390.0, 392.0)]) == tuple(words)
    # a normal word that overlaps a glance away is speech: untouched
    glance = [word(0, "Euro", 375.0, 375.6)]
    assert clipped_words(glance, [], away=[(375.2, 379.0)]) == tuple(glance)
