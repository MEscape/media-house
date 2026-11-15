"""Render the real desktop in isolated demo data; never open the user's application home.

Run with ``uv run python scripts/preview_studio.py``. Screenshots are review artifacts, not
proof of Resolve, model availability or rendered-media quality.
"""

import os
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication

from media_house.bootstrap.application import Application, StartupOptions
from media_house.bootstrap.desktop import DesktopSession
from media_house.modules.control_center.presentation.views.brief_to_cut_view import BriefToCutView
from media_house.modules.production_project.application.contracts import (
    ProductionWorkflow,
    ProjectSettings,
)
from media_house.shared.configuration import Environment, Theme
from media_house.shared.errors import Err


def settle(session: DesktopSession) -> None:
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        QCoreApplication.processEvents()
        # Developer-only instrumentation: every actual UI job must finish before capture.
        if not session.jobs._handles:
            QCoreApplication.processEvents()
            return
        time.sleep(0.01)
    raise TimeoutError("The desktop did not finish its background jobs")


def main() -> int:
    output = Path("docs/ui-redesign/screenshots")
    output.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    # Windows' offscreen plugin has no system font database. Load installed fonts for previews.
    if sys.platform == "win32" and not QFontDatabase.families():
        fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        for name in ("segoeui.ttf", "seguisb.ttf", "segoeuib.ttf"):
            font = fonts / name
            if font.is_file():
                QFontDatabase.addApplicationFont(str(font))
    with TemporaryDirectory(prefix="media-house-studio-preview-") as home:
        application = Application.start(
            StartupOptions(home=Path(home), environment=Environment.TEST)
        )
        workflow = application.container.resolve(ProductionWorkflow)
        primary_id = ""
        for title in (
            "A quieter creative workflow",
            "The story behind better sound",
            "Small desk, big ideas",
        ):
            result = workflow.create_project(
                ProjectSettings("", title, "Studio journal", "generic", 2026, sponsored=False)
            )
            if isinstance(result, Err):
                raise RuntimeError(result.error.user_message)
            project = result.value
            if title == "A quieter creative workflow":
                primary_id = project.project_id
                extracted = workflow.extract_brief(
                    project.project_id,
                    "Ein Video über einen ruhigen kreativen Arbeitsplatz. "
                    "Ziel: einen klaren, praktischen Arbeitsablauf zeigen. Keine Werbung.",
                )
                if isinstance(extracted, Err):
                    raise RuntimeError(extracted.error.user_message)
                script = workflow.generate_script(project.project_id, use_model=False)
                if isinstance(script, Err):
                    raise RuntimeError(script.error.user_message)
                material = workflow.plan_material(project.project_id)
                if isinstance(material, Err):
                    raise RuntimeError(material.error.user_message)
        session = DesktopSession(application, app)
        try:
            window = session.window
            if window is None:
                raise RuntimeError("The desktop window was not created")
            window.show()
            settle(session)
            navigator = window._navigator
            navigator.navigate("control_center.brief_to_cut")
            editor = navigator.stack.currentWidget()
            if not isinstance(editor, BriefToCutView):
                raise RuntimeError("The production workspace was not created")
            editor.open_project(primary_id, step=2, tab=1)
            settle(session)
            for theme in (Theme.LIGHT, Theme.DARK):
                session.theme.apply(theme)
                for route, name in (
                    ("control_center.home", "home"),
                    ("control_center.projects", "projects"),
                    ("control_center.brief_to_cut", "project-workspace"),
                    ("media_library.main", "media"),
                    ("control_center.thumbnail", "thumbnail"),
                    ("control_center.review", "review"),
                    ("core.settings", "settings"),
                ):
                    navigator.navigate(route)
                    settle(session)
                    QCoreApplication.processEvents()
                    if not window.grab().save(str(output / f"{name}-{theme.value}.png")):
                        raise RuntimeError("Could not save a desktop screenshot")
            for route in (
                "control_center.resolve",
                "control_center.sounds",
                "control_center.style_review",
                "control_center.pipeline",
            ):
                navigator.navigate(route)
                settle(session)
            navigator.advanced_button.setChecked(False)
            navigator.navigate("control_center.home")
            settle(session)
            window.resize(1024, 768)
            QCoreApplication.processEvents()
            window.grab().save(str(output / "home-compact-dark.png"))
            print(f"Saved studio previews to {output.resolve()}")
        finally:
            session.close()
            if session.window is not None:
                session.window.close()
            application.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
