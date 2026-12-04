"""Word edges snapped to measured speech: a pause swallowed by the aligner becomes a pause again."""

import pytest

from tests.support.analysis_fakes import speech_track, timeline

#: Where the voice really is.
VOICE = [("Das", 0.0, 0.3), ("ist", 0.35, 0.7), ("gut", 4.0, 4.4)]


def test_a_word_stretched_across_a_pause_ends_where_the_voice_stops() -> None:
    aligned = [("Das", 0.0, 0.3), ("ist", 0.35, 3.98), ("gut", 4.0, 4.4)]

    result = timeline([aligned], speech_track(VOICE, seconds=5.0))

    das, ist, gut = result.transcript.words
    assert (das.start, das.end) == (0.0, 0.3)
    assert ist.start == pytest.approx(0.35)
    assert ist.end == pytest.approx(0.7 + 0.06, abs=0.021)
    assert (gut.start, gut.end) == (4.0, 4.4)
    assert any(p.duration > 3.0 for p in result.pauses)
    assert result.transcript.segments[0].end == pytest.approx(4.4)


def test_a_leading_silence_inside_a_word_moves_its_start_to_the_voice() -> None:
    aligned = [("Das", 0.0, 0.3), ("ist", 0.35, 0.7), ("gut", 0.75, 4.4)]

    gut = timeline([aligned], speech_track(VOICE, seconds=5.0)).transcript.words[2]

    assert gut.start == pytest.approx(4.0, abs=0.021)
    assert gut.end == pytest.approx(4.4)


def test_words_matching_the_voice_and_words_without_any_voice_are_left_alone() -> None:
    aligned = [("Das", 0.0, 0.3), ("ist", 0.35, 0.7), ("leise", 1.5, 2.0), ("gut", 4.0, 4.4)]

    words = timeline([aligned], speech_track(VOICE, seconds=5.0)).transcript.words

    assert [(w.start, w.end) for w in words] == [(0.0, 0.3), (0.35, 0.7), (1.5, 2.0), (4.0, 4.4)]


def test_speech_after_an_internal_pause_stays_inside_the_word() -> None:
    voice = [("first syllables", 0.0, 0.4), ("last syllables", 0.9, 1.3)]

    word = timeline([[("compoundword", 0.0, 1.3)]], speech_track(voice, seconds=2.0)).words[0]

    assert (word.start, word.end) == (0.0, 1.3)


def test_only_the_tail_after_all_supported_speech_is_trimmed() -> None:
    voice = [("first syllables", 0.0, 0.4), ("last syllables", 0.9, 1.3)]

    word = timeline([[("compoundword", 0.0, 2.0)]], speech_track(voice, seconds=3.0)).words[0]

    assert word.start == 0.0
    assert word.end == pytest.approx(1.36, abs=0.021)


def test_short_unvoiced_word_ending_is_not_trimmed() -> None:
    voice = [("voiced part", 0.0, 0.3)]

    word = timeline([[("soft-ending", 0.0, 0.55)]], speech_track(voice, seconds=1.0)).words[0]

    assert (word.start, word.end) == (0.0, 0.55)


def test_snapping_with_source_offset_preserves_internal_speech() -> None:
    voice = [("first syllables", 0.0, 0.4), ("last syllables", 0.9, 1.3)]

    word = timeline(
        [[("compoundword", 0.0, 2.0)]],
        speech_track(voice, seconds=3.0),
        offset=1.25,
        duration=4.25,
    ).words[0]

    assert word.start == 1.25
    assert word.end == pytest.approx(2.61, abs=0.021)


def test_a_word_stretched_to_the_next_sentences_onset_ends_with_its_own_voice() -> None:
    # "werden." is spoken 0.0-0.4 s, the aligner stretched it to 3.0 s, and the next sentence
    # starts at 2.75 s: the word keeps only its own voice
    voice = [("werden", 0.0, 0.4), ("Nicht einfach", 2.75, 3.6)]

    word = timeline([[("werden.", 0.0, 3.0), ("Nicht", 3.0, 3.6)]], speech_track(voice, seconds=4.0)).words[0]

    assert word.end == pytest.approx(0.46, abs=0.03)
