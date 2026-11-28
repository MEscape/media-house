"""Guided native editor for the existing source brief and optional creative direction.

The component owns only interaction state. Its parent saves through the existing viewmodel
and fills the sourced evidence tree after the production workflow returns successfully.
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QHeaderView,
    QPlainTextEdit,
    QSizePolicy,
    QStackedWidget,
    QTabWidget,
    QTreeWidget,
    QVBoxLayout,
    QWidget,
)

from media_house.presentation.components.studio import (
    Disclosure,
    Spacing,
    action_button,
    text_label,
)


class BriefPlanning(QWidget):
    save_requested = Signal(str, str, bool)
    import_requested = Signal()
    export_requested = Signal()
    next_requested = Signal()

    def __init__(self, source: QPlainTextEdit) -> None:
        super().__init__()
        self.source = source
        self.source.setMinimumHeight(150)
        self.source.setTabChangesFocus(True)
        self.ideas = QPlainTextEdit()
        self.ideas.setMinimumHeight(150)
        self.ideas.setTabChangesFocus(True)
        self.ideas.setAccessibleName("Kreative Richtung (optional)")
        self.ideas.setPlaceholderText(
            "Zum Beispiel: ruhig und persönlich erzählen, "
            "mit einer konkreten Alltagsszene beginnen."
        )
        self._busy = False
        self._saved = False
        self._project_available = False
        self._context = ""
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(Spacing.CONTROL)
        self.progress = text_label("", "eyebrow")
        root.addWidget(self.progress)
        self.stages = QStackedWidget()
        root.addWidget(self.stages, 1)

        source_page, source_layout = self._page(
            "Was möchtest du erzählen?",
            "Beschreibe deine Videoidee oder übernimm den Auftrag. "
            "Der Originaltext bleibt erhalten und wird für "
            "Story, Script und Material wiederverwendet.",
        )
        source_label = text_label("Videoidee oder Auftrag · erforderlich", "heading")
        source_label.setBuddy(self.source)
        source_layout.addWidget(source_label)
        source_layout.addWidget(self.source, 1)
        self.import_button = action_button(
            "Briefing aus Datei laden…", self.import_requested.emit, "tertiary"
        )
        source_layout.addWidget(
            self.import_button,
            0,
            Qt.AlignmentFlag.AlignLeft,
        )
        self.stages.addWidget(source_page)

        direction, direction_layout = self._page(
            "Gib dem Video deine Richtung",
            "Optional: Ton, Zielgruppe, Einstieg oder besondere Wünsche. "
            "Was bereits im Briefing steht, musst du hier nicht wiederholen.",
        )
        idea_label = text_label("Deine Ideen und Wünsche · optional", "heading")
        idea_label.setBuddy(self.ideas)
        direction_layout.addWidget(idea_label)
        direction_layout.addWidget(self.ideas, 1)
        options = QWidget()
        option_layout = QVBoxLayout(options)
        option_layout.setContentsMargins(0, 0, 0, 0)
        self.enrich = QCheckBox("KI-Ergänzungen verwenden")
        self.enrich.setAccessibleName("Optionale KI-Ergänzungen")
        option_layout.addWidget(self.enrich)
        option_layout.addWidget(
            text_label(
                "Ohne Auswahl wird das Briefing regelbasiert verarbeitet. "
                "Vertraulichkeit und Anbieterregeln des Projekts gelten weiterhin.",
                "muted",
            )
        )
        direction_layout.addWidget(Disclosure("Optionale Unterstützung", options))
        self.stages.addWidget(direction)

        review, review_layout = self._page(
            "Prüfe dein Briefing",
            "",
        )
        review_layout.setSpacing(Spacing.SMALL)
        self.context = text_label("", "muted")
        review_layout.addWidget(self.context)
        self.review_status = text_label("Noch nicht gespeichert", "muted")
        self.review_status.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        review_layout.addWidget(self.review_status)
        edit_sections = QHBoxLayout()
        self.edit_source = action_button("Videoidee bearbeiten", lambda: self.go(0), "tertiary")
        self.edit_direction = action_button("Richtung bearbeiten", lambda: self.go(1), "tertiary")
        edit_sections.addWidget(self.edit_source)
        edit_sections.addWidget(self.edit_direction)
        edit_sections.addStretch(1)
        review_layout.addLayout(edit_sections)
        self.review_tabs = QTabWidget()
        self.review_tabs.setAccessibleName("Briefing prüfen")
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setMinimumHeight(110)
        self.preview.setAccessibleName("Originaltext und kreative Richtung zur Prüfung")
        self.review_tabs.addTab(self.preview, "Dein Briefing")
        self.evidence = QTreeWidget()
        self.evidence.setMinimumHeight(110)
        self.evidence.setHeaderLabels(["Vorgabe oder Frage", "Art", "Quelle"])
        self.evidence.setAccessibleName("Erkannte Vorgaben und offene Fragen mit Quellen")
        self.evidence.setWordWrap(True)
        self.evidence.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.evidence.header().setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self.evidence.header().setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.evidence.setColumnWidth(1, 110)
        self.evidence.setColumnWidth(2, 80)
        self.review_tabs.addTab(self.evidence, "Vorgaben und Fragen")
        review_layout.addWidget(self.review_tabs, 1)
        self.export_button = action_button(
            "Dokumente exportieren…", self.export_requested.emit, "tertiary"
        )
        self.export_button.setProperty("workflowAction", "brief_documents")
        edit_sections.insertWidget(2, self.export_button)
        self.stages.addWidget(review)

        navigation = QHBoxLayout()
        self.back_button = action_button("Zurück", self._back)
        navigation.addWidget(self.back_button)
        self.hint = text_label("", "muted")
        navigation.addWidget(self.hint, 1)
        self.continue_button = action_button("Weiter", self._continue, "primary")
        navigation.addWidget(self.continue_button)
        root.addLayout(navigation)
        self.source.textChanged.connect(self._changed)
        self.ideas.textChanged.connect(self._changed)
        self.enrich.toggled.connect(self._changed)
        self.go(0)

    @staticmethod
    def _page(title: str, detail: str) -> tuple[QWidget, QVBoxLayout]:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(Spacing.CONTROL)
        layout.addWidget(text_label(title, "heading"))
        if detail:
            layout.addWidget(text_label(detail, "muted"))
        return page, layout

    def configure(self, context: str, *, available: bool, saved: bool) -> None:
        self._context = context
        self.context.setText(context)
        self._project_available = available
        self._saved = saved
        self._refresh()

    def set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.source.setReadOnly(busy)
        self.ideas.setReadOnly(busy)
        self.enrich.setEnabled(not busy)
        self._refresh()

    def go(self, index: int) -> None:
        self.stages.setCurrentIndex(max(0, min(index, 2)))
        if self.stages.currentIndex() == 2:
            self.preview.setPlainText(
                self.source.toPlainText()
                + (
                    "\n\nKREATIVE RICHTUNG\n" + self.ideas.toPlainText()
                    if self.ideas.toPlainText()
                    else ""
                )
            )
        self._refresh()
        if self.stages.currentIndex() == 0:
            self.source.setFocus()
        elif self.stages.currentIndex() == 1:
            self.ideas.setFocus()

    def review_saved(self) -> None:
        self._saved = True
        self.go(2)
        self.review_tabs.setCurrentIndex(1)

    def _changed(self) -> None:
        self._saved = False
        self._refresh()

    def _continue(self) -> None:
        if self._busy or not self._project_available or not self.source.toPlainText().strip():
            return
        if self.stages.currentIndex() < 2:
            self.go(self.stages.currentIndex() + 1)
        elif self._saved:
            self.next_requested.emit()
        else:
            self.save_requested.emit(
                self.source.toPlainText(), self.ideas.toPlainText(), self.enrich.isChecked()
            )

    def _back(self) -> None:
        self.go(0 if self.stages.currentIndex() == 2 else self.stages.currentIndex() - 1)

    def _refresh(self) -> None:
        index = self.stages.currentIndex()
        self.progress.setText(f"BRIEF PLANEN · {index + 1} VON 3")
        self.back_button.setVisible(index > 0)
        self.back_button.setText("Briefing bearbeiten" if index == 2 else "Zurück")
        self.back_button.setEnabled(not self._busy)
        for button in (self.import_button, self.edit_source, self.edit_direction):
            button.setEnabled(not self._busy)
        self.edit_source.setVisible(not self._busy)
        self.edit_direction.setVisible(not self._busy)
        valid = self._project_available and bool(self.source.toPlainText().strip())
        self.continue_button.setEnabled(valid and not self._busy)
        self.continue_button.setText(
            "Briefing wird gespeichert…"
            if self._busy and index == 2
            else "Zur Risikoprüfung"
            if index == 2 and self._saved
            else "Briefing speichern und auswerten"
            if index == 2
            else "Zur Prüfung"
            if index == 1
            else "Weiter"
        )
        self.hint.setText(
            "Projekt öffnen oder anlegen."
            if not self._project_available
            else "Füge deine Videoidee oder den Auftrag ein."
            if not valid
            else "Dieser Schritt ist optional."
            if index == 1
            else ""
        )
        self.review_status.setText(
            "Briefing wird gespeichert und ausgewertet. Deine Eingaben bleiben erhalten."
            if self._busy
            else "Gespeichert · Prüfe Vorgaben und offene Fragen."
            if self._saved
            else "Entwurf · Speichern markiert abhängige Planungen bei Bedarf als veraltet."
        )
        self.review_tabs.setTabEnabled(1, self._saved)
        self.export_button.setVisible(self._saved and index == 2 and not self._busy)
