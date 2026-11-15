"""Production affordances follow saved evidence and retain the owner's final gate."""

from pathlib import Path

import pytest

from media_house.modules.control_center.application.production_guidance import describe_workflow
from media_house.modules.control_center.application.project_workspace import describe_project
from media_house.modules.production_project.application.contracts import (
    Criterion,
    GateReport,
    Project,
    ProjectSettings,
    RunMeasurements,
    Score,
)
from media_house.shared.errors import Ok
from tests.unit.production_project.fakes import FakeEvidence
from tests.unit.production_project.world import World, build_world

BRIEF = Path(__file__).resolve().parents[2] / "fixtures" / "brief_to_cut" / "lidl_brief.txt"


@pytest.fixture
def world() -> World:
    return build_world(FakeEvidence({}, {}))


def _create(world: World) -> Project:
    result = world.workflow.create_project(
        ProjectSettings("", "Market visit", "Lidl", "ranking", 2026, sponsored=False)
    )
    assert isinstance(result, Ok)
    return result.value


def _available(project: Project | None, key: str, gate: GateReport | None = None) -> bool:
    return next(
        action.available for action in describe_workflow(project, gate).actions if action.key == key
    )


def test_no_project_cannot_start_production_even_with_an_unassociated_successful_gate() -> None:
    guidance = describe_workflow(None)
    assert not any(guidance.stages)
    assert not _available(None, "generate_script")
    assert not _available(None, "ingest")
    assert not _available(None, "export_package", GateReport((), ()))
    assert guidance.instruction


def test_empty_project_explains_why_downstream_stages_are_unavailable(world: World) -> None:
    project = _create(world)
    guidance = describe_workflow(project)
    assert guidance.stages[0]
    assert not any(guidance.stages[1:])
    assert _available(project, "extract")
    for key in ("generate_script", "plan_material", "ingest", "metadata"):
        action = next(action for action in guidance.actions if action.key == key)
        assert not action.available
        assert action.reason


def test_saved_brief_unlocks_story_without_claiming_unperformed_risk_review(world: World) -> None:
    project = _create(world)
    result = world.workflow.extract_brief(project.project_id, "A quiet visit to a local market.")
    assert isinstance(result, Ok)
    saved = result.value.project
    assert saved.brief is not None and not saved.risks
    assert describe_workflow(saved).stages[2]
    assert _available(saved, "brainstorm")
    assert _available(saved, "risk_run")
    assert not _available(saved, "plan_material")
    gate = world.workflow.check_gate(project.project_id)
    assert isinstance(gate, Ok)
    review = next(m for m in describe_project(saved, gate.value).milestones if m.step == 1)
    assert review.state not in {"ready", "completed"}


def test_ingestion_waits_for_the_real_material_plan(world: World) -> None:
    project = _create(world)
    extracted = world.workflow.extract_brief(project.project_id, BRIEF.read_text(encoding="utf-8"))
    assert isinstance(extracted, Ok)
    assert not _available(extracted.value.project, "ingest")
    scripted = world.workflow.generate_script(project.project_id, use_model=False)
    assert isinstance(scripted, Ok)
    assert _available(scripted.value, "plan_material")
    assert not _available(scripted.value, "ingest")
    planned = world.workflow.plan_material(project.project_id)
    assert isinstance(planned, Ok) and planned.value.requirements
    assert _available(planned.value, "ingest")


def test_export_requires_a_successful_explicit_gate_not_just_an_existing_script(
    world: World,
) -> None:
    project = _create(world)
    gate = world.workflow.check_gate(project.project_id)
    assert isinstance(gate, Ok) and gate.value.blocking
    assert not _available(project, "export_package")
    assert not _available(project, "export_package", gate.value)
    assert _available(project, "export_package", GateReport((), ()))


@pytest.mark.parametrize(
    ("runs", "can_choose"),
    [
        ((("minimal", "full", True), ("normal", "full", True)), False),
        (
            (("minimal", "full", True), ("normal", "full", True), ("detailed", "full", False)),
            False,
        ),
        (
            (("minimal", "full", True), ("normal", "excerpt", True), ("detailed", "full", True)),
            False,
        ),
        (
            (("minimal", "full", True), ("normal", "full", True), ("detailed", "full", True)),
            True,
        ),
    ],
)
def test_context_choice_requires_complete_comparable_ratings(
    world: World, runs: tuple[tuple[str, str, bool], ...], *, can_choose: bool
) -> None:
    project = _create(world)
    for level, scope, complete in runs:
        ratings = (
            tuple(Score(criterion, 4.0, "manual") for criterion in Criterion)
            if complete
            else (Score(Criterion.HOOK, 4.0, "manual"),)
        )
        result = world.workflow.record_evaluation(
            project.project_id, level, scope, RunMeasurements(), manual=ratings
        )
        assert isinstance(result, Ok)
        project = result.value
    assert _available(project, "choose_context") is can_choose
    chosen = world.workflow.choose_context(project.project_id)
    assert isinstance(chosen, Ok) is can_choose
