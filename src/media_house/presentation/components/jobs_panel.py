"""Widget: list of background jobs with a cancel button. Pure view."""

from PySide6.QtWidgets import (
    QHBoxLayout,
    QListView,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from media_house.presentation import strings
from media_house.presentation.components.studio import EmptyState, Spacing, text_label
from media_house.presentation.models.job_list_model import IS_ACTIVE_ROLE, JOB_ID_ROLE, JobListModel
from media_house.presentation.qt.job_bridge import UiJobRunner


class JobsPanel(QWidget):
    def __init__(self, model: JobListModel, runner: UiJobRunner) -> None:
        super().__init__()
        self._runner = runner
        self._view = QListView()
        self._view.setModel(model)
        self._view.setAccessibleName(strings.DOCK_JOBS)
        self._view.setWordWrap(True)
        self._cancel = QPushButton(strings.BUTTON_CANCEL_JOB)
        self._cancel.setEnabled(False)
        self._cancel.clicked.connect(self._cancel_selected)
        self._view.selectionModel().currentChanged.connect(self._update_button)
        model.dataChanged.connect(lambda *_: self._update_button())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(
            Spacing.SECTION, Spacing.CONTROL, Spacing.SECTION, Spacing.CONTROL
        )
        layout.setSpacing(Spacing.SMALL)
        toolbar = QHBoxLayout()
        toolbar.addWidget(
            text_label("Imports and production tasks report their actual state here.", "muted"), 1
        )
        toolbar.addWidget(self._cancel)
        layout.addLayout(toolbar)
        self._body = QStackedWidget()
        self._body.addWidget(
            EmptyState(
                "No background work yet", "Your imports and production tasks will appear here."
            )
        )
        self._body.addWidget(self._view)
        self._body.setMinimumHeight(100)
        layout.addWidget(self._body)
        self._detail = text_label("Select a job to see its full status.", "muted")
        layout.addWidget(self._detail)
        model.rowsInserted.connect(self._sync_jobs)
        model.rowsRemoved.connect(self._sync_jobs)
        self._sync_jobs()

    def _sync_jobs(self, *_args: object) -> None:
        model = self._view.model()
        if model is not None:
            self._body.setCurrentIndex(1 if model.rowCount() else 0)
            if model.rowCount() and not self._view.currentIndex().isValid():
                self._view.setCurrentIndex(model.index(model.rowCount() - 1, 0))

    def _update_button(self, *_: object) -> None:
        index = self._view.currentIndex()
        self._cancel.setEnabled(index.isValid() and bool(index.data(IS_ACTIVE_ROLE)))
        self._detail.setText(
            str(index.data()) if index.isValid() else "Select a job to see its full status."
        )

    def _cancel_selected(self) -> None:
        index = self._view.currentIndex()
        if index.isValid():
            self._runner.cancel(str(index.data(JOB_ID_ROLE)))
            self._detail.setText(
                "Cancellation requested. The task will stop at its next cancellation check."
            )
