"""Processing identity of the analysis configuration: stale results must never look current."""

from dataclasses import fields

import pytest

from media_house.modules.audio_intelligence.domain.analysis import config as config_module
from media_house.modules.audio_intelligence.domain.analysis.config import (
    AcousticConfig,
    AnalysisConfig,
    AudioIntelligenceConfig,
    ScoringConfig,
)
from media_house.modules.audio_intelligence.domain.values import (
    EXTRACTION_VERSION,
    TranscriptionConfig,
)
from media_house.shared.errors import InvariantViolation

ANALYZERS = {"pitch": "parselmouth-1/praat-1"}


def timeline_identity(scorer: str = "heuristic-1") -> object:
    return AudioIntelligenceConfig().timeline_fingerprint("3.8.6", ANALYZERS, scorer)


@pytest.mark.parametrize("config", [AcousticConfig(), AnalysisConfig(), ScoringConfig()])
def test_every_setting_is_part_of_the_identity(config: object) -> None:
    exported = set(config.to_config())  # type: ignore[attr-defined]

    assert exported == {f.name for f in fields(config)}  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "version", ["TRANSCRIPTION_VERSION", "EXTRACTION_VERSION", "MEASUREMENTS_VERSION"]
)
def test_bumping_a_pipeline_version_retires_stored_timelines(
    version: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = timeline_identity()

    monkeypatch.setattr(config_module, version, getattr(config_module, version) + 1)

    assert timeline_identity() != before


def test_bumping_the_analysis_version_retires_stored_timelines(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    before = timeline_identity()

    monkeypatch.setattr(config_module, "ANALYSIS_VERSION", config_module.ANALYSIS_VERSION + 1)

    assert timeline_identity() != before


def test_a_different_scorer_gets_its_own_timeline() -> None:
    assert timeline_identity("heuristic-1") != timeline_identity("learned-1")


def test_a_new_extraction_version_retires_stored_measurements(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    before = AudioIntelligenceConfig().measurements_fingerprint(ANALYZERS)

    monkeypatch.setattr(config_module, "EXTRACTION_VERSION", EXTRACTION_VERSION + 1)

    assert AudioIntelligenceConfig().measurements_fingerprint(ANALYZERS) != before


def test_interpretation_settings_do_not_retire_measurements() -> None:
    base = AudioIntelligenceConfig().measurements_fingerprint(ANALYZERS)
    rescored = AudioIntelligenceConfig(
        analysis=AnalysisConfig(min_pause=0.2), scoring=ScoringConfig(version=2)
    )

    assert rescored.measurements_fingerprint(ANALYZERS) == base


@pytest.mark.parametrize(
    "factory",
    [
        lambda: AcousticConfig(loudness_window=0.0),
        lambda: AcousticConfig(activity_margin_db=-1.0),
        lambda: AnalysisConfig(min_pitch_confidence=1.5),
        lambda: AnalysisConfig(min_word_voiced_frames=0),
        lambda: AnalysisConfig(min_baseline_voiced_frames=0),
        lambda: AnalysisConfig(min_silence=0.0),
        lambda: AnalysisConfig(pitch_event_min_st=-1.0),
        lambda: AnalysisConfig(energy_full_scale_db=0.0),
    ],
)
def test_nonsensical_settings_are_rejected(factory: object) -> None:
    with pytest.raises(InvariantViolation):
        factory()  # type: ignore[operator]


# --- implicit identities (A15): each one retires only the layer it changes -------------------
def layers(config: AudioIntelligenceConfig, analyzers: dict[str, str] = ANALYZERS) -> list[object]:
    """(transcript, measurements, timeline) identities of one configuration."""
    return [
        config.transcription.fingerprint_config("3.8.6"),
        config.measurements_fingerprint(analyzers),
        config.timeline_fingerprint("3.8.6", analyzers, "heuristic-1"),
    ]


def test_the_same_configuration_always_has_the_same_identities() -> None:
    assert layers(AudioIntelligenceConfig()) == layers(AudioIntelligenceConfig())


@pytest.mark.parametrize(
    "analysis",
    [
        AnalysisConfig(snap_min_silence=0.4),
        AnalysisConfig(snap_hangover=0.08),
        AnalysisConfig(snap_max_lead=0.2),
        AnalysisConfig(snap_min_change=0.1),
    ],
)
def test_snap_settings_retire_only_the_fused_timeline(analysis: AnalysisConfig) -> None:
    transcript, measured, fused = layers(AudioIntelligenceConfig())

    changed = layers(AudioIntelligenceConfig(analysis=analysis))

    assert changed[:2] == [transcript, measured]
    assert changed[2] != fused


def test_activity_settings_retire_measurements_and_timeline_but_not_the_transcript() -> None:
    base = layers(AudioIntelligenceConfig())

    margin = layers(AudioIntelligenceConfig(acoustic=AcousticConfig(activity_margin_db=12.0)))
    detector = layers(AudioIntelligenceConfig(), {**ANALYZERS, "activity": "adaptive-2"})

    for changed in (margin, detector):
        assert changed[0] == base[0]
        assert changed[1] != base[1]
        assert changed[2] != base[2]


def test_vad_settings_retire_the_transcript_and_everything_built_on_it() -> None:
    base = layers(AudioIntelligenceConfig())

    changed = layers(
        AudioIntelligenceConfig(transcription=TranscriptionConfig(vad_onset=0.6, vad_offset=0.4))
    )

    assert changed[0] != base[0]
    assert changed[1] == base[1]
    assert changed[2] != base[2]


def test_snap_settings_must_make_sense() -> None:
    with pytest.raises(InvariantViolation):
        AnalysisConfig(snap_min_silence=0.0)
    with pytest.raises(InvariantViolation):
        AnalysisConfig(snap_hangover=-0.01)
