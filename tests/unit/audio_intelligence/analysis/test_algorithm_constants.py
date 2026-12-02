"""Algorithm constants are not settings, so nothing in a fingerprint reflects them.

A changed constant therefore changes results while old cached results still look current. These
snapshots make that impossible to do by accident: change a constant, bump the matching version,
then update the snapshot here in the same commit.
"""

from media_house.modules.audio_intelligence.domain.analysis import config, features, scoring
from media_house.modules.audio_intelligence.infrastructure import acoustic_extractor as extractor
from media_house.modules.audio_intelligence.infrastructure import defect_localizer as defects
from media_house.modules.audio_intelligence.infrastructure import local_activity as local
from media_house.modules.audio_intelligence.infrastructure import nonspeech_detector as nonspeech


def test_extractor_constants_are_pinned_to_the_analyzer_versions() -> None:
    assert {
        "energy": extractor.ENERGY_VERSION,
        "loudness": extractor.LOUDNESS_VERSION,
        "activity": extractor.ACTIVITY_VERSION,
        "min_pitch_seconds": extractor._MIN_PITCH_SECONDS,
        "first_pass_range": extractor._FIRST_PASS_RANGE,
        "min_range_frames": extractor._MIN_RANGE_FRAMES,
        "min_dynamic_db": extractor._MIN_DYNAMIC_DB,
        "absolute_voiced_floor_db": extractor._ABSOLUTE_VOICED_FLOOR_DB,
        "max_gap_frames": extractor._MAX_GAP_FRAMES,
        "min_run_frames": extractor._MIN_RUN_FRAMES,
        "voiced_activity_margin_db": extractor._VOICED_ACTIVITY_MARGIN_DB,
        "adaptive_noise": (
            extractor._NOISE_WINDOW_SECONDS,
            extractor._NOISE_GUARD_SECONDS,
            extractor._NOISE_MIN_SECONDS,
            extractor._NOISE_MAX_CHANGE_DB_PER_SECOND,
        ),
        "impulse": (
            extractor.IMPULSE_VERSION,
            extractor._IMPULSE_WINDOW,
            extractor._IMPULSE_CONTEXT,
            extractor._IMPULSE_RISE_DB,
            extractor._IMPULSE_ATTACK_DB,
            extractor._IMPULSE_FULL_RISE_DB,
            extractor._IMPULSE_RELEASE_DB,
            extractor._IMPULSE_MAX_SECONDS,
            extractor._IMPULSE_FLOOR_DBFS,
            extractor._IMPULSE_PEAK_WINDOWS,
            extractor._IMPULSE_DECAY_FROM,
            extractor._IMPULSE_DECAY_TO,
            extractor._IMPULSE_DECAY_DB,
        ),
    } == {
        "energy": "rms-1",
        "loudness": "bs1770-momentary-1",
        "activity": "adaptive-2",
        "min_pitch_seconds": 0.2,
        "first_pass_range": (60.0, 700.0),
        "min_range_frames": 20,
        "min_dynamic_db": 6.0,
        "absolute_voiced_floor_db": -60.0,
        "max_gap_frames": 3,
        "min_run_frames": 3,
        "voiced_activity_margin_db": 3.0,
        "adaptive_noise": (2.0, 0.2, 0.3, 12.0),
        "impulse": ("transient-1", 0.005, 0.3, 20.0, 12.0, 40.0, 6.0, 1.0, -50.0, 6, 8, 16, 12.0),
    }


def test_challenger_activity_constants_are_pinned_to_its_version() -> None:
    assert (
        local.LOCAL_ACTIVITY_VERSION,
        local.SPEECH_BAND_LOW_HZ,
        local.SPEECH_BAND_HIGH_HZ,
        local._MIN_DYNAMIC_DB,
        local._ABSOLUTE_VOICED_FLOOR_DB,
        local._FLOOR_WINDOW_S,
        local._FLOOR_STEP_S,
        local._FLOOR_GUARD_S,
        local._FLOOR_MIN_UNVOICED_S,
        local._FLOOR_PERCENTILE,
        local._EXIT_MARGIN_DB,
        local._VOICED_MARGIN_DB,
        local._VOICED_EXIT_MARGIN_DB,
        local._MIN_ACTIVE_DBFS,
        local.FRICATIVE_BAND_HZ,
        local._RESCUE_MARGIN_DB,
        local._RESCUE_MAX_S,
        local._MAX_BRIDGE_S,
        local._MIN_SPEECH_S,
        local._BREATH_MIN_S,
        local._BREATH_MAX_S,
        local._BREATH_BELOW_DB,
        local._BREATH_CONTEXT_S,
        local._BREATH_MAX_VOICED_SHARE,
    ) == (
        "local-hysteresis-4",
        120.0,
        4500.0,
        6.0,
        -60.0,
        3.0,
        0.5,
        0.10,
        0.30,
        10.0,
        5.0,
        3.0,
        2.0,
        -70.0,
        2500.0,
        6.0,
        0.3,
        0.1,
        0.06,
        0.16,
        0.8,
        18.0,
        10.0,
        0.05,
    )


def test_defect_constants_are_pinned_to_the_defects_version() -> None:
    pinned = {
        name: value
        for name, value in vars(defects).items()
        if name.startswith(("_CLIP", "_HUM", "_STEP", "_DROPOUT", "_CLICK"))
    }
    assert (defects.DEFECTS_VERSION, pinned) == (
        "defects-1",
        {
            "_CLIP_MIN_PEAK": 0.01,
            "_CLIP_BIN": 0.01,
            "_CLIP_FLAT_RATIO": 5.0,
            "_CLIP_MIN_SAMPLES": 16,
            "_CLIP_MIN_RUN": 3,
            "_CLIP_FULL_SCALE": 0.99,
            "_CLIP_MERGE_S": 0.05,
            "_HUM_WINDOW_S": 1.0,
            "_HUM_HOP_S": 0.5,
            "_HUM_MAINS": (50.0, 60.0),
            "_HUM_HARMONICS": 4,
            "_HUM_PROMINENCE_DB": 10.0,
            "_HUM_MIN_LINES": 2,
            "_HUM_MIN_LINE_DBFS": -80.0,
            "_HUM_MIN_WINDOWS": 2,
            "_HUM_BLOCK": 64,
            "_STEP_DB": 8.0,
            "_STEP_CONTEXT_S": 0.5,
            "_STEP_MAX_GAP_S": 0.5,
            "_STEP_MIN_DBFS": -100.0,
            "_DROPOUT_LEVEL": 2.0 / 32768.0,
            "_DROPOUT_MIN_S": 0.005,
            "_DROPOUT_MAX_S": 0.2,
            "_DROPOUT_CONTEXT_S": 0.06,
            "_DROPOUT_EDGE_S": 0.002,
            "_DROPOUT_EDGE_DBFS": -40.0,
            "_CLICK_BLOCK_S": 0.01,
            "_CLICK_RATIO": 12.0,
            "_CLICK_MIN": 0.02,
            "_CLICK_MAX_S": 0.001,
            "_CLICK_ISOLATION_S": 0.005,
            "_CLICK_ISOLATION_RATIO": 10.0,
        },
    )


def test_nonspeech_constants_are_pinned_to_its_version() -> None:
    assert (
        nonspeech.NONSPEECH_VERSION,
        nonspeech._NONSPEECH_MIN_S,
        nonspeech._NONSPEECH_MAX_VOICED_SHARE,
        nonspeech._NONSPEECH_EDGE_GUARD_S,
        nonspeech._NONSPEECH_EDGE_MAX_S,
        nonspeech._NONSPEECH_MIN_RISE_DB,
        nonspeech._NONSPEECH_MIN_PEAK_DBFS,
        nonspeech._NONSPEECH_MIN_FLATNESS,
        nonspeech._NONSPEECH_FLATNESS_LOW_HZ,
        nonspeech._NONSPEECH_FLATNESS_HIGH_HZ,
        nonspeech._PACKAGING_HF_RATIO_DB,
        nonspeech._PACKAGING_MIN_FLATNESS,
    ) == (
        "nonspeech-1",
        0.14,
        0.08,
        0.06,
        0.35,
        8.0,
        -55.0,
        0.20,
        120.0,
        7500.0,
        -6.0,
        0.28,
    )


def test_analysis_constants_are_pinned_to_the_analysis_version() -> None:
    assert {
        "analysis_version": config.ANALYSIS_VERSION,
        "min_local_frames": features._MIN_LOCAL_FRAMES,
        "min_range_frames": features._MIN_RANGE_FRAMES,
        "min_rate_seconds": features._MIN_RATE_SECONDS,
        "min_rate_words": features._MIN_RATE_WORDS,
        "min_cv_words": features._MIN_CV_WORDS,
        "pause_before_context_weight": scoring.PAUSE_BEFORE_CONTEXT_WEIGHT,
        "pause_structure_weight": scoring.PAUSE_STRUCTURE_WEIGHT,
        "seconds_per_structuring_pause": scoring.SECONDS_PER_STRUCTURING_PAUSE,
    } == {
        "analysis_version": 4,
        "min_local_frames": 10,
        "min_range_frames": 5,
        "min_rate_seconds": 0.5,
        "min_rate_words": 2,
        "min_cv_words": 3,
        "pause_before_context_weight": 0.5,
        "pause_structure_weight": 0.34,
        "seconds_per_structuring_pause": 10.0,
    }
