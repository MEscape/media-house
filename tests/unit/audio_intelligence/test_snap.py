"""A word stretched across a silence is trimmed to its speech, whatever blips sit in the gap."""

from media_house.modules.audio_intelligence.domain.analysis.acoustic import AcousticTrack
from media_house.modules.audio_intelligence.domain.analysis.snap import snap_to_speech
from media_house.modules.audio_intelligence.domain.transcript import (
    Transcript,
    TranscriptSegment,
    TranscriptWord,
)


def _track(speech: list[float]) -> AcousticTrack:
    n = len(speech)
    return AcousticTrack.of(
        origin=0.0, hop=0.02, f0=[float("nan")] * n, pitch_confidence=[0.0] * n,
        rms_db=[-20.0 if s else -60.0 for s in speech], loudness=[-20.0] * n, speech=speech,
    )  # fmt: skip


def _transcript(end: float) -> Transcript:
    word = TranscriptWord(
        index=0, segment_id=0, raw_word="kaufen.", normalized_word="kaufen", start=0.0, end=end,
        confidence=0.9, speaker=None, timing="aligned", emphasis_hints=(),
    )  # fmt: skip
    segment = TranscriptSegment(
        id=0, start=0.0, end=end, text="kaufen.", words=(word,), speaker=None
    )
    return Transcript(None, (segment,))  # type: ignore[arg-type]


def test_a_stretched_word_ends_with_its_speech_even_when_a_blip_sits_at_the_edge_of_the_gap() -> (
    None
):
    speech = (
        [1.0] * 25 + [0.0] * 74 + [1.0]
    )  # 0.5 s of speech, 1.5 s of silence, one frame of the next word
    out = snap_to_speech(_transcript(2.0), _track(speech))
    assert out.words[0].end < 0.7 and out.words[0].raw_end == 2.0


def test_a_word_that_really_runs_to_its_end_is_left_alone() -> None:
    out = snap_to_speech(_transcript(1.0), _track([1.0] * 50))
    assert out.words[0].end == 1.0


def test_the_next_words_onset_at_the_end_of_a_stretched_word_does_not_hold_it_open() -> None:
    # 0.5 s of speech, 1.4 s of silence, then 5 frames (0.1 s) of the next word's onset
    speech = [1.0] * 25 + [0.0] * 70 + [1.0] * 5
    out = snap_to_speech(_transcript(2.0), _track(speech))
    assert out.words[0].end < 0.7


def test_a_word_the_recogniser_ended_early_is_extended_over_its_own_speech_tail() -> None:
    word = TranscriptWord(
        index=0, segment_id=0, raw_word="Euro.", normalized_word="euro", start=0.0, end=0.4,
        confidence=0.9, speaker=None, timing="aligned", emphasis_hints=(),
    )  # fmt: skip
    nxt = TranscriptWord(
        index=1, segment_id=0, raw_word="Aber", normalized_word="aber", start=2.5, end=2.8,
        confidence=0.9, speaker=None, timing="aligned", emphasis_hints=(),
    )  # fmt: skip
    segment = TranscriptSegment(
        id=0, start=0.0, end=2.8, text="Euro. Aber", words=(word, nxt), speaker=None
    )
    # speech to 0.9 s although the word was given 0.4 s; silence from there to the next word
    speech = [1.0] * 45 + [0.0] * 80 + [1.0] * 15
    out = snap_to_speech(Transcript(None, (segment,)), _track(speech))  # type: ignore[arg-type]
    assert 0.85 < out.words[0].end <= 1.1


def test_a_long_word_ends_where_its_own_energy_gives_out_even_if_room_noise_counts_as_speech() -> None:
    # 0.5 s of voice at -20 dB, then 1.5 s of room noise at -52 dB that the gate flags as speech
    n = 100
    track = AcousticTrack.of(
        origin=0.0, hop=0.02, f0=[float("nan")] * n, pitch_confidence=[0.0] * n,
        rms_db=[-20.0] * 25 + [-52.0] * 75, loudness=[-20.0] * n, speech=[1.0] * n,
    )  # fmt: skip
    out = snap_to_speech(_transcript(2.0), track)
    assert out.words[0].end < 0.7 and out.words[0].raw_end == 2.0


def test_a_long_word_without_any_speech_frame_keeps_half_a_second() -> None:
    out = snap_to_speech(_transcript(2.0), _track([0.0] * 100))
    assert out.words[0].end == 0.5 and out.words[0].raw_end == 2.0
