"""Theme tokens + one stylesheet template. Widgets never carry their own stylesheets."""

from dataclasses import asdict, dataclass
from importlib import resources
from string import Template

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication

from media_house.shared.configuration import Theme


@dataclass(frozen=True, slots=True)
class ThemeTokens:
    background: str
    surface: str
    text: str
    text_muted: str
    accent: str
    accent_text: str
    border: str
    #: Status roles: always paired with a text label, never colour alone.
    success: str
    warning: str
    danger: str
    surface_alt: str
    surface_hover: str = "#e8efee"
    surface_pressed: str = "#dce8e6"
    accent_hover: str = "#095b63"
    accent_pressed: str = "#074c53"
    accent_soft: str = "#e1f1ef"
    accent_soft_text: str = "#145d64"
    sidebar: str = "#edf2f1"
    text_disabled: str = "#8993a2"
    danger_hover: str = "#b42333"


LIGHT = ThemeTokens(
    "#f5f7f7",
    "#ffffff",
    "#202a30",
    "#566773",
    "#0b6972",
    "#ffffff",
    "#dce1e8",
    success="#23754a",
    warning="#916311",
    danger="#c52f40",
    surface_alt="#f0f5f4",
)
DARK = ThemeTokens(
    "#141b1f",
    "#1b2429",
    "#eef0f5",
    "#a0a9b8",
    "#79d4d3",
    "#10272b",
    "#344249",
    success="#7ace9b",
    warning="#e3bc70",
    danger="#ff8e9a",
    surface_alt="#222e34",
    surface_hover="#2b3a41",
    surface_pressed="#364951",
    accent_hover="#94e1df",
    accent_pressed="#b3eae6",
    accent_soft="#223e43",
    accent_soft_text="#b2e7e3",
    sidebar="#172126",
    text_disabled="#687384",
    danger_hover="#ffacb5",
)


class ThemeManager:
    def __init__(self, app: QApplication, initial: Theme) -> None:
        self._app = app
        self._template = Template(
            resources.files("media_house.presentation")
            .joinpath("resources/styles/base.qss")
            .read_text(encoding="utf-8"),
        )
        self._theme = initial
        self._resolved = LIGHT
        app.setStyle("Fusion")
        font = QFontDatabase.systemFont(QFontDatabase.SystemFont.GeneralFont)
        font.setPointSizeF(10.0)
        app.setFont(font)
        app.styleHints().colorSchemeChanged.connect(self._system_theme_changed)
        self.apply(initial)

    @property
    def theme(self) -> Theme:
        return self._theme

    @property
    def resolved_tokens(self) -> ThemeTokens:
        return self._resolved

    def apply(self, theme: Theme) -> None:
        self._theme = theme
        self._resolved = self._resolve(theme)
        self._app.setPalette(self._palette(self._resolved))
        self._app.setStyleSheet(self._template.substitute(asdict(self._resolved)))

    def _system_theme_changed(self, _scheme: Qt.ColorScheme) -> None:
        if self._theme is Theme.SYSTEM:
            self.apply(Theme.SYSTEM)

    @staticmethod
    def _palette(tokens: ThemeTokens) -> QPalette:
        palette = QPalette()
        colors = {
            QPalette.ColorRole.Window: tokens.background,
            QPalette.ColorRole.WindowText: tokens.text,
            QPalette.ColorRole.Base: tokens.surface,
            QPalette.ColorRole.AlternateBase: tokens.surface_alt,
            QPalette.ColorRole.Text: tokens.text,
            QPalette.ColorRole.Button: tokens.surface,
            QPalette.ColorRole.ButtonText: tokens.text,
            QPalette.ColorRole.Highlight: tokens.accent,
            QPalette.ColorRole.HighlightedText: tokens.accent_text,
            QPalette.ColorRole.ToolTipBase: tokens.surface,
            QPalette.ColorRole.ToolTipText: tokens.text,
            QPalette.ColorRole.PlaceholderText: tokens.text_muted,
            QPalette.ColorRole.Link: tokens.accent_soft_text,
            QPalette.ColorRole.LinkVisited: tokens.accent_soft_text,
            QPalette.ColorRole.Light: tokens.surface_hover,
            QPalette.ColorRole.Midlight: tokens.surface_alt,
            QPalette.ColorRole.Mid: tokens.border,
            QPalette.ColorRole.Dark: tokens.border,
            QPalette.ColorRole.Shadow: tokens.border,
        }
        for role, value in colors.items():
            palette.setColor(role, QColor(value))
        for role in (
            QPalette.ColorRole.WindowText,
            QPalette.ColorRole.Text,
            QPalette.ColorRole.ButtonText,
            QPalette.ColorRole.PlaceholderText,
        ):
            palette.setColor(QPalette.ColorGroup.Disabled, role, QColor(tokens.text_disabled))
        palette.setColor(
            QPalette.ColorGroup.Disabled, QPalette.ColorRole.Highlight, QColor(tokens.surface_hover)
        )
        palette.setColor(
            QPalette.ColorGroup.Disabled,
            QPalette.ColorRole.HighlightedText,
            QColor(tokens.text_disabled),
        )
        return palette

    def _resolve(self, theme: Theme) -> ThemeTokens:
        if theme is Theme.DARK:
            return DARK
        if theme is Theme.LIGHT:
            return LIGHT
        scheme = self._app.styleHints().colorScheme()
        return DARK if scheme == Qt.ColorScheme.Dark else LIGHT
