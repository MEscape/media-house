"""Step 3b: the fact gate. Each spoken sentence of the script is checked against the brief by a
model of another family than the writer; unsupported sentences become risks in the panel.

Sentences already checked (same text, same prompt version) are not asked again, so a small edit
costs a few requests, not a new run. Without a usable model the step does nothing and says so.
"""

from dataclasses import dataclass, replace

from media_house.core.application.ports import Clock
from media_house.modules.content_intelligence.application.contracts import (
    TaskProfile,
    TextGenerator,
    model_family,
)
from media_house.modules.production_project.application.projects import ProjectCatalog
from media_house.modules.production_project.application.structured import check_allowed
from media_house.modules.production_project.application.views import parsed_script
from media_house.modules.production_project.domain.fact_gate import (
    FACT_GATE_SYSTEM,
    FactCheck,
    check_items,
    fact_check_user,
    keep_current,
    parse_verdict,
    unchecked,
    verdict_problem,
)
from media_house.modules.production_project.domain.project import Project
from media_house.modules.production_project.domain.values import Artifact
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import (
    ConflictError,
    Err,
    ExternalSystemError,
    NotFoundError,
    Ok,
    Result,
)
from media_house.shared.logging import get_logger

log = get_logger(__name__)


@dataclass(frozen=True, slots=True)
class FactGateReport:
    checked: int
    asked: int
    unsupported: int
    #: Why nothing or not everything was checked ("" = all checked).
    note: str = ""


class CheckScriptFacts:
    def __init__(
        self, projects: ProjectCatalog, generator: TextGenerator | None, clock: Clock
    ) -> None:
        self._projects = projects
        self._generator = generator
        self._clock = clock

    def execute(
        self, project_id: str, cancellation: CancellationToken
    ) -> Result[tuple[Project, FactGateReport], NotFoundError | ConflictError]:
        found = self._projects.get(project_id)
        if isinstance(found, Err):
            return found
        project = found.value
        if not project.script or project.brief is None:
            return Ok((project, FactGateReport(0, 0, 0, "kein Skript")))
        script = parsed_script(project)
        items = check_items(script)
        kept = keep_current(project.fact_checks, script)
        todo = unchecked(items, kept)
        if not todo:
            return Ok((project, _report(kept, 0)))
        if self._generator is None:
            return Ok((project, _report(kept, 0, "kein Sprachmodell")))
        allowed = check_allowed(project.settings, self._generator)
        if isinstance(allowed, Err):
            if isinstance(allowed.error, ConflictError):
                return Err(allowed.error)
            return Ok((project, _report(kept, 0, allowed.error.reason)))
        task = allowed.value
        if not callable(getattr(task, "generate_for_task", None)):
            return Ok((project, _report(kept, 0, "Modell ohne Aufgaben-Routing")))
        writer = _writer_family(project)
        new: list[FactCheck] = []
        note = ""
        for item in todo:
            cancellation.raise_if_cancelled()
            try:
                outcome = task.generate_for_task(  # type: ignore[attr-defined]
                    TaskProfile.FAST_STRUCTURED,
                    FACT_GATE_SYSTEM,
                    fact_check_user(project.brief_text, item),
                    cancellation,
                    validator=verdict_problem,
                    prompt_version="fc-2",
                    **({"avoid_families": (writer,)} if writer else {}),
                )
            except ExternalSystemError as exc:
                note = exc.user_message
                log.warning("Fact gate stopped", reason=note[:200], asked=len(new))
                break
            verdict = parse_verdict(outcome.text)
            if verdict is None:
                continue
            prov = outcome.provenance
            new.append(
                FactCheck(
                    item.scene_id,
                    item.text,
                    verdict[0],
                    verdict[1],
                    f"{prov.provider}:{prov.model}",
                )
            )
        checks = (*kept, *new)
        now = self._clock.now()

        def apply(p: Project) -> Project:
            return replace(p, fact_checks=checks, updated_at=now)

        updated = self._projects.update(project_id, apply)
        if isinstance(updated, Err):
            return updated
        return Ok((updated.value, _report(checks, len(new), note)))


def _report(checks: tuple[FactCheck, ...], asked: int, note: str = "") -> FactGateReport:
    return FactGateReport(len(checks), asked, sum(not c.supported for c in checks), note)


def _writer_family(project: Project) -> str:
    """The family of the model that wrote the script ("" when written without one)."""
    record = next((g for g in reversed(project.generated) if g.artifact is Artifact.SCRIPT), None)
    if record is None or ":" not in record.generator:
        return ""
    return model_family(record.generator.split(":", 1)[1])
