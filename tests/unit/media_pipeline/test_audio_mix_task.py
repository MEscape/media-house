"""The audio mix task: its place in the graph, what the engine is handed, how it ends."""

from dataclasses import replace
from types import SimpleNamespace
from typing import Any

from media_house.modules.audio_mix_engine.application.contracts import (
    DialogueSource,
    JobState,
    NothingToMix,
    RenderMixCommand,
    Severity,
)
from media_house.modules.media_pipeline.application.executors import (
    StageSettings,
    mix_quiet_regions,
)
from media_house.modules.media_pipeline.application.run_pipeline import (
    DEFAULT_STAGES,
    LAYER5_STAGES,
)
from media_house.modules.media_pipeline.application.tasks import TaskJob, TaskResult
from media_house.modules.media_pipeline.domain.plan import plan_asset
from media_house.modules.media_pipeline.domain.values import TaskId, TaskKind, TaskStatus
from media_house.shared.concurrency import JobContext
from media_house.shared.errors import Err, Ok, ValidationError
from tests.support import analysis_fakes as af
from tests.support.asset_dto import make_asset
from tests.unit.media_pipeline.test_executors import Recorder, executors, job
from tests.unit.timeline_builder import fixtures as bf

K = TaskKind


def built_result() -> TaskResult:
    return TaskResult(TaskStatus.SUCCEEDED, payload=bf.built())


def done(
    state: JobState = JobState.COMPLETED, *, reused: bool = False, issues: tuple[Any, ...] = ()
) -> Any:
    measurement = SimpleNamespace(integrated_lufs=-14.1, true_peak_dbtp=-1.6)
    stems = (SimpleNamespace(reused=reused), SimpleNamespace(reused=reused))
    result = SimpleNamespace(
        state=state, profile="talking_head", delivery="youtube", master_trim_db=1.5, stems=stems,
        mix=SimpleNamespace(asset_id="mix-1", reused=reused, measurement=measurement),
        issues=issues, errors=("backend broke",) if state is JobState.FAILED else (),
        reused_stems=2 if reused else 0,
    )  # fmt: skip
    return SimpleNamespace(
        result=result, spec_asset=make_asset("spec-1"), result_asset=make_asset("res-1")
    )


def issue(severity: Severity, text: str) -> Any:
    return SimpleNamespace(severity=severity, message=text)


def test_the_task_is_opt_in_in_no_group_and_independent_of_resolve() -> None:
    plan = plan_asset("a", has_video=True, has_audio=True, requested=frozenset({K.AUDIO_MIX}))
    spec = next(s for s in plan.specs if s.id.kind is K.AUDIO_MIX)

    assert K.AUDIO_MIX not in DEFAULT_STAGES and K.AUDIO_MIX not in LAYER5_STAGES
    assert spec.needs == {TaskId("a", K.TIMELINE_BUILD)}
    assert K.RESOLVE_EXECUTE not in plan.implied and K.TIMELINE_BUILD in plan.implied


def test_only_the_delivery_and_resolve_wait_for_the_mix() -> None:
    plan = plan_asset("a", has_video=True, has_audio=True, requested=set(K))

    waiting = {s.id.kind for s in plan.specs if TaskId("a", K.AUDIO_MIX) in s.upstream}
    # the delivery puts the mix under the picture; Resolve plays each clip at the mix's level
    assert waiting == {K.DELIVER, K.RESOLVE_EXECUTE}


def test_the_engine_is_handed_the_built_timeline_and_the_runs_choices() -> None:
    owner = Recorder(Ok(done()))

    executors(
        StageSettings(mix_profile="tutorial", mix_delivery="shorts"), audio_mixer=owner
    ).audio_mix(job(K.AUDIO_MIX, (K.TIMELINE_BUILD, built_result())))

    [command] = owner.commands
    assert isinstance(command, RenderMixCommand) and command.timeline is not None
    assert (command.config.profile, command.config.delivery) == ("tutorial", "shorts")


def test_a_finished_mix_is_a_success_with_its_measurements() -> None:
    out = executors(audio_mixer=Recorder(Ok(done()))).audio_mix(
        job(K.AUDIO_MIX, (K.TIMELINE_BUILD, built_result()))
    )

    assert out.status is TaskStatus.SUCCEEDED
    assert out.facts["mix_asset_id"] == "mix-1" and out.facts["integrated_lufs"] == -14.1
    assert (out.facts["stems"], out.facts["delivery"], out.facts["result_asset_id"]) == (
        2,
        "youtube",
        "res-1",
    )


def test_the_mix_is_handed_on_for_the_levels_resolve_plays_the_clips_at() -> None:
    finished = done()

    out = executors(audio_mixer=Recorder(Ok(finished))).audio_mix(
        job(K.AUDIO_MIX, (K.TIMELINE_BUILD, built_result()))
    )

    assert out.payload is finished


def test_an_unchanged_mix_is_reused() -> None:
    out = executors(audio_mixer=Recorder(Ok(done(reused=True)))).audio_mix(
        job(K.AUDIO_MIX, (K.TIMELINE_BUILD, built_result()))
    )

    assert out.status is TaskStatus.REUSED and out.facts["stems_reused"] == 2


def test_errors_against_the_delivery_make_it_partial_and_are_listed() -> None:
    bad = (issue(Severity.ERROR, "loudness out of range"), issue(Severity.WARNING, "music is loud"))

    out = executors(audio_mixer=Recorder(Ok(done(JobState.PARTIAL, issues=bad)))).audio_mix(
        job(K.AUDIO_MIX, (K.TIMELINE_BUILD, built_result()))
    )

    assert out.status is TaskStatus.PARTIAL
    assert out.facts["errors"] == 1 and out.facts["warnings"] == 1
    assert out.warnings == ("loudness out of range", "music is loud")


def test_a_failed_render_is_a_failure_with_the_reason() -> None:
    out = executors(audio_mixer=Recorder(Ok(done(JobState.FAILED)))).audio_mix(
        job(K.AUDIO_MIX, (K.TIMELINE_BUILD, built_result()))
    )

    assert out.status is TaskStatus.FAILED and "backend broke" in out.detail


def test_a_timeline_with_no_sound_is_unavailable_not_a_failure() -> None:
    out = executors(audio_mixer=Recorder(Err(NothingToMix()))).audio_mix(
        job(K.AUDIO_MIX, (K.TIMELINE_BUILD, built_result()))
    )

    assert out.status is TaskStatus.SKIPPED_UNAVAILABLE


def test_any_other_error_is_a_failure() -> None:
    out = executors(audio_mixer=Recorder(Err(ValidationError("no")))).audio_mix(
        job(K.AUDIO_MIX, (K.TIMELINE_BUILD, built_result()))
    )

    assert out.status is TaskStatus.FAILED


def test_without_a_built_timeline_the_engine_is_never_asked() -> None:
    owner = Recorder(Ok(done()))

    out = executors(audio_mixer=owner).audio_mix(job(K.AUDIO_MIX))

    assert out.status is TaskStatus.FAILED and owner.commands == []


# --- the delivery: the rendered picture with the final mix --------------------------------------
def _deliver_job(picture: str | None, mix: str | None) -> Any:
    upstream = []
    if picture is not None:
        upstream.append(
            (
                K.RESOLVE_EXECUTE,
                TaskResult(TaskStatus.PARTIAL, "", facts={"render_asset_id": picture}),
            )
        )
    if mix is not None:
        upstream.append(
            (K.AUDIO_MIX, TaskResult(TaskStatus.SUCCEEDED, "", facts={"mix_asset_id": mix}))
        )
    return job(K.DELIVER, *upstream)


def _attached(*, created: bool = True) -> Any:
    measurement = SimpleNamespace(integrated_lufs=-14.0, true_peak_dbtp=-1.4, loudness_range_lu=2.1)
    return SimpleNamespace(asset=make_asset("delivery"), measurement=measurement, created=created)


def test_the_delivery_puts_the_mix_under_the_rendered_picture() -> None:
    owner = Recorder(Ok(_attached()))

    out = executors(mix_attacher=owner).deliver(_deliver_job("pic", "mix"))

    assert out.status is TaskStatus.SUCCEEDED
    assert (owner.commands[0].picture_asset_id, owner.commands[0].mix_asset_id) == ("pic", "mix")
    assert out.facts["delivery_asset_id"] == "delivery" and out.facts["integrated_lufs"] == -14.0


def test_without_a_rendered_picture_or_a_mix_the_delivery_is_unavailable_not_failed() -> None:
    owner = Recorder(Ok(_attached()))

    no_picture = executors(mix_attacher=owner).deliver(_deliver_job(None, "mix"))
    no_mix = executors(mix_attacher=owner).deliver(_deliver_job("pic", None))

    assert (
        no_picture.status is TaskStatus.SKIPPED_UNAVAILABLE
        and "--resolve-render" in no_picture.detail
    )
    assert no_mix.status is TaskStatus.SKIPPED_UNAVAILABLE and owner.commands == []


def test_a_mix_that_cannot_be_attached_fails_with_the_reason() -> None:
    out = executors(mix_attacher=Recorder(Err(ValidationError("drift")))).deliver(
        _deliver_job("pic", "mix")
    )

    assert out.status is TaskStatus.FAILED


def test_a_new_delivery_archives_the_earlier_attempts_of_the_same_format() -> None:
    # owner 2026-11-11: every attempt left a render behind; only the final one should stay
    from media_house.modules.media_library.application.contracts import AssetStatus

    def asset(id_: str, width: int = 1080) -> SimpleNamespace:
        made = SimpleNamespace(operation="resolve_render")
        return SimpleNamespace(
            id=id_, width=width, height=1920, derivation=made, status=AssetStatus.ACTIVE
        )

    class Library:
        archived: list[str] = []

        def get(self, asset_id: str) -> Ok[SimpleNamespace]:
            return Ok(asset(asset_id))

        def list_derived(self, asset_id: str) -> list[SimpleNamespace]:
            if asset_id == "a":  # the video: this render, an older one, one of another format
                return [asset("pic"), asset("old"), asset("wide", width=1920)]
            return [SimpleNamespace(id="old-delivery")] if asset_id == "old" else []

        def archive(self, asset_id: str) -> Ok[None]:
            self.archived.append(asset_id)
            return Ok(None)

    library = Library()
    out = executors(mix_attacher=Recorder(Ok(_attached())), library=library).deliver(
        _deliver_job("pic", "mix")
    )

    assert out.status is TaskStatus.SUCCEEDED and out.facts["pruned"] == 2
    assert library.archived == ["old-delivery", "old"]


# --- room tone: confirmed-silent regions of the stored analysis --------------------------------
def _analysis(source: str, offset: float = 0.0) -> Any:
    words = [("one", 0.5, 1.0), ("two", 2.0, 2.5)]
    tl = af.timeline([words], duration=4.0 + offset, offset=offset)
    return replace(tl, metadata=replace(tl.metadata, source_asset_id=source))


def _mix_job(asset: str, *upstream: tuple[K, TaskResult]) -> TaskJob:
    return TaskJob(
        TaskId(asset, K.AUDIO_MIX),
        {TaskId(asset, k): r for k, r in upstream},
        JobContext.detached(),
    )


def test_the_mix_waits_for_the_analysis_it_takes_room_tone_facts_from() -> None:
    plan = plan_asset("a", has_video=True, has_audio=True, requested=set(K))
    spec = next(s for s in plan.specs if s.id.kind is K.AUDIO_MIX)

    assert TaskId("a", K.AUDIO_ANALYSIS) in spec.wants


def test_the_engine_gets_the_confirmed_silences_of_the_recording_it_plays() -> None:
    owner = Recorder(Ok(done()))
    analysed = TaskResult(TaskStatus.REUSED, payload=_analysis("rec1"))

    executors(audio_mixer=owner).audio_mix(
        _mix_job("rec1", (K.TIMELINE_BUILD, built_result()), (K.AUDIO_ANALYSIS, analysed))
    )

    [command] = owner.commands
    quiet = dict(command.config.quiet_regions)
    assert set(quiet) == {"rec1"}
    assert [round(r.end_seconds - r.start_seconds, 2) for r in quiet["rec1"]] == [0.4, 0.9, 1.4]
    assert all(r.level_db == -90.0 for r in quiet["rec1"])


def test_without_an_analysis_room_tone_stays_unknown() -> None:
    owner = Recorder(Ok(done()))

    executors(audio_mixer=owner).audio_mix(_mix_job("rec1", (K.TIMELINE_BUILD, built_result())))

    assert owner.commands[0].config.quiet_regions is None


def test_quiet_regions_keep_the_media_clock_of_the_source_ranges() -> None:
    # the analysis already added the audio stream's offset; it is not applied twice
    built = bf.built()
    plain = mix_quiet_regions(built, {"rec1": _analysis("rec1")})
    shifted = mix_quiet_regions(built, {"rec1": _analysis("rec1", offset=0.25)})

    assert plain is not None and shifted is not None
    gaps = [
        (a.start_seconds, b.start_seconds) for a, b in zip(plain[0][1], shifted[0][1], strict=True)
    ]
    assert all(abs(after - before - 0.25) < 1e-9 for before, after in gaps)


def test_no_floor_is_claimed_for_a_file_the_analysis_did_not_hear() -> None:
    built = bf.built()
    analysis = {"rec1": _analysis("rec1")}

    # an analysis of some other recording is not this file's
    assert mix_quiet_regions(built, {"rec1": _analysis("other")}) is None
    # a source that is not the recording itself (a render of it) gets nothing
    assert "cap-file" not in dict(mix_quiet_regions(built, analysis) or ())


def test_an_enhanced_dialogue_keeps_the_recordings_silent_regions() -> None:
    # the enhancement is sample-aligned with the recording: its silences are where the
    # recording's are, and the engine measures the enhancement's own floor inside them
    owner = Recorder(Ok(done()))
    analysed = TaskResult(TaskStatus.REUSED, payload=_analysis("rec1"))
    enhanced = TaskResult(TaskStatus.SUCCEEDED, payload=DialogueSource("rec1", "enh", "auto"))

    executors(audio_mixer=owner).audio_mix(
        _mix_job(
            "rec1",
            (K.TIMELINE_BUILD, built_result()),
            (K.AUDIO_ANALYSIS, analysed),
            (K.AUDIO_IMPROVEMENT, enhanced),
        )
    )

    [command] = owner.commands
    assert set(dict(command.config.quiet_regions)) == {"rec1"}
    assert command.dialogue_sources == (DialogueSource("rec1", "enh", "auto"),)


# --- where each file's audio starts: the inspection's, reused ---------------------------------
class Inspections:
    def __init__(self, starts: dict[str, tuple[float, float | None]]) -> None:
        self.starts = starts
        self.asked: list[str] = []

    def find(self, asset_id: str, config: object = None) -> Any:
        from media_house.modules.media_inspection.application.contracts import InspectionResult
        from tests.support.inspection_fakes import audio, inspect, observed, video

        self.asked.append(asset_id)
        if asset_id not in self.starts:
            return None
        origin, start = self.starts[asset_id]
        media = observed(videos=(video(),), audios=(audio(start_time=start),))
        media = replace(media, container=replace(media.container, start_time=origin))
        return InspectionResult(inspect(media), make_asset("insp"), created=False)


def test_the_engine_gets_each_sources_inspected_audio_offset() -> None:
    owner = Recorder(Ok(done()))
    found = Inspections({"rec1": (0.1, 0.6), "song1": (0.0, None)})

    executors(audio_mixer=owner, inspector=found).audio_mix(
        _mix_job("rec1", (K.TIMELINE_BUILD, built_result()))
    )

    [command] = owner.commands
    # rec1's stream starts 0.5 s after its container's origin; song1's start is not known (the
    # engine probes it) and a source with no stored inspection is left to the engine too
    assert dict(command.config.audio_offsets) == {"rec1": 0.5}
    assert "rec1" in found.asked and "song1" in found.asked
