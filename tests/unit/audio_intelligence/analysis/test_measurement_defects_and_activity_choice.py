"""Defects stored with the measurements (A13) and the selectable activity method (A11)."""

import json

import pytest

from media_house.modules.audio_intelligence.domain.analysis.acoustic import (
    DEFECT_CLICK,
    AcousticMeasurements,
    AudioEvent,
)
from media_house.modules.audio_intelligence.domain.analysis.config import (
    AcousticConfig,
    AudioIntelligenceConfig,
)
from media_house.modules.audio_intelligence.domain.analysis.serialization import (
    measurements_from_json,
    measurements_to_json,
)
from media_house.modules.audio_intelligence.infrastructure.acoustic_extractor import (
    AcousticExtractor,
)
from media_house.shared.errors import InvariantViolation
from tests.support.analysis_fakes import make_track

CLICK = AudioEvent(DEFECT_CLICK, 1.0, 1.001, 0.4, confidence=0.8, source="defects/defects-1")


def stored(defects: tuple[AudioEvent, ...] = ()) -> AcousticMeasurements:
    track = make_track(seconds=1.0, f0=lambda _t: 150.0, db=lambda _t: -30.0)
    return AcousticMeasurements(track, {"pitch": "x-1"}, defects=defects)


def test_defects_round_trip_with_the_measurements() -> None:
    assert measurements_from_json(measurements_to_json(stored((CLICK,)))).defects == (CLICK,)


def test_measurements_written_before_defects_still_load_without_any() -> None:
    document = json.loads(measurements_to_json(stored()))
    del document["defects"]

    assert measurements_from_json(json.dumps(document)).defects == ()


def test_the_production_activity_stays_the_default() -> None:
    assert AcousticConfig().activity_detector == "adaptive"


def test_an_unknown_activity_method_is_refused() -> None:
    with pytest.raises(InvariantViolation):
        AcousticConfig(activity_detector="neural")


def test_choosing_the_challenger_changes_identity_and_measurement_fingerprint() -> None:
    extractor = AcousticExtractor(detectors=())
    production, challenger = AcousticConfig(), AcousticConfig(activity_detector="local_hysteresis")

    assert extractor.identity(production)["activity"] == "adaptive-1"
    assert extractor.identity(challenger)["activity"] == "local-hysteresis-1"
    assert extractor.identity(production)["defects"] == "defects-1"
    assert AudioIntelligenceConfig(acoustic=production).measurements_fingerprint(
        extractor.identity(production)
    ) != AudioIntelligenceConfig(acoustic=challenger).measurements_fingerprint(
        extractor.identity(challenger)
    )
