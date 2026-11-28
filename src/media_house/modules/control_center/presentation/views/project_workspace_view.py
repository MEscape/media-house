"""Home and Projects use the real project catalogue and a read-only overview projection."""

from collections.abc import Callable, Sequence
from functools import partial
from typing import override

from PySide6.QtCore import QDate, QModelIndex, QPersistentModelIndex, QSize, Qt
from PySide6.QtGui import QFontMetrics, QHideEvent, QPainter, QResizeEvent, QShowEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QProgressBar,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QVBoxLayout,
    QWidget,
)

from media_house.modules.control_center.application.project_workspace import ProjectOverview
from media_house.modules.control_center.presentation import strings
from media_house.modules.control_center.presentation.viewmodels.project_workspace_viewmodel import (
    ProjectWorkspaceViewModel,
)
from media_house.modules.control_center.presentation.widgets import status_chip
from media_house.modules.production_project.application.contracts import (
    Project,
    ProjectSettings,
    ProjectSummary,
)
from media_house.presentation.components.studio import (
    Disclosure,
    EmptyState,
    PageHeader,
    Spacing,
    Surface,
    action_button,
    text_label,
)
from media_house.presentation.qt.studio_context import StudioContext

type OpenProject = Callable[[str, int, int | None], None]


class _ProjectListDelegate(QStyledItemDelegate):
    """Use the native row background and independently elide its two text lines."""

    @staticmethod
    def elided_lines(text: str, metrics: QFontMetrics, width: int) -> tuple[str, str]:
        title, _separator, detail = text.partition("\n")
        return (
            metrics.elidedText(title, Qt.TextElideMode.ElideRight, width),
            metrics.elidedText(detail, Qt.TextElideMode.ElideRight, width),
        )

    @override
    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        native = QStyleOptionViewItem(option)
        self.initStyleOption(native, index)
        style = native.widget.style()
        metrics = QFontMetrics(native.font)
        rect = native.rect.adjusted(Spacing.CONTROL, 0, -Spacing.CONTROL, 0)
        title, detail = self.elided_lines(
            str(index.data(Qt.ItemDataRole.DisplayRole)), metrics, rect.width()
        )
        native.text = f"{title}\n{detail}"
        style.drawControl(QStyle.ControlElement.CE_ItemViewItem, native, painter, native.widget)


class _ProjectIdentityLabel(QLabel):
    """Keep long project identities within the pane; retain the complete accessible text."""

    def __init__(self, text: str, role: str) -> None:
        super().__init__(text)
        self._full_text = text
        self.setProperty("role", role)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setAccessibleName(text)
        self.setToolTip(text)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)

    @override
    def minimumSizeHint(self) -> QSize:
        return QSize(0, super().minimumSizeHint().height())

    @override
    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self.setText(
            self.fontMetrics().elidedText(
                self._full_text, Qt.TextElideMode.ElideRight, self.contentsRect().width()
            )
        )


class NewProjectDialog(QDialog):
    def __init__(self, viewmodel: ProjectWorkspaceViewModel, parent: QWidget) -> None:
        super().__init__(parent)
        self._vm = viewmodel
        self._busy = False
        self.setWindowTitle("New video project")
        self.setMinimumWidth(480)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(Spacing.PAGE, Spacing.PAGE, Spacing.PAGE, Spacing.PAGE)
        layout.setSpacing(Spacing.SECTION)
        layout.addWidget(
            PageHeader("Start a video", "Give your idea a name. You can develop the brief next.")
        )
        self.title = QLineEdit()
        self.title.setAccessibleName("Project title")
        self.title.setPlaceholderText("What are you making?")
        layout.addWidget(text_label("Project title", "heading"))
        layout.addWidget(self.title)
        options = QWidget()
        form = QFormLayout(options)
        form.setContentsMargins(0, 0, 0, 0)
        form.setSpacing(Spacing.CONTROL)
        self.client = QLineEdit()
        self.client.setAccessibleName("Client (optional)")
        self.client.setPlaceholderText("Optional")
        self.profile = QComboBox()
        self.profile.setAccessibleName("Content profile")
        for title, key in (
            ("General video", "generic"),
            ("Ranking", "ranking"),
            ("Brochure review", "brochure_review"),
        ):
            self.profile.addItem(title, key)
        self.year = QSpinBox()
        self.year.setAccessibleName("Production year")
        self.year.setRange(2000, 2100)
        self.year.setValue(QDate.currentDate().year())
        self.sponsored = QCheckBox("Contains sponsored content")
        form.addRow("Client", self.client)
        form.addRow("Content profile", self.profile)
        form.addRow("Year", self.year)
        form.addRow(self.sponsored)
        layout.addWidget(Disclosure("Project details", options))
        self.error = text_label("", "alert")
        self.error.hide()
        layout.addWidget(self.error)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.create_button = self.buttons.addButton(
            "Create project", QDialogButtonBox.ButtonRole.AcceptRole
        )
        self.create_button.setProperty("role", "primary")
        self.create_button.setEnabled(False)
        self.create_button.clicked.connect(self._create)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        self.title.textChanged.connect(self._validate)
        viewmodel.creating_changed.connect(self._set_busy)
        viewmodel.error_changed.connect(self._show_error)
        viewmodel.created.connect(self._created)
        self.title.setFocus()

    def _create(self) -> None:
        self._vm.create(
            ProjectSettings(
                "",
                self.title.text().strip(),
                self.client.text().strip(),
                str(self.profile.currentData()),
                self.year.value(),
                sponsored=self.sponsored.isChecked(),
            )
        )

    def _created(self, _project: Project) -> None:
        self.accept()

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.create_button.setText("Creating project…" if busy else "Create project")
        self.buttons.setEnabled(not busy)
        for field in (self.title, self.client, self.profile, self.year, self.sponsored):
            field.setEnabled(not busy)
        self._validate()

    @override
    def reject(self) -> None:
        if not self._busy:
            super().reject()

    def _validate(self) -> None:
        self.create_button.setEnabled(bool(self.title.text().strip()) and not self._busy)

    def _show_error(self, message: str) -> None:
        self.error.setText(message)
        self.error.setVisible(bool(message))


class ProjectWorkspaceView(QWidget):
    def __init__(
        self,
        viewmodel: ProjectWorkspaceViewModel,
        context: StudioContext,
        on_open: OpenProject,
        *,
        home: bool = False,
    ) -> None:
        super().__init__()
        self._vm = viewmodel
        self._context = context
        self._on_open = on_open
        self._home = home
        self._rows: tuple[ProjectSummary, ...] = ()
        self._overview: ProjectOverview | None = None
        self._selected_id = ""
        self._pending_activation = ""
        self._dialog: NewProjectDialog | None = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(Spacing.PAGE, Spacing.PAGE, Spacing.PAGE, Spacing.PAGE)
        layout.setSpacing(Spacing.SECTION)
        header = PageHeader(
            "Your studio" if home else "Projects",
            "Continue a video, see what needs attention, and take the next step."
            if home
            else "Your ideas, stories and production work in one place.",
        )
        self.new_button = action_button("New project", self.new_project, "primary")
        header.action_layout.addWidget(self.new_button)
        layout.addWidget(header)
        self.error = text_label("", "alert")
        self.error.hide()
        layout.addWidget(self.error)
        self.activity = QProgressBar()
        self.activity.setRange(0, 0)
        self.activity.setTextVisible(False)
        self.activity.setMaximumHeight(3)
        self.activity.setAccessibleName("Loading projects")
        self.activity.hide()
        layout.addWidget(self.activity)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(Spacing.CONTROL)
        left_layout.addWidget(text_label("Recent projects" if home else "All projects", "heading"))
        tools = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search projects…")
        self.search.setAccessibleName("Search production projects")
        self.search.setClearButtonEnabled(True)
        tools.addWidget(self.search, 1)
        self.refresh_button = action_button("Refresh", viewmodel.refresh, "tertiary")
        tools.addWidget(self.refresh_button)
        left_layout.addLayout(tools)
        self.projects = QListWidget()
        self.projects.setAccessibleName("Production projects")
        self.projects.setSpacing(4)
        self.projects.setWordWrap(True)
        self.projects.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.projects.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.projects.setItemDelegate(_ProjectListDelegate(self.projects))
        self.projects.setMinimumWidth(240)
        self.projects.currentItemChanged.connect(self._select)
        self.projects.itemActivated.connect(self._activate)
        self.list_body = QStackedWidget()
        self.list_empty = EmptyState(
            "No projects yet",
            "Start with an idea. The studio will guide you through the production.",
            "New project",
            self.new_project,
        )
        self.list_body.addWidget(self.projects)
        self.list_body.addWidget(self.list_empty)
        left_layout.addWidget(self.list_body, 1)
        if home:
            left_layout.addWidget(
                action_button(
                    "View all projects",
                    lambda: context.navigate("control_center.projects"),
                    "tertiary",
                )
            )

        self.detail = QStackedWidget()
        self.detail.setMinimumWidth(360)
        self.detail_empty = EmptyState(
            "Choose a project", "See its story, material and next production step here."
        )
        self.detail.addWidget(self.detail_empty)
        self.overview_scroll = QScrollArea()
        self.overview_scroll.setWidgetResizable(True)
        self.overview_scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self.detail.addWidget(self.overview_scroll)
        split = QSplitter(Qt.Orientation.Horizontal)
        self._split = split
        self._project_list_panel = left
        split.addWidget(left)
        split.addWidget(self.detail)
        split.setChildrenCollapsible(False)
        split.setStretchFactor(0, 2)
        split.setStretchFactor(1, 3)
        split.setSizes([380, 620])
        layout.addWidget(split, 1)
        self.search.textChanged.connect(self._filter)
        viewmodel.projects_changed.connect(self._set_projects)
        viewmodel.overview_changed.connect(self._show_overview)
        viewmodel.error_changed.connect(self._show_error)
        viewmodel.busy_changed.connect(self._set_busy)
        viewmodel.created.connect(self._created)

    @override
    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        if self._home and self._context.project is not None:
            self._selected_id = self._context.project.project_id
        self._vm.refresh()

    @override
    def hideEvent(self, event: QHideEvent) -> None:
        self._pending_activation = ""
        super().hideEvent(event)

    @override
    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        compact = self.width() < 900
        orientation = Qt.Orientation.Vertical if compact else Qt.Orientation.Horizontal
        if self._split.orientation() != orientation:
            self._split.setOrientation(orientation)
            self._project_list_panel.setMinimumHeight(220 if compact else 0)
            self._project_list_panel.setMaximumHeight(220 if compact else 16777215)
            self._split.setSizes([220, 500] if compact else [380, 620])

    def new_project(self) -> None:
        if self._dialog is not None and self._dialog.isVisible():
            self._dialog.raise_()
            return
        self._dialog = NewProjectDialog(self._vm, self)
        self._dialog.finished.connect(self._dialog_finished)
        self._dialog.open()

    def _dialog_finished(self, _result: int) -> None:
        self._dialog = None

    def _created(self, project: Project) -> None:
        self._selected_id = project.project_id
        self._on_open(project.project_id, 0, None)

    def _set_projects(self, rows: Sequence[ProjectSummary]) -> None:
        self._rows = tuple(rows)
        self._filter()

    def _filter(self, _text: str = "") -> None:
        query = self.search.text().strip().casefold()
        rows = [r for r in self._rows if query in f"{r.title} {r.client}".casefold()]
        if self._home:
            identity = self._context.project
            if identity is not None:
                active = [r for r in rows if r.project_id == identity.project_id]
                rows = [*active, *(r for r in rows if r.project_id != identity.project_id)]
            rows = rows[:6]
        identity = self._context.project
        preferred = self._selected_id or (identity.project_id if identity else "")
        self.projects.blockSignals(True)
        self.projects.clear()
        selected = 0
        for index, row in enumerate(rows):
            item = QListWidgetItem(
                f"{' '.join(row.title.split())}\n"
                f"{' '.join(row.client.split()) or 'Personal project'} · {row.updated_at:%d %b %Y}"
            )
            item.setData(Qt.ItemDataRole.UserRole, row.project_id)
            item.setToolTip(
                f"{row.title}\n{row.client or 'Personal project'}\n"
                f"Updated {row.updated_at:%Y-%m-%d %H:%M} UTC"
            )
            item.setSizeHint(
                QSize(
                    0, max(76, self.projects.fontMetrics().lineSpacing() * 2 + Spacing.CONTROL * 2)
                )
            )
            self.projects.addItem(item)
            if row.project_id == preferred:
                selected = index
        self.projects.blockSignals(False)
        self.list_body.setCurrentWidget(self.projects if rows else self.list_empty)
        self.list_empty.title.setText("No matching projects" if query else "No projects yet")
        self.list_empty.detail.setText(
            "Try another title or client name."
            if query
            else "Start with an idea. The studio will guide you through the production."
        )
        if rows:
            self.projects.setCurrentRow(selected)
        else:
            self._pending_activation = ""
            self._vm.select("")

    def _select(
        self, current: QListWidgetItem | None, _previous: QListWidgetItem | None = None
    ) -> None:
        project_id = str(current.data(Qt.ItemDataRole.UserRole)) if current else ""
        if project_id != self._selected_id:
            self._pending_activation = ""
        self._selected_id = project_id
        self._vm.select(self._selected_id)

    def _activate(self, item: QListWidgetItem) -> None:
        project_id = str(item.data(Qt.ItemDataRole.UserRole) or "")
        if not project_id or self.projects.row(item) < 0:
            return
        if self.projects.currentItem() is not item:
            self.projects.setCurrentItem(item)
        if self._overview is not None and self._overview.project_id == project_id:
            self._continue()
            return
        self._pending_activation = project_id
        if not self._vm.is_loading_overview(project_id):
            self._vm.select(project_id)

    def _show_overview(self, overview: ProjectOverview | None) -> None:
        self._overview = overview
        if overview is None:
            self.detail.setCurrentWidget(self.detail_empty)
            return
        content = Surface()
        content.body.addWidget(text_label("NEXT UP", "eyebrow"))
        content.body.addWidget(_ProjectIdentityLabel(overview.title, "title"))
        content.body.addWidget(
            _ProjectIdentityLabel(
                f"{overview.client or 'Personal project'} · {overview.scenes} scenes", "muted"
            )
        )
        content.body.addWidget(text_label(overview.next_detail))
        content.body.addWidget(action_button(overview.next_action, self._continue, "primary"))
        if overview.stale_artifacts:
            content.body.addWidget(
                text_label(
                    "Needs an update: "
                    + ", ".join(
                        strings.PROJECT_ARTIFACT_LABELS.get(item, item)
                        for item in overview.stale_artifacts
                    ),
                    "note",
                )
            )
        content.body.addWidget(text_label("Production checklist", "heading"))
        for milestone in overview.milestones:
            row = QHBoxLayout()
            copy = QVBoxLayout()
            copy.setSpacing(4)
            copy.addWidget(text_label(milestone.title, "heading"))
            copy.addWidget(
                text_label(
                    milestone.detail if milestone.available else milestone.prerequisite, "muted"
                )
            )
            row.addLayout(copy, 1)
            if milestone.state == "ready":
                row.addWidget(status_chip("ok", "Saved"))
            elif milestone.state == "attention":
                row.addWidget(status_chip("warn", "Needs attention"))
            button = action_button(
                "Review" if milestone.state == "ready" else "Open",
                partial(self._on_open, overview.project_id, milestone.step, milestone.tab),
                "tertiary",
            )
            button.setAccessibleName(f"Open {milestone.title}")
            button.setVisible(milestone.available)
            row.addWidget(button)
            content.body.addLayout(row)
        if overview.blockers:
            details = QWidget()
            issues = QVBoxLayout(details)
            issues.setContentsMargins(0, 0, 0, 0)
            for blocker in overview.blockers:
                issues.addWidget(text_label(blocker, "muted"))
            content.body.addWidget(
                Disclosure(f"{len(overview.blockers)} package checks need attention", details)
            )
        content.body.addStretch(1)
        content.body.addWidget(
            text_label(
                "Checklist shows saved production data. "
                "Final video approval and rendering are separate workflows.",
                "muted",
            )
        )
        old = self.overview_scroll.takeWidget()
        if old is not None:
            old.deleteLater()
        self.overview_scroll.setWidget(content)
        self.detail.setCurrentWidget(self.overview_scroll)
        if self._pending_activation == overview.project_id == self._selected_id:
            self._pending_activation = ""
            self._continue()

    def _continue(self) -> None:
        if self._overview is not None and self._overview.project_id == self._selected_id:
            self._on_open(
                self._overview.project_id, self._overview.next_step, self._overview.next_tab
            )

    def _show_error(self, message: str) -> None:
        if message:
            self._pending_activation = ""
        self.error.setText(message)
        self.error.setVisible(bool(message))

    def _set_busy(self, busy: bool) -> None:
        self.activity.setVisible(busy)
        self.refresh_button.setEnabled(not busy)
        self.new_button.setEnabled(not busy)
