"""Brief to Cut: the five-step wizard as passive widgets over ``BriefToCutViewModel``.

Nothing here decides anything: each button hands what the person typed to the view model and each
signal fills a widget. Styling comes from ``base.qss`` through ``role`` / ``status`` properties.
"""

import difflib
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from PySide6.QtCore import QDate, Qt, QTimer
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QResizeEvent, QTextCursor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QTableWidget,
    QTabWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from media_house.modules.control_center.presentation import strings
from media_house.modules.control_center.presentation.viewmodels.brief_to_cut_viewmodel import (
    BriefToCutViewModel,
)
from media_house.modules.control_center.presentation.views.brief_planning import BriefPlanning
from media_house.modules.control_center.presentation.widgets import (
    ERROR,
    OK,
    WARN,
    fill,
    label,
    set_status,
    table,
)
from media_house.modules.production_project.application.contracts import (
    FlagKind,
    Resolution,
    RewriteProposal,
)
from media_house.presentation.components.studio import Disclosure, PageHeader, Spacing

_FORMATS = (
    ("Allgemein", "generic"),
    ("Ranking", "ranking"),
    ("Prospekt-Besprechung", "brochure_review"),
)

_ACTION_KEYS = {
    strings.B2C_RISK_RUN: "risk_run",
    strings.B2C_RISK_REPLACE: "risk_decide",
    strings.B2C_RISK_KEEP: "risk_decide",
    strings.B2C_BRAINSTORM: "brainstorm",
    strings.B2C_CHOOSE: "choose_concept",
    strings.B2C_GENERATE: "generate_script",
    strings.B2C_SAVE_SCRIPT: "save_script",
    strings.B2C_RESTORE: "restore_script",
    strings.B2C_REWRITE_RUN: "rewrite",
    strings.B2C_PLAN: "plan_material",
    strings.B2C_PICK_FOLDER: "ingest",
    strings.B2C_SETTLE_APPROVE: "settle",
    strings.B2C_SETTLE_BLUR: "settle",
    strings.B2C_SETTLE_REPLACE: "settle",
    strings.B2C_CONTEXT_BUILD: "build_context",
    strings.B2C_VARIANT_RUN: "run_variant",
    strings.B2C_CONTEXT_CHOOSE: "choose_context",
    strings.B2C_METADATA: "metadata",
    strings.B2C_TIMELINE: "attach_timeline",
    strings.B2C_GATE: "check_gate",
    strings.B2C_EXPORT: "export_package",
}


def _button(text: str, name: str) -> QPushButton:
    button = QPushButton(text.replace("&", "&&"))
    button.setAccessibleName(name)
    return button


def _context_line(project: Any, variant: Any) -> str:
    """The word count of a variant and, when it was run, what the run's checks found."""
    run = next((r for r in project.eval_runs if r.variant == variant.level), None)
    words = strings.B2C_CONTEXT_WORDS.format(words=variant.word_count)
    if run is None:
        return words
    summary = "; ".join(s.note for s in run.scores if s.note)
    return strings.B2C_CONTEXT_SCORE.format(
        words=variant.word_count, summary=summary or "ohne Messwerte"
    )


class DropZone(QLabel):
    """Accepts a dragged folder anywhere on it: "Alles hier reinziehen, ich sortiere"."""

    def __init__(self, on_folder: Any) -> None:
        super().__init__(f"{strings.B2C_DROP}\n{strings.B2C_DROP_HINT}")
        self._on_folder = on_folder
        self.setAcceptDrops(True)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setProperty("role", "dropzone")
        self.setMinimumHeight(90)
        self.setAccessibleName(strings.B2C_DROP)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802 - Qt override
        if not self.isEnabled() or not self.acceptDrops():
            event.ignore()
            return
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802 - Qt override
        if not self.isEnabled() or not self.acceptDrops():
            event.ignore()
            return
        for url in event.mimeData().urls():
            path = Path(url.toLocalFile())
            if path.is_dir():
                self._on_folder(path)
                event.acceptProposedAction()
                return
            if path.parent.is_dir():
                # A single file must not implicitly import its entire parent directory.
                self.setText(strings.B2C_DROP_HINT)


class BriefTextEdit(QPlainTextEdit):
    """Drop a document into the briefing editor without inserting its path as text."""

    def __init__(self, on_file: Any) -> None:
        super().__init__()
        self._on_file = on_file

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event: Any) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                path = Path(url.toLocalFile())
                if path.is_file():
                    self._on_file(path)
                    event.acceptProposedAction()
                    return
        else:
            super().dropEvent(event)


class BriefToCutView(QWidget):
    def __init__(self, viewmodel: BriefToCutViewModel, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._vm = viewmodel
        self._project: Any = None
        self._proposal: RewriteProposal | None = None
        self._risks: list[Any] = []
        self._entries: list[Any] = []
        self._concepts: list[Any] = []
        self._saved_script = ""
        self._saved_brief = ""
        self._busy = False
        self._pending_location: tuple[str, int, int | None] | None = None
        self._enabled_before_busy: dict[QPushButton, bool] = {}
        self._rewrite_dialog: QDialog | None = None
        self.setObjectName("briefToCut")
        self.setAccessibleName(strings.B2C_TITLE)

        root = QVBoxLayout(self)
        root.setContentsMargins(Spacing.PAGE, Spacing.PAGE, Spacing.PAGE, Spacing.PAGE)
        root.setSpacing(Spacing.CONTROL)
        self._page_header = PageHeader(strings.B2C_TITLE, strings.B2C_SUBTITLE)
        root.addWidget(self._page_header)
        root.addLayout(self._header())
        self._summary = label(strings.B2C_SUMMARY_EMPTY, "heading", wrap=True)
        self._dirty = label("", "note", wrap=True)
        self._dirty.hide()
        self._project_details = QWidget()
        details = QVBoxLayout(self._project_details)
        details.setContentsMargins(0, 0, 0, 0)
        details.addWidget(self._summary)
        details.addWidget(self._dirty)
        root.addWidget(self._project_details)
        self._project_details.hide()
        self._banner = label("", "muted", wrap=True)
        self._banner.hide()
        root.addWidget(self._banner)
        self._guidance_label = label(viewmodel.guidance.instruction, "muted", wrap=True)
        root.addWidget(self._guidance_label)
        self._stack = QStackedWidget()
        self._stack.addWidget(self._brief_page())
        self._stack.addWidget(self._risk_page())
        self._stack.addWidget(self._story_page())
        self._stack.addWidget(self._material_page())
        self._stack.addWidget(self._final_page())
        root.addLayout(self._stepper())
        body = QSplitter(Qt.Orientation.Horizontal)
        body.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        self._body = body
        body.setChildrenCollapsible(False)
        body.addWidget(self._stack)
        self._brainstorm_dock = self._dock()
        self._brainstorm_dock.setMinimumWidth(280)
        self._brainstorm_dock.setMaximumWidth(420)
        body.addWidget(self._brainstorm_dock)
        self._brainstorm_dock.hide()
        body.setStretchFactor(0, 3)
        body.setStretchFactor(1, 1)
        body.setSizes([1000, 340])
        root.addWidget(body, 1)
        navigation = QHBoxLayout()
        self._navigation = navigation
        self._back = _button(strings.B2C_BACK, strings.B2C_BACK)
        self._back.clicked.connect(lambda: self._go(self._stack.currentIndex() - 1))
        self._next = _button(strings.B2C_NEXT, strings.B2C_NEXT)
        self._next.clicked.connect(lambda: self._go(self._stack.currentIndex() + 1))
        navigation.addWidget(self._back)
        navigation.addStretch(1)
        self._operation = label("", "muted", wrap=True)
        self._operation.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        navigation.addWidget(self._operation, 1)
        navigation.addWidget(self._next)
        root.addLayout(navigation)
        self._activity = QProgressBar()
        self._activity.setRange(0, 0)
        self._activity.setMaximumHeight(4)
        self._activity.setTextVisible(False)
        self._activity.hide()
        root.addWidget(self._activity)
        self._go(0)
        self._lint_timer = QTimer(self)
        self._lint_timer.setSingleShot(True)
        self._lint_timer.setInterval(500)
        self._lint_timer.timeout.connect(
            lambda: self._vm.refresh_report(self._script.toPlainText())
        )
        self._script.textChanged.connect(self._script_changed)

        viewmodel.projects_changed.connect(self._set_projects)
        viewmodel.project_changed.connect(self._show_project)
        viewmodel.report_changed.connect(self._show_report)
        viewmodel.ingest_changed.connect(self._show_ingest)
        viewmodel.gate_changed.connect(self._show_gate)
        viewmodel.proposal_changed.connect(self._show_proposal)
        viewmodel.brief_text_loaded.connect(self._replace_brief_text)
        viewmodel.message_changed.connect(self._set_message)
        viewmodel.busy_changed.connect(self._set_busy)
        viewmodel.operation_changed.connect(self._show_operation)
        viewmodel.guidance_changed.connect(lambda _guidance: self._update_actions())
        viewmodel.brief_saved.connect(self._brief_planning.review_saved)
        self._risk_table.itemSelectionChanged.connect(self._update_actions)
        self._concept_list.currentRowChanged.connect(lambda _row: self._update_actions())
        self._ingest_table.itemSelectionChanged.connect(self._update_actions)
        self._brief.textChanged.connect(self._update_actions)
        self._ideas.textChanged.connect(self._update_actions)
        self._script.textChanged.connect(self._update_actions)
        self._title.textChanged.connect(self._update_actions)
        for field in self._context_views.values():
            field.textChanged.connect(self._update_actions)
        self._update_actions()
        viewmodel.refresh_projects()

    def open_project(self, project_id: str, *, step: int = 0, tab: int | None = None) -> bool:
        """Route catalogue intent through the same draft guard as the existing picker."""
        if self._busy:
            self._set_message(strings.B2C_ALREADY_BUSY)
            return False
        if project_id != self._vm.project_id:
            if self._has_unsaved_drafts():
                self._set_message(strings.B2C_UNSAVED_DRAFTS)
                return False
            self._story_tabs.setCurrentIndex(0)
            self._pending_location = (project_id, step, tab)
            self._vm.open_project(project_id)
            return True
        self._go(step)
        if tab is not None:
            self._story_tabs.setCurrentIndex(tab)
        return True

    def confirm_close(self) -> bool:
        if not self._has_unsaved_drafts():
            return True
        answer = QMessageBox.warning(
            self,
            "Ungespeicherte Änderungen",
            "Briefing, Script oder Kontext enthalten ungespeicherte Änderungen. "
            "Abbrechen lässt das Studio geöffnet, damit du sie speichern kannst. "
            "Möchtest du die Änderungen verwerfen und schließen?",
            QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        return answer is QMessageBox.StandardButton.Discard

    # --- header and stepper ---------------------------------------------------------------------
    def _header(self) -> QVBoxLayout:
        toolbar = QVBoxLayout()
        row = QHBoxLayout()
        row.addWidget(label(strings.B2C_PROJECT, "muted"))
        self._projects = QComboBox()
        self._projects.setAccessibleName(strings.B2C_PROJECT)
        self._projects.setMinimumWidth(220)
        self._projects.setMinimumContentsLength(18)
        self._projects.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self._projects.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._projects.activated.connect(self._open_selected)
        row.addWidget(self._projects, 1)
        self._title = QLineEdit()
        self._title.setPlaceholderText(strings.B2C_PROJECT_TITLE)
        self._title.setAccessibleName(strings.B2C_PROJECT_TITLE)
        self._client = QLineEdit()
        self._client.setPlaceholderText(strings.B2C_PROJECT_CLIENT)
        self._client.setAccessibleName(strings.B2C_PROJECT_CLIENT)
        self._format = QComboBox()
        self._format.setAccessibleName(strings.B2C_PROJECT_FORMAT)
        for text, key in _FORMATS:
            self._format.addItem(text, key)
        self._year = QSpinBox()
        self._year.setRange(2000, 2100)
        self._year.setValue(QDate.currentDate().year())
        self._year.setAccessibleName(strings.B2C_YEAR)
        self._year.setToolTip(strings.B2C_YEAR)
        self._sponsored = QCheckBox(strings.B2C_SPONSORED)
        create = _button(strings.B2C_CREATE, strings.B2C_NEW_PROJECT)
        create.setProperty("role", "primary")
        create.clicked.connect(self._create)
        row.addStretch(1)
        self._details_toggle = _button("Projektdetails", "Projektdetails")
        self._details_toggle.setCheckable(True)
        self._details_toggle.setEnabled(False)
        self._details_toggle.toggled.connect(self._show_details)
        row.addWidget(self._details_toggle)
        self._rewrite_toggle = _button("Szene überarbeiten", "Szene überarbeiten")
        self._rewrite_toggle.setCheckable(True)
        self._rewrite_toggle.setToolTip("Vorschläge und Änderungen neben dem Script anzeigen")
        self._rewrite_toggle.toggled.connect(self._toggle_rewrite)
        row.addWidget(self._rewrite_toggle)
        toolbar.addLayout(row)
        creation = QWidget()
        new_project = QVBoxLayout(creation)
        new_project.setContentsMargins(0, 0, 0, 0)
        title_row = QHBoxLayout()
        title_row.addWidget(self._title, 1)
        title_row.addWidget(create)
        new_project.addLayout(title_row)
        details = QFormLayout()
        details.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        details.addRow("Auftraggeber (optional)", self._client)
        details.addRow("Format", self._format)
        details.addRow("Jahr", self._year)
        details.addRow(self._sponsored)
        new_project.addLayout(details)
        self._create_disclosure = Disclosure(strings.B2C_NEW_PROJECT, creation)
        toolbar.addWidget(self._create_disclosure)
        return toolbar

    def _toggle_rewrite(self, visible: bool) -> None:
        if hasattr(self, "_brainstorm_dock"):
            show = visible and self._stack.currentIndex() == 2
            if show and (self.width() < 1000 or self._body.height() < 560):
                if self._rewrite_dialog is None:
                    self._rewrite_dialog = QDialog(self)
                    self._rewrite_dialog.setWindowTitle(strings.B2C_REWRITE_TITLE)
                    self._rewrite_dialog.resize(460, 580)
                    dialog_layout = QVBoxLayout(self._rewrite_dialog)
                    dialog_layout.addWidget(self._brainstorm_dock)
                    self._rewrite_dialog.finished.connect(
                        lambda _result: self._rewrite_toggle.setChecked(False)
                    )
                self._brainstorm_dock.show()
                self._rewrite_dialog.show()
            else:
                if self._rewrite_dialog is not None:
                    dialog = self._rewrite_dialog
                    self._rewrite_dialog = None
                    dialog.hide()
                    self._body.addWidget(self._brainstorm_dock)
                    dialog.deleteLater()
                self._brainstorm_dock.setVisible(show)

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt override
        super().resizeEvent(event)
        if hasattr(self, "_brainstorm_dock"):
            self._toggle_rewrite(self._rewrite_toggle.isChecked())

    def _show_details(self, visible: bool) -> None:
        self._project_details.setVisible(visible)

    def _stepper(self) -> QHBoxLayout:
        row = QHBoxLayout()
        self._steps: list[QPushButton] = []
        for index, text in enumerate(strings.B2C_STEPS):
            button = _button(text, text)
            button.setCheckable(True)
            button.setProperty("role", "step")
            button.clicked.connect(lambda _c=False, i=index: self._go(i))
            self._steps.append(button)
            row.addWidget(button)
        self._steps[0].setChecked(True)
        return row

    def _go(self, index: int) -> None:
        index = max(0, min(index, len(self._steps) - 1))
        if not self._vm.guidance.stages[index] and index != 0:
            self._set_message(self._vm.guidance.stage_reasons[index])
            return
        self._stack.setCurrentIndex(index)
        for i, button in enumerate(self._steps):
            button.setChecked(i == index)
            button.setAccessibleDescription(f"Schritt {i + 1} von {len(self._steps)}")
        self._rewrite_toggle.setVisible(index == 2)
        self._toggle_rewrite(self._rewrite_toggle.isChecked())
        if index == 2:
            self._vm.refresh_report()
        if hasattr(self, "_back"):
            self._back.setEnabled(index > 0)
            self._update_actions()

    # --- step 1: briefing -----------------------------------------------------------------------
    def _brief_page(self) -> QWidget:
        self._brief = BriefTextEdit(self._vm.load_brief_file)
        self._brief.setPlaceholderText(strings.B2C_BRIEF_PLACEHOLDER)
        self._brief.setAccessibleName(strings.B2C_BRIEF_LABEL)
        self._brief_planning = BriefPlanning(self._brief)
        self._brief_stages = self._brief_planning.stages
        self._ideas = self._brief_planning.ideas
        self._enrich = self._brief_planning.enrich
        self._model = self._brief_planning.evidence
        self._brief_planning.import_requested.connect(self._load_brief)
        self._brief_planning.export_requested.connect(self._export_docs)
        self._brief_planning.next_requested.connect(lambda: self._go(1))
        self._brief_planning.save_requested.connect(
            lambda source, ideas, enrich: self._vm.extract(source, ideas, use_model=enrich)
        )
        return self._brief_planning

    def _load_brief(self) -> None:
        name, _ = QFileDialog.getOpenFileName(
            self, strings.B2C_BRIEF_LOAD, "", strings.B2C_BRIEF_FILTER
        )
        if name:
            self._vm.load_brief_file(Path(name))

    def _replace_brief_text(self, text: str) -> None:
        cursor = self._brief.textCursor()
        cursor.beginEditBlock()
        cursor.select(QTextCursor.SelectionType.Document)
        cursor.insertText(text)
        cursor.endEditBlock()
        cursor.movePosition(QTextCursor.MoveOperation.Start)
        self._brief.setTextCursor(cursor)
        self._brief_planning.go(0)
        self._set_message(
            "Briefing geladen. Mit Strg+Z stellst du den vorherigen Text wieder her. "
            "Deine kreative Richtung bleibt erhalten."
        )

    def _export_docs(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, strings.B2C_EXPORT_DOCS)
        if folder:
            self._vm.export_brief_documents(Path(folder))

    # --- step 2: risks --------------------------------------------------------------------------
    def _risk_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        row = QHBoxLayout()
        run = _button(strings.B2C_RISK_RUN, strings.B2C_RISK_RUN)
        run.clicked.connect(self._vm.run_risks)
        replace = _button(strings.B2C_RISK_REPLACE, strings.B2C_RISK_REPLACE)
        replace.clicked.connect(lambda: self._decide(keep=False))
        keep = _button(strings.B2C_RISK_KEEP, strings.B2C_RISK_KEEP)
        keep.clicked.connect(lambda: self._decide(keep=True))
        for widget in (run, replace, keep):
            row.addWidget(widget)
        row.addStretch(1)
        layout.addLayout(row)
        self._risk_table = table(strings.B2C_RISK_HEADERS, "Risiken")
        layout.addWidget(self._risk_table, 1)
        self._risk_status = label("", "muted")
        layout.addWidget(self._risk_status)
        return page

    def _decide(self, *, keep: bool) -> None:
        row = self._risk_table.currentRow()
        if not 0 <= row < len(self._risks):
            return
        risk = self._risks[row]
        reason = ""
        if keep:
            reason, accepted = QInputDialog.getText(
                self, strings.B2C_RISK_KEEP, strings.B2C_RISK_REASON
            )
            if not accepted:
                return
        self._vm.decide_risk(risk.risk_id, keep, reason)

    # --- step 3: story and script ---------------------------------------------------------------
    def _story_page(self) -> QWidget:
        tabs = QTabWidget()
        self._story_tabs = tabs
        tabs.setTabBarAutoHide(True)
        tabs.setAccessibleName("Story und Script")
        story = QWidget()
        sl = QVBoxLayout(story)
        row = QHBoxLayout()
        brainstorm = _button(strings.B2C_BRAINSTORM, strings.B2C_BRAINSTORM)
        brainstorm.clicked.connect(lambda: self._vm.brainstorm())
        choose = _button(strings.B2C_CHOOSE, strings.B2C_CHOOSE)
        choose.clicked.connect(self._choose)
        generate = _button(strings.B2C_GENERATE, strings.B2C_GENERATE)
        generate.clicked.connect(self._generate_script)
        for widget in (brainstorm, choose, generate):
            row.addWidget(widget)
        row.addStretch(1)
        sl.addLayout(row)
        generate.setProperty("role", "primary")
        self._story_empty = label(
            "Entwickle eine Story-Idee oder erzeuge einen Script-Entwurf aus deinem Briefing. "
            "Vorhandene Scripts und Szenen findest du in den benachbarten Tabs.",
            "muted",
            wrap=True,
        )
        sl.addWidget(self._story_empty)
        self._concept_list = QListWidget()
        self._concept_list.setAccessibleName("Konzepte")
        sl.addWidget(self._concept_list, 1)
        tabs.addTab(story, "Story")
        tabs.addTab(self._script_tab(), "Script")
        self._slots = table(strings.B2C_SLOT_HEADERS, "Technik-Felder")
        self._slots.setEditTriggers(QTableWidget.EditTrigger.DoubleClicked)
        self._slots.itemChanged.connect(self._slot_edited)
        self._facts = table(strings.B2C_FACT_HEADERS, "Fakten")
        facts_tab = QWidget()
        fl = QVBoxLayout(facts_tab)
        fl.addWidget(label("Fakten", "muted"))
        fl.addWidget(self._facts, 1)
        fl.addWidget(label("Technik-Felder (Doppelklick zum Ausfüllen)", "muted"))
        fl.addWidget(self._slots, 2)
        tabs.addTab(facts_tab, "Fakten und Technik")
        self._scenes = table(strings.B2C_SCENE_HEADERS, "Szenenplan")
        tabs.addTab(self._scenes, "Szenenplan")
        self._requirements = table(strings.B2C_REQ_HEADERS, "Asset-Empfehlungen")
        tabs.addTab(self._requirements, "Asset-Empfehlungen")
        tabs.addTab(self._context_tab(), "Kontext")
        return tabs

    def _script_tab(self) -> QWidget:
        self._script: QPlainTextEdit = QPlainTextEdit()
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(Spacing.SMALL, Spacing.SMALL, Spacing.SMALL, Spacing.SMALL)
        toolbar = QHBoxLayout()
        save = _button(strings.B2C_SAVE_SCRIPT, strings.B2C_SAVE_SCRIPT)
        save.setProperty("role", "primary")
        save.clicked.connect(lambda: self._vm.save_script(self._script.toPlainText()))
        toolbar.addWidget(save)
        self._length = label("", "muted", wrap=True)
        toolbar.addWidget(self._length, 1)
        self._script_tools_dialog = QDialog(self)
        self._script_tools_dialog.setWindowTitle("Script-Versionen und Prüfung")
        self._script_tools_dialog.resize(680, 480)
        tools = QVBoxLayout(self._script_tools_dialog)
        self._script_tools_button = _button("Versionen und Prüfung", "Script-Versionen und Prüfung")
        self._script_tools_button.setProperty("role", "tertiary")
        self._script_tools_button.clicked.connect(self._script_tools_dialog.show)
        toolbar.addWidget(self._script_tools_button)
        layout.addLayout(toolbar)
        self._script.setAccessibleName("Script")
        self._script.setPlaceholderText(
            "Schreibe dein Script oder füge einen vorhandenen Entwurf ein. "
            "Speichere den Text, bevor du Material planst.\n\n"
            "Mit Szenenüberschriften erkennt das Studio deinen Szenenplan:\n"
            "## S01 · Einstieg\nSPRECHTEXT:\nDein gesprochener Text."
        )
        self._script.setMinimumHeight(150)
        layout.addWidget(self._script, 1)
        layout.addWidget(label(strings.B2C_DRAFT_NOTE, "muted", wrap=True))
        versions = QHBoxLayout()
        self._versions = QComboBox()
        self._versions.setAccessibleName(strings.B2C_VERSION)
        restore = _button(strings.B2C_RESTORE, strings.B2C_RESTORE)
        restore.clicked.connect(self._restore_script)
        versions.addWidget(self._versions, 1)
        versions.addWidget(restore)
        tools.addLayout(versions)
        self._lint = QListWidget()
        self._lint.setAccessibleName(strings.B2C_LINT_TITLE)
        tools.addWidget(self._lint, 1)
        return tab

    def _dock(self) -> QWidget:
        """The brainstorm dock: an instruction for one scene, a diff, and "Übernehmen"."""
        dock = QWidget()
        layout = QVBoxLayout(dock)
        layout.addWidget(label(strings.B2C_REWRITE_TITLE, "heading"))
        self._scene_pick = QComboBox()
        self._scene_pick.setAccessibleName("Szene")
        layout.addWidget(self._scene_pick)
        self._instruction = QLineEdit()
        self._instruction.setPlaceholderText(strings.B2C_REWRITE_INSTRUCTION)
        self._instruction.setAccessibleName(strings.B2C_REWRITE_INSTRUCTION)
        layout.addWidget(self._instruction)
        quick = QGridLayout()
        for index, text in enumerate(strings.B2C_QUICK):
            b = _button(text, text)
            b.clicked.connect(lambda _c=False, t=text: self._propose(t))
            quick.addWidget(b, index // 2, index % 2)
        layout.addLayout(quick)
        run = _button(strings.B2C_REWRITE_RUN, strings.B2C_REWRITE_RUN)
        run.clicked.connect(lambda: self._propose(self._instruction.text()))
        layout.addWidget(run)
        self._diff = QPlainTextEdit()
        self._diff.setReadOnly(True)
        self._diff.setAccessibleName("Änderung")
        layout.addWidget(self._diff, 1)
        row = QHBoxLayout()
        self._apply = _button(strings.B2C_REWRITE_APPLY, strings.B2C_REWRITE_APPLY)
        self._apply.setEnabled(False)
        self._apply.clicked.connect(self._apply_proposal)
        self._discard = _button(strings.B2C_REWRITE_DISCARD, strings.B2C_REWRITE_DISCARD)
        self._discard.clicked.connect(self._vm.discard_proposal)
        row.addWidget(self._apply)
        row.addWidget(self._discard)
        layout.addLayout(row)
        return dock

    def _propose(self, instruction: str) -> None:
        if self._has_unsaved_script():
            self._set_message(strings.B2C_UNSAVED)
            return
        scene = self._scene_pick.currentData()
        if scene and instruction.strip():
            self._vm.propose_rewrite(str(scene), instruction.strip())
        else:
            self._set_message(strings.B2C_NO_SCENE)

    def _apply_proposal(self) -> None:
        if self._has_unsaved_script():
            self._set_message(strings.B2C_UNSAVED)
            return
        if self._proposal is not None:
            self._vm.apply_proposal(self._proposal)

    def _context_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        build = _button(strings.B2C_CONTEXT_BUILD, strings.B2C_CONTEXT_BUILD)
        build.clicked.connect(self._vm.build_context)
        toolbar = QHBoxLayout()
        toolbar.addWidget(build)
        toolbar.addStretch(1)
        self._context_tools_dialog = QDialog(self)
        self._context_tools_dialog.setWindowTitle("Pipeline-Testläufe und Kontextvergleich")
        self._context_tools_dialog.resize(680, 480)
        trial_layout = QVBoxLayout(self._context_tools_dialog)
        trial_layout.addWidget(
            label(
                "Teste alle drei Kontextvarianten mit vergleichbaren Aufnahmen. "
                "Eine automatische Auswahl braucht vollständige Bewertungen im selben Umfang.",
                "muted",
                wrap=True,
            )
        )
        trials = _button("Testläufe und Auswahl…", "Pipeline-Testläufe und Kontextvergleich")
        trials.setProperty("role", "tertiary")
        trials.clicked.connect(self._context_tools_dialog.show)
        toolbar.addWidget(trials)
        layout.addLayout(toolbar)
        run_row = QGridLayout()
        run_row.addWidget(label(strings.B2C_VARIANT_LEVEL, "muted"), 0, 0)
        self._variant_level = QComboBox()
        self._variant_level.setAccessibleName(strings.B2C_VARIANT_LEVEL)
        for level, text in strings.B2C_LEVEL_LABELS.items():
            self._variant_level.addItem(text, level)
        run_row.addWidget(self._variant_level, 0, 1)
        run = _button(strings.B2C_VARIANT_RUN, strings.B2C_VARIANT_RUN)
        run.clicked.connect(self._run_variant)
        choose = _button(strings.B2C_CONTEXT_CHOOSE, strings.B2C_CONTEXT_CHOOSE)
        choose.clicked.connect(self._vm.choose_context)
        run_row.addWidget(run, 1, 0)
        run_row.addWidget(choose, 1, 1)
        run_row.setColumnStretch(1, 1)
        trial_layout.addLayout(run_row)
        self._winner = label("", "muted")
        trial_layout.addWidget(self._winner)
        results = QWidget()
        results_layout = QVBoxLayout(results)
        results_layout.setContentsMargins(0, 0, 0, 0)
        result_scroll = QScrollArea()
        result_scroll.setWidgetResizable(True)
        result_scroll.setWidget(results)
        trial_layout.addWidget(result_scroll, 1)
        self._context_views: dict[str, QPlainTextEdit] = {}
        self._context_counts: dict[str, QLabel] = {}
        variants = QTabWidget()
        layout.addWidget(variants, 1)
        for level, title in strings.B2C_LEVEL_LABELS.items():
            variant_tab = QWidget()
            variant_layout = QVBoxLayout(variant_tab)
            variant_layout.setContentsMargins(0, Spacing.SMALL, 0, 0)
            edit = QPlainTextEdit()
            edit.setAccessibleName(f"Kontext {level}")
            edit.setMinimumHeight(120)
            count = label("", "muted", wrap=True)
            results_layout.addWidget(label(title, "heading"))
            results_layout.addWidget(count)
            save = _button(strings.B2C_CONTEXT_SAVE, f"{strings.B2C_CONTEXT_SAVE} {title}")
            save.clicked.connect(
                lambda _checked=False, lv=level, field=edit: self._vm.edit_context(
                    lv, field.toPlainText()
                )
            )
            variant_layout.addWidget(save, 0, Qt.AlignmentFlag.AlignLeft)
            variant_layout.addWidget(edit, 1)
            variants.addTab(variant_tab, title)
            self._context_views[level] = edit
            self._context_counts[level] = count
        results_layout.addStretch(1)
        return tab

    def _run_variant(self) -> None:
        if self._has_unsaved_drafts():
            self._set_message(strings.B2C_UNSAVED_DRAFTS)
            return
        files, _filter = QFileDialog.getOpenFileNames(self, strings.B2C_VARIANT_PICK)
        if files:
            self._vm.run_variant(str(self._variant_level.currentData()), [Path(f) for f in files])

    def _choose(self) -> None:
        row = self._concept_list.currentRow()
        if 0 <= row < len(self._concepts):
            self._vm.choose_concept(self._concepts[row].concept_id)

    def _slot_edited(self, item: Any) -> None:
        if not self._busy and item.column() == 2:
            key = self._slots.item(item.row(), 0)
            if key is not None:
                self._vm.fill_slot(key.data(Qt.ItemDataRole.UserRole), item.text())

    # --- step 4: material -----------------------------------------------------------------------
    def _material_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        row = QHBoxLayout()
        plan = _button(strings.B2C_PLAN, strings.B2C_PLAN)
        plan.clicked.connect(self._vm.plan_material)
        pick = _button(strings.B2C_PICK_FOLDER, strings.B2C_PICK_FOLDER)
        pick.clicked.connect(self._pick_folder)
        row.addWidget(plan)
        row.addWidget(pick)
        row.addStretch(1)
        layout.addLayout(row)
        slots = QSplitter(Qt.Orientation.Horizontal)
        self._material_slots = QTreeWidget()
        self._material_slots.setHeaderLabels(list(strings.B2C_MATERIAL_HEADERS))
        self._material_slots.setAccessibleName(strings.B2C_PLAN)
        self._material_slots.header().setStretchLastSection(False)
        self._material_slots.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self._material_slots.header().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        self._material_slots.header().setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self._material_slots.setColumnWidth(2, 90)
        self._material_slots.currentItemChanged.connect(self._show_requirement)
        slots.addWidget(self._material_slots)
        self._material_detail = QPlainTextEdit()
        self._material_detail.setReadOnly(True)
        self._material_detail.setPlaceholderText(strings.B2C_MATERIAL_EMPTY)
        slots.addWidget(self._material_detail)
        layout.addWidget(slots, 2)
        self._drop_zone = DropZone(self._ingest_folder)
        layout.addWidget(self._drop_zone)
        self._messages = QListWidget()
        self._messages.setAccessibleName("Hinweise")
        self._messages.hide()
        layout.addWidget(self._messages, 1)
        self._ingest_table = table(strings.B2C_INGEST_HEADERS, "Material")
        self._ingest_table.hide()
        layout.addWidget(self._ingest_table, 3)
        flags = QHBoxLayout()
        for text, how in (
            (strings.B2C_SETTLE_APPROVE, Resolution.APPROVED),
            (strings.B2C_SETTLE_BLUR, Resolution.BLURRED),
            (strings.B2C_SETTLE_REPLACE, Resolution.REPLACED),
        ):
            b = _button(text, text)
            b.clicked.connect(lambda _c=False, h=how: self._settle(h))
            flags.addWidget(b)
        flags.addStretch(1)
        layout.addLayout(flags)
        return page

    def _pick_folder(self) -> None:
        if blocker := self._ingest_blocker():
            self._set_message(blocker)
            return
        folder = QFileDialog.getExistingDirectory(self, strings.B2C_PICK_FOLDER)
        if folder:
            self._ingest_folder(Path(folder))

    def _ingest_blocker(self) -> str:
        if self._busy:
            return strings.B2C_ALREADY_BUSY
        if self._has_unsaved_drafts():
            return strings.B2C_UNSAVED_DRAFTS
        action = next(action for action in self._vm.guidance.actions if action.key == "ingest")
        return "" if action.available else action.reason

    def _ingest_folder(self, root: Path) -> None:
        if blocker := self._ingest_blocker():
            self._set_message(blocker)
            return
        self._vm.ingest(root)

    def _settle(self, how: Resolution) -> None:
        row = self._ingest_table.currentRow()
        if not 0 <= row < len(self._entries):
            return
        entry = self._entries[row]
        flag = next((f for f in entry.flags if f.open), None)
        if flag is None:
            return
        note = ""
        if how is Resolution.APPROVED:
            note, accepted = QInputDialog.getText(
                self, strings.B2C_SETTLE_APPROVE, strings.B2C_SETTLE_NOTE
            )
            if not accepted:
                return
        self._vm.settle(entry.file, FlagKind(flag.kind), how, note or how.value)

    # --- step 5: finalisation -------------------------------------------------------------------
    def _final_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        field = QFormLayout()
        field.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self._tracking = QLineEdit()
        self._tracking.setAccessibleName(strings.B2C_TRACKING)
        field.addRow(strings.B2C_TRACKING, self._tracking)
        layout.addLayout(field)
        row = QGridLayout()
        meta = _button(strings.B2C_METADATA, strings.B2C_METADATA)
        meta.clicked.connect(lambda: self._vm.build_metadata(self._tracking.text()))
        timeline = _button(strings.B2C_TIMELINE, strings.B2C_TIMELINE)
        timeline.clicked.connect(self._vm.attach_timeline)
        gate = _button(strings.B2C_GATE, strings.B2C_GATE)
        gate.clicked.connect(self._vm.check_gate)
        export = _button(strings.B2C_EXPORT, strings.B2C_EXPORT)
        export.clicked.connect(self._export)
        gate.setProperty("role", "primary")
        for index, widget in enumerate((gate, export, meta, timeline)):
            row.addWidget(widget, index // 2, index % 2)
        layout.addLayout(row)
        self._metadata = QPlainTextEdit()
        self._metadata.setReadOnly(True)
        self._metadata.setPlaceholderText(
            "Erzeuge Titel, Beschreibung und Tags aus dem gespeicherten Briefing und Script."
        )
        self._metadata.setAccessibleName("Metadaten")
        self._final_tabs = QTabWidget()
        self._final_tabs.setAccessibleName("Metadaten und Paketprüfung")
        self._final_tabs.addTab(self._metadata, "Metadaten")
        checks = QWidget()
        check_layout = QVBoxLayout(checks)
        self._gate_status = label(
            "Prüfe das Paket. Fehlende Anforderungen werden hier mit ihrer Ursache angezeigt.",
            "muted",
            wrap=True,
        )
        check_layout.addWidget(self._gate_status)
        self._gate_list = QListWidget()
        self._gate_list.setAccessibleName("Prüfergebnis")
        self._gate_list.hide()
        check_layout.addWidget(self._gate_list, 1)
        self._final_tabs.addTab(checks, "Prüfergebnis")
        layout.addWidget(self._final_tabs, 1)
        return page

    def _export(self) -> None:
        if self._has_unsaved_drafts():
            self._set_message(strings.B2C_UNSAVED_DRAFTS)
            return
        folder = QFileDialog.getExistingDirectory(self, strings.B2C_EXPORT)
        if folder:
            self._vm.export_package(Path(folder))

    # --- showing state --------------------------------------------------------------------------
    def _set_message(self, text: str) -> None:
        self._banner.setText(text)
        self._banner.setVisible(bool(text))
        self._banner.setProperty("role", "note")

    def _show_operation(self, text: str) -> None:
        self._operation.setText(text)
        self._operation.updateGeometry()
        layout = self.layout()
        if layout is not None:
            layout.activate()

    def _set_busy(self, busy: bool) -> None:
        was_busy = self._busy
        self._busy = busy
        self._navigation.setStretch(1, 0 if busy else 1)
        self.setCursor(Qt.CursorShape.BusyCursor if busy else Qt.CursorShape.ArrowCursor)
        self._activity.setVisible(busy)
        if busy and not was_busy:
            self._enabled_before_busy = {
                button: button.isEnabled()
                for button in self.findChildren(QPushButton)
                if button not in (*self._steps, self._back, self._next)
            }
            for button in self._enabled_before_busy:
                button.setEnabled(False)
        elif not busy:
            for button, enabled in self._enabled_before_busy.items():
                button.setEnabled(enabled)
            self._enabled_before_busy.clear()
        self._projects.setEnabled(not busy)
        self._slots.setEnabled(not busy)
        self._script.setReadOnly(busy)
        self._brief_planning.set_busy(busy)
        self._update_actions()

    def _update_actions(self) -> None:
        """Render the viewmodel projection; keep local selection and draft affordances local."""
        if not hasattr(self, "_back"):
            return
        guidance = self._vm.guidance
        available = {action.key: action for action in guidance.actions}
        brief_draft = self._project is not None and (
            self._brief.toPlainText() != self._project.brief_text
            or self._ideas.toPlainText() != self._project.ideas
        )
        script_draft = self._has_unsaved_script()
        ingest_blocker = self._ingest_blocker()
        self._drop_zone.setEnabled(not ingest_blocker)
        self._drop_zone.setAcceptDrops(not ingest_blocker)
        self._drop_zone.setToolTip(ingest_blocker)
        self._drop_zone.setText(f"{strings.B2C_DROP}\n{ingest_blocker or strings.B2C_DROP_HINT}")
        for button in self.findChildren(QPushButton):
            key = button.property("workflowAction") or _ACTION_KEYS.get(button.accessibleName())
            if button.accessibleName().startswith(strings.B2C_CONTEXT_SAVE):
                key = "save_context"
            if button.text() in strings.B2C_QUICK:
                key = "rewrite"
            if key in available:
                action = available[key]
                enabled = action.available and not self._busy
                reason = action.reason
                if brief_draft and key not in {"check_gate", "save_script", "save_context"}:
                    enabled = False
                    reason = "Speichere zuerst die Änderungen im Briefing."
                if script_draft and key in {
                    "plan_material",
                    "build_context",
                    "run_variant",
                    "metadata",
                    "export_package",
                }:
                    enabled = False
                    reason = "Speichere zuerst die Änderungen im Script."
                if key == "risk_decide":
                    enabled &= self._risk_table.currentRow() >= 0
                    if self._risk_table.currentRow() < 0:
                        reason = "Wähle zuerst ein gespeichertes Risiko aus."
                    button.setVisible(bool(self._risks))
                elif key == "choose_concept":
                    enabled &= self._concept_list.currentRow() >= 0
                    if self._concept_list.currentRow() < 0:
                        reason = "Wähle zuerst ein Konzept aus."
                    button.setVisible(bool(self._concepts))
                elif key == "settle":
                    row = self._ingest_table.currentRow()
                    enabled &= 0 <= row < len(self._entries) and any(
                        flag.open for flag in self._entries[row].flags
                    )
                    button.setVisible(bool(self._entries))
                elif key == "export_package":
                    enabled &= not self._has_unsaved_drafts()
                elif key == "rewrite":
                    enabled &= self._scene_pick.currentData() is not None
                elif key == "run_variant":
                    enabled &= not self._has_unsaved_drafts()
                elif key == "save_script":
                    enabled &= bool(self._script.toPlainText().strip())
                elif key == "ingest":
                    enabled = not ingest_blocker
                    reason = ingest_blocker
                button.setEnabled(enabled)
                button.setToolTip(reason)
        self._details_toggle.setEnabled(self._project is not None and not self._busy)
        self._rewrite_toggle.setEnabled(bool(self._scene_pick.count()) and not self._busy)
        self._apply.setEnabled(self._proposal is not None and not self._busy)
        project = self._project
        self._story_tabs.setTabVisible(1, project is not None and project.brief is not None)
        self._story_tabs.setTabVisible(
            2, project is not None and bool(project.facts or project.slots)
        )
        self._story_tabs.setTabVisible(3, project is not None and bool(project.script.strip()))
        self._story_tabs.setTabVisible(4, project is not None and bool(project.requirements))
        self._story_tabs.setTabVisible(
            5, project is not None and bool(project.script.strip() or project.contexts)
        )
        self._discard.setEnabled(self._proposal is not None and not self._busy)
        for index, button in enumerate(self._steps):
            button.setVisible(self._project is not None)
            button.setEnabled(guidance.stages[index] or index == 0)
            button.setToolTip("" if guidance.stages[index] else guidance.stage_reasons[index])
        index = self._stack.currentIndex()
        self._back.setVisible(index > 0)
        self._back.setEnabled(index > 0)
        next_available = index < 4 and guidance.stages[index + 1]
        self._next.setVisible(0 < index < 4)
        self._next.setEnabled(next_available and not self._busy)
        self._next.setText(
            ("Zur Risikoprüfung", "Zur Story", "Zum Material", "Zum Paket", "")[index]
        )
        self._guidance_label.setText(
            "Vorgang läuft. Dein Projekt bleibt geöffnet. "
            "Details und Abbruch findest du unter Background Jobs."
            if self._busy
            else "Ungespeichertes Briefing: Speichere deine Änderungen im Briefing."
            if brief_draft
            else "Script geändert: Speichere deine Änderungen vor dem nächsten Produktionsschritt."
            if script_draft and index == 2
            else (
                "Beschreibe die Videoidee. Prüfe und speichere das Briefing für die Produktion.",
                "Prüfe Vorgaben und Risiken. Entscheide bei Punkten, die deine Freigabe brauchen.",
                "Entwickle die Story. Speichere das Script und prüfe die Szenen.",
                "Plane Aufnahmen und Dateien. Importiere Material und kläre offene Hinweise.",
                "Ergänze Metadaten und prüfe das Paket. Die Prüfung gibt den Export frei.",
            )[index]
            if self._project is not None
            else guidance.instruction
        )
        self._body.setVisible(self._project is not None)
        self._guidance_label.setVisible(True)
        self._operation.setVisible(self._busy)
        for button in self.findChildren(QPushButton):
            if button.accessibleName() == strings.B2C_NEW_PROJECT:
                button.setEnabled(bool(self._title.text().strip()) and not self._busy)

    def _has_unsaved_script(self) -> bool:
        return self._script.toPlainText() != self._saved_script

    def _script_changed(self) -> None:
        self._vm.invalidate_report()
        self._lint_timer.start()

    def _has_unsaved_drafts(self) -> bool:
        if self._project is None:
            return False
        contexts = {v.level: v.text for v in self._project.contexts}
        return (
            self._has_unsaved_script()
            or self._brief.toPlainText() != self._project.brief_text
            or self._ideas.toPlainText() != self._project.ideas
            or any(
                field.toPlainText() != contexts.get(level, "")
                for level, field in self._context_views.items()
            )
        )

    def _generate_script(self) -> None:
        if self._has_unsaved_script():
            self._set_message(strings.B2C_UNSAVED)
            return
        self._vm.generate_script()

    def _restore_script(self) -> None:
        if self._has_unsaved_script():
            self._set_message(strings.B2C_UNSAVED)
            return
        if (version := self._versions.currentData()) is not None:
            self._vm.restore_script(int(version))

    def _create(self) -> None:
        if self._has_unsaved_drafts():
            self._set_message(strings.B2C_UNSAVED_DRAFTS)
            return
        self._vm.create_project(
            self._title.text(),
            self._client.text(),
            str(self._format.currentData()),
            self._year.value(),
            sponsored=self._sponsored.isChecked(),
        )

    def _open_selected(self, index: int) -> None:
        if self._has_unsaved_drafts():
            self._set_message(strings.B2C_UNSAVED_DRAFTS)
            selected = self._projects.findData(self._vm.project_id)
            if selected >= 0:
                self._projects.setCurrentIndex(selected)
            return
        project_id = self._projects.itemData(index)
        if project_id:
            self.open_project(str(project_id))

    def _set_projects(self, rows: Sequence[Any]) -> None:
        self._projects.clear()
        for row in rows:
            self._projects.addItem(f"{row.title} ({row.client})", row.project_id)
        if self._vm.project_id:
            at = self._projects.findData(self._vm.project_id)
            if at >= 0:
                self._projects.setCurrentIndex(at)
        elif not rows:
            self._create_disclosure.toggle.setChecked(True)

    def _show_project(self, project: Any) -> None:
        previous = self._project
        same_project = previous is not None and previous.project_id == project.project_id
        locally_edited = self._has_unsaved_script()
        self._project = project
        self._page_header.subtitle.hide()
        self._projects.setToolTip(f"{project.settings.title} · {project.settings.client}")
        self._gate_list.clear()
        self._gate_list.hide()
        set_status(
            self._gate_status,
            WARN,
            "Paket noch nicht geprüft. Prüfe den aktuellen Stand vor dem Export.",
        )
        selected = self._projects.findData(project.project_id)
        if selected >= 0:
            self._projects.setCurrentIndex(selected)
        self._create_disclosure.hide()
        self._details_toggle.setEnabled(True)
        if not same_project:
            self._create_disclosure.toggle.setChecked(False)
            for field in self._context_views.values():
                field.clear()
            for count in self._context_counts.values():
                count.clear()
            self._metadata.clear()
            self._gate_list.clear()
            self._gate_status.clear()
            self._ingest_table.setRowCount(0)
            self._ingest_table.hide()
            self._messages.hide()
            self._messages.clear()
            self._lint.clear()
            self._length.clear()
            self._entries = []
            self._show_proposal(None)
        if not same_project or self._brief.toPlainText() == self._saved_brief:
            self._brief.setPlainText(project.brief_text)
        self._saved_brief = project.brief_text
        if not same_project or self._ideas.toPlainText() == previous.ideas:
            self._ideas.setPlainText(project.ideas)
        if not same_project:
            self._sponsored.setChecked(project.settings.sponsored)
        self._versions.clear()
        for version in reversed(project.script_versions):
            self._versions.addItem(f"{version.version} · {version.label}", version.version)
        self._show_model(project)
        self._show_risks(project)
        self._concepts = list(project.concepts)
        self._story_empty.setVisible(not self._concepts)
        self._concept_list.setVisible(bool(self._concepts))
        self._concept_list.clear()
        for c in self._concepts:
            mark = "✓ " if c.concept_id == project.chosen_concept else ""
            self._concept_list.addItem(
                f"{mark}{c.logline}\n   Hook: {c.hook}\n   Faden: {c.red_thread}"
            )
        if not same_project or not locally_edited or project.script == self._script.toPlainText():
            self._script.blockSignals(True)
            self._script.setPlainText(project.script)
            self._script.blockSignals(False)
            self._saved_script = project.script
        self._show_facts(project)
        self._show_plan(project)
        for variant in project.contexts:
            field = self._context_views[variant.level]
            old = (
                next((v.text for v in previous.contexts if v.level == variant.level), "")
                if same_project
                else ""
            )
            if (
                not same_project
                or field.toPlainText() == old
                or field.toPlainText() == variant.text
            ):
                field.setPlainText(variant.text)
            self._context_counts[variant.level].setText(_context_line(project, variant))
        self._winner.setText(
            strings.B2C_CONTEXT_WINNER.format(level=project.context_winner)
            if project.context_winner
            else ""
        )
        if project.metadata is not None:
            meta = project.metadata
            self._metadata.setPlainText(
                "\n".join(meta.titles) + "\n\n" + meta.description + "\n\n" + ", ".join(meta.tags)
            )
        from media_house.modules.production_project.application.contracts import parse_script

        self._summary.setText(
            strings.B2C_SUMMARY.format(
                products=sum(f.kind == "product" for f in project.facts),
                facts=len(project.facts),
                questions=len(project.brief.open_questions) if project.brief else 0,
                scenes=len(parse_script(project.script).scenes) if project.script else 0,
            )
        )
        self._dirty.setVisible(bool(project.dirty))
        self._dirty.setText(
            strings.B2C_DIRTY.format(
                items=", ".join(
                    strings.B2C_ARTIFACT_LABELS.get(a.value, a.value) for a in project.dirty
                )
            )
        )
        format_title = next(
            (title for title, key in _FORMATS if key == project.settings.format),
            project.settings.format.replace("_", " "),
        )
        self._brief_planning.configure(
            f"{project.settings.title} · {project.settings.client or 'Eigenes Projekt'} · "
            f"{format_title} · {project.settings.year}",
            available=True,
            saved=self._brief.toPlainText() == project.brief_text
            and self._ideas.toPlainText() == project.ideas
            and project.brief is not None,
        )
        if not same_project:
            self._brief_planning.go(2 if project.brief is not None else 0)
        if self._pending_location is not None:
            project_id, step, tab = self._pending_location
            if project_id == project.project_id:
                self._pending_location = None
                self._go(step)
                if tab is not None:
                    self._story_tabs.setCurrentIndex(tab)
        self._update_actions()

        self._lint_timer.stop()
        if self._script.toPlainText().strip():
            self._vm.refresh_report(self._script.toPlainText())

    def _show_requirement(self, item: Any, _previous: Any = None) -> None:
        requirement = item.data(0, Qt.ItemDataRole.UserRole) if item is not None else None
        if requirement is None:
            self._material_detail.clear()
            return
        self._material_detail.setPlainText(
            strings.B2C_MATERIAL_DETAIL.format(
                instruction=requirement.instruction,
                checklist="\n".join(f"☐ {step}" for step in requirement.howto),
                name=requirement.target_name_pattern,
                types=", ".join(requirement.accepts),
                duration=requirement.duration_hint or "-",
                depends=", ".join(requirement.depends_on) or "-",
            )
        )

    def _show_model(self, project: Any) -> None:
        self._model.clear()
        brief = project.brief
        if brief is None:
            return
        groups: dict[str, QTreeWidgetItem] = {}

        def group(name: str) -> QTreeWidgetItem:
            if name not in groups:
                groups[name] = QTreeWidgetItem(self._model, [name])
            return groups[name]

        for c in brief.constraints:
            QTreeWidgetItem(
                group("Vorgaben"), [c.text, strings.B2C_KIND_LABELS[c.kind.value], c.source.ref]
            ).setToolTip(0, c.source.quote)
        for f in brief.facts:
            QTreeWidgetItem(
                group("Fakten"),
                [
                    f"{f.label}: {f.value}",
                    "ungeprüft" if not f.verified else "geprüft",
                    f.source.ref if f.source else "",
                ],
            )
        for d in brief.deadlines:
            QTreeWidgetItem(
                group("Termine"), [f"{d.label} {d.date} {d.time}", d.kind, d.source.ref]
            )
        for m in brief.mandatory:
            QTreeWidgetItem(group("Pflichtelemente"), [m.text, m.kind.value, m.source.ref])
        for q in brief.open_questions:
            QTreeWidgetItem(
                group("Offene Fragen"), [q.text, str(q.priority), q.source.ref if q.source else ""]
            )
        for name, node in groups.items():
            node.setText(1, str(node.childCount()))
            node.setExpanded(name in {"Vorgaben", "Offene Fragen"})

    def _show_risks(self, project: Any) -> None:
        self._risks = list(project.risks)
        decided = {d.risk_id: d.action.value for d in project.decisions}
        fill(
            self._risk_table,
            [
                (
                    r.severity.value + (f" ({decided[r.risk_id]})" if r.risk_id in decided else ""),
                    r.kind.value,
                    r.where,
                    r.why,
                    r.safe_alternative,
                )
                for r in self._risks
            ],
        )
        set_status(
            self._risk_status,
            WARN,
            "Keine Risiken gespeichert. Starte die Prüfung; beachte Vorgaben und Quellen."
            if not self._risks
            else f"{len(self._risks)} gespeicherte Risiken · Wähle eine Zeile aus.",
        )

    def _show_facts(self, project: Any) -> None:
        fill(
            self._facts,
            [
                (
                    f.key,
                    f"{f.value} {f.unit}".strip(),
                    f.source.ref if f.source else "",
                    "ja" if f.verified else "nein",
                )
                for f in project.facts
                if f.kind != "product"
            ],
        )
        self._slots.blockSignals(True)
        fill(self._slots, [(s.key, s.label, s.value) for s in project.slots])
        for row, slot in enumerate(project.slots):
            for col in (0, 1):
                if (cell := self._slots.item(row, col)) is not None:
                    cell.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            if (first := self._slots.item(row, 0)) is not None:
                first.setData(Qt.ItemDataRole.UserRole, slot.key)
        self._slots.blockSignals(False)

    def _show_plan(self, project: Any) -> None:
        from media_house.modules.production_project.application.contracts import parse_script

        scenes = parse_script(project.script).scenes if project.script else ()
        fill(
            self._scenes, [(s.scene_id, s.function, s.time_hint, s.graphics_intent) for s in scenes]
        )
        self._scene_pick.clear()
        for s in scenes:
            self._scene_pick.addItem(f"{s.scene_id} {s.heading}", s.scene_id)
        fill(
            self._requirements,
            [
                (
                    str(r.order),
                    r.title,
                    r.folder,
                    strings.B2C_PRIORITY_LABELS[r.priority.value],
                    strings.B2C_TIMING_LABELS[r.timing.value],
                    strings.B2C_STATUS_LABELS[r.status.value],
                )
                for r in project.requirements
            ],
        )
        self._material_slots.clear()
        folders: dict[str, QTreeWidgetItem] = {}
        for requirement in project.requirements:
            folder = requirement.folder
            if folder not in folders:
                items = [r for r in project.requirements if r.folder == folder]
                filled = sum(r.status.value == "filled" for r in items)
                folders[folder] = QTreeWidgetItem(
                    self._material_slots, [folder, f"{filled} / {len(items)}"]
                )
            row = QTreeWidgetItem(
                folders[folder],
                [
                    requirement.title,
                    strings.B2C_STATUS_LABELS.get(
                        requirement.status.value, requirement.status.value
                    ),
                    ", ".join(requirement.scene_ids),
                ],
            )
            row.setData(0, Qt.ItemDataRole.UserRole, requirement)
            row.setToolTip(0, requirement.instruction)
        self._material_slots.expandAll()

    def _show_report(self, report: Any) -> None:
        self._lint.clear()
        self._script_tools_button.setText(f"Versionen und Prüfung ({len(report.findings)})")
        for f in report.findings:
            item = QListWidgetItem(f"[{f.severity.value}] {f.where}: {f.message}")
            item.setToolTip(f.safe_alternative)
            self._lint.addItem(item)
        self._length.setText(strings.B2C_LENGTH.format(minutes=f"{report.seconds / 60:.1f}"))

    def _show_proposal(self, proposal: Any) -> None:
        self._proposal = proposal
        self._apply.setEnabled(proposal is not None)
        if proposal is None:
            self._diff.clear()
            return
        self._rewrite_toggle.setChecked(True)
        self._toggle_rewrite(True)
        diff = difflib.unified_diff(
            proposal.before.splitlines(),
            proposal.after.splitlines(),
            "vorher",
            "nachher",
            lineterm="",
            n=1,
        )
        self._diff.setPlainText("\n".join(diff) or "Keine Änderung.")

    def _show_ingest(self, report: Any) -> None:
        manifest = report.project.manifest
        self._entries = list(manifest.entries) if manifest else []
        self._ingest_table.setVisible(bool(self._entries))
        fill(
            self._ingest_table,
            [
                (
                    e.file,
                    e.role or "?",
                    e.slot or "-",
                    "ok"
                    if e.usable
                    else "prüfen: " + "; ".join(f.message for f in e.flags if f.open),
                )
                for e in self._entries
            ],
        )
        self._messages.clear()
        for message in report.reconciliation.messages:
            self._messages.addItem(message)
        for name in report.ignored:
            self._messages.addItem(f"Ignoriert: {name}")
        self._messages.setVisible(self._messages.count() > 0)

    def _show_gate(self, report: Any) -> None:
        self._final_tabs.setCurrentIndex(1)
        self._gate_list.clear()
        self._gate_list.setVisible(bool(report.findings))
        for f in report.findings:
            overridden = f" (bewusst behalten: {f.overridden})" if f.overridden else ""
            self._gate_list.addItem(f"[{f.severity.value}] {f.where}: {f.message}{overridden}")
        if report.can_export:
            set_status(self._gate_status, OK, strings.B2C_GATE_OK)
        else:
            set_status(
                self._gate_status,
                ERROR,
                strings.B2C_GATE_BLOCKED.format(count=len(report.blocking)),
            )
