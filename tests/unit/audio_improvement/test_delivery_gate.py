"""The binding delivery gate, the alignment check, the correlation and the latency probe."""

from pathlib import Path

import numpy as np
import pytest
from scipy.io import wavfile

from media_house.modules.audio_improvement.domain.provenance import StageRecord
from media_house.modules.audio_improvement.domain.values import ProcessingStage as Stage
from media_house.modules.audio_improvement.domain.values import StageStatus
from media_house.modules.audio_improvement.domain.verification import (
    Check,
    Verdict,
    alignment_check,
    decide_delivery,
)
from media_house.modules.audio_improvement.infrastructure import ffmpeg_stages
from media_house.modules.audio_improvement.infrastructure.alignment import (
    impulse_latency,
    lag_samples,
)
from media_house.modules.audio_improvement.infrastructure.ffmpeg_stages import FfmpegNoiseReducer
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import ProcessFailedError

PASSED = (Check("loudness_on_target", True, "ok"), Check("sample_aligned", True, "shift 0"))
DENOISED = (
    StageRecord(Stage.NOISE_REDUCTION, StageStatus.APPLIED, "noisy"),
    StageRecord(Stage.MASTERING, StageStatus.APPLIED, "gain"),
)
ONLY_MASTERED = (
    StageRecord(Stage.NOISE_REDUCTION, StageStatus.SKIPPED, "clean"),
    StageRecord(Stage.DE_ESSING, StageStatus.BYPASSED, "reverted"),
    StageRecord(Stage.MASTERING, StageStatus.APPLIED, "gain"),
)


# --- the gate ----------------------------------------------------------------------------------
def test_restoration_with_every_check_passed_is_accepted() -> None:
    decision = decide_delivery(PASSED, DENOISED)

    assert decision.verdict is Verdict.ACCEPTED and decision.accepted
    assert decision.reasons == ("applied noise_reduction",)


def test_a_failed_check_rejects_with_its_reason() -> None:
    failed = (*PASSED, Check("true_peak_below_ceiling", False, "-0.2 dBTP, ceiling -1.0"))

    decision = decide_delivery(failed, DENOISED)

    assert decision.verdict is Verdict.REJECTED and not decision.accepted
    assert decision.reasons == ("true_peak_below_ceiling: -0.2 dBTP, ceiling -1.0",)


def test_an_unknown_check_rejects() -> None:
    decision = decide_delivery((*PASSED, alignment_check(None, 48_000)), DENOISED)

    assert decision.verdict is Verdict.REJECTED
    assert decision.reasons == ("sample_aligned: not measurable (no signal to compare)",)


def test_clean_media_that_was_only_mastered_is_bypassed_with_the_reason() -> None:
    decision = decide_delivery(PASSED, ONLY_MASTERED)

    assert decision.verdict is Verdict.BYPASSED and not decision.accepted
    assert "already clean" in decision.reasons[0]


def test_a_rejection_wins_over_a_bypass() -> None:
    assert decide_delivery((Check("x", False, "bad"),), ONLY_MASTERED).verdict is Verdict.REJECTED


@pytest.mark.parametrize(
    ("lag", "passed"), [(0, True), (24, True), (-24, True), (25, False), (1200, False)]
)
def test_alignment_allows_filter_phase_but_not_latency(lag: int, passed: bool) -> None:
    assert alignment_check(lag, 48_000).passed is passed


# --- correlation -------------------------------------------------------------------------------
def noise(n: int = 48_000) -> np.ndarray:
    return np.random.default_rng(3).standard_normal(n)


@pytest.mark.parametrize("shift", [0, 7, 1200, -300])
def test_the_lag_of_a_shifted_copy_is_found_to_the_sample(shift: int) -> None:
    x = noise()
    y = np.roll(x, shift)

    assert lag_samples(x, y, 4_800) == shift


def test_silence_carries_no_alignment_evidence() -> None:
    assert lag_samples(np.zeros(1000), noise(1000), 100) is None


def impulses(n: int = 48_000) -> np.ndarray:
    x = np.zeros(n)
    x[[2_400, 6_240, 10_560, 14_880, 20_640]] = 0.5
    return x


def test_an_impulse_train_reveals_a_filter_delay() -> None:
    x = impulses()
    response = np.roll(x, 1200) * 0.03  # heavily attenuated, still one clear delay

    assert impulse_latency(x, response, 24_000) == 1200


def test_an_ambiguous_or_silent_response_is_inconclusive() -> None:
    x = impulses()
    smeared = np.roll(x, 1200) + np.roll(x, 2400)  # two equally strong delays

    assert impulse_latency(x, smeared, 24_000) is None
    assert impulse_latency(x, np.zeros_like(x), 24_000) is None
    assert impulse_latency(x, np.roll(x, -50), 24_000) is None  # output before input: not a delay


# --- the probe (FFmpeg behind a fake) ----------------------------------------------------------
class DelayingTool:
    """Stands in for FFmpeg: 'filters' by delaying the signal, or fails."""

    def __init__(self, delay: int | None, version: str = "test-1") -> None:
        self.delay = delay
        self.version = version
        self.graphs: list[str] = []

    def filter_audio(
        self, source: Path, destination: Path, graph: str, cancellation: CancellationToken
    ) -> None:
        self.graphs.append(graph)
        if self.delay is None:
            raise ProcessFailedError("ffmpeg", 1, "no such filter")
        rate, data = wavfile.read(source)
        out = np.concatenate([np.zeros(self.delay, data.dtype), data])[: len(data)]
        wavfile.write(destination, rate, out)


PARAMS = {"broadband": True, "strength": 0.5, "noise_floor_dbfs": -45.0}


@pytest.fixture(autouse=True)
def empty_cache() -> None:
    ffmpeg_stages._LATENCY.clear()


def test_the_probe_measures_and_caches_per_version_chain_and_rate(tmp_path: Path) -> None:
    tool = DelayingTool(1100)
    engine = FfmpegNoiseReducer(tool)  # type: ignore[arg-type]

    first = engine.latency(PARAMS, 48_000, tmp_path, CancellationToken())
    again = engine.latency(PARAMS, 48_000, tmp_path, CancellationToken())

    assert first == again == (1100, "probe")
    assert tool.graphs == ["afftdn=nr=18.0:nf=-45.0:tn=0"]  # the exact chain, probed once
    assert engine.graph(PARAMS, 48_000, first[0]).startswith("apad=pad_len=1100,afftdn=")
    tool.version = "test-2"
    engine.latency(PARAMS, 48_000, tmp_path, CancellationToken())
    assert len(tool.graphs) == 2  # another FFmpeg is measured again


def test_an_impossible_probe_falls_back_to_the_fixed_delay_and_says_so(tmp_path: Path) -> None:
    engine = FfmpegNoiseReducer(DelayingTool(None))  # type: ignore[arg-type]

    assert engine.latency(PARAMS, 44_100, tmp_path, CancellationToken()) == (1102, "fallback")
    assert ffmpeg_stages._LATENCY == {}  # a failure is not remembered as a measurement
