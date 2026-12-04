"""Activity inside a gap is missed speech only when it sounds like speech (voiced or loud)."""

from dataclasses import replace

from media_house.modules.audio_intelligence.application.contracts import AcousticSample, WordTiming
from media_house.modules.editing_intelligence.application.views import _classify_run, audio_facts
from tests.support.analysis_fakes import speech_track, timeline


def _frame(i: int, *, voiced: bool, level: float | None) -> AcousticSample:
    return AcousticSample(
        index=i,
        start=i * 0.02,
        duration=0.02,
        f0=130.0 if voiced else None,
        voiced=voiced,
        pitch_confidence=0.9 if voiced else 0.0,
        rms_db=-20.0,
        loudness=None,
        speech_activity=True,
        relative_pitch_st=None,
        relative_energy_db=level,
    )


def test_unvoiced_quiet_activity_is_noise() -> None:
    # typing on the laptop: never voiced, 27 dB under the speaker's speech level
    assert _classify_run([_frame(i, voiced=False, level=-27.0) for i in range(50)]) == "noise"


def test_voiced_activity_is_speech() -> None:
    frames = [_frame(i, voiced=i % 2 == 0, level=3.0) for i in range(50)]
    assert _classify_run(frames) == "speech"


def test_loud_unvoiced_activity_is_handling_noise() -> None:
    # packaging, a box put away: as loud as speech, no voice in it (0-8 % voiced on the real takes)
    assert _classify_run([_frame(i, voiced=False, level=-4.0) for i in range(50)]) == "handling"


def test_loud_activity_with_some_voice_is_kept_as_speech() -> None:
    # in doubt keep: a whisper or a laugh has some voicing
    frames = [_frame(i, voiced=i % 7 == 0, level=-4.0) for i in range(50)]
    assert _classify_run(frames) == "speech"


def test_without_baseline_activity_stays_speech() -> None:
    assert _classify_run([_frame(i, voiced=False, level=None) for i in range(50)]) == "speech"


def test_near_pure_long_silence_still_exposes_short_untranscribed_speech() -> None:
    words = [("Before.", 0.0, 0.4), ("After.", 120.0, 120.4)]
    track = speech_track([*words, ("missed", 60.0, 60.22)], seconds=121.0)

    facts = audio_facts(timeline([words], track, duration=121.0), "src")
    pause = next(p for p in facts.pauses if p.start == 0.4)

    assert pause.silence_ratio is not None and pause.silence_ratio > 0.995
    assert pause.speech == ((60.0, 60.22),)


def test_exactly_two_hundred_ms_of_missed_speech_in_short_gap_is_preserved() -> None:
    words = [("Before.", 0.0, 0.4), ("After.", 0.9, 1.3)]
    track = speech_track([*words, ("missed", 0.5, 0.7)], seconds=2.0)

    facts = audio_facts(timeline([words], track, duration=2.0), "src")
    pause = next(p for p in facts.pauses if p.start == 0.4)

    assert pause.speech == ((0.5, 0.7),)


def test_audio_facts_preserve_timing_and_speaker_for_noncontiguous_word_ids() -> None:
    result = timeline([[("First.", 0.0, 0.4), ("Second.", 0.6, 1.0)]])
    first, second = result.transcript.words
    first = replace(first, index=12, timing=WordTiming.INTERPOLATED, speaker="speaker-a")
    second = replace(second, index=41, timing=WordTiming.FORCED_ALIGNED, speaker="speaker-b")
    segment = replace(result.transcript.segments[0], words=(first, second))
    result = replace(
        result,
        transcript=replace(result.transcript, segments=(segment,)),
        words=(replace(result.words[0], word=first), replace(result.words[1], word=second)),
    )

    facts = audio_facts(result, "src")

    assert [(w.index, w.timing, w.speaker) for w in facts.words] == [
        (12, "interpolated", "speaker-a"),
        (41, "aligned", "speaker-b"),
    ]


def test_audio_facts_treat_missing_word_metadata_as_estimated() -> None:
    result = timeline([[("First.", 0.0, 0.4)]])
    result = replace(result, transcript=replace(result.transcript, segments=()))

    facts = audio_facts(result, "src")

    assert facts.words[0].timing == "segment_estimate"
    assert facts.words[0].speaker is None
