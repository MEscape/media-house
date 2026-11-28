"""The main window: a thin shell that renders whatever was contributed.

It knows *contribution types*, never modules.
"""

from typing import override

from PySide6.QtCore import Qt
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QDockWidget, QMainWindow, QPushButton

from media_house.presentation import strings
from media_house.presentation.application_window.menus import build_menus
from media_house.presentation.application_window.navigation import ViewNavigator
from media_house.presentation.extension import UiRegistry
from media_house.presentation.qt.job_bridge import UiJobRunner
from media_house.presentation.qt.status import StatusReporter
from media_house.presentation.qt.window_state import WindowStateStore
from media_house.shared.concurrency import JobHandle, JobOutcome, JobState


class MainWindow(QMainWindow):
    def __init__(
        self,
        registry: UiRegistry,
        *,
        title: str = strings.APP_TITLE,
        status: StatusReporter | None = None,
        state_store: WindowStateStore | None = None,
        jobs: UiJobRunner | None = None,
    ) -> None:
        super().__init__()
        self.setWindowTitle(title)
        self.resize(1440, 920)
        self.setMinimumSize(1000, 680)
        self._state_store = state_store
        self._active_jobs: set[str] = set()
        self._activity_button: QPushButton | None = None

        self._navigator = ViewNavigator(registry.views, self, registry.context)
        self.setCentralWidget(self._navigator.stack)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self._navigator.dock)

        required = [strings.MENU_VIEW] if registry.docks else []
        menus = build_menus(self, registry.actions, required=required)
        self.docks: dict[str, QDockWidget] = {}
        for contribution in registry.docks:
            dock = QDockWidget(contribution.title, self)
            dock.setObjectName(f"dock-{contribution.id}")
            dock.setWidget(contribution.factory())
            self.addDockWidget(contribution.area, dock)
            self.docks[contribution.id] = dock
            view_menu = menus[strings.MENU_VIEW]
            view_menu.addAction(dock.toggleViewAction())
            if contribution.id == "core.jobs":
                dock.hide()
                activity = QPushButton(strings.DOCK_JOBS)
                activity.setProperty("role", "tertiary")
                activity.setAccessibleName("Show background jobs and cancellation")
                activity.setCheckable(True)
                activity.toggled.connect(dock.setVisible)
                dock.visibilityChanged.connect(activity.setChecked)
                self.statusBar().addPermanentWidget(activity)
                self._activity_button = activity

        self.statusBar().showMessage(strings.READY)
        if status is not None:
            status.message.connect(self.statusBar().showMessage)
        if state_store is not None:
            state_store.restore(self)
        self._navigator.dock.setFloating(False)
        self._navigator.dock.show()
        if jobs is not None:
            jobs.job_submitted.connect(self._job_submitted)
            jobs.job_finished.connect(self._job_finished)

    def _job_submitted(self, handle: JobHandle[object]) -> None:
        self._active_jobs.add(handle.id)
        self._update_activity()

    def _job_finished(self, handle: JobHandle[object], outcome: JobOutcome[object]) -> None:
        self._active_jobs.discard(handle.id)
        self._update_activity()
        if outcome.state is JobState.FAILED and "core.jobs" in self.docks:
            self.docks["core.jobs"].show()

    def _update_activity(self) -> None:
        if self._activity_button is not None:
            count = len(self._active_jobs)
            self._activity_button.setText(
                f"{count} active · Background jobs" if count else strings.DOCK_JOBS
            )
            self._activity_button.setMinimumWidth(self._activity_button.sizeHint().width())
            layout = self.statusBar().layout()
            if layout is not None:
                layout.activate()

    @override
    def closeEvent(self, event: QCloseEvent) -> None:
        if not self._navigator.can_close():
            event.ignore()
            return
        if self._state_store is not None:
            self._state_store.save(self)
        super().closeEvent(event)
