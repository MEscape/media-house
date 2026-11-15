"""Session appearance and contributed tools, without owning application configuration I/O."""

from collections.abc import Sequence
from functools import partial
from typing import override

from PySide6.QtCore import Qt
from PySide6.QtGui import QShowEvent
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from media_house.presentation.components.studio import (
    Disclosure,
    PageHeader,
    Spacing,
    Surface,
    action_button,
    text_label,
)
from media_house.presentation.extension import UiRegistry
from media_house.presentation.styling import ThemeManager
from media_house.shared.configuration import Theme


class PreferencesView(QScrollArea):
    def __init__(
        self,
        theme: ThemeManager,
        registry: UiRegistry,
        configuration: Sequence[tuple[str, str]] = (),
    ) -> None:
        super().__init__()
        self._theme = theme
        self.setWidgetResizable(True)
        self.setFrameShape(QScrollArea.Shape.NoFrame)
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(Spacing.PAGE, Spacing.PAGE, Spacing.PAGE, Spacing.PAGE)
        layout.setSpacing(Spacing.PAGE)
        layout.addWidget(
            PageHeader("Settings", "Make the studio comfortable and manage your connected tools.")
        )
        appearance = Surface()
        appearance.body.addWidget(text_label("Appearance", "heading"))
        appearance.body.addWidget(
            text_label("Choose a theme, or follow your system appearance.", "muted")
        )
        self.appearance = QComboBox()
        self.appearance.setAccessibleName("Application appearance")
        self.appearance.setMaximumWidth(360)
        for title, choice in (
            ("Use system appearance", Theme.SYSTEM),
            ("Light", Theme.LIGHT),
            ("Dark", Theme.DARK),
        ):
            self.appearance.addItem(title, choice)
        self.appearance.setCurrentIndex(self.appearance.findData(theme.theme))
        self.appearance.currentIndexChanged.connect(self._change_theme)
        appearance.body.addWidget(self.appearance)
        appearance.body.addWidget(
            text_label(
                "Appearance changes apply to this session. "
                "Startup preferences come from application configuration.",
                "muted",
            )
        )
        layout.addWidget(appearance)
        tools = Surface()
        tools.body.addWidget(text_label("Connections and tools", "heading"))
        for view in sorted(registry.views, key=lambda v: v.order):
            if view.group == "Tools" and view.id != "core.settings":
                row = QHBoxLayout()
                row.setSpacing(Spacing.SECTION)
                copy = QVBoxLayout()
                copy.setSpacing(4)
                copy.addWidget(text_label(view.title, "heading"))
                if view.description:
                    copy.addWidget(text_label(view.description, "muted"))
                row.addLayout(copy, 1)
                button = action_button(
                    "Open", partial(registry.context.navigate, view.id), "secondary"
                )
                button.setAccessibleName(f"Open {view.title}")
                row.addWidget(button, 0, Qt.AlignmentFlag.AlignVCenter)
                tools.body.addLayout(row)
        layout.addWidget(tools)
        shortcuts = Surface()
        shortcuts.body.addWidget(text_label("Keyboard navigation", "heading"))
        shortcuts.body.addWidget(
            text_label(
                "Ctrl+K  Find a page\nAlt+1…9  Open a destination\n"
                "Ctrl+N  New video project\nF5  Refresh media\nCtrl+Q  Quit",
                "muted",
            )
        )
        layout.addWidget(shortcuts)
        if configuration:
            technical = QWidget()
            form = QFormLayout(technical)
            form.setContentsMargins(0, 0, 0, 0)
            form.setSpacing(Spacing.CONTROL)
            for name, value in configuration:
                form.addRow(name, text_label(value))
            layout.addWidget(Disclosure("Application details", technical))
        layout.addStretch(1)
        self.setWidget(content)

    def _change_theme(self, _index: int) -> None:
        self._theme.apply(Theme(self.appearance.currentData()))

    @override
    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        self.appearance.blockSignals(True)
        self.appearance.setCurrentIndex(self.appearance.findData(self._theme.theme))
        self.appearance.blockSignals(False)
