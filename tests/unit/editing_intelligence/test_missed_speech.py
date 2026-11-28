"""Activity inside a gap is missed speech only when it sounds like speech (voiced or loud)."""

from media_house.modules.audio_intelligence.application.contracts import AcousticSample
from media_house.modules.editing_intelligence.application.views import _speech_like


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
    assert not _speech_like([_frame(i, voiced=False, level=-27.0) for i in range(50)])


def test_voiced_activity_is_speech() -> None:
    frames = [_frame(i, voiced=i % 2 == 0, level=3.0) for i in range(50)]
    assert _speech_like(frames)


def test_loud_unvoiced_activity_is_speech() -> None:
    # whispered or fricative-heavy speech at speech level
    assert _speech_like([_frame(i, voiced=False, level=-4.0) for i in range(50)])


def test_without_baseline_activity_stays_speech() -> None:
    assert _speech_like([_frame(i, voiced=False, level=None) for i in range(50)])
