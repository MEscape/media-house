"""Home and Projects exercise real persisted workflow calls behind the Qt job boundary."""

import threading
from collections.abc import Sequence
from dataclasses import dataclass

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QLabel, QPushButton, QWidget
from pytestqt.qtbot import QtBot

from media_house.modules.control_center.application.project_workspace import (
    ProjectOverview,
    ProjectWorkspace,
)
from media_house.modules.control_center.presentation.contributor import ControlCenterUiContributor
from media_house.modules.control_center.presentation.viewmodels.brief_to_cut_viewmodel import (
    BriefToCutViewModel,
)
from media_house.modules.control_center.presentation.viewmodels.project_workspace_viewmodel import (
    ProjectWorkspaceViewModel,
)
from media_house.modules.control_center.presentation.views.brief_to_cut_view import BriefToCutView
from media_house.modules.control_center.presentation.views.project_workspace_view import (
    NewProjectDialog,
    ProjectWorkspaceView,
)
from media_house.modules.production_project.application.contracts import (
    Project,
    ProjectSettings,
    ProjectSummary,
)
from media_house.presentation.application_window import MainWindow
from media_house.presentation.extension import UiRegistry
from media_house.presentation.qt.dispatcher import UiDispatcher
from media_house.presentation.qt.job_bridge import UiJobRunner
from media_house.presentation.qt.status import StatusReporter
from media_house.presentation.qt.studio_context import StudioContext
from media_house.shared.concurrency import ThreadPoolJobScheduler
from media_house.shared.errors import NotFoundError, Ok, OperationCancelledError, Result
from media_house.shared.errors.handler import ErrorHandler, ErrorReport
from tests.support.fakes import ImmediateJobScheduler
from tests.unit.production_project.fakes import FakeEvidence
from tests.unit.production_project.world import World, build_world

pytestmark = pytest.mark.presentation


def test_creation_runs_while_the_catalogue_is_loading(
    qtbot: QtBot,
    dispatcher: UiDispatcher,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    world = build_world(FakeEvidence({}, {}))
    workspace = ProjectWorkspace(world.workflow)
    started = threading.Event()
    release = threading.Event()
    original = workspace.projects

    def delayed_projects() -> Sequence[ProjectSummary]:
        started.set()
        release.wait(10)
        return original()

    monkeypatch.setattr(workspace, "projects", delayed_projects)
    scheduler = ThreadPoolJobScheduler(max_workers=2, error_handler=ErrorHandler())
    errors: list[ErrorReport] = []
    runner = UiJobRunner(scheduler, dispatcher, errors.append)
    viewmodel = ProjectWorkspaceViewModel(workspace, runner)
    created: list[Project] = []
    viewmodel.created.connect(created.append)
    parent = QWidget()
    qtbot.addWidget(parent)
    parent.show()
    try:
        viewmodel.refresh()
        qtbot.waitUntil(started.is_set, timeout=1000)
        dialog = NewProjectDialog(viewmodel, parent)
        dialog.open()
        dialog.title.setText("Created while loading")
        assert dialog.create_button.isEnabled()
        dialog.create_button.click()
        assert not dialog.create_button.isEnabled()
        assert all(
            not field.isEnabled()
            for field in (
                dialog.title,
                dialog.client,
                dialog.profile,
                dialog.year,
                dialog.sponsored,
            )
        )
        dialog.reject()
        assert dialog.isVisible()
        qtbot.waitUntil(lambda: bool(created), timeout=2000)
        assert created[0].settings.title == "Created while loading"
        assert errors == []
    finally:
        release.set()
        qtbot.waitUntil(lambda: viewmodel._pending == 0, timeout=3000)
        scheduler.shutdown(timeout=3)


def test_create_continue_and_project_switch_preserve_the_active_draft(
    qtbot: QtBot,
    dispatcher: UiDispatcher,
) -> None:
    world = build_world(FakeEvidence({}, {}))
    errors: list[ErrorReport] = []
    runner = UiJobRunner(ImmediateJobScheduler(), dispatcher, errors.append)
    workspace = ProjectWorkspace(world.workflow)
    registry = UiRegistry()
    ControlCenterUiContributor(
        resolve=lambda: pytest.fail("connection is lazy"),
        sounds=lambda: pytest.fail("sounds are lazy"),
        review=lambda: pytest.fail("review is lazy"),
        thumbnail=lambda: pytest.fail("thumbnails are lazy"),
        brief_to_cut=lambda: BriefToCutViewModel(world.workflow, runner, StatusReporter()),
        projects=lambda: ProjectWorkspaceViewModel(workspace, runner),
    ).contribute(registry)
    window = MainWindow(registry)
    qtbot.addWidget(window)
    window.show()
    create = window.findChild(QAction, "studio.new_project")
    assert create is not None
    create.trigger()
    page = window._navigator.stack.currentWidget()
    assert isinstance(page, ProjectWorkspaceView)
    dialog = page._dialog
    assert dialog is not None
    dialog.title.setText("First video")
    dialog.create_button.click()
    editor = window._navigator.stack.currentWidget()
    assert isinstance(editor, BriefToCutView)
    identity = registry.context.project
    assert identity is not None
    assert identity.title == "First video"
    editor._script.setPlainText("An unsaved story that must survive navigation.")
    registry.context.navigate("control_center.home")
    registry.context.return_to_project()
    assert window._navigator.stack.currentWidget() is editor
    assert editor._script.toPlainText() == "An unsaved story that must survive navigation."

    other = workspace.create(ProjectSettings("", "Second video", "", "generic", 2026))
    assert isinstance(other, Ok)
    registry.context.navigate("control_center.projects")
    for row in range(page.projects.count()):
        if page.projects.item(row).data(Qt.ItemDataRole.UserRole) == other.value.project_id:
            page.projects.setCurrentRow(row)
    page._continue()
    assert window._navigator.stack.currentWidget() is editor
    assert registry.context.project == identity
    assert editor._has_unsaved_script()
    assert editor._banner.text()
    assert errors == []


@dataclass
class Studio:
    world: World
    workspace: ProjectWorkspace
    viewmodel: ProjectWorkspaceViewModel
    view: ProjectWorkspaceView
    opened: list[tuple[str, int, int | None]]
    errors: list[ErrorReport]


@pytest.fixture
def studio(qtbot: QtBot, dispatcher: UiDispatcher) -> Studio:
    world = build_world(FakeEvidence({}, {}))
    workspace = ProjectWorkspace(world.workflow)
    errors: list[ErrorReport] = []
    runner = UiJobRunner(ImmediateJobScheduler(), dispatcher, errors.append)
    viewmodel = ProjectWorkspaceViewModel(workspace, runner)
    opened: list[tuple[str, int, int | None]] = []
    view = ProjectWorkspaceView(
        viewmodel,
        StudioContext(),
        lambda project_id, step, tab: opened.append((project_id, step, tab)),
    )
    qtbot.addWidget(view)
    view.show()
    return Studio(world, workspace, viewmodel, view, opened, errors)


def _add(studio: Studio, title: str, client: str) -> str:
    created = studio.workspace.create(
        ProjectSettings("", title, client, "generic", 2026, sponsored=False)
    )
    assert isinstance(created, Ok)
    return created.value.project_id


def test_opening_a_catalogue_project_updates_the_editor_picker(
    studio: Studio, qtbot: QtBot
) -> None:
    _add(studio, "One video", "")
    _add(studio, "Another video", "")
    runner = UiJobRunner(ImmediateJobScheduler(), UiDispatcher(), studio.errors.append)
    viewmodel = BriefToCutViewModel(studio.world.workflow, runner, StatusReporter())
    view = BriefToCutView(viewmodel)
    qtbot.addWidget(view)
    assert view._projects.count() == 2
    target = str(view._projects.itemData(1))
    assert view._projects.currentData() != target
    viewmodel.open_project(target)
    assert view._projects.currentData() == target
    assert viewmodel.project_id == target
    assert studio.errors == []


def test_empty_studio_explains_how_to_start(studio: Studio) -> None:
    assert studio.view.list_body.currentWidget() is studio.view.list_empty
    assert studio.view.list_empty.title.text() == "No projects yet"
    assert studio.view.detail.currentWidget() is studio.view.detail_empty
    assert studio.view.new_button.isEnabled()
    assert studio.errors == []


def test_new_project_validates_title_persists_and_opens_the_workflow(
    studio: Studio, qtbot: QtBot
) -> None:
    studio.view.new_button.click()
    dialog = studio.view._dialog
    assert dialog is not None
    assert not dialog.create_button.isEnabled()
    dialog.title.setText("   ")
    assert not dialog.create_button.isEnabled()
    dialog.title.setText("  Market visit  ")
    assert dialog.create_button.isEnabled()
    dialog.create_button.click()

    assert len(studio.opened) == 1
    project_id, step, tab = studio.opened[0]
    saved = studio.world.workflow.open_project(project_id)
    assert isinstance(saved, Ok)
    assert saved.value.settings.title == "Market visit"
    assert saved.value.settings.format == "generic"
    assert not saved.value.settings.sponsored
    assert (step, tab) == (0, None)
    assert studio.view.projects.count() == 1
    closed_dialog = studio.view._dialog
    assert closed_dialog is None
    assert studio.errors == []


def test_reopening_and_repeated_clicks_keep_one_live_creation_dialog(
    studio: Studio, qtbot: QtBot
) -> None:
    studio.view.new_project()
    first = studio.view._dialog
    assert first is not None
    studio.view.new_project()
    current_dialog = studio.view._dialog
    assert current_dialog is first
    with qtbot.waitSignal(first.destroyed, timeout=1000):
        first.reject()
    closed_dialog = studio.view._dialog
    assert closed_dialog is None

    studio.view.new_project()
    second = studio.view._dialog
    assert second is not None and second is not first
    second.title.setText("Second attempt")
    second.create_button.click()

    assert len(studio.workspace.projects()) == 1
    assert len(studio.opened) == 1
    assert studio.errors == []


def test_search_and_continue_use_the_selected_real_project(studio: Studio, qtbot: QtBot) -> None:
    alpha = _add(studio, "Alpha recording", "North")
    beta = _add(studio, "Beta recording", "Acme")
    studio.viewmodel.refresh()
    assert studio.view.projects.count() == 2
    assert {studio.view.projects.item(i).data(Qt.ItemDataRole.UserRole) for i in range(2)} == {
        alpha,
        beta,
    }

    studio.view.search.setText("ACME")

    assert studio.view.projects.count() == 1
    assert studio.view.projects.item(0).data(Qt.ItemDataRole.UserRole) == beta
    overview = studio.view._overview
    assert overview is not None and overview.project_id == beta
    assert overview.title == "Beta recording"
    assert studio.view.detail.currentWidget() is studio.view.overview_scroll
    content = studio.view.overview_scroll.widget()
    assert content is not None
    assert any(label.text() == "Beta recording" for label in content.findChildren(QLabel))
    continue_button = next(
        button
        for button in content.findChildren(QPushButton)
        if button.property("role") == "primary"
    )
    continue_button.click()
    assert studio.opened == [(beta, 0, None)]

    studio.view.search.setText("missing project")
    assert studio.view.list_body.currentWidget() is studio.view.list_empty
    assert studio.view.list_empty.title.text() == "No matching projects"
    assert studio.view.detail.currentWidget() is studio.view.detail_empty
    empty_overview = studio.view._overview
    assert empty_overview is None


def test_overview_navigation_follows_saved_brief_state(studio: Studio, qtbot: QtBot) -> None:
    project_id = _add(studio, "Prepared idea", "")
    result = studio.world.workflow.extract_brief(project_id, "Ein Rundgang durch den Wochenmarkt.")
    assert isinstance(result, Ok)
    studio.viewmodel.refresh()

    overview = studio.view._overview
    assert overview is not None
    assert overview.project_id == project_id
    assert overview.next_step == 2
    content = studio.view.overview_scroll.widget()
    assert content is not None
    continue_button = next(
        button
        for button in content.findChildren(QPushButton)
        if button.property("role") == "primary"
    )
    continue_button.click()

    assert studio.opened == [(project_id, 2, 0)]
    assert studio.errors == []


def test_missing_project_error_restores_controls_and_clears_old_detail(studio: Studio) -> None:
    project_id = _add(studio, "Deleted project", "")
    studio.viewmodel.refresh()
    initial_overview = studio.view._overview
    assert initial_overview is not None
    studio.world.projects.delete(project_id)
    busy: list[bool] = []
    studio.viewmodel.busy_changed.connect(busy.append)

    studio.viewmodel.select(project_id)

    assert studio.view.error.text()
    assert studio.view.error.isVisibleTo(studio.view)
    empty_overview = studio.view._overview
    assert empty_overview is None
    assert studio.view.detail.currentWidget() is studio.view.detail_empty
    assert busy == [True, False]
    assert studio.view.refresh_button.isEnabled()
    assert studio.view.new_button.isEnabled()
    assert not studio.view.activity.isVisibleTo(studio.view)
    assert studio.errors == []


def test_unexpected_background_failure_can_be_retried(
    studio: Studio, monkeypatch: pytest.MonkeyPatch
) -> None:
    project_id = _add(studio, "Still available", "")
    busy: list[bool] = []
    studio.viewmodel.busy_changed.connect(busy.append)

    def fail() -> None:
        raise OSError("private store failure details")

    monkeypatch.setattr(studio.world.store, "list", fail)
    studio.viewmodel.refresh()

    assert studio.view.error.text()
    assert "private store failure details" not in studio.view.error.text()
    assert busy == [True, False]
    assert studio.view.refresh_button.isEnabled()
    assert not studio.view.activity.isVisibleTo(studio.view)
    assert studio.errors == []

    monkeypatch.undo()
    studio.viewmodel.refresh()

    assert not studio.view.error.isVisibleTo(studio.view)
    assert studio.view._overview is not None
    assert studio.view._overview.project_id == project_id
    assert busy == [True, False, True, False]


def test_refresh_immediately_removes_actions_based_on_cached_project_state(
    studio: Studio, qtbot: QtBot, dispatcher: UiDispatcher, monkeypatch: pytest.MonkeyPatch
) -> None:
    project_id = _add(studio, "An evolving production", "")
    studio.viewmodel.refresh()
    assert studio.view._overview is not None
    assert studio.view._overview.next_step == 0
    result = studio.world.workflow.extract_brief(
        project_id, "Ein Besuch in einer kleinen Werkstatt."
    )
    assert isinstance(result, Ok)
    release = threading.Event()
    original = studio.workspace.projects

    def delayed() -> Sequence[ProjectSummary]:
        release.wait(3)
        return original()

    monkeypatch.setattr(studio.workspace, "projects", delayed)
    scheduler = ThreadPoolJobScheduler(max_workers=2, error_handler=ErrorHandler())
    studio.viewmodel._jobs = UiJobRunner(scheduler, dispatcher, studio.errors.append)
    try:
        studio.viewmodel.refresh()
        assert studio.view._overview is None
        studio.view._continue()
        assert studio.opened == []
        release.set()
        qtbot.waitUntil(lambda: studio.view._overview is not None, timeout=3000)
        assert studio.view._overview.next_step == 2
    finally:
        release.set()
        qtbot.waitUntil(lambda: studio.viewmodel._pending == 0, timeout=3000)
        scheduler.shutdown(timeout=3)


@pytest.mark.parametrize("leave_page", [False, True])
def test_keyboard_activation_opens_actual_item_only_if_user_stays_on_the_page(
    studio: Studio,
    qtbot: QtBot,
    dispatcher: UiDispatcher,
    monkeypatch: pytest.MonkeyPatch,
    leave_page: bool,
) -> None:
    _add(studio, "First project", "")
    target_id = _add(studio, "Second project", "")
    studio.viewmodel.refresh()
    target = next(
        studio.view.projects.item(row)
        for row in range(studio.view.projects.count())
        if studio.view.projects.item(row).data(Qt.ItemDataRole.UserRole) == target_id
    )
    studio.view.projects.setCurrentRow(1 - studio.view.projects.row(target))
    release = threading.Event()
    original = studio.workspace.overview

    def delayed(project_id: str) -> Result[ProjectOverview, NotFoundError]:
        release.wait(3)
        return original(project_id)

    monkeypatch.setattr(studio.workspace, "overview", delayed)
    scheduler = ThreadPoolJobScheduler(max_workers=2, error_handler=ErrorHandler())
    studio.viewmodel._jobs = UiJobRunner(scheduler, dispatcher, studio.errors.append)
    try:
        studio.view.projects.itemActivated.emit(target)
        assert studio.opened == []
        if leave_page:
            studio.view.hide()
        release.set()
        qtbot.waitUntil(lambda: studio.viewmodel._pending == 0, timeout=3000)
        assert studio.opened == ([] if leave_page else [(target_id, 0, None)])
        assert studio.errors == []
    finally:
        release.set()
        qtbot.waitUntil(lambda: studio.viewmodel._pending == 0, timeout=3000)
        scheduler.shutdown(timeout=3)


def test_long_project_identity_stays_inside_its_overview_and_retains_full_tooltip(
    studio: Studio, qtbot: QtBot
) -> None:
    title = "Project_" + "W" * 300
    client = "Client_" + "W" * 250
    _add(studio, title, client)
    studio.view.resize(740, 600)
    studio.viewmodel.refresh()
    qtbot.wait(30)

    assert studio.view.overview_scroll.horizontalScrollBar().maximum() == 0
    assert title in studio.view.projects.item(0).toolTip()
    assert client in studio.view.projects.item(0).toolTip()
    content = studio.view.overview_scroll.widget()
    assert content is not None
    title_label = next(
        label for label in content.findChildren(QLabel) if label.accessibleName() == title
    )
    assert title_label.textFormat() is Qt.TextFormat.PlainText
    assert (
        title_label.fontMetrics().horizontalAdvance(title_label.text())
        <= title_label.contentsRect().width()
    )


def test_cancelled_activation_explains_retry_and_cannot_open_on_a_later_refresh(
    studio: Studio, monkeypatch: pytest.MonkeyPatch
) -> None:
    project_id = _add(studio, "Cancelled overview", "")
    studio.viewmodel.refresh()

    def cancelled(_project_id: str) -> Result[ProjectOverview, NotFoundError]:
        raise OperationCancelledError("Cancelled by the user")

    monkeypatch.setattr(studio.workspace, "overview", cancelled)
    studio.viewmodel.select(project_id)
    studio.view.projects.itemActivated.emit(studio.view.projects.item(0))

    assert "cancelled" in studio.view.error.text()
    assert studio.view._pending_activation == ""
    assert studio.view.refresh_button.isEnabled()
    assert studio.opened == []
    monkeypatch.undo()
    studio.viewmodel.refresh()
    assert studio.view._overview is not None
    assert studio.opened == []
