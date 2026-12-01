"""Which audio the delivered dialogue plays: the selection, its lineage, and its way to the mix."""

from typing import Any

import pytest

from media_house.modules.audio_improvement.application.contracts import (
    Check,
    DeliveryDecision,
    ImprovementResult,
    ProcessingProvenance,
    ProcessingStage,
    StageRecord,
    StageStatus,
    Verdict,
    resolve_profile,
)
from media_house.modules.audio_mix_engine.application.contracts import (
    DialogueSource,
    RenderMixCommand,
)
from media_house.modules.media_pipeline.application.executors import StageSettings
from media_house.modules.media_pipeline.application.tasks import TaskJob, TaskResult
from media_house.modules.media_pipeline.domain.graph import PipelineGraph
from media_house.modules.media_pipeline.domain.plan import link_project, member_stages, plan_asset
from media_house.modules.media_pipeline.domain.values import TaskId, TaskKind, TaskStatus
from media_house.shared.concurrency import JobContext
from media_house.shared.errors import Ok
from tests.support.asset_dto import make_asset
from tests.support.improvement_fakes import measurements
from tests.unit.media_pipeline.test_audio_mix_task import built_result, done
from tests.unit.media_pipeline.test_executors import ASSET, Recorder, executors, inspection, job

K = TaskKind
ALIGNED = (
    Check("loudness_on_target", True, "-14.0 LUFS"),
    Check("timing_preserved", True, "10.0000 s -> 10.0000 s"),
    Check("sample_aligned", True, "shift 0 samples (limit ±24)"),
)
ACCEPTED = DeliveryDecision(Verdict.ACCEPTED, ("applied noise_reduction",))
REJECTED = DeliveryDecision(Verdict.REJECTED, ("true_peak_below_ceiling: -0.2 dBTP",))


def improvement(
    checks: tuple[Check, ...] = ALIGNED,
    delivery: DeliveryDecision = ACCEPTED,
    *,
    pad: float = 0.0,
    rate: int = 48_000,
) -> ImprovementResult:
    provenance = ProcessingProvenance(
        profile="youtube",
        processing_version=2,
        sample_rate=rate,
        channels=2,
        stages=(
            StageRecord(
                ProcessingStage.NOISE_REDUCTION,
                StageStatus.APPLIED,
                "noisy",
                "ffmpeg-afftdn",
                "9+r2",
                {"strength": 0.5, "latency_samples": 1200.0, "latency_source": "probe"},
            ),
        ),
        output_integrated_lufs=-14.0,
        output_true_peak_dbtp=-1.5,
        leading_pad_seconds=pad,
    )
    return ImprovementResult(
        make_asset(ASSET),
        make_asset("enh"),
        resolve_profile(),
        provenance,
        measurements(),
        measurements(),
        checks,
        (),
        delivery,
        created=True,
    )


def improve(result: ImprovementResult, setting: str = "auto") -> TaskResult:
    owner = Recorder(Ok(result))
    return executors(StageSettings(dialogue_source=setting), audio_improver=owner).improve_audio(
        job(K.AUDIO_IMPROVEMENT, (K.INSPECT, inspection(audios=1)))
    )


# --- the selection ------------------------------------------------------------------------------
def test_auto_selects_an_accepted_aligned_enhancement_with_its_full_lineage() -> None:
    task = improve(improvement())

    assert task.status is TaskStatus.SUCCEEDED
    assert task.payload == DialogueSource(ASSET, "enh", task.facts["dialogue_reason"])  # type: ignore[arg-type]
    assert task.facts["dialogue_source"] == "enhanced"
    assert task.facts["dialogue_asset_id"] == "enh"
    assert task.facts["parent_asset_id"] == ASSET
    assert task.facts["stream_map"] == "0:a:0 -> 0:a:0"
    assert task.facts["timestamp_offset_seconds"] == 0.0
    assert task.facts["latency_correction"] == {"samples": 1200.0, "source": "probe"}
    assert task.facts["delivery_verdict"] == "accepted"


def test_auto_falls_back_to_the_original_when_the_checks_rejected_it() -> None:
    task = improve(improvement(delivery=REJECTED))

    assert task.payload is None
    assert task.facts["dialogue_source"] == "original"
    assert task.facts["dialogue_asset_id"] == ASSET
    assert "rejected" in str(task.facts["dialogue_reason"])
    assert task.facts["improved_asset_id"] == "enh"  # still recorded as a derived asset


def test_clean_media_bypassed_by_the_gate_keeps_the_original() -> None:
    bypassed = DeliveryDecision(Verdict.BYPASSED, ("source already clean",))

    assert improve(improvement(delivery=bypassed)).payload is None


def test_enhanced_is_honoured_despite_a_rejection_but_warns() -> None:
    task = improve(improvement(delivery=REJECTED), "enhanced")

    assert isinstance(task.payload, DialogueSource) and task.payload.asset_id == "enh"
    assert any("although rejected" in w for w in task.warnings)


@pytest.mark.parametrize(
    "unproven",
    [
        {"checks": (*ALIGNED[:2], Check("sample_aligned", False, "shift 1200 samples"))},
        {"checks": (*ALIGNED[:2], Check("sample_aligned", False, "not measurable"))},
        {"checks": ALIGNED[:2]},  # never checked
        {"checks": (ALIGNED[0], Check("timing_preserved", False, "10 s -> 10.2 s"), ALIGNED[2])},
        {"pad": 0.5},  # a pad the inspection (stream at 0.0 s) does not confirm
        {"rate": 44_100},  # the inspection says 48 kHz
    ],
)
def test_an_enhancement_not_proven_sample_aligned_is_refused_even_when_asked_for(
    unproven: dict[str, Any],
) -> None:
    for setting in ("auto", "enhanced"):
        task = improve(improvement(**unproven), setting)

        assert task.payload is None
        assert task.facts["dialogue_source"] == "original"
        assert "not proven sample-aligned" in str(task.facts["dialogue_reason"])
    assert any("not proven sample-aligned" in w for w in task.warnings)  # asked for: warned


def _late_inspection(start: float) -> TaskResult:
    from media_house.modules.media_inspection.application.contracts import InspectionResult
    from tests.support.inspection_fakes import audio, inspect, observed, video

    media = observed(videos=(video(),), audios=(audio(start_time=start),))
    return TaskResult(
        TaskStatus.SUCCEEDED, payload=InspectionResult(inspect(media), make_asset("i"), True)
    )


def test_a_pad_that_is_the_inspected_stream_offset_is_aligned_and_reaches_the_mix() -> None:
    # A07: the enhancement starts at the container's origin (the stream's 0.5 s offset as
    # silence); the mix cuts the original from its stream's first sample and the enhancement from
    # its own, so both address the same sound and the enhancement may be heard
    owner = Recorder(Ok(improvement(pad=0.5)))
    task = executors(StageSettings(), audio_improver=owner).improve_audio(
        job(K.AUDIO_IMPROVEMENT, (K.INSPECT, _late_inspection(0.5)))
    )

    assert isinstance(task.payload, DialogueSource), task.facts["dialogue_reason"]
    assert task.payload.leading_pad_seconds == 0.5
    assert task.facts["timestamp_offset_seconds"] == 0.5


@pytest.mark.parametrize("inspected", [None, 0.25])
def test_a_pad_the_inspection_does_not_confirm_is_still_refused(inspected: float | None) -> None:
    upstream = () if inspected is None else ((K.INSPECT, _late_inspection(inspected)),)
    owner = Recorder(Ok(improvement(pad=0.5)))

    task = executors(StageSettings(), audio_improver=owner).improve_audio(
        job(K.AUDIO_IMPROVEMENT, *upstream)
    )

    assert task.payload is None
    assert "timestamp offset 0.5000 s" in str(task.facts["dialogue_reason"])


def test_original_never_plays_the_enhancement() -> None:
    task = improve(improvement(), "original")

    assert task.payload is None and task.facts["dialogue_source"] == "original"


def test_an_unknown_setting_fails_before_any_work() -> None:
    owner = Recorder(Ok(improvement()))

    task = executors(StageSettings(dialogue_source="loudest"), audio_improver=owner).improve_audio(
        job(K.AUDIO_IMPROVEMENT)
    )

    assert task.status is TaskStatus.FAILED and "dialogue_source" in task.detail
    assert owner.commands == []


# --- to the mix ---------------------------------------------------------------------------------
def test_the_mix_is_handed_every_recordings_selected_dialogue() -> None:
    owner = Recorder(Ok(done()))
    anchor = DialogueSource(ASSET, "enh", "auto")
    member = DialogueSource("b", "enh-b", "auto")
    upstream = {
        TaskId(ASSET, K.TIMELINE_BUILD): built_result(),
        TaskId(ASSET, K.AUDIO_IMPROVEMENT): TaskResult(TaskStatus.SUCCEEDED, payload=anchor),
        TaskId("b", K.AUDIO_IMPROVEMENT): TaskResult(TaskStatus.REUSED, payload=member),
        TaskId("c", K.AUDIO_IMPROVEMENT): TaskResult(TaskStatus.SUCCEEDED),  # original kept
    }
    settings = StageSettings(project_assets=(ASSET, "b", "c"))

    task = executors(settings, audio_mixer=owner).audio_mix(
        TaskJob(TaskId(ASSET, K.AUDIO_MIX), upstream, JobContext.detached())
    )

    [command] = owner.commands
    assert isinstance(command, RenderMixCommand)
    assert command.dialogue_sources == (anchor, member)
    assert task.facts["dialogue_sources"] == [
        {"original_asset_id": ASSET, "asset_id": "enh"},
        {"original_asset_id": "b", "asset_id": "enh-b"},
    ]


def test_without_improvement_the_mix_plays_the_original() -> None:
    owner = Recorder(Ok(done()))

    executors(audio_mixer=owner).audio_mix(job(K.AUDIO_MIX, (K.TIMELINE_BUILD, built_result())))

    assert owner.commands[0].dialogue_sources == ()


def test_the_mix_waits_for_the_improvement_of_every_recording() -> None:
    asked = frozenset({K.AUDIO_MIX, K.AUDIO_IMPROVEMENT})
    anchor = plan_asset(ASSET, has_video=True, has_audio=True, requested=asked)
    member = plan_asset("b", has_video=True, has_audio=True, requested=member_stages(anchor))

    alone = {s.id: s for s in anchor.specs}[TaskId(ASSET, K.AUDIO_MIX)]
    linked = PipelineGraph(link_project([anchor, member]))

    assert TaskId(ASSET, K.AUDIO_IMPROVEMENT) in alone.wants
    mix_wants = linked[TaskId(ASSET, K.AUDIO_MIX)].wants
    assert {TaskId(ASSET, K.AUDIO_IMPROVEMENT), TaskId("b", K.AUDIO_IMPROVEMENT)} <= mix_wants
    analysis = plan_asset(ASSET, has_video=True, has_audio=True, requested={K.AUDIO_ANALYSIS})
    assert all(TaskId(ASSET, K.AUDIO_IMPROVEMENT) not in s.upstream for s in analysis.specs)


def test_a_recording_without_improvement_asked_has_no_improvement_to_wait_for() -> None:
    plan = plan_asset(ASSET, has_video=True, has_audio=True, requested={K.AUDIO_MIX})

    assert K.AUDIO_IMPROVEMENT not in {s.id.kind for s in plan.specs}


def test_settings_default_to_auto() -> None:
    assert StageSettings().dialogue_source == "auto"
