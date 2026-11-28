"""The application shell routes generic contributed pages without knowing feature modules."""

from collections.abc import Callable
from dataclasses import dataclass

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel, QLineEdit, QListWidgetItem, QPushButton, QVBoxLayout, QWidget
from pytestqt.qtbot import QtBot

from media_house.presentation.application_window.main_window import MainWindow
from media_house.presentation.application_window.navigation import ViewNavigator
from media_house.presentation.extension import UiRegistry, ViewContribution
from media_house.presentation.qt.studio_context import ProjectIdentity

pytestmark = pytest.mark.presentation


@dataclass
class Shell:
    registry: UiRegistry
    window: MainWindow
    navigator: ViewNavigator
    created: dict[str, list[QWidget]]


def _factory(identity: str, created: dict[str, list[QWidget]]) -> Callable[[], QWidget]:
    def build() -> QWidget:
        page = QWidget()
        page.setObjectName(identity)
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel(identity))
        created.setdefault(identity, []).append(page)
        return page

    return build


@pytest.fixture
def shell(qtbot: QtBot) -> Shell:
    registry = UiRegistry()
    created: dict[str, list[QWidget]] = {}
    specifications = (
        ("delivery", "Delivery", "Finish", 10, False, "Review production packages"),
        ("diagnostics", "Diagnostics", "Tools", 10, True, "Inspect engine adapters"),
        ("story", "Story", "Create", 20, False, "Write the script"),
        ("projects", "Projects", "Workspace", 20, False, "Find existing productions"),
        ("home", "Home", "Workspace", 0, False, "Continue recent work"),
        ("media", "Media", "Create", 10, False, "Find recordings"),
    )
    for identity, title, group, order, advanced, description in specifications:
        registry.add_view(
            ViewContribution(
                identity,
                title,
                _factory(identity, created),
                group=group,
                order=order,
                advanced=advanced,
                description=description,
            )
        )
    window = MainWindow(registry)
    qtbot.addWidget(window)
    window.show()
    return Shell(registry, window, window._navigator, created)


def _items(navigator: ViewNavigator) -> list[QListWidgetItem]:
    return [navigator._list.item(row) for row in range(navigator._list.count())]


def _item(navigator: ViewNavigator, identity: str) -> QListWidgetItem:
    return next(
        item for item in _items(navigator) if item.data(Qt.ItemDataRole.UserRole) == identity
    )


def _current_name(navigator: ViewNavigator) -> str:
    page = navigator.stack.currentWidget()
    assert page is not None
    return page.objectName()


def test_groups_and_order_are_respected_without_eager_page_creation(shell: Shell) -> None:
    pages = [
        item.data(Qt.ItemDataRole.UserRole)
        for item in _items(shell.navigator)
        if item.data(Qt.ItemDataRole.UserRole)
    ]
    assert pages == ["home", "projects", "media", "story", "delivery", "diagnostics"]
    assert _current_name(shell.navigator) == "home"
    assert list(shell.created) == ["home"]
    assert shell.navigator.stack.count() == 1
    headings = [item for item in _items(shell.navigator) if not item.data(Qt.ItemDataRole.UserRole)]
    assert [item.text() for item in headings] == ["WORKSPACE", "CREATE", "FINISH", "TOOLS"]
    assert all(item.flags() == Qt.ItemFlag.NoItemFlags for item in headings)
    assert _item(shell.navigator, "diagnostics").isHidden()


def test_search_finds_hidden_advanced_tools_by_description_and_enter_opens_them(
    shell: Shell,
) -> None:
    shell.navigator.search.setText("ADAPTERS")
    assert not _item(shell.navigator, "diagnostics").isHidden()
    assert all(
        item.isHidden()
        for item in _items(shell.navigator)
        if item.data(Qt.ItemDataRole.UserRole) != "diagnostics"
    )
    assert "diagnostics" not in shell.created

    QTest.keyClick(shell.navigator.search, Qt.Key.Key_Return)

    assert _current_name(shell.navigator) == "diagnostics"
    assert shell.navigator.search.text() == ""
    assert shell.navigator.advanced_button.isChecked()
    assert len(shell.created["diagnostics"]) == 1
    assert shell.navigator.stack.count() == 2


def test_repeated_navigation_preserves_one_widget_and_its_local_state(shell: Shell) -> None:
    shell.registry.context.navigate("story")
    story = shell.navigator.stack.currentWidget()
    assert story is not None
    story.setProperty("draft", "unsaved story text")
    shell.registry.context.navigate("media")
    shell.registry.context.navigate("story")

    assert shell.navigator.stack.currentWidget() is story
    assert story.property("draft") == "unsaved story text"
    assert len(shell.created["story"]) == 1
    assert len(shell.created["media"]) == 1
    assert shell.navigator.stack.count() == 3


def test_current_project_button_returns_to_the_registered_project_route(shell: Shell) -> None:
    assert not shell.navigator.project_button.isEnabled()
    title = "A long project title that must retain its complete tooltip"
    shell.registry.context.set_project(
        ProjectIdentity("project-1", title, "recording-1"), view_id="story"
    )
    assert shell.navigator.project_button.isEnabled()
    assert title in shell.navigator.project_button.toolTip()
    assert len(shell.navigator.project_button.text()) < len(title)
    shell.registry.context.navigate("media")

    shell.navigator.project_button.click()

    assert _current_name(shell.navigator) == "story"
    assert shell.registry.context.project == ProjectIdentity("project-1", title, "recording-1")
    assert len(shell.created["story"]) == 1


def test_no_search_results_and_unknown_routes_preserve_the_current_page(shell: Shell) -> None:
    original = shell.navigator.stack.currentWidget()
    shell.navigator.search.setText("no such workspace")
    assert shell.navigator.no_results.isVisibleTo(shell.window)
    QTest.keyClick(shell.navigator.search, Qt.Key.Key_Return)
    assert shell.navigator.stack.currentWidget() is original
    shell.registry.context.navigate("missing-contribution")
    assert shell.navigator.stack.currentWidget() is original

    shell.navigator.search.clear()

    assert not shell.navigator.no_results.isVisibleTo(shell.window)
    assert not _item(shell.navigator, "home").isHidden()
    assert shell.navigator.stack.count() == 1


def test_advanced_disclosure_changes_visibility_without_building_pages(shell: Shell) -> None:
    shell.navigator.advanced_button.click()
    assert not _item(shell.navigator, "diagnostics").isHidden()
    assert list(shell.created) == ["home"]
    shell.navigator.advanced_button.click()
    assert _item(shell.navigator, "diagnostics").isHidden()
    assert list(shell.created) == ["home"]


def test_close_guard_can_keep_a_loaded_page_open(qtbot: QtBot) -> None:
    registry = UiRegistry()
    allow_close = [False]
    registry.add_view(
        ViewContribution("draft", "Draft", QWidget, close_guard=lambda: allow_close[0])
    )
    window = MainWindow(registry)
    qtbot.addWidget(window)
    window.show()
    assert not window.close()
    assert window.isVisible()
    allow_close[0] = True
    assert window.close()
    assert not window.isVisible()


def test_search_enter_focuses_content_and_restores_last_editing_field(
    shell: Shell, qtbot: QtBot
) -> None:
    shell.navigator.navigate("story")
    page = shell.navigator.stack.currentWidget()
    assert page is not None
    first = QPushButton("Start")
    second = QLineEdit()
    page.layout().addWidget(first)
    page.layout().addWidget(second)
    qtbot.waitUntil(first.isVisible)
    shell.navigator.navigate("home")
    shell.navigator.search.setFocus()
    shell.navigator.search.setText("story")
    QTest.keyClick(shell.navigator.search, Qt.Key.Key_Return)

    assert page.isAncestorOf(shell.window.focusWidget())
    assert shell.window.focusWidget() is not shell.navigator.stack
    second.setFocus()
    shell.navigator.navigate("home")
    shell.navigator.search.setFocus()
    shell.navigator.search.setText("story")
    QTest.keyClick(shell.navigator.search, Qt.Key.Key_Return)

    assert second.hasFocus()


def test_search_enter_without_focusable_content_returns_to_named_navigation(shell: Shell) -> None:
    shell.navigator.search.setFocus()
    shell.navigator.search.setText("delivery")
    QTest.keyClick(shell.navigator.search, Qt.Key.Key_Return)

    assert shell.navigator._list.hasFocus()
