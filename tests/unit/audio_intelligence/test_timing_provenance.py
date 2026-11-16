"""Per-word timing provenance: forced alignment, provider times and estimates are never confused."""

import pytest

from media_house.modules.audio_intelligence.domain.raw import ALIGNMENT_FORCED, ALIGNMENT_SEGMENT
from media_house.modules.audio_intelligence.domain.serialization import (
    SCHEMA_VERSION,
    from_document,
    from_json,
    to_document,
    to_json,
)
from media_house.modules.audio_intelligence.domain.transcript import WordTiming
from tests.support.analysis_fakes import speech_track, timeline
from tests.support.audio_fakes import build, raw_transcription


def test_forced_alignment_words_are_labelled_forced_aligned() -> None:
    t = build(raw_transcription(method=ALIGNMENT_FORCED))

    assert {w.timing for w in t.words} == {WordTiming.FORCED_ALIGNED}


def test_provider_word_times_are_not_passed_off_as_forced_alignment() -> None:
    t = build(raw_transcription(method=ALIGNMENT_SEGMENT))

    assert {w.timing for w in t.words} == {WordTiming.PROVIDER}


def test_provider_gaps_are_still_interpolated() -> None:
    raw = raw_transcription(
        words=(("one", 1.0, 1.4), ("2024", None, None), ("three", 2.0, 2.4)),
        split_after=3,
        method=ALIGNMENT_SEGMENT,
    )

    timings = [w.timing for w in build(raw).words]

    assert timings == [WordTiming.PROVIDER, WordTiming.INTERPOLATED, WordTiming.PROVIDER]


def test_provider_words_round_trip() -> None:
    t = build(raw_transcription(method=ALIGNMENT_SEGMENT))

    assert from_json(to_json(t)) == t


def _legacy(method: str) -> dict[str, object]:
    """A schema-1 document as stored before provenance: every timed word says ``aligned``."""
    document = to_document(build(raw_transcription(method=method)))
    document["schema_version"] = 1
    for word in document["words"]:
        word["timing"] = "aligned"
    return document


def test_legacy_aligned_words_of_a_forced_alignment_document_stay_forced_aligned() -> None:
    t = from_document(_legacy(ALIGNMENT_FORCED))

    assert {w.timing for w in t.words} == {WordTiming.FORCED_ALIGNED}
    assert not any(w.refined for w in t.words)


def test_legacy_aligned_words_of_a_provider_document_become_provider_times() -> None:
    t = from_document(_legacy(ALIGNMENT_SEGMENT))

    assert {w.timing for w in t.words} == {WordTiming.PROVIDER}


def test_new_documents_carry_the_current_schema() -> None:
    assert to_document(build())["schema_version"] == SCHEMA_VERSION == 2


# --- snapping keeps the measured times ------------------------------------------------------
VOICE = [("Das", 0.0, 0.3), ("ist", 0.35, 0.7), ("gut", 4.0, 4.4)]


def test_a_snapped_word_keeps_its_raw_times_and_says_it_was_refined() -> None:
    aligned = [("Das", 0.0, 0.3), ("ist", 0.35, 3.98), ("gut", 4.0, 4.4)]

    das, ist, gut = timeline([aligned], speech_track(VOICE, seconds=5.0)).transcript.words

    assert ist.refined
    assert (ist.raw_start, ist.raw_end) == (0.35, 3.98)
    assert ist.end == pytest.approx(0.76, abs=0.021)
    assert ist.timing is WordTiming.FORCED_ALIGNED
    assert not das.refined and das.raw_start is None
    assert not gut.refined


def test_raw_times_survive_serialization() -> None:
    aligned = [("Das", 0.0, 0.3), ("ist", 0.35, 3.98), ("gut", 4.0, 4.4)]
    transcript = timeline([aligned], speech_track(VOICE, seconds=5.0)).transcript

    reloaded = from_json(to_json(transcript))

    assert (reloaded.words[1].raw_start, reloaded.words[1].raw_end) == (0.35, 3.98)
    assert reloaded.words[0].raw_start is None
