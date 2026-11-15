"""Project navigation is derived from saved production evidence, without changing that evidence."""

from dataclasses import replace

import pytest

from media_house.modules.control_center.application.project_workspace import (
    ProjectWorkspace,
    describe_project,
)
from media_house.modules.production_project.application.contracts import (
    Artifact,
    GateReport,
    ProductionWorkflow,
    Project,
    ProjectSettings,
    RiskAction,
    SlotStatus,
    parse_script,
)
from media_house.modules.production_project.domain.compliance import TimelineFacts
from media_house.shared.errors import Err, NotFoundError, Ok, ValidationError
from tests.unit.production_project.fakes import FakeEvidence
from tests.unit.production_project.world import World, build_world


@pytest.fixture
def world() -> World:
    return build_world(FakeEvidence({}, {}))


def _settings(title: str = "Market visit") -> ProjectSettings:
    return ProjectSettings("", title, "Acme", "generic", 2026, sponsored=False)


def _scripted(world: World) -> Project:
    created = world.workflow.create_project(_settings())
    assert isinstance(created, Ok)
    project_id = created.value.project_id
    extracted = world.workflow.extract_brief(
        project_id, "Wir besuchen einen Wochenmarkt und stellen drei lokale Produkte vor."
    )
    assert isinstance(extracted, Ok)
    scripted = world.workflow.generate_script(project_id, use_model=False)
    assert isinstance(scripted, Ok)
    return scripted.value


def _prepared(world: World) -> Project:
    scripted = _scripted(world)
    planned = world.workflow.plan_material(scripted.project_id)
    assert isinstance(planned, Ok)
    metadata = world.workflow.build_metadata(scripted.project_id)
    assert isinstance(metadata, Ok)
    project = metadata.value
    assert project.requirements
    assert project.metadata is not None
    return replace(
        project,
        requirements=tuple(replace(r, status=SlotStatus.FILLED) for r in project.requirements),
        timeline=TimelineFacts(30.0, (), ("hard_cut",), 0, (), ()),
        timeline_anchor="source-recording",
        dirty=(),
    )


def test_creation_and_overview_read_the_real_project_store(world: World) -> None:
    workspace = ProjectWorkspace(world.workflow)
    created = workspace.create(_settings())
    assert isinstance(created, Ok)
    saved = world.workflow.open_project(created.value.project_id)
    assert isinstance(saved, Ok)
    assert saved.value == created.value
    assert saved.value is not created.value
    assert saved.value.settings.slug == "market-visit"
    assert [row.project_id for row in workspace.projects()] == [created.value.project_id]

    overview = workspace.overview(created.value.project_id)
    assert isinstance(overview, Ok)
    assert overview.value.title == "Market visit"
    assert overview.value.client == "Acme"
    assert overview.value.next_step == 0
    assert overview.value.scenes == 0
    assert all(milestone.state != "ready" for milestone in overview.value.milestones)
    unchanged = world.workflow.open_project(created.value.project_id)
    assert isinstance(unchanged, Ok)
    assert unchanged.value == saved.value


def test_invalid_creation_does_not_add_a_project(world: World) -> None:
    workspace = ProjectWorkspace(world.workflow)
    result = workspace.create(_settings("   "))
    assert isinstance(result, Err)
    assert isinstance(result.error, ValidationError)
    assert result.error.user_message
    assert workspace.projects() == []


def test_a_deleted_project_returns_a_recoverable_not_found_result(world: World) -> None:
    workspace = ProjectWorkspace(world.workflow)
    created = workspace.create(_settings())
    assert isinstance(created, Ok)
    world.projects.delete(created.value.project_id)

    result = workspace.overview(created.value.project_id)

    assert isinstance(result, Err)
    assert isinstance(result.error, NotFoundError)
    assert result.error.user_message
    assert workspace.projects() == []


def test_a_brief_without_recorded_risks_never_claims_review_is_complete(world: World) -> None:
    workspace = ProjectWorkspace(world.workflow)
    created = workspace.create(_settings())
    assert isinstance(created, Ok)
    extracted = world.workflow.extract_brief(
        created.value.project_id, "Ein Rundgang durch den Markt."
    )
    assert isinstance(extracted, Ok)
    assert not extracted.value.project.risks

    result = workspace.overview(created.value.project_id)

    assert isinstance(result, Ok)
    assert result.value.next_step == 2
    review = result.value.milestones[1]
    assert review.state != "ready"
    assert "reviewed" not in review.detail.casefold()


def test_recorded_risks_require_decisions_before_story_work(world: World) -> None:
    workspace = ProjectWorkspace(world.workflow)
    created = workspace.create(_settings())
    assert isinstance(created, Ok)
    project_id = created.value.project_id
    extracted = world.workflow.extract_brief(
        project_id,
        "Wir stellen das Sortiment des Kunden vor.",
        ideas="Das gibt es bei keinem anderen Discounter.",
    )
    assert isinstance(extracted, Ok)
    scanned = world.workflow.risk_panel(project_id)
    assert isinstance(scanned, Ok)
    assert scanned.value.risks

    before = workspace.overview(project_id)
    assert isinstance(before, Ok)
    assert before.value.next_step == 1
    assert before.value.milestones[1].state == "attention"
    for risk in scanned.value.risks:
        decision = world.workflow.decide_risk(project_id, risk.risk_id, RiskAction.REPLACED)
        assert isinstance(decision, Ok)

    after = workspace.overview(project_id)
    assert isinstance(after, Ok)
    assert after.value.next_step == 2
    assert after.value.milestones[1].state != "ready"


def test_saved_script_and_unfilled_material_lead_to_material_preparation(world: World) -> None:
    scripted = _scripted(world)
    planned = world.workflow.plan_material(scripted.project_id)
    assert isinstance(planned, Ok)
    assert any(
        r.priority.value == "required" and r.status is not SlotStatus.FILLED
        for r in planned.value.requirements
    )

    result = ProjectWorkspace(world.workflow).overview(scripted.project_id)

    assert isinstance(result, Ok)
    assert result.value.scenes == len(parse_script(scripted.script).scenes)
    assert result.value.scenes > 0
    assert result.value.milestones[2].state == "ready"
    assert result.value.milestones[3].state == "attention"
    assert result.value.next_step == 3


@pytest.mark.parametrize(
    ("artifact", "milestone_index", "next_step"),
    [(Artifact.SCRIPT, 2, 2), (Artifact.REQUIREMENTS, 3, 3), (Artifact.METADATA, 5, 4)],
)
def test_stale_artifacts_cannot_appear_ready(
    world: World, artifact: Artifact, milestone_index: int, next_step: int
) -> None:
    project = replace(_prepared(world), dirty=(artifact,))

    overview = describe_project(project, GateReport((), ()))

    assert overview.milestones[milestone_index].state != "ready"
    assert overview.next_step == next_step
    assert artifact.value.replace("_", " ") in overview.stale_artifacts
    if artifact is Artifact.SCRIPT:
        assert overview.milestones[4].state != "ready"


def test_prepared_documents_and_timeline_do_not_claim_render_or_export_completion(
    world: World,
) -> None:
    project = _prepared(world)

    overview = describe_project(project, GateReport((), ()))

    assert overview.next_step == 4
    assert overview.anchor_asset_id == "source-recording"
    assert overview.milestones[4].detail == "Built timeline attached"
    assert overview.milestones[5].detail == "Ready for package review"
    assert all(
        "rendered" not in milestone.detail.casefold()
        and "exported" not in milestone.detail.casefold()
        for milestone in overview.milestones
    )


def test_filled_material_without_a_timeline_leads_to_the_real_context_trial(world: World) -> None:
    project = replace(_prepared(world), timeline=None, timeline_anchor="")

    overview = describe_project(project, GateReport((), ()))

    assert overview.next_step == 2
    assert overview.next_tab == 5
    assert overview.milestones[4].state == "pending"


def test_missing_future_artifacts_are_not_reported_as_outdated(world: World) -> None:
    created = world.workflow.create_project(_settings())
    assert isinstance(created, Ok)
    project = replace(
        created.value,
        dirty=(Artifact.METADATA, Artifact.REQUIREMENTS, Artifact.CONTEXT),
    )
    overview = describe_project(project, GateReport((), ()))
    assert overview.stale_artifacts == ()
    assert overview.next_step == 0


def test_workflow_factory_is_deferred_until_work_is_requested(world: World) -> None:
    calls: list[bool] = []

    def resolve() -> ProductionWorkflow:
        calls.append(True)
        return world.workflow

    workspace = ProjectWorkspace(resolve)
    assert calls == []
    assert list(workspace.projects()) == []
    assert calls == [True]
