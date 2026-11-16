"""The binding delivery gate and the measured afftdn latency, on real FFmpeg and a real library."""

from pathlib import Path

import pytest

from media_house.modules.audio_improvement.application.contracts import Verdict
from media_house.modules.audio_improvement.application.ports import EngineIdentity
from media_house.modules.audio_improvement.domain.values import ProcessingStage as Stage
from media_house.modules.audio_improvement.infrastructure import ffmpeg_stages
from media_house.modules.audio_improvement.infrastructure.ffmpeg_stages import FfmpegNoiseReducer
from media_house.shared.concurrency import CancellationToken
from tests.integration.audio_improvement.conftest import Env
from tests.support.improvement_fakes import save, voice, with_noise

pytestmark = pytest.mark.integration

NOISE = {"broadband": True, "strength": 0.6, "noise_floor_dbfs": -40.0}


class FixedAligner:
    """Reports a fixed shift, or ``None`` (nothing measurable)."""

    identity = EngineIdentity("fixed-aligner", "1")

    def __init__(self, lag: int | None) -> None:
        self._lag = lag

    def lag(self, reference: Path, candidate: Path, cancellation: CancellationToken) -> int | None:
        return self._lag


def import_voice(env: Env, name: str, noisy: bool = True) -> str:
    x = with_noise(voice(), -40.0) if noisy else voice()
    return env.import_media(save(env.tmp / name, x))


def test_restored_speech_that_passes_every_check_is_accepted(env: Env) -> None:
    result = env.improve(import_voice(env, "noisy.wav"))

    assert result.delivery.verdict is Verdict.ACCEPTED
    assert "applied noise_reduction" in result.delivery.reasons
    aligned = next(c for c in result.checks if c.name == "sample_aligned")
    assert aligned.passed, aligned.detail
    stored = env.library.get(result.asset.id)
    assert stored.value.metadata["delivery"]["verdict"] == "accepted"  # type: ignore[union-attr,index,call-overload]


def test_the_latency_is_measured_and_recorded_in_the_provenance(env: Env) -> None:
    result = env.improve(import_voice(env, "noisy.wav"))

    record = result.provenance.record(Stage.NOISE_REDUCTION)
    assert record is not None
    assert record.parameters["latency_source"] == "probe"
    assert record.parameters["latency_samples"] == 1200  # 25 ms at 48 kHz on this FFmpeg


def test_clean_speech_is_bypassed_and_says_why(env: Env) -> None:
    result = env.improve(import_voice(env, "clean.wav", noisy=False))

    assert result.delivery.verdict is Verdict.BYPASSED
    assert "already clean" in result.delivery.reasons[0]


def test_an_unknown_alignment_blocks_delivery_but_keeps_the_derived_asset(env: Env) -> None:
    env.use_case = env.build(aligner=FixedAligner(None))
    source_id = import_voice(env, "noisy.wav")

    result = env.improve(source_id)
    again = env.improve(source_id)  # served from the library: the verdict is stored

    assert result.delivery.verdict is Verdict.REJECTED
    assert any(r.startswith("sample_aligned: not measurable") for r in result.delivery.reasons)
    assert not again.created and again.delivery == result.delivery
    assert [a.id for a in env.library.list_derived(source_id)] == [result.asset.id]


def test_a_shifted_result_is_rejected(env: Env) -> None:
    env.use_case = env.build(aligner=FixedAligner(1200))

    result = env.improve(import_voice(env, "noisy.wav"))

    assert result.delivery.verdict is Verdict.REJECTED
    assert not next(c for c in result.checks if c.name == "sample_aligned").passed


def test_a_failed_loudness_check_is_binding(env: Env) -> None:
    quiet = env.import_media(save(env.tmp / "quiet.wav", with_noise(voice(amplitude=0.01), -60)))

    result = env.improve(quiet)

    assert result.delivery.verdict is Verdict.REJECTED
    assert any(r.startswith("loudness_on_target") for r in result.delivery.reasons)


@pytest.mark.parametrize(("rate", "expected"), [(48_000, 1200), (44_100, 1102), (16_000, 400)])
def test_the_probe_measures_the_installed_afftdn(
    env: Env, tmp_path: Path, rate: int, expected: int
) -> None:
    ffmpeg_stages._LATENCY.clear()

    delay, how = FfmpegNoiseReducer(env.tool).latency(NOISE, rate, tmp_path, CancellationToken())

    assert (delay, how) == (expected, "probe")
    assert not list(tmp_path.glob("latency_probe_*"))  # probe files are cleaned up
