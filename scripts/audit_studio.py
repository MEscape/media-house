"""Capture the running native studio against isolated, deterministic project data.

Run ``uv run python scripts/audit_studio.py --output docs/ui-refinement/before``
before editing, then repeat with ``--output docs/ui-refinement/after``. The default
Qt offscreen platform renders actual widgets and event-loop-driven jobs, but does
not certify operating-system window chrome, hardware, external tools, or media quality.
No production home, credentials, AI models, or media processing are needed.
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication, Qt, QTimer
from PySide6.QtGui import QColor, QFontDatabase, QImage, QImageReader
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDockWidget,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QWidget,
)

from media_house.bootstrap.application import Application, StartupOptions
from media_house.bootstrap.desktop import DesktopSession
from media_house.modules.control_center.application.creative_studio import IdeaForm
from media_house.modules.control_center.presentation.views.brief_to_cut_view import BriefToCutView
from media_house.modules.control_center.presentation.views.project_workspace_view import (
    ProjectWorkspaceView,
)
from media_house.modules.control_center.presentation.views.studio_view import ThumbnailStudioPage
from media_house.modules.media_library.application.contracts import MediaLibrary
from media_house.modules.media_library.presentation.views.asset_vault_view import AssetVaultView
from media_house.modules.media_library.presentation.views.media_library_view import MediaLibraryView
from media_house.modules.production_project.application.contracts import (
    ProductionWorkflow,
    ProjectSettings,
)
from media_house.presentation.components.studio import Disclosure
from media_house.presentation.qt.studio_context import ProjectIdentity
from media_house.presentation.styling.theme import DARK, LIGHT
from media_house.shared.configuration import Environment, Theme
from media_house.shared.errors import Err, ValidationError

SIZES = ((1000, 680), (1280, 720), (1440, 900), (1920, 1080), (2560, 1440))
DETAIL_SIZES = SIZES
BRIEF = (
    "Ein Video über einen ruhigen kreativen Arbeitsplatz. "
    "Ziel: einen klaren, praktischen Arbeitsablauf zeigen. "
    "Zielgruppe: Menschen, die zuhause Videos produzieren. Keine Werbung. "
    "Veröffentlichung am 20.11.2026. Der Film soll fünf Minuten dauern."
)


def contrast_ratio(first: str, second: str) -> float:
    def luminance(color: str) -> float:
        channels = [int(color[index : index + 2], 16) / 255 for index in (1, 3, 5)]
        linear = [
            value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
            for value in channels
        ]
        return sum(
            value * weight for value, weight in zip(linear, (0.2126, 0.7152, 0.0722), strict=True)
        )

    values = sorted((luminance(first), luminance(second)))
    return round((values[1] + 0.05) / (values[0] + 0.05), 2)


def settle(session: DesktopSession) -> None:
    """Drain actual UI jobs without replacing their implementations with mocks."""
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        QCoreApplication.processEvents()
        if not session.jobs._handles:
            QCoreApplication.processEvents()
            return
        time.sleep(0.01)
    raise TimeoutError("The desktop did not finish its background jobs within 45 seconds")


def _load_fonts() -> None:
    # The Windows offscreen plugin can start without the system font database.
    if sys.platform == "win32" and not QFontDatabase.families():
        fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        for name in ("segoeui.ttf", "seguisb.ttf", "segoeuib.ttf"):
            font = fonts / name
            if font.is_file():
                QFontDatabase.addApplicationFont(str(font))


def _in_scroll_content(widget: QWidget, root: QWidget) -> bool:
    parent = widget.parentWidget()
    while parent is not None and parent is not root:
        if isinstance(parent, QScrollArea) or parent.objectName() == "qt_scrollarea_viewport":
            return True
        parent = parent.parentWidget()
    return False


def _widget_name(widget: QWidget) -> str:
    if widget.accessibleName():
        return widget.accessibleName()
    if isinstance(widget, QPushButton | QLabel):
        return widget.text()
    return widget.objectName() or type(widget).__name__


def _inspect(root: QWidget) -> dict[str, Any]:
    """Record candidate defects; screenshots and judgment decide whether they are defects."""
    compressed = []
    compressed_controls = []
    outside = []
    horizontal = []
    clipped_labels = []
    compressed_editors = []
    for label in root.findChildren(QLabel):
        if not label.isVisibleTo(root) or not label.text() or _in_scroll_content(label, root):
            continue
        required = (
            label.heightForWidth(label.width())
            if label.hasHeightForWidth()
            else label.minimumSizeHint().height()
        )
        if label.height() + 2 < required:
            clipped_labels.append(
                {"widget": _widget_name(label), "height": label.height(), "required": required}
            )
    for editor in root.findChildren(QPlainTextEdit):
        if editor.isVisibleTo(root) and editor.height() < 80:
            compressed_editors.append({"widget": _widget_name(editor), "height": editor.height()})
    for button in root.findChildren(QPushButton):
        if button.isVisibleTo(root) and button.text():
            hint = button.minimumSizeHint()
            if button.width() + 1 < hint.width() or button.height() + 1 < hint.height():
                compressed_controls.append(
                    {
                        "widget": _widget_name(button),
                        "actual": [button.width(), button.height()],
                        "minimum_hint": [hint.width(), hint.height()],
                    }
                )
        if button.isVisibleTo(root) and button.property("role") == "primary":
            hint = button.minimumSizeHint()
            if button.width() < hint.width() or button.height() < hint.height():
                compressed.append(
                    {
                        "widget": _widget_name(button),
                        "actual": [button.width(), button.height()],
                        "minimum_hint": [hint.width(), hint.height()],
                    }
                )
    # QScrollArea is intentionally narrower than QAbstractScrollArea: tables and
    # source editors may legitimately scroll horizontally over structured data.
    for area in root.findChildren(QScrollArea):
        if area.isVisibleTo(root) and area.horizontalScrollBar().maximum() > 0:
            horizontal.append(
                {
                    "widget": _widget_name(area),
                    "maximum": area.horizontalScrollBar().maximum(),
                }
            )
    for widget in root.findChildren(QWidget):
        if not isinstance(widget, QPushButton | QLineEdit | QComboBox | QLabel | QPlainTextEdit):
            continue
        parent = widget.parentWidget()
        if (
            parent is None
            or not widget.isVisibleTo(root)
            or widget.isWindow()
            or _in_scroll_content(widget, root)
        ):
            continue
        geometry = widget.geometry()
        if not parent.rect().adjusted(-1, -1, 1, 1).contains(geometry):
            outside.append(
                {
                    "widget": _widget_name(widget),
                    "parent": _widget_name(parent),
                    "geometry": [geometry.x(), geometry.y(), geometry.width(), geometry.height()],
                    "parent_size": [parent.width(), parent.height()],
                }
            )
    return {
        "compressed_primary_controls": compressed,
        "compressed_controls": compressed_controls,
        "page_horizontal_scroll": horizontal,
        "outside_parent_candidates": outside,
        "clipped_label_candidates": clipped_labels,
        "compressed_editor_candidates": compressed_editors,
    }


class Capture:
    def __init__(self, session: DesktopSession, output: Path) -> None:
        self.session = session
        self.output = output
        self.rows: list[dict[str, Any]] = []
        output.mkdir(parents=True, exist_ok=True)

    def save(
        self,
        name: str,
        theme: Theme,
        size: tuple[int, int],
        *,
        target: QWidget | None = None,
        wait_for_jobs: bool = True,
    ) -> None:
        window = self.session.window
        if window is None:
            raise RuntimeError("The desktop window was not created")
        window.resize(*size)
        if wait_for_jobs:
            settle(self.session)
        root = target or window
        filename = f"{name}-{theme.value}-{size[0]}x{size[1]}.png"
        if not root.grab().save(str(self.output / filename)):
            raise RuntimeError(f"Could not save {filename}")
        self.rows.append(
            {
                "capture": filename,
                "state": name,
                "theme": theme.value,
                "requested_window": list(size),
                "actual_window": [window.width(), window.height()],
                "captured_widget": [root.width(), root.height()],
                **_inspect(root),
            }
        )

    def write_report(self) -> None:
        report = {
            "platform": QApplication.platformName(),
            "device_pixel_ratio": self.session.window.devicePixelRatioF()
            if self.session.window is not None
            else 1.0,
            "text_contrast_ratios": {
                name: {
                    "body_on_surface": contrast_ratio(tokens.text, tokens.surface),
                    "muted_on_background": contrast_ratio(tokens.text_muted, tokens.background),
                    "primary_label": contrast_ratio(tokens.accent_text, tokens.accent),
                    "selected_label": contrast_ratio(tokens.accent_soft_text, tokens.accent_soft),
                    "success_label": contrast_ratio(tokens.success, tokens.surface_alt),
                    "warning_label": contrast_ratio(tokens.warning, tokens.surface_alt),
                    "error_label": contrast_ratio(tokens.danger, tokens.surface_alt),
                }
                for name, tokens in (("light", LIGHT), ("dark", DARK))
            },
            "scope": "Real native Qt widgets; isolated temporary SQLite home; deterministic data",
            "limitations": [
                "Offscreen capture does not test operating-system chrome or native file dialogs.",
                "Geometry findings are candidates requiring visual review, not automatic failures.",
                "No external Resolve, model generation, rendering, or real-footage quality claim.",
            ],
            "captures": self.rows,
        }
        (self.output / "layout-report.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )


def _seed(workflow: ProductionWorkflow) -> tuple[str, str]:
    print("Seeding isolated projects without AI models", flush=True)
    identities = []
    for title in ("A quieter creative workflow", "Small desk, big ideas"):
        result = workflow.create_project(
            ProjectSettings("", title, "Studio journal", "generic", 2026, sponsored=False)
        )
        if isinstance(result, Err):
            raise RuntimeError(result.error.user_message)
        identities.append(result.value.project_id)
    primary = identities[0]
    extracted = workflow.extract_brief(primary, BRIEF, use_model=False)
    if isinstance(extracted, Err):
        raise RuntimeError(extracted.error.user_message)
    script = workflow.generate_script(primary, use_model=False)
    if isinstance(script, Err):
        raise RuntimeError(script.error.user_message)
    material = workflow.plan_material(primary)
    if isinstance(material, Err):
        raise RuntimeError(material.error.user_message)
    return primary, identities[1]


def _project_dialog(capture: Capture, theme: Theme, size: tuple[int, int]) -> None:
    window = capture.session.window
    if window is None:
        return
    window._navigator.navigate("control_center.projects")
    page = window._navigator.stack.currentWidget()
    if not isinstance(page, ProjectWorkspaceView):
        return
    settle(capture.session)
    page.new_project()
    dialog = page._dialog
    if dialog is None:
        raise RuntimeError("New project dialog did not open")
    capture.save("new-project", theme, size, target=dialog)
    for disclosure in dialog.findChildren(Disclosure):
        disclosure.toggle.setChecked(True)
    dialog.adjustSize()
    capture.save("new-project-details", theme, size, target=dialog)
    dialog.reject()
    settle(capture.session)


def _details(capture: Capture, editor: BriefToCutView, theme: Theme) -> None:
    window = capture.session.window
    if window is None:
        return
    navigator = window._navigator
    for size in DETAIL_SIZES:
        navigator.navigate("control_center.brief_to_cut")
        for step in range(editor._stack.count()):
            editor._go(step)
            capture.save(f"project-step-{step + 1}", theme, size)
        editor._go(2)
        for tab in range(editor._story_tabs.count()):
            editor._story_tabs.setCurrentIndex(tab)
            capture.save(f"story-tab-{tab + 1}", theme, size)
        editor._story_tabs.setCurrentIndex(1)
        editor._script_tools_dialog.show()
        capture.save("script-versions-checks", theme, size, target=editor._script_tools_dialog)
        editor._script_tools_dialog.hide()
        editor._story_tabs.setCurrentIndex(5)
        editor._context_tools_dialog.show()
        capture.save("context-trials", theme, size, target=editor._context_tools_dialog)
        editor._context_tools_dialog.hide()
        editor._rewrite_toggle.setChecked(True)
        capture.save("scene-rewrite", theme, size, target=editor._rewrite_dialog)
        editor._rewrite_toggle.setChecked(False)
        editor._go(0)
        stages = getattr(editor, "_brief_stages", None)
        if isinstance(stages, QStackedWidget):
            for stage in range(stages.count()):
                editor._brief_planning.go(stage)
                capture.save(f"brief-stage-{stage + 1}", theme, size)
            editor._brief_planning.review_tabs.setCurrentIndex(1)
            capture.save("brief-evidence", theme, size)
        # Expand one disclosure at a time, preserving a coherent current screen.
        for index, disclosure in enumerate(editor.findChildren(Disclosure)):
            if disclosure.isVisibleTo(editor) and not disclosure.toggle.isChecked():
                disclosure.toggle.setChecked(True)
                capture.save(f"project-disclosure-{index + 1}", theme, size)
                disclosure.toggle.setChecked(False)
        _project_dialog(capture, theme, size)
        navigator.navigate("control_center.thumbnail")
        thumbnail = navigator.stack.currentWidget()
        if thumbnail is not None:
            for disclosure in thumbnail.findChildren(Disclosure):
                disclosure.toggle.setChecked(True)
            capture.save("thumbnail-advanced", theme, size)
            for disclosure in thumbnail.findChildren(Disclosure):
                disclosure.toggle.setChecked(False)
    editor._go(0)


def _close_guard(capture: Capture, editor: BriefToCutView) -> None:
    window = capture.session.window
    if window is None:
        raise RuntimeError("The desktop window was not created")
    window.resize(1280, 720)
    original = editor._brief.toPlainText()
    draft = original + "\nEin noch ungespeicherter Entwurf."
    editor._brief.setPlainText(draft)
    for theme in (Theme.LIGHT, Theme.DARK):
        capture.session.theme.apply(theme)

        def capture_and_cancel(current_theme: Theme = theme) -> None:
            dialog = QApplication.activeModalWidget()
            if not isinstance(dialog, QMessageBox):
                raise RuntimeError("The unsaved-changes dialog did not open")
            capture.save(
                "unsaved-close", current_theme, (1280, 720), target=dialog, wait_for_jobs=False
            )
            dialog.reject()

        QTimer.singleShot(0, capture_and_cancel)
        if window.close():
            raise RuntimeError("Cancelling the unsaved-changes dialog closed the studio")
        if editor._brief.toPlainText() != draft:
            raise RuntimeError("Cancelling close lost the draft")
    editor._brief.setPlainText(original)


def _thumbnail_journey(
    capture: Capture, application: Application, sizes: tuple[tuple[int, int], ...]
) -> None:
    """Exercise real local rendering and measured review using the imported synthetic image.

    Reuse that image as a cached background plate and supply the caption explicitly. This
    keeps the native workflow real while avoiding image generation and remote word advice.
    """
    window = capture.session.window
    if window is None:
        return
    navigator = window._navigator
    navigator.navigate("control_center.thumbnail")
    page = navigator.stack.currentWidget()
    if not isinstance(page, ThumbnailStudioPage):
        return
    create = page.create_view
    create._vm.load()
    settle(capture.session)
    if create.product_pick.count() == 0:
        raise RuntimeError("The imported synthetic image did not reach Thumbnail Studio")
    source_id = str(create.product_pick.itemData(0))
    tagged = application.container.resolve(MediaLibrary).add_tags(
        source_id, ("studio_plate", "studio_plate:fireworks_gold")
    )
    if isinstance(tagged, Err):
        raise RuntimeError(tagged.error.user_message)
    create._vm.load()
    settle(capture.session)
    create.title.setText("A quieter creative workflow")
    create.line1.setText("STUDIO")
    create.use_face.setChecked(False)
    create.product_pick.setCurrentIndex(0)
    create.generate.click()
    capture.session.theme.apply(Theme.DARK)
    capture.save("thumbnail-generating", Theme.DARK, (1280, 720), wait_for_jobs=False)
    settle(capture.session)
    if create._vm.current is None:
        raise RuntimeError("Real thumbnail rendering failed: " + create.error.text())
    create._vm.vision = False
    create._vm.autonomous = False
    create.rv_vision.setChecked(False)
    create.rv_auto.setChecked(False)
    create._vm.run_review()
    settle(capture.session)
    if create._vm.review is None:
        raise RuntimeError("Measured thumbnail review failed: " + create.error.text())
    previous = create._vm.current
    create._vm.propose(
        IdeaForm(
            title="Unavailable fixture picture",
            line1="STUDIO",
            product_ids=("audit-missing-picture",),
            plate_id=source_id,
            use_face=False,
        )
    )
    settle(capture.session)
    if create._vm.current is not previous or not create.error.text():
        raise RuntimeError("A failed thumbnail proposal did not preserve its previous design")
    for theme in (Theme.LIGHT, Theme.DARK):
        capture.session.theme.apply(theme)
        capture.save("thumbnail-failure-recovery", theme, SIZES[0])
    create._vm.run_review()
    settle(capture.session)
    _thumbnail_actions(capture, page, sizes)
    for theme in (Theme.LIGHT, Theme.DARK):
        capture.session.theme.apply(theme)
        for size in sizes:
            page.tabs.setCurrentIndex(0)
            create.inspector.setCurrentIndex(0)
            capture.save("thumbnail-generated", theme, size)
            create.inspector.setCurrentIndex(1)
            create.preview.select("text")
            capture.save("thumbnail-review", theme, size)
            for disclosure in create.findChildren(Disclosure):
                disclosure.toggle.setChecked(True)
            capture.save("thumbnail-tools-expanded", theme, size)
            for disclosure in create.findChildren(Disclosure):
                disclosure.toggle.setChecked(False)
            page.tabs.setCurrentIndex(1)
            capture.save("reactions-empty", theme, size)
            page.tabs.setCurrentIndex(2)
            capture.save("thumbnail-classic", theme, size)
            navigator.navigate("media_library.vault")
            vault = navigator.stack.currentWidget()
            if isinstance(vault, AssetVaultView):
                vault._tabs.setCurrentIndex(1)
                capture.save("asset-recommendations-empty", theme, size)
                vault._tabs.setCurrentIndex(0)
            navigator.navigate("control_center.thumbnail")


def _thumbnail_actions(
    capture: Capture, page: ThumbnailStudioPage, sizes: tuple[tuple[int, int], ...]
) -> None:
    """Edit a real design, preserve a close-cancelled draft, and exercise real JPEG export."""
    create = page.create_view
    page.tabs.setCurrentIndex(0)
    create.inspector.setCurrentIndex(1)
    for disclosure in create.findChildren(Disclosure):
        if disclosure.toggle.text() == "Fine-tune":
            disclosure.toggle.setChecked(True)
    previous = create._vm.current
    create.ft_line1.setText("FOCUSED STUDIO")
    if not create.has_unapplied_adjustments or create.export.isEnabled():
        raise RuntimeError("Unapplied thumbnail adjustments did not guard export")
    for theme in (Theme.LIGHT, Theme.DARK):
        capture.session.theme.apply(theme)
        for size in sizes:
            capture.save("thumbnail-unapplied-adjustments", theme, size)

        def capture_and_cancel(current_theme: Theme = theme) -> None:
            dialog = QApplication.activeModalWidget()
            if not isinstance(dialog, QMessageBox):
                raise RuntimeError("The thumbnail draft-close dialog did not open")
            capture.save(
                "thumbnail-draft-close", current_theme, SIZES[0], target=dialog, wait_for_jobs=False
            )
            dialog.reject()

        QTimer.singleShot(0, capture_and_cancel)
        if page.confirm_close() or create.ft_line1.text() != "FOCUSED STUDIO":
            raise RuntimeError("Cancelling close did not preserve thumbnail adjustments")
    create.ft_apply.click()
    capture.save("thumbnail-adjustments-applying", Theme.DARK, SIZES[0], wait_for_jobs=False)
    settle(capture.session)
    if create.has_unapplied_adjustments or create._vm.current is previous:
        raise RuntimeError("Thumbnail adjustments did not commit through the real renderer")
    for theme in (Theme.LIGHT, Theme.DARK):
        capture.session.theme.apply(theme)
        for size in sizes:
            capture.save("thumbnail-adjustments-applied", theme, size)
    with TemporaryDirectory(prefix="media-house-thumbnail-export-") as export_home:
        blocked = Path(export_home) / "blocked.jpg"
        blocked.mkdir()
        create._vm.export(str(blocked))
        settle(capture.session)
        failure = create.error.text()
        if not failure or create._vm.current is None:
            raise RuntimeError("The real export failure did not retain the design and feedback")
        create._vm.load()
        settle(capture.session)
        if create.error.text() != failure:
            raise RuntimeError("Refreshing pictures discarded export recovery feedback")
        for theme in (Theme.LIGHT, Theme.DARK):
            capture.session.theme.apply(theme)
            for size in sizes:
                capture.save("thumbnail-export-failure", theme, size)
        destination = Path(export_home) / "thumbnail.jpg"
        create._vm.export(str(destination))
        settle(capture.session)
        reader = QImageReader(str(destination))
        if reader.size().width() != 1280 or reader.size().height() != 720:
            raise RuntimeError("Thumbnail export did not produce a 1280x720 JPEG")
        if reader.format() != b"jpeg" or create.error.text():
            raise RuntimeError("Thumbnail export retry did not recover")
        for theme in (Theme.LIGHT, Theme.DARK):
            capture.session.theme.apply(theme)
            capture.save("thumbnail-export-succeeded", theme, SIZES[0])
    create._vm.run_review()
    settle(capture.session)


def _edge_cases(
    capture: Capture, application: Application, sizes: tuple[tuple[int, int], ...]
) -> None:
    """Exercise unusually long real persisted data and a catalogue exceeding one page."""
    session = capture.session
    window = session.window
    if window is None:
        raise RuntimeError("The desktop window was not created")
    workflow = application.container.resolve(ProductionWorkflow)
    title = "Project_" + "W" * 300
    result = workflow.create_project(
        ProjectSettings("", title, "Client_" + "W" * 250, "generic", 2026)
    )
    if isinstance(result, Err):
        raise RuntimeError(result.error.user_message)
    project_id = result.value.project_id
    navigator = window._navigator
    navigator._context.set_project(
        ProjectIdentity(project_id, title), view_id="control_center.brief_to_cut"
    )
    navigator.navigate("control_center.projects")
    projects = navigator.stack.currentWidget()
    if not isinstance(projects, ProjectWorkspaceView):
        raise RuntimeError("Projects did not open")
    projects._vm.refresh()
    settle(session)
    for row in range(projects.projects.count()):
        if projects.projects.item(row).data(Qt.ItemDataRole.UserRole) == project_id:
            projects.projects.setCurrentRow(row)
            break
    settle(session)
    for theme in (Theme.LIGHT, Theme.DARK):
        session.theme.apply(theme)
        for size in sizes:
            capture.save("long-project-identity", theme, size)
    navigator.navigate("control_center.brief_to_cut")
    editor = navigator.stack.currentWidget()
    if not isinstance(editor, BriefToCutView):
        raise RuntimeError("The editor did not open")
    editor.open_project(project_id)
    settle(session)
    for theme in (Theme.LIGHT, Theme.DARK):
        session.theme.apply(theme)
        for size in sizes:
            capture.save("long-project-editor", theme, size)

    library = application.container.resolve(MediaLibrary)
    with TemporaryDirectory(prefix="media-house-catalogue-") as media_home:
        for index in range(101):
            picture = QImage(32, 18, QImage.Format.Format_RGB32)
            picture.fill(QColor(index, 80, 120))
            path = Path(media_home) / f"Production still {index:03d}.png"
            if not picture.save(str(path)):
                raise RuntimeError("Could not create a catalogue fixture")
            imported = library.import_file(path, display_name="Studio_" + "W" * 240)
            if isinstance(imported, Err):
                raise RuntimeError(imported.error.user_message)
        navigator.navigate("media_library.main")
        page = navigator.stack.currentWidget()
        if not isinstance(page, MediaLibraryView):
            raise RuntimeError("The media library did not open")
        page._vm.refresh()
        settle(session)
        page._list.setCurrentIndex(page._model.index(7))
        for theme in (Theme.LIGHT, Theme.DARK):
            session.theme.apply(theme)
            for size in sizes:
                capture.save("large-library-long-name", theme, size)
        page._vm.refresh()
        settle(session)
        capture.save("library-after-refresh", Theme.DARK, SIZES[0])
        page._next.click()
        settle(session)
        capture.save("library-second-page", Theme.DARK, SIZES[0])
        page._vm.import_media(str(Path(media_home) / "missing-frame.png"))
        settle(session)
        capture.save("library-import-failed", Theme.DARK, SIZES[0])

    session.jobs.submit(
        "Production readiness",
        lambda _ctx: Err(
            ValidationError(
                "private diagnostic", user_message="Add the missing scene recording, then retry."
            )
        ),
        on_success=lambda _result: None,
    )
    settle(session)
    for dock in window.findChildren(QDockWidget):
        if dock.objectName() == "dock-core.jobs":
            dock.show()
    for theme in (Theme.LIGHT, Theme.DARK):
        session.theme.apply(theme)
        for size in sizes:
            capture.save("jobs-rejected-operation", theme, size)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("docs/ui-refinement/after"))
    parser.add_argument("--quick", action="store_true", help="Route checks at minimum and 1440x900")
    parser.add_argument("--scale-factor", type=float, default=1.0)
    parser.add_argument("--close-guard-only", action="store_true")
    parser.add_argument("--edge-cases-only", action="store_true")
    parser.add_argument("--thumbnail-only", action="store_true")
    args = parser.parse_args()
    if args.scale_factor <= 0:
        parser.error("--scale-factor must be positive")
    os.environ["QT_SCALE_FACTOR"] = str(args.scale_factor)
    sizes = (SIZES[0], SIZES[2]) if args.quick else SIZES
    app = QApplication([])
    _load_fonts()
    print("Starting isolated native desktop", flush=True)
    with TemporaryDirectory(prefix="media-house-ux-audit-") as home:
        application = Application.start(
            StartupOptions(
                env={"MEDIA_HOUSE_LIBRARY__VAULT_DIR": str(Path(home) / "vault")},
                home=Path(home),
                environment=Environment.TEST,
            )
        )
        session = DesktopSession(application, app)
        capture = Capture(session, args.output)
        try:
            window = session.window
            if window is None:
                raise RuntimeError("The desktop window was not created")
            window.show()
            settle(session)
            navigator = window._navigator
            if args.thumbnail_only:
                fixture = QImage(640, 360, QImage.Format.Format_RGB32)
                fixture.fill(QColor("#0b6972"))
                fixture_path = Path(home) / "Synthetic studio test frame.png"
                if not fixture.save(str(fixture_path)):
                    raise RuntimeError("Could not create the isolated import fixture")
                imported = application.container.resolve(MediaLibrary).import_file(fixture_path)
                if isinstance(imported, Err):
                    raise RuntimeError(imported.error.user_message)
                _thumbnail_journey(capture, application, sizes)
                capture.write_report()
                print(
                    f"Saved {len(capture.rows)} thumbnail captures to {args.output.resolve()}",
                    flush=True,
                )
                return 0
            if args.edge_cases_only:
                _edge_cases(capture, application, sizes)
                capture.write_report()
                print(
                    f"Saved {len(capture.rows)} stress captures to {args.output.resolve()}",
                    flush=True,
                )
                return 0
            navigator.navigate("control_center.brief_to_cut")
            editor = navigator.stack.currentWidget()
            if not isinstance(editor, BriefToCutView):
                raise RuntimeError("The production workspace was not created")
            print("Capturing no-project and creation states", flush=True)
            for theme in (Theme.LIGHT, Theme.DARK):
                session.theme.apply(theme)
                navigator.navigate("control_center.home")
                capture.save("no-project-home", theme, (1280, 720))
                navigator.navigate("control_center.brief_to_cut")
                capture.save("no-project-editor", theme, (1280, 720))
            workflow = application.container.resolve(ProductionWorkflow)
            primary, empty = _seed(workflow)
            editor._vm.refresh_projects()
            editor.open_project(empty)
            settle(session)
            for theme in (Theme.LIGHT, Theme.DARK):
                session.theme.apply(theme)
                capture.save("empty-project", theme, (1280, 720))
            editor._brief.setPlainText("Ein ruhiges Video über eine kleine Werkstatt.")
            editor._brief_planning.go(2)
            editor._brief_planning.continue_button.click()
            settle(session)
            editor._go(2)
            editor._story_tabs.setCurrentIndex(1)
            if editor._stack.currentIndex() != 2 or not editor._story_tabs.isTabVisible(1):
                raise RuntimeError("A saved brief did not open the manual Script editor")
            for theme in (Theme.LIGHT, Theme.DARK):
                session.theme.apply(theme)
                capture.save("manual-script-start", theme, SIZES[0])
            manual_script = (
                "## S01: In der Werkstatt\nANMOD:\nHeute besuchen wir eine kleine Werkstatt."
            )
            editor._script.setPlainText(manual_script)
            editor._vm.save_script(manual_script)
            settle(session)
            saved = workflow.open_project(empty)
            if isinstance(saved, Err) or saved.value.script != manual_script:
                raise RuntimeError(
                    "Manual script entry did not save through the production workflow"
                )
            for theme in (Theme.LIGHT, Theme.DARK):
                session.theme.apply(theme)
                capture.save("manual-script-saved", theme, SIZES[0])
            editor.open_project(primary)
            settle(session)
            if args.close_guard_only:
                _close_guard(capture, editor)
                capture.write_report()
                print(
                    "Captured unsaved-close dialogs; cancellation preserved the draft", flush=True
                )
                return 0
            for theme in (Theme.LIGHT, Theme.DARK):
                print(f"Capturing {theme.value} routes at five sizes", flush=True)
                session.theme.apply(theme)
                navigator.navigate("control_center.brief_to_cut")
                editor._go(0)
                editor._brief_planning.go(2)
                editor._vm.extract(BRIEF, "")
                capture.save("brief-saving", theme, SIZES[0], wait_for_jobs=False)
                settle(session)
                for size in sizes:
                    for view in navigator._views:
                        navigator.navigate(view.id)
                        capture.save(view.id.replace(".", "-"), theme, size)
                print(f"Capturing {theme.value} workflow and expanded states", flush=True)
                if not args.quick:
                    _details(capture, editor, theme)
            navigator.navigate("control_center.brief_to_cut")
            editor._go(4)
            window.resize(1280, 720)
            editor._vm.check_gate()
            capture.save("processing-started", Theme.DARK, (1280, 720), wait_for_jobs=False)
            settle(session)
            capture.save("missing-requirements", Theme.DARK, (1280, 720))
            editor._vm.load_brief_file(Path(home) / "missing-brief.txt")
            settle(session)
            capture.save("operation-failed", Theme.DARK, (1280, 720))
            navigator.navigate("media_library.main")
            library_page = navigator.stack.currentWidget()
            if not isinstance(library_page, MediaLibraryView):
                raise RuntimeError("The media library was not created")
            fixture = QImage(640, 360, QImage.Format.Format_RGB32)
            fixture.fill(QColor("#0b6972"))
            fixture_path = Path(home) / "Synthetic studio test frame.png"
            if not fixture.save(str(fixture_path)):
                raise RuntimeError("Could not create the isolated import fixture")
            library_page._vm.import_media(str(fixture_path))
            capture.save("media-import-running", Theme.DARK, (1280, 720), wait_for_jobs=False)
            navigator.navigate("control_center.home")
            capture.save("navigate-during-import", Theme.DARK, (1280, 720), wait_for_jobs=False)
            settle(session)
            navigator.navigate("media_library.main")
            settle(session)
            if library_page._model.rowCount():
                library_page._list.setCurrentIndex(library_page._model.index(0, 0))
            for theme in (Theme.LIGHT, Theme.DARK):
                session.theme.apply(theme)
                for size in sizes:
                    capture.save("media-imported-details", theme, size)
            _thumbnail_journey(capture, application, sizes)
            capture.write_report()
            print(f"Saved {len(capture.rows)} captures to {args.output.resolve()}", flush=True)
        finally:
            session.close()
            if session.window is not None:
                session.window.close()
            application.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
