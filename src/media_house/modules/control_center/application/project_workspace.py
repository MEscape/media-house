"""Read-only project overview and creation facade over the production owner's contract.

Milestones describe existing evidence, not an estimated percentage or export authorization.
The production workflow remains responsible for validation, decisions and final gates.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from media_house.modules.production_project.application.contracts import (
    Artifact,
    GateReport,
    ProductionWorkflow,
    Project,
    ProjectSettings,
    ProjectSummary,
    parse_script,
)
from media_house.shared.errors import Err, NotFoundError, Ok, Result, ValidationError


@dataclass(frozen=True, slots=True)
class Milestone:
    title: str
    state: str
    detail: str
    step: int
    tab: int | None = None
    available: bool = True
    prerequisite: str = ""


@dataclass(frozen=True, slots=True)
class ProjectOverview:
    project_id: str
    title: str
    client: str
    revision: int
    anchor_asset_id: str
    milestones: tuple[Milestone, ...]
    next_action: str
    next_detail: str
    next_step: int
    next_tab: int | None
    scenes: int
    stale_artifacts: tuple[str, ...]
    blockers: tuple[str, ...]


class ProjectWorkspace:
    def __init__(self, workflow: ProductionWorkflow | Callable[[], ProductionWorkflow]) -> None:
        self._workflow_source = workflow

    @property
    def _workflow(self) -> ProductionWorkflow:
        """Resolve collaborators inside a job, including first-use style initialization."""
        source = self._workflow_source
        return source() if callable(source) else source

    def projects(self) -> Sequence[ProjectSummary]:
        return self._workflow.list_projects()

    def create(self, settings: ProjectSettings) -> Result[Project, ValidationError]:
        return self._workflow.create_project(settings)

    def overview(self, project_id: str) -> Result[ProjectOverview, NotFoundError]:
        opened = self._workflow.open_project(project_id)
        if isinstance(opened, Err):
            return opened
        gate = self._workflow.check_gate(project_id)
        if isinstance(gate, Err):
            return gate
        return Ok(describe_project(opened.value, gate.value))


def describe_project(project: Project, gate: GateReport) -> ProjectOverview:
    """Project facts projected for navigation; no writes, probing or automatic approvals."""
    dirty = set(project.dirty)
    has_brief = project.brief is not None
    decided = {d.risk_id for d in project.decisions}
    unresolved = sum(r.risk_id not in decided for r in project.risks)
    has_script = bool(project.script.strip())
    script_ready = has_script and Artifact.SCRIPT not in dirty
    required = [r for r in project.requirements if r.priority.value == "required"]
    missing = sum(r.status.value != "filled" for r in required)
    material_ready = (
        bool(project.requirements) and not missing and Artifact.REQUIREMENTS not in dirty
    )
    timeline_ready = project.timeline is not None and script_ready and material_ready
    metadata_ready = project.metadata is not None and Artifact.METADATA not in dirty
    existing = {record.artifact for record in project.generated}
    existing.update(
        artifact
        for artifact, present in (
            (Artifact.BRIEF, has_brief),
            (Artifact.RISKS, bool(project.risks)),
            (Artifact.CONCEPTS, bool(project.concepts)),
            (Artifact.FACTS, bool(project.facts)),
            (Artifact.SLOTS, bool(project.slots)),
            (Artifact.SCRIPT, has_script),
            (Artifact.REQUIREMENTS, bool(project.requirements)),
            (Artifact.CONTEXT, bool(project.contexts)),
            (Artifact.METADATA, project.metadata is not None),
        )
        if present
    )
    milestones = (
        Milestone(
            "Brief",
            "ready" if has_brief else "pending",
            "Brief prepared" if has_brief else "Add your idea or client brief",
            0,
        ),
        Milestone(
            "Risk review",
            "attention" if unresolved else "pending",
            f"{unresolved} decisions to review"
            if unresolved
            else "Review claims before delivery; no unresolved recorded risks"
            if has_brief
            else "Check claims and requirements",
            1,
            available=has_brief,
            prerequisite="Save the brief first.",
        ),
        Milestone(
            "Story & scenes",
            "ready" if script_ready else "attention" if has_script else "pending",
            "Saved script"
            if script_ready
            else "Script needs an update"
            if has_script
            else "Shape the story and script",
            2,
            available=has_brief,
            prerequisite="Save the brief first.",
        ),
        Milestone(
            "Material",
            "ready" if material_ready else "attention" if missing else "pending",
            f"{missing} required items need attention"
            if missing
            else "Required material prepared"
            if material_ready
            else "Plan and collect your assets",
            3,
            available=script_ready,
            prerequisite="Prepare a current script first.",
        ),
        Milestone(
            "Production",
            "ready" if timeline_ready else "pending",
            "Built timeline attached" if timeline_ready else "Prepare and test the edit",
            2,
            5,
            available=script_ready and material_ready,
            prerequisite="Prepare the script and required material first.",
        ),
        Milestone(
            "Package",
            "ready" if metadata_ready and gate.can_export else "pending",
            "Ready for package review"
            if metadata_ready and gate.can_export
            else "Metadata and final checks",
            4,
            available=has_brief and has_script,
            prerequisite="Save the brief and script first.",
        ),
    )
    next_tab: int | None = None
    if not has_brief:
        action, detail, step = (
            "Prepare the brief",
            "Add a brief to turn your idea into a production plan.",
            0,
        )
    elif unresolved:
        action, detail, step = (
            "Review the brief",
            "Check claims and resolve the decisions that need you.",
            1,
        )
    elif not script_ready:
        action, detail, step = (
            "Work on the story",
            "Choose a concept, write the script and organize scenes.",
            2,
        )
        next_tab = 1 if has_script else 0
    elif not material_ready:
        action, detail, step = (
            "Prepare the material",
            "Plan recordings, collect files and review missing assets.",
            3,
        )
    elif not timeline_ready:
        action, detail, step = (
            "Prepare production",
            "Build context and run the existing editing pipeline trial.",
            2,
        )
        next_tab = 5
    else:
        action, detail, step = (
            "Review the production package",
            "Check metadata and compliance before exporting production documents.",
            4,
        )
    return ProjectOverview(
        project.project_id,
        project.settings.title,
        project.settings.client,
        project.revision,
        project.timeline_anchor,
        milestones,
        action,
        detail,
        step,
        next_tab,
        len(parse_script(project.script).scenes) if has_script else 0,
        tuple(a.value.replace("_", " ") for a in project.dirty if a in existing),
        tuple(f.message for f in gate.blocking),
    )
