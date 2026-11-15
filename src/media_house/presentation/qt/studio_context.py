"""Shared presentation context. Business projects and their storage remain in their module."""

from dataclasses import dataclass

from PySide6.QtCore import QObject, Signal


@dataclass(frozen=True, slots=True)
class ProjectIdentity:
    project_id: str
    title: str
    anchor_asset_id: str = ""


class StudioContext(QObject):
    navigation_requested = Signal(str)
    project_changed = Signal(object)  # ProjectIdentity

    def __init__(self) -> None:
        super().__init__()
        self._project: ProjectIdentity | None = None
        self._project_view = ""

    @property
    def project(self) -> ProjectIdentity | None:
        return self._project

    def set_project(self, project: ProjectIdentity, *, view_id: str) -> None:
        self._project_view = view_id
        if project != self._project:
            self._project = project
            self.project_changed.emit(project)

    def navigate(self, view_id: str) -> None:
        self.navigation_requested.emit(view_id)

    def return_to_project(self) -> None:
        if self._project_view:
            self.navigate(self._project_view)
