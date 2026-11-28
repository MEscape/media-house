"""Async presentation state for Home and Projects. Widgets never read the store."""

from collections.abc import Sequence

from PySide6.QtCore import QObject, Signal

from media_house.modules.control_center.application.project_workspace import (
    ProjectOverview,
    ProjectWorkspace,
)
from media_house.modules.production_project.application.contracts import (
    Project,
    ProjectSettings,
    ProjectSummary,
)
from media_house.presentation.qt.job_bridge import UiJobRunner
from media_house.shared.errors import Err, NotFoundError, Ok, Result, ValidationError
from media_house.shared.errors.handler import ErrorReport


class ProjectWorkspaceViewModel(QObject):
    projects_changed = Signal(object)  # Sequence[ProjectSummary]
    overview_changed = Signal(object)  # ProjectOverview | None
    created = Signal(object)  # Project
    busy_changed = Signal(bool)
    creating_changed = Signal(bool)
    error_changed = Signal(str)

    def __init__(self, workspace: ProjectWorkspace, jobs: UiJobRunner) -> None:
        super().__init__()
        self._workspace = workspace
        self._jobs = jobs
        self._pending = 0
        self._creating = False
        self._generation = 0
        self._selection = 0
        self._selected_id = ""
        self._overview_request = ""

    def refresh(self) -> None:
        self._generation += 1
        generation = self._generation
        self._selection += 1
        self._overview_request = ""
        self.overview_changed.emit(None)
        self._begin()

        def loaded(rows: Sequence[ProjectSummary]) -> None:
            if generation == self._generation:
                self.projects_changed.emit(rows)

        def failed(report: ErrorReport) -> None:
            if generation == self._generation:
                self._error(report)

        def cancelled() -> None:
            if generation == self._generation:
                self.error_changed.emit("Project refresh cancelled. Choose Refresh to try again.")

        self._jobs.submit(
            "Load production projects",
            lambda _ctx: self._workspace.projects(),
            on_success=loaded,
            on_error=failed,
            on_cancelled=cancelled,
            on_finished=self._end,
        )

    def select(self, project_id: str) -> None:
        self._selected_id = project_id
        self._overview_request = project_id
        self._selection += 1
        selection = self._selection
        self.overview_changed.emit(None)
        if not project_id:
            return
        self._begin()

        def loaded(result: Result[ProjectOverview, NotFoundError]) -> None:
            if selection != self._selection:
                return
            if isinstance(result, Ok):
                self.overview_changed.emit(result.value)
            elif isinstance(result, Err):
                self.error_changed.emit(result.error.user_message)

        def failed(report: ErrorReport) -> None:
            if selection == self._selection:
                self._error(report)

        def finished() -> None:
            if selection == self._selection:
                self._overview_request = ""
            self._end()

        def cancelled() -> None:
            if selection == self._selection:
                self.error_changed.emit(
                    "Project loading cancelled. Activate the project to try again."
                )

        self._jobs.submit(
            "Load project overview",
            lambda _ctx: self._workspace.overview(project_id),
            on_success=loaded,
            on_error=failed,
            on_cancelled=cancelled,
            on_finished=finished,
        )

    def is_loading_overview(self, project_id: str) -> bool:
        return bool(project_id) and self._overview_request == project_id

    def create(self, settings: ProjectSettings) -> None:
        if self._creating:
            return
        self._creating = True
        self.creating_changed.emit(True)
        self._begin()

        def created(result: Result[Project, ValidationError]) -> None:
            if isinstance(result, Ok):
                self._selected_id = result.value.project_id
                self.created.emit(result.value)
                self.refresh()
            elif isinstance(result, Err):
                self.error_changed.emit(result.error.user_message)

        self._jobs.submit(
            "Create production project",
            lambda _ctx: self._workspace.create(settings),
            on_success=created,
            on_error=self._error,
            on_cancelled=lambda: self.error_changed.emit(
                "Project creation cancelled. Check Projects before trying again."
            ),
            on_finished=self._creation_finished,
        )

    def _creation_finished(self) -> None:
        self._creating = False
        self.creating_changed.emit(False)
        self._end()

    def _begin(self) -> None:
        self.error_changed.emit("")
        self._pending += 1
        if self._pending == 1:
            self.busy_changed.emit(True)

    def _end(self) -> None:
        self._pending = max(0, self._pending - 1)
        if not self._pending:
            self.busy_changed.emit(False)

    def _error(self, report: ErrorReport) -> None:
        self.error_changed.emit(report.user_message)
