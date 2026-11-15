"""Small, shared native widgets for the studio. Appearance comes from theme roles."""

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)


class Spacing:
    SMALL = 8
    CONTROL = 12
    SECTION = 16
    PAGE = 24
    LARGE = 32


def text_label(text: str, role: str = "", *, wrap: bool = True) -> QLabel:
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(wrap)
    if role:
        label.setProperty("role", role)
    return label


def action_button(text: str, callback: Callable[[], None], role: str = "secondary") -> QPushButton:
    button = QPushButton(text)
    button.setAccessibleName(text)
    button.setProperty("role", role)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.clicked.connect(callback)
    return button


class PageHeader(QWidget):
    def __init__(self, title: str, subtitle: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setProperty("role", "pageHeader")
        self.action_layout = QHBoxLayout()
        self.action_layout.setSpacing(Spacing.SMALL)
        copy = QVBoxLayout()
        copy.setSpacing(Spacing.SMALL)
        self.title = text_label(title, "title")
        self.subtitle = text_label(subtitle, "muted")
        copy.addWidget(self.title)
        copy.addWidget(self.subtitle)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, Spacing.SMALL)
        layout.addLayout(copy, 1)
        layout.addLayout(self.action_layout)


class Surface(QFrame):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setProperty("role", "card")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(Spacing.PAGE, Spacing.PAGE, Spacing.PAGE, Spacing.PAGE)
        self.body.setSpacing(Spacing.SECTION)


class EmptyState(QWidget):
    def __init__(
        self,
        title: str,
        detail: str,
        action: str = "",
        callback: Callable[[], None] | None = None,
    ) -> None:
        super().__init__()
        self.setAccessibleName(title)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(Spacing.LARGE, Spacing.LARGE, Spacing.LARGE, Spacing.LARGE)
        layout.setSpacing(Spacing.SECTION)
        layout.addStretch(1)
        self.title = text_label(title, "heading")
        self.detail = text_label(detail, "muted")
        for label in (self.title, self.detail):
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(label)
        if action and callback is not None:
            layout.addWidget(
                action_button(action, callback, "primary"), 0, Qt.AlignmentFlag.AlignHCenter
            )
        layout.addStretch(1)


class Disclosure(QWidget):
    """Keep optional controls in the widget tree without consuming the default workspace."""

    def __init__(self, title: str, content: QWidget, *, expanded: bool = False) -> None:
        super().__init__()
        self.toggle = QToolButton()
        self.toggle.setText(title)
        self.toggle.setAccessibleName(title)
        self.toggle.setCheckable(True)
        self.toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.content = content
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(Spacing.CONTROL)
        layout.addWidget(self.toggle, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(content)
        self.toggle.toggled.connect(self._expand)
        self.toggle.setChecked(expanded)
        self._expand(expanded)

    def _expand(self, expanded: bool) -> None:
        self.toggle.setArrowType(Qt.ArrowType.DownArrow if expanded else Qt.ArrowType.RightArrow)
        self.toggle.setAccessibleDescription("Expanded" if expanded else "Collapsed")
        self.content.setVisible(expanded)
