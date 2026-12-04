"""Overlapping voices: the next sentence starts into the fading end of the one before, never into
a word's body, and the picture follows the sound."""

from fractions import Fraction
from types import SimpleNamespace

from media_house.core.domain import Rational
from media_house.modules.editing_intelligence.domain.assemble import (
    Piece,
    build_timeline,
    voice_overlaps,
)
from media_house.modules.editing_intelligence.domain.facts import (
    AssetEvidence,
    AudioFacts,
    SourceFacts,
    WordFact,
)
from media_house.modules.editing_intelligence.domain.profile import PROFILES
from media_house.modules.editing_intelligence.domain.values import Precision


def _word(i: int, start: float, end: float) -> WordFact:
    return WordFact(index=i, start=start, end=end, text=f"w{i}")


def _evidence(words: list[WordFact], method: str = "forced_alignment") -> dict[str, AssetEvidence]:
    return {
        "a": AssetEvidence(
            source=SourceFacts(
                asset_id="a",
                name="a",
                duration=30.0,
                frame_rate=Rational(30, 1),
                variable_frame_rate=False,
                has_video=True,
                has_audio=True,
                sample_rate=48000,
                usable=True,
                identity="a",
            ),
            audio=AudioFacts(
                asset_id="a",
                duration=30.0,
                alignment_method=method,
                words=tuple(words),
                pauses=(),
                events=(),
                identity="a",
            ),
        )
    }


def _piece(start: str, end: str) -> Piece:
    return Piece(
        asset_id="a",
        start=Fraction(start),
        end=Fraction(end),
        start_precision=Precision.WORD_ALIGNED,
        end_precision=Precision.WORD_ALIGNED,
        cut_in=None,
        cut_out=None,
        units=(SimpleNamespace(decision_id="d", beat_id=None, section_id=None),),  # type: ignore[arg-type]
    )


# sentence one 1.0-3.0 s (last word 2.7-2.9: 0.1 s of silence after it), sentence two 5.0-7.0 s
# (first word starts at 5.1: 0.1 s of silence before it)
WORDS = [_word(0, 1.1, 1.5), _word(1, 2.7, 2.9), _word(2, 5.1, 5.5), _word(3, 6.5, 6.9)]
PIECES = [_piece("1", "3"), _piece("5", "7")]


def test_overlap_is_bounded_by_the_silences_and_a_share_of_the_last_word() -> None:
    out = voice_overlaps(PIECES, _evidence(WORDS), 0.5)
    # tail 0.1 + lead 0.1 + 0.7 of a 0.2 s word = 0.34
    assert out[0] == 0 and abs(float(out[1]) - 0.34) < 1e-9


def test_the_cap_wins_when_it_is_smaller() -> None:
    assert abs(float(voice_overlaps(PIECES, _evidence(WORDS), 0.15)[1]) - 0.15) < 1e-9


def test_an_estimated_word_time_is_never_overlapped() -> None:
    assert voice_overlaps(PIECES, _evidence(WORDS, "whisper_segment"), 0.5) == [0, 0]


def test_the_picture_follows_the_sound_and_the_sound_rings_out() -> None:
    ev = _evidence(WORDS)
    plain = build_timeline(PIECES, ev, Rational(30, 1), PROFILES["generic"])
    lapped = build_timeline(PIECES, ev, Rational(30, 1), PROFILES["generic"], 0.5)
    shift = Fraction(17, 50)
    assert lapped.total == plain.total - shift
    assert lapped.starts[1] == plain.starts[1] - shift
    video = [p for p in lapped.placements if p.placement_id.endswith(":v")]
    audio = [p for p in lapped.placements if p.placement_id.endswith(":a")]
    # sentence one: its picture ends where the next starts, its sound is whole
    assert (
        Fraction(video[0].timeline_duration.numerator, video[0].timeline_duration.denominator)
        == Fraction(2) - shift
    )
    assert (
        Fraction(audio[0].timeline_duration.numerator, audio[0].timeline_duration.denominator) == 2
    )
    assert audio[0].fade_out.numerator / audio[0].fade_out.denominator >= 0.28 - 1e-9


def test_off_changes_nothing() -> None:
    ev = _evidence(WORDS)
    a = build_timeline(PIECES, ev, Rational(30, 1), PROFILES["generic"])
    b = build_timeline(PIECES, ev, Rational(30, 1), PROFILES["generic"], 0.0)
    assert a == b
