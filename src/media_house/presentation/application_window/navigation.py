"""Navigation list + lazily created pages."""

from collections.abc import Sequence
from typing import cast, override

from PySide6.QtCore import QEvent, QSize, Qt
from PySide6.QtGui import QKeySequence, QResizeEvent, QShortcut
from PySide6.QtWidgets import (
    QDockWidget,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QStyle,
    QStyleOptionButton,
    QVBoxLayout,
    QWidget,
)

from media_house.presentation import strings
from media_house.presentation.components.studio import Spacing, text_label
from media_house.presentation.extension import ViewContribution
from media_house.presentation.qt.studio_context import ProjectIdentity, StudioContext

_GROUP_ORDER = {"Workspace": 0, "Create": 1, "Finish": 2, "Tools": 3}
_VIEW_ROLE = Qt.ItemDataRole.UserRole


class _ProjectContextButton(QPushButton):
    """Keep a complete project name accessible while adapting its visible text to the sidebar."""

    def __init__(self, text: str) -> None:
        super().__init__(text)
        self._full_text = text
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)

    def set_full_text(self, text: str) -> None:
        self._full_text = text
        self._elide()

    def _elide(self) -> None:
        option = QStyleOptionButton()
        self.initStyleOption(option)
        contents = self.style().subElementRect(
            QStyle.SubElement.SE_PushButtonContents, option, self
        )
        text = self.fontMetrics().elidedText(
            self._full_text, Qt.TextElideMode.ElideRight, max(0, contents.width())
        )
        if text != self.text():
            self.setText(text)

    @override
    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._elide()

    @override
    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange) and hasattr(
            self, "_full_text"
        ):
            self._elide()


class ViewNavigator:
    """Owns the central stacked widget and the navigation dock. Pages are built on first visit."""

    def __init__(
        self,
        views: Sequence[ViewContribution],
        parent: QMainWindow,
        context: StudioContext | None = None,
    ) -> None:
        self._views = tuple(sorted(views, key=lambda v: (_GROUP_ORDER.get(v.group, 4), v.order)))
        self._pages: dict[str, QWidget] = {}
        self._context = context or StudioContext()
        self.stack = QStackedWidget()
        self.stack.setObjectName("studioContent")
        sidebar = QWidget()
        sidebar.setObjectName("studioSidebar")
        sidebar.setProperty("role", "sidebar")
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(Spacing.SECTION, Spacing.PAGE, Spacing.SECTION, Spacing.SECTION)
        layout.setSpacing(Spacing.CONTROL)
        layout.addWidget(text_label("Media House", "heading"))
        layout.addWidget(text_label("CREATOR STUDIO", "eyebrow"))
        self.search = QLineEdit()
        self.search.setPlaceholderText("Go to…")
        self.search.setAccessibleName("Find a page")
        self.search.setClearButtonEnabled(True)
        self.search.setToolTip("Find a page (Ctrl+K)")
        layout.addWidget(self.search)
        self._list = QListWidget()
        self._list.setAccessibleName(strings.DOCK_NAVIGATION)
        self._list.setObjectName("studioNavigation")
        self._list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._list.setSpacing(2)
        previous_group = ""
        for view in self._views:
            if view.group and view.group != previous_group:
                heading = QListWidgetItem(view.group.upper())
                heading.setFlags(Qt.ItemFlag.NoItemFlags)
                heading.setSizeHint(QSize(0, 28))
                font = heading.font()
                font.setPointSize(8)
                font.setBold(True)
                heading.setFont(font)
                self._list.addItem(heading)
            item = QListWidgetItem(view.title)
            item.setData(_VIEW_ROLE, view.id)
            item.setToolTip(view.description or view.title)
            item.setSizeHint(QSize(0, 36))
            self._list.addItem(item)
            previous_group = view.group
        self._list.currentRowChanged.connect(self._show)
        layout.addWidget(self._list, 1)
        self.no_results = text_label("No matching pages. Try another name.", "muted")
        self.no_results.hide()
        layout.addWidget(self.no_results)
        self.advanced_button = QPushButton("Advanced tools")
        self.advanced_button.setAccessibleName("Show advanced tools")
        self.advanced_button.setProperty("role", "tertiary")
        self.advanced_button.setCheckable(True)
        self.advanced_button.toggled.connect(lambda _checked: self._filter(self.search.text()))
        self.advanced_button.setVisible(any(v.advanced for v in self._views))
        layout.addWidget(self.advanced_button)
        layout.addWidget(text_label("CURRENT PROJECT", "eyebrow"))
        self.project_button = _ProjectContextButton("No project open")
        self.project_button.setProperty("role", "projectContext")
        self.project_button.setAccessibleName("Return to current project")
        self.project_button.setEnabled(False)
        self.project_button.clicked.connect(self._context.return_to_project)
        layout.addWidget(self.project_button)

        self.dock = QDockWidget(strings.DOCK_NAVIGATION, parent)
        self.dock.setObjectName("dock-navigation")
        self.dock.setAllowedAreas(Qt.DockWidgetArea.LeftDockWidgetArea)
        self.dock.setFeatures(QDockWidget.DockWidgetFeature.NoDockWidgetFeatures)
        self.dock.setTitleBarWidget(QWidget())
        self.dock.setWidget(sidebar)
        self.dock.setMinimumWidth(224)
        self.dock.setMaximumWidth(260)
        self.search.textChanged.connect(self._filter)
        self.search.returnPressed.connect(self._open_first_match)
        self._context.navigation_requested.connect(self.navigate)
        self._context.project_changed.connect(self._project_changed)
        if self._context.project is not None:
            self._project_changed(self._context.project)
        shortcut = QShortcut(QKeySequence("Ctrl+K"), parent)
        shortcut.activated.connect(self._focus_search)
        escape = QShortcut(QKeySequence("Escape"), self.search)
        escape.setContext(Qt.ShortcutContext.WidgetShortcut)
        escape.activated.connect(self.search.clear)
        shortcut_views = [
            view for view in self._views if not view.advanced and not view.requires_project
        ]
        for index, view in enumerate(shortcut_views[:9], start=1):
            shortcut = QShortcut(QKeySequence(f"Alt+{index}"), parent)
            shortcut.activated.connect(lambda view_id=view.id: self.navigate(view_id))

        if self._views:
            self._filter("")
            self.navigate(self._views[0].id)

    def navigate(self, view_id: str) -> None:
        for row in range(self._list.count()):
            item = self._list.item(row)
            if item.data(_VIEW_ROLE) == view_id:
                self.search.clear()
                view = next(v for v in self._views if v.id == view_id)
                if view.advanced:
                    self.advanced_button.setChecked(True)
                if self._list.currentRow() == row:
                    self._show(row)
                else:
                    self._list.setCurrentRow(row)
                return

    def _focus_search(self) -> None:
        self.search.setFocus()
        self.search.selectAll()

    def can_close(self) -> bool:
        return all(
            view.close_guard is None or view.close_guard()
            for view in self._views
            if view.id in self._pages
        )

    def _project_changed(self, identity: ProjectIdentity) -> None:
        title = identity.title
        self.project_button.set_full_text(title)
        self.project_button.setToolTip(f"Return to {title}")
        self.project_button.setAccessibleName(f"Return to {title}")
        self.project_button.setEnabled(True)
        self._filter(self.search.text())

    def _filter(self, text: str) -> None:
        matched = 0
        heading: QListWidgetItem | None = None
        group_visible = False
        for row in range(self._list.count()):
            item = self._list.item(row)
            if not item.data(_VIEW_ROLE):
                if heading is not None:
                    heading.setHidden(bool(text) or not group_visible)
                heading = item
                group_visible = False
                continue
            view = next(v for v in self._views if v.id == item.data(_VIEW_ROLE))
            visible = text.casefold() in f"{view.title} {view.group} {view.description}".casefold()
            if view.advanced and not text and not self.advanced_button.isChecked():
                visible = False
            if view.requires_project and self._context.project is None and not text:
                visible = False
            item.setHidden(not visible)
            group_visible |= visible
            matched += visible
        if heading is not None:
            heading.setHidden(bool(text) or not group_visible)
        self.no_results.setVisible(matched == 0)

    def _open_first_match(self) -> None:
        for row in range(self._list.count()):
            item = self._list.item(row)
            if not item.isHidden() and item.data(_VIEW_ROLE):
                self.navigate(str(item.data(_VIEW_ROLE)))
                self._focus_current_page()
                return

    def _focus_current_page(self) -> None:
        page = self.stack.currentWidget()
        if page is not None:
            # Qt may return no saved focus even though the generated binding stub omits None.
            saved = cast("QWidget | None", page.focusWidget())
            if (
                saved is not None
                and (saved is page or page.isAncestorOf(saved))
                and saved.isEnabled()
                and saved.isVisibleTo(page)
                and saved.focusPolicy() != Qt.FocusPolicy.NoFocus
            ):
                saved.setFocus(Qt.FocusReason.ShortcutFocusReason)
                return
            candidate = page.nextInFocusChain()
            while candidate is not None and candidate is not page:
                if (
                    page.isAncestorOf(candidate)
                    and candidate.isEnabled()
                    and candidate.isVisibleTo(page)
                    and candidate.focusPolicy() & Qt.FocusPolicy.TabFocus
                ):
                    candidate.setFocus(Qt.FocusReason.ShortcutFocusReason)
                    return
                candidate = candidate.nextInFocusChain()
        self._list.setFocus(Qt.FocusReason.ShortcutFocusReason)

    def _show(self, row: int) -> None:
        if not 0 <= row < self._list.count():
            return
        view_id = self._list.item(row).data(_VIEW_ROLE)
        view = next((v for v in self._views if v.id == view_id), None)
        if view is None:
            return
        page = self._pages.get(view.id)
        if page is None:
            page = view.factory()
            layout = page.layout()
            if view.group and layout is not None:
                layout.setContentsMargins(Spacing.PAGE, Spacing.PAGE, Spacing.PAGE, Spacing.PAGE)
                layout.setSpacing(Spacing.CONTROL)
            self._pages[view.id] = page
            self.stack.addWidget(page)
        self.stack.setCurrentWidget(page)
