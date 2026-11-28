"""The asset vault page: assets kept across projects, and what a project folder should add.

Passive: renders ``VaultPageState`` and forwards intents to ``AssetVaultViewModel``. Left: the
kept assets (search by name/alias/brand/tag, filter by kind and season). Right: "Projektordner
prüfen" lists the files the vault recommends, each with its score and the reasons behind it;
ticked ones are kept with one click.

The two regions use separate native tabs so each keeps enough space at compact widths.
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from media_house.modules.media_library.application.contracts import VaultKind
from media_house.modules.media_library.presentation.viewmodels.asset_vault_viewmodel import (
    AssetVaultViewModel,
    VaultPageState,
)
from media_house.presentation.components.studio import Spacing

_KIND_LABELS = {
    VaultKind.LOGO: "Logo", VaultKind.PACKSHOT: "Packshot", VaultKind.PRODUCT_PHOTO: "Produktfoto",
    VaultKind.ARCHIVE: "Archiv", VaultKind.PLATE: "Hintergrund", VaultKind.FOOTAGE: "Footage",
    VaultKind.MUSIC: "Musik", VaultKind.SFX: "Soundeffekt", VaultKind.OVERLAY: "Overlay",
    VaultKind.BRAND: "Kanal-Branding", VaultKind.REACTION: "Reaktion", VaultKind.OTHER: "Sonstiges",
}  # fmt: skip
_LICENCE = {True: "frei", False: "nicht kommerziell", None: "ungeklärt"}


class AssetVaultView(QWidget):
    def __init__(self, viewmodel: AssetVaultViewModel) -> None:
        super().__init__()
        self._vm = viewmodel
        self._rendering = False
        self._loading = False

        title = QLabel("Asset-Bibliothek")
        title.setProperty("role", "title")
        helper = QLabel(
            "Logos, Produktbilder, Hintergründe und Sounds für deine Projekte. "
            "Nimm Dateien auf oder prüfe einen Projektordner auf wiederverwendbare Assets."
        )
        helper.setToolTip(f"Speicherort: {viewmodel.root}")
        helper.setProperty("role", "muted")
        helper.setWordWrap(True)

        self._search = QLineEdit()
        self._search.setPlaceholderText("Suchen: Name, Marke, Tag … (z. B. golden phoenix)")
        self._search.setClearButtonEnabled(True)
        self._search.setMinimumWidth(200)
        self._search.setAccessibleName("Assets suchen")
        self._kind = QComboBox()
        self._kind.addItem("Alle Arten", None)
        for k, label in _KIND_LABELS.items():
            self._kind.addItem(label, k)
        self._era = QComboBox()
        self._era.addItem("Alle Saisons", "")
        self._era.addItem("Neueste je Produkt", "latest")
        self._era.addItem("Vorgänger je Produkt", "previous")
        self._kind.setAccessibleName("Asset-Art")
        self._era.setAccessibleName("Saison")
        add = QPushButton("Dateien aufnehmen…")
        self._add_button = add
        add.setProperty("role", "primary")
        add.setToolTip("Dateien werden in die Bibliothek kopiert; Originale bleiben unverändert.")
        filters = QHBoxLayout()
        filters.addWidget(self._kind)
        filters.addWidget(self._era)
        filters.addStretch(1)
        search_actions = QHBoxLayout()
        search_actions.addWidget(self._search, 1)
        search_actions.addWidget(add)

        self._table = QTableWidget(0, 6)
        self._table.setHorizontalHeaderLabels(
            ["Name", "Art", "Marke", "Saison", "Lizenz", "Genutzt"]
        )
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.setAccessibleName("Gespeicherte Assets")
        self._library_hint = QLabel()
        self._library_hint.setWordWrap(True)
        self._library_hint.setProperty("role", "muted")
        clear = QPushButton("Lizenz: frei")
        clear.setToolTip("Für kommerzielle Videos freigegeben (Nachweis liegt vor)")
        unclear = QPushButton("Lizenz: ungeklärt")
        drop = QPushButton("Aus Bibliothek entfernen")
        drop.setToolTip("Nur aus dem Index; die Datei bleibt im Ordner")
        self._selection_actions = (clear, unclear, drop)
        actions = QHBoxLayout()
        actions.addWidget(clear)
        actions.addWidget(unclear)
        actions.addStretch(1)
        actions.addWidget(drop)
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.setSpacing(Spacing.SMALL)
        lv.addLayout(search_actions)
        lv.addLayout(filters)
        lv.addWidget(self._library_hint)
        lv.addWidget(self._table, 1)
        lv.addLayout(actions)

        check = QPushButton("Projektordner prüfen…")
        self._check_button = check
        check.setToolTip(
            "Empfiehlt, welche Dateien eines Projekts dauerhaft gespeichert werden sollen"
        )
        self._accept = QPushButton("Angehakte speichern")
        self._accept.setProperty("role", "primary")
        self._recs = QTableWidget(0, 5)
        self._recs.setHorizontalHeaderLabels(["", "Score", "Datei", "Art", "Status"])
        self._recs.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self._recs.setColumnWidth(0, 36)
        self._recs.setColumnWidth(1, 70)
        self._recs.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._recs.setAccessibleName("Empfehlungen")
        self._recommendation_hint = QLabel()
        self._recommendation_hint.setProperty("role", "muted")
        self._recommendation_hint.setWordWrap(True)
        self._why = QTextEdit()
        self._why.setReadOnly(True)
        self._why.setPlaceholderText("Begründung der ausgewählten Empfehlung")
        self._why.setMaximumHeight(140)
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        rv.setSpacing(Spacing.SMALL)
        head = QHBoxLayout()
        head.addWidget(check)
        head.addStretch(1)
        head.addWidget(self._accept)
        rv.addLayout(head)
        rv.addWidget(self._recommendation_hint)
        rv.addWidget(self._recs, 1)
        rv.addWidget(self._why)

        self._tabs = QTabWidget()
        self._tabs.setAccessibleName("Asset-Bibliothek Bereiche")
        self._tabs.addTab(left, "Bibliothek")
        self._tabs.addTab(right, "Projektordner prüfen")
        self._progress = QProgressBar()
        self._progress.setRange(0, 0)
        self._progress.setTextVisible(False)
        self._progress.setAccessibleName("Asset-Bibliothek wird aktualisiert")
        self._progress.hide()
        for button in (add, check, self._accept, *self._selection_actions):
            button.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)

        self._error = QLabel()
        self._error.setProperty("role", "alert")
        self._error.setWordWrap(True)
        self._error.hide()
        root = QVBoxLayout(self)
        root.setContentsMargins(Spacing.PAGE, Spacing.PAGE, Spacing.PAGE, Spacing.SECTION)
        root.setSpacing(Spacing.CONTROL)
        root.addWidget(title)
        root.addWidget(helper)
        root.addWidget(self._error)
        root.addWidget(self._progress)
        root.addWidget(self._tabs, 1)

        self._search.returnPressed.connect(self._apply)
        self._kind.currentIndexChanged.connect(lambda _i: self._apply())
        self._era.currentIndexChanged.connect(lambda _i: self._apply())
        add.clicked.connect(self._add)
        clear.clicked.connect(lambda: self._licence(True))
        unclear.clicked.connect(lambda: self._licence(None))
        drop.clicked.connect(self._drop)
        check.clicked.connect(self._check)
        self._accept.clicked.connect(viewmodel.accept_ticked)
        self._table.itemSelectionChanged.connect(self._update_selection_actions)
        self._recs.itemChanged.connect(self._ticked)
        self._recs.currentCellChanged.connect(lambda r, _c, _pr, _pc: self._explain(r))
        viewmodel.state_changed.connect(self._render)
        self._render(viewmodel.state)

    # --- intents ----------------------------------------------------------------------------
    def _apply(self) -> None:
        self._vm.set_filter(self._search.text(), self._kind.currentData(), self._era.currentData())

    def _add(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "Dateien aufnehmen")
        if not paths:
            return
        labels = list(_KIND_LABELS.values())
        label, ok = QInputDialog.getItem(self, "Art", "Was zeigen die Dateien?", labels, 1, False)
        if not ok:
            return
        kind = next(k for k, v in _KIND_LABELS.items() if v == label)
        entity = ""
        if len(paths) == 1:
            entity, _ = QInputDialog.getText(self, "Name", "Marke/Produkt (leer = aus Dateiname):")
        self._vm.add_files(paths, kind, entity.strip())

    def _selected_key(self) -> str | None:
        row = self._table.currentRow()
        item = self._table.item(row, 0) if row >= 0 else None
        return str(item.data(Qt.ItemDataRole.UserRole)) if item else None

    def _licence(self, cleared: bool | None) -> None:
        if (key := self._selected_key()) is not None:
            self._vm.set_licence(key, cleared)

    def _drop(self) -> None:
        if (key := self._selected_key()) is not None:
            self._vm.remove(key)

    def _check(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Projektordner wählen")
        if not folder:
            return
        script, _ = QFileDialog.getOpenFileName(
            self,
            "Skript/Transcript (optional, verbessert die Empfehlung)",
            folder,
            "Text (*.md *.txt)",
        )
        self._vm.check_folder(folder, script)

    def _ticked(self, item: QTableWidgetItem) -> None:
        if self._rendering or item.column() != 0:
            return
        self._vm.tick(
            str(item.data(Qt.ItemDataRole.UserRole)), item.checkState() == Qt.CheckState.Checked
        )

    def _explain(self, row: int) -> None:
        recs = self._vm.state.recommendations
        if 0 <= row < len(recs):
            r = recs[row]
            self._why.setPlainText(
                f"{r.entity} · {_KIND_LABELS[r.kind]} · Saison {r.era or '-'}\n"
                + "\n".join(f"• {why}" for why in r.reasons)
            )
        else:
            self._why.clear()

    def _update_selection_actions(self) -> None:
        available = not self._loading and self._selected_key() is not None
        for button in self._selection_actions:
            button.setEnabled(available)
            button.setAccessibleDescription(
                "Wähle zuerst ein Asset aus der Bibliothek." if not available else ""
            )

    # --- rendering --------------------------------------------------------------------------
    def _render(self, state: VaultPageState) -> None:
        selected_key = self._selected_key()
        selected_recommendation = self._recs.item(self._recs.currentRow(), 0)
        selected_path = (
            selected_recommendation.data(Qt.ItemDataRole.UserRole)
            if selected_recommendation is not None
            else None
        )
        self._rendering = True
        try:
            self._loading = state.loading
            self._progress.setVisible(state.loading)
            self._add_button.setEnabled(not state.loading)
            self._check_button.setEnabled(not state.loading)
            self._kind.setEnabled(not state.loading)
            self._era.setEnabled(not state.loading)
            self._recs.setEnabled(not state.loading)
            self._library_hint.setText(
                "Bibliothek wird aktualisiert…"
                if state.loading
                else (
                    f"{len(state.hits)} Asset(s) · "
                    "Wähle einen Eintrag, um seine Lizenz zu bearbeiten."
                )
                if state.hits
                else "Keine passenden Assets. Ändere Suche oder Filter."
                if state.text or state.kind or state.era
                else (
                    "Deine Bibliothek ist noch leer. Nimm Dateien auf; "
                    "sie bleiben für weitere Projekte verfügbar."
                )
            )
            self._recommendation_hint.setText(
                "Bibliothek wird aktualisiert…"
                if state.loading
                else (
                    f"Empfehlungen: {len(state.recommendations)} · "
                    f"ausgewählt: {len(state.ticked)}. "
                    "Prüfe die Begründung vor dem Speichern."
                )
                if state.recommendations
                else (
                    "Keine neuen wiederverwendbaren Assets in diesem Ordner gefunden. "
                    "Bereits gespeicherte Dateien werden ausgelassen."
                )
                if state.folder
                else (
                    "Prüfe einen Projektordner. Wähle anschließend die Dateien aus, "
                    "die du dauerhaft behalten möchtest."
                )
            )
            self._error.setText(state.error)
            self._error.setVisible(bool(state.error))
            self._table.setRowCount(len(state.hits))
            for i, h in enumerate(state.hits):
                e = h.entry
                cells = (e.entity, _KIND_LABELS[e.kind], e.brand, e.era or "-",
                         _LICENCE[e.commercial_use], f"{e.uses}x")  # fmt: skip
                for c, text in enumerate(cells):
                    item = QTableWidgetItem(text)
                    if c == 0:
                        item.setData(Qt.ItemDataRole.UserRole, e.key)
                        item.setToolTip(", ".join(e.aliases) or e.entity)
                    self._table.setItem(i, c, item)
                if e.key == selected_key:
                    self._table.setCurrentCell(i, 0)
            self._recs.setRowCount(len(state.recommendations))
            for i, r in enumerate(state.recommendations):
                tick = QTableWidgetItem()
                tick.setFlags(tick.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                tick.setCheckState(
                    Qt.CheckState.Checked
                    if r.candidate.path in state.ticked
                    else Qt.CheckState.Unchecked
                )
                tick.setData(Qt.ItemDataRole.UserRole, r.candidate.path)
                self._recs.setItem(i, 0, tick)
                name = r.candidate.path.replace("\\", "/").rsplit("/", 1)[-1]
                for c, text in enumerate(
                    (f"{r.score:.2f}", name, _KIND_LABELS[r.kind], r.status), 1
                ):
                    self._recs.setItem(i, c, QTableWidgetItem(text))
                if r.candidate.path == selected_path:
                    self._recs.setCurrentCell(i, 2)
            self._accept.setEnabled(bool(state.ticked) and not state.loading)
            self._why.setVisible(bool(state.recommendations))
            self._explain(self._recs.currentRow())
            self._update_selection_actions()
        finally:
            self._rendering = False
