"""Thumbnail Studio: Create (idea -> 3 concepts -> improve) and My reactions, plus the classic page.

Progressive disclosure: the left column asks only what is needed to start (title, pictures),
the right column shows one-click improvements first; fine-tuning, the score details and the
reference thumbnail stay folded until asked for.
"""

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QImageReader, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from media_house.modules.control_center.application.creative_studio import (
    ACCENTS,
    COST_PER_POSE_USD,
    ELEMENT_CHOICES,
    EXPRESSIONS,
    FORMAT_CHOICES,
    GAZES,
    POSE_CHOICES,
    REFINEMENTS,
    DesignRow,
    DesignState,
    IdeaForm,
    ReactionRow,
)
from media_house.modules.control_center.application.thumbnail_studio import AssetRow
from media_house.modules.control_center.presentation.viewmodels.studio_viewmodel import (
    ReactionsViewModel,
    StudioViewModel,
)
from media_house.modules.control_center.presentation.views.thumbnail_view import PreviewLabel
from media_house.modules.control_center.presentation.widgets import label, page_header
from media_house.presentation.components.studio import Disclosure, Spacing, action_button

_ROLE = Qt.ItemDataRole.UserRole
_CARD = QSize(256, 144)
_FACE = QSize(150, 200)


def _icon(path: str | None, size: QSize) -> QIcon:
    if not path:
        return QIcon()
    reader = QImageReader(path)
    reader.setAutoTransform(True)
    original = reader.size()
    if original.isValid():
        reader.setScaledSize(original.scaled(size, Qt.AspectRatioMode.KeepAspectRatio))
    image = reader.read()
    return QIcon(QPixmap.fromImage(image)) if not image.isNull() else QIcon()


def _section(title: str) -> QLabel:
    return label(title, "heading")


def _scroll(inner: QWidget, width: int) -> QScrollArea:
    area = QScrollArea()
    area.setWidget(inner)
    area.setWidgetResizable(True)
    area.setFrameShape(QScrollArea.Shape.NoFrame)
    area.setMinimumWidth(width)
    area.setMaximumWidth(width + 80)
    return area


class CreateView(QWidget):
    """Idea -> concepts -> the picture being refined."""

    def __init__(self, vm: StudioViewModel, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._vm = vm
        self._products: list[AssetRow] = []
        self._pictures: tuple[AssetRow, ...] = ()
        self._reactions: tuple[ReactionRow, ...] = ()
        self._busy = False
        self._history = (False, False)
        self._build()
        self._wire()
        self._update()

    # --- layout --------------------------------------------------------------------------------

    def _build(self) -> None:
        # left: the idea
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setSpacing(Spacing.CONTROL)
        lv.addWidget(_section("1 · The video"))
        self.title = QLineEdit()
        self.title.setPlaceholderText("Video title, e.g. Top 10 BESTE Lidl Batterien 2026/27")
        self.title.setAccessibleName("Video title")
        lv.addWidget(self.title)
        self.format = QComboBox()
        self.format.setAccessibleName("Video format")
        self.format.addItem("Format: detect from the title", "")
        for value, text in FORMAT_CHOICES:
            self.format.addItem(text, value)
        lv.addWidget(self.format)
        self.detected = label("", "muted", wrap=True)
        lv.addWidget(self.detected)
        self.video = QComboBox()
        self.video.setAccessibleName("Video (optional)")
        lv.addWidget(self.video)
        lv.addSpacing(Spacing.SMALL)
        lv.addWidget(_section("2 · Pictures"))
        self.product_list = QListWidget()
        self.product_list.setAccessibleName("Products (most important first)")
        self.product_list.setIconSize(QSize(64, 64))
        self.product_list.setMaximumHeight(160)
        lv.addWidget(label("Products (max. 3, the first is the hero)", "muted"))
        lv.addWidget(self.product_list)
        row = QHBoxLayout()
        self.product_pick = QComboBox()
        self.product_pick.setAccessibleName("Library picture to add")
        self.add_product = QPushButton("Add")
        self.import_product = QPushButton("Import…")
        self.remove_product = QPushButton("Remove")
        row.addWidget(self.product_pick, 1)
        row.addWidget(self.add_product)
        lv.addLayout(row)
        row2 = QHBoxLayout()
        row2.addWidget(self.import_product)
        row2.addWidget(self.remove_product)
        lv.addLayout(row2)
        form = QFormLayout()
        self.logo = QComboBox()
        self.logo.setAccessibleName("Retailer logo")
        self.price = QLineEdit()
        self.price.setPlaceholderText("e.g. 29,99 €")
        self.price.setAccessibleName("Price (optional)")
        form.addRow("Logo", self.logo)
        form.addRow("Price", self.price)
        lv.addLayout(form)
        self.use_face = QCheckBox("Use my face")
        self.use_face.setChecked(True)
        lv.addWidget(self.use_face)
        words = QWidget()
        wl = QFormLayout(words)
        self.line1 = QLineEdit()
        self.line2 = QLineEdit()
        self.accent_word = QLineEdit()
        self.line1.setPlaceholderText("FEUERWERK")
        self.accent_word.setPlaceholderText("WERK (the coloured part)")
        wl.addRow("Line 1", self.line1)
        wl.addRow("Line 2", self.line2)
        wl.addRow("Colour", self.accent_word)
        lv.addWidget(Disclosure("Your own words (optional)", words))
        self.generate = action_button("Generate 3 concepts", self._propose, "primary")
        lv.addWidget(self.generate)
        lv.addStretch(1)

        # centre: the picture
        centre = QWidget()
        cv = QVBoxLayout(centre)
        cv.setSpacing(Spacing.CONTROL)
        self.preview = PreviewLabel(QSize(480, 270), "Thumbnail preview")
        cv.addWidget(self.preview, 4)
        info = QHBoxLayout()
        self.feed = QLabel()
        self.feed.setFixedSize(QSize(196, 110))
        self.feed.setAccessibleName("Feed-size preview (phone)")
        self.feed.setToolTip("How it looks in the YouTube feed on a phone")
        self.score = label("", "heading", wrap=True)
        self.note = label("", "muted", wrap=True)
        side = QVBoxLayout()
        side.addWidget(self.score)
        side.addWidget(self.note)
        side.addStretch(1)
        info.addWidget(self.feed)
        info.addLayout(side, 1)
        cv.addLayout(info)
        self.strip_title = label("Concepts appear here", "muted")
        cv.addWidget(self.strip_title)
        self.strip = QListWidget()
        self.strip.setAccessibleName("Concepts and variations")
        self.strip.setViewMode(QListWidget.ViewMode.IconMode)
        self.strip.setFlow(QListWidget.Flow.LeftToRight)
        self.strip.setWrapping(False)
        self.strip.setIconSize(_CARD)
        self.strip.setMovement(QListWidget.Movement.Static)
        self.strip.setFixedHeight(_CARD.height() + 64)
        self.strip.setWordWrap(True)
        cv.addWidget(self.strip)
        self.progress = QProgressBar()
        self.progress.setTextVisible(True)
        self.progress.setVisible(False)
        cv.addWidget(self.progress)
        self.error = label("", "error", wrap=True)
        cv.addWidget(self.error)

        # right: improve
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setSpacing(Spacing.CONTROL)
        rv.addWidget(_section("3 · Improve"))
        grid = QGridLayout()
        self.refine_buttons: list[QPushButton] = []
        for i, (value, text) in enumerate(REFINEMENTS):
            b = QPushButton(text)
            b.setAccessibleName(text)
            b.clicked.connect(lambda _c=False, v=value: self._vm.refine(v))
            grid.addWidget(b, i // 2, i % 2)
            self.refine_buttons.append(b)
        rv.addLayout(grid)
        hist = QHBoxLayout()
        self.undo = QPushButton("Undo")
        self.redo = QPushButton("Redo")
        hist.addWidget(self.undo)
        hist.addWidget(self.redo)
        rv.addLayout(hist)
        self.vary = action_button("Variations A-E", self._vm.variations)
        self.ai = action_button("AI critique", self._vm.critique)
        rv.addWidget(self.vary)
        rv.addWidget(self.ai)
        self.critique = label("", "muted", wrap=True)
        rv.addWidget(self.critique)
        rv.addWidget(Disclosure("Fine-tune", self._fine_tune()))
        self.details = label("", "muted", wrap=True)
        rv.addWidget(Disclosure("Score details", self.details))
        rv.addWidget(Disclosure("Reference thumbnail", self._reference()))
        self.export = action_button("Export 1280x720 JPEG…", self._export, "primary")
        rv.addWidget(self.export)
        rv.addStretch(1)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.addWidget(_scroll(left, 330))
        split.addWidget(centre)
        split.addWidget(_scroll(right, 300))
        split.setStretchFactor(1, 1)
        split.setChildrenCollapsible(False)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(split)

    def _fine_tune(self) -> QWidget:
        box = QWidget()
        form = QFormLayout(box)
        self.ft_line1 = QLineEdit()
        self.ft_line2 = QLineEdit()
        self.ft_accent_word = QLineEdit()
        self.ft_accent = QComboBox()
        for a in ACCENTS:
            self.ft_accent.addItem(a.capitalize(), a)
        self.ft_reaction = QComboBox()
        self.ft_reaction.setIconSize(QSize(36, 48))
        self.ft_face = QComboBox()
        self.ft_face.addItem("Face left", "left")
        self.ft_face.addItem("Face right", "right")
        self.ft_has_face = QCheckBox("Show my face")
        self.ft_top = QCheckBox("Words on top")
        self.ft_glow = QSlider(Qt.Orientation.Horizontal)
        self.ft_glow.setRange(0, 100)
        self.ft_glow.setAccessibleName("Blue glow")
        self.ft_punch = QSlider(Qt.Orientation.Horizontal)
        self.ft_punch.setRange(0, 100)
        self.ft_punch.setAccessibleName("Punch")
        self.ft_price = QLineEdit()
        self.ft_price.setPlaceholderText("29,99 €")
        form.addRow("Line 1", self.ft_line1)
        form.addRow("Line 2", self.ft_line2)
        form.addRow("Coloured part", self.ft_accent_word)
        form.addRow("Colour", self.ft_accent)
        form.addRow("Reaction", self.ft_reaction)
        form.addRow("", self.ft_has_face)
        form.addRow("Side", self.ft_face)
        form.addRow("", self.ft_top)
        form.addRow("Blue glow", self.ft_glow)
        form.addRow("Punch", self.ft_punch)
        self.ft_elements: dict[str, QCheckBox] = {}
        elements = QWidget()
        eg = QGridLayout(elements)
        eg.setContentsMargins(0, 0, 0, 0)
        for i, (value, text) in enumerate(ELEMENT_CHOICES):
            cb = QCheckBox(text)
            self.ft_elements[value] = cb
            eg.addWidget(cb, i // 2, i % 2)
        form.addRow("Elements", elements)
        form.addRow("Price", self.ft_price)
        self.ft_apply = action_button("Apply", self._apply_fine_tune, "primary")
        form.addRow("", self.ft_apply)
        return box

    def _reference(self) -> QWidget:
        box = QWidget()
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 0, 0, 0)
        v.addWidget(
            label(
                "A thumbnail you like: its colours, word position and layout can be taken over.",
                "muted",
                wrap=True,
            )
        )
        self.ref_pick = QComboBox()
        self.ref_pick.setAccessibleName("Reference thumbnail")
        row = QHBoxLayout()
        self.ref_import = QPushButton("Import…")
        self.ref_read = QPushButton("Read")
        row.addWidget(self.ref_import)
        row.addWidget(self.ref_read)
        v.addWidget(self.ref_pick)
        v.addLayout(row)
        self.ref_text = label("", "muted", wrap=True)
        v.addWidget(self.ref_text)
        self.ref_influence = QComboBox()
        self.ref_influence.addItem("Low: colours", "low")
        self.ref_influence.addItem("Medium: + word position", "medium")
        self.ref_influence.addItem("High: + layout", "high")
        self.ref_influence.setCurrentIndex(1)
        self.ref_apply = QPushButton("Apply to my thumbnail")
        v.addWidget(self.ref_influence)
        v.addWidget(self.ref_apply)
        return box

    # --- wiring --------------------------------------------------------------------------------

    def _wire(self) -> None:
        vm = self._vm
        vm.catalogue_changed.connect(self._on_catalogue)
        vm.reactions_changed.connect(self._on_reactions)
        vm.picture_added.connect(self._on_picture_added)
        vm.concepts_changed.connect(self._on_concepts)
        vm.current_changed.connect(self._on_current)
        vm.note_changed.connect(self.note.setText)
        vm.critique_changed.connect(
            lambda notes: self.critique.setText("\n".join(f"• {n}" for n in notes))
        )
        vm.reference_changed.connect(self.ref_text.setText)
        vm.history_changed.connect(self._on_history)
        vm.busy_changed.connect(self._on_busy)
        vm.progress_changed.connect(self._on_progress)
        vm.error_changed.connect(self.error.setText)
        self.title.editingFinished.connect(self._detect)
        self.title.textChanged.connect(lambda _t: self._update())
        self.add_product.clicked.connect(self._add_product)
        self.remove_product.clicked.connect(self._remove_product)
        self.import_product.clicked.connect(lambda: self._import("product"))
        self.strip.itemClicked.connect(self._on_strip)
        self.undo.clicked.connect(vm.undo)
        self.redo.clicked.connect(vm.redo)
        self.ref_import.clicked.connect(lambda: self._import("reference"))
        self.ref_read.clicked.connect(lambda: vm.read_reference(self.ref_pick.currentData() or ""))
        self.ref_apply.clicked.connect(lambda: vm.apply_reference(self.ref_influence.currentData()))

    def _detect(self) -> None:
        text = self.title.text().strip()
        if not text:
            self.detected.setText("")
            return
        _, name, confidence = self._vm.detect(text)
        sure = "sure" if confidence >= 0.6 else "a guess"
        self.detected.setText(f"Detected: {name} ({sure}) — change it above if wrong.")

    def _on_catalogue(self, videos: tuple[AssetRow, ...], pictures: tuple[AssetRow, ...]) -> None:
        self._pictures = pictures
        for combo, rows, none in (
            (self.video, videos, "(no video)"),
            (self.product_pick, pictures, None),
            (self.logo, pictures, "(no logo)"),
            (self.ref_pick, pictures, None),
        ):
            keep = combo.currentData()
            combo.blockSignals(True)
            combo.clear()
            if none is not None:
                combo.addItem(none, "")
            for r in rows:
                combo.addItem(
                    _icon(r.path, QSize(32, 32)) if combo is not self.video else QIcon(),
                    r.name,
                    r.asset_id,
                )
            index = combo.findData(keep)
            combo.setCurrentIndex(max(index, 0))
            combo.blockSignals(False)
        self._update()

    def _on_reactions(self, rows: tuple[ReactionRow, ...]) -> None:
        self._reactions = tuple(r for r in rows if r.usable)
        keep = self.ft_reaction.currentData()
        self.ft_reaction.clear()
        for r in self._reactions:
            self.ft_reaction.addItem(
                _icon(r.path, QSize(36, 48)), f"{r.name} ({r.expression})", r.asset_id
            )
        index = self.ft_reaction.findData(keep)
        self.ft_reaction.setCurrentIndex(max(index, 0))

    def _on_picture_added(self, role: str, row: AssetRow) -> None:
        if role == "product":
            self._append_product(row)
        elif role == "reference":
            index = self.ref_pick.findData(row.asset_id)
            if index >= 0:
                self.ref_pick.setCurrentIndex(index)
            self._vm.read_reference(row.asset_id)

    def _add_product(self) -> None:
        asset_id = self.product_pick.currentData()
        row = next((p for p in self._pictures if p.asset_id == asset_id), None)
        if row is not None:
            self._append_product(row)

    def _append_product(self, row: AssetRow) -> None:
        if len(self._products) >= 3 or any(p.asset_id == row.asset_id for p in self._products):
            return
        self._products.append(row)
        item = QListWidgetItem(_icon(row.path, QSize(64, 64)), row.name)
        item.setData(_ROLE, row.asset_id)
        self.product_list.addItem(item)
        self._update()

    def _remove_product(self) -> None:
        row = self.product_list.currentRow()
        if row >= 0:
            self.product_list.takeItem(row)
            del self._products[row]
        self._update()

    def _import(self, role: str) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose a picture", "", "Pictures (*.png *.jpg *.jpeg *.webp)"
        )
        if path:
            self._vm.import_picture(path, role)

    def _propose(self) -> None:
        self._vm.propose(
            IdeaForm(
                title=self.title.text().strip(),
                video_id=self.video.currentData() or "",
                format=self.format.currentData() or "",
                line1=self.line1.text(),
                line2=self.line2.text(),
                accent=self.accent_word.text(),
                product_ids=tuple(p.asset_id for p in self._products),
                logo_id=self.logo.currentData() or "",
                price=self.price.text(),
                use_face=self.use_face.isChecked(),
            )
        )

    def _on_concepts(self, head: str, rows: tuple[DesignRow, ...]) -> None:
        self.strip_title.setText(head)
        self.strip.clear()
        for r in rows:
            score = f" · {r.score}" if r.score is not None else ""
            item = QListWidgetItem(_icon(r.path, _CARD), f"{r.label}{score}")
            item.setData(_ROLE, r)
            tip = "\n".join(x for x in (r.direction, r.hook, r.why, *r.notes) if x)
            item.setToolTip(tip)
            self.strip.addItem(item)

    def _on_strip(self, item: QListWidgetItem) -> None:
        row = item.data(_ROLE)
        if isinstance(row, DesignRow):
            self._vm.select(row)

    def _on_current(self, row: DesignRow | None) -> None:
        self.preview.show_file(row.path if row else None)
        if row is None:
            self.feed.clear()
            self.score.setText("")
            self._update()
            return
        self.feed.setPixmap(_icon(row.path, QSize(196, 110)).pixmap(QSize(196, 110)))
        small = "readable on a phone" if row.readable_small else "words too small on a phone"
        self.score.setText(
            f"Design score {row.score}/100 · {small}" if row.score is not None else ""
        )
        lines = [*row.score_lines, ""]
        if row.good:
            lines += ["Works:", *(f"✓ {g}" for g in row.good), ""]
        if row.weak:
            lines += ["Weak:", *(f"✗ {w}" for w in row.weak), ""]
        lines.append(self._vm.studio.disclaimer())
        self.details.setText("\n".join(lines))
        self._fill_fine_tune(self._vm.studio.state(row.design))
        self._update()

    def _fill_fine_tune(self, s: DesignState) -> None:
        self.ft_line1.setText(s.line1)
        self.ft_line2.setText(s.line2)
        self.ft_accent_word.setText(s.accent_word)
        self.ft_accent.setCurrentIndex(max(0, self.ft_accent.findData(s.accent)))
        if s.reaction_id:
            self.ft_reaction.setCurrentIndex(max(0, self.ft_reaction.findData(s.reaction_id)))
        self.ft_has_face.setChecked(s.has_face)
        self.ft_face.setCurrentIndex(max(0, self.ft_face.findData(s.face_side)))
        self.ft_top.setChecked(s.text_top)
        self.ft_glow.setValue(round(s.glow * 100))
        self.ft_punch.setValue(round(s.intensity * 100))
        for value, cb in self.ft_elements.items():
            cb.setChecked(value in s.elements)
        self.ft_price.setText(s.price)

    def _apply_fine_tune(self) -> None:
        self._vm.apply_state(
            DesignState(
                line1=self.ft_line1.text(),
                line2=self.ft_line2.text(),
                accent_word=self.ft_accent_word.text(),
                accent=self.ft_accent.currentData(),
                reaction_id=self.ft_reaction.currentData() or "",
                face_side=self.ft_face.currentData(),
                text_top=self.ft_top.isChecked(),
                glow=self.ft_glow.value() / 100,
                intensity=self.ft_punch.value() / 100,
                elements=frozenset(v for v, cb in self.ft_elements.items() if cb.isChecked()),
                price=self.ft_price.text(),
                has_face=self.ft_has_face.isChecked(),
            )
        )

    def _on_history(self, can_undo: bool, can_redo: bool) -> None:
        self._history = (can_undo, can_redo)
        self._update()

    def _export(self) -> None:
        if self._vm.current is None:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export thumbnail", "thumbnail.jpg", "JPEG (*.jpg)"
        )
        if path:
            self._vm.export(path)

    def _on_busy(self, busy: bool) -> None:
        self._busy = busy
        self.progress.setVisible(busy)
        if not busy:
            self.progress.setRange(0, 0)
        self._update()

    def _on_progress(self, current: int, total: int, message: str) -> None:
        self.progress.setRange(0, total or 0)
        self.progress.setValue(current)
        self.progress.setFormat(message or "%p%")

    def _update(self) -> None:
        has = self._vm.current is not None
        idle = not self._busy
        self.generate.setEnabled(idle and bool(self.title.text().strip()))
        for w in (
            *self.refine_buttons,
            self.vary,
            self.ai,
            self.export,
            self.ft_apply,
            self.ref_apply,
        ):
            w.setEnabled(idle and has)
        self.undo.setEnabled(idle and self._history[0])
        self.redo.setEnabled(idle and self._history[1])
        self.remove_product.setEnabled(bool(self._products))
        self.add_product.setEnabled(len(self._products) < 3 and self.product_pick.count() > 0)


class PoseDialog(QDialog):
    """Choose which reaction poses to generate (with the cost up front)."""

    def __init__(self, existing: set[str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Generate reaction poses")
        v = QVBoxLayout(self)
        v.addWidget(
            label(
                "New poses are made from your own photos (Nano Banana 2.1 via OpenRouter). "
                "Each new pose starts as 'pending': approve only the ones that really look "
                "like you.",
                "muted",
                wrap=True,
            )
        )
        self.list = QListWidget()
        for pose_id, text in POSE_CHOICES:
            item = QListWidgetItem(text + ("  (you have one)" if pose_id in existing else ""))
            item.setData(_ROLE, pose_id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(
                Qt.CheckState.Unchecked if pose_id in existing else Qt.CheckState.Checked
            )
            self.list.addItem(item)
        v.addWidget(self.list)
        self.cost = label("", "muted")
        v.addWidget(self.cost)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        v.addWidget(buttons)
        self.list.itemChanged.connect(lambda _i: self._cost())
        self._cost()

    def chosen(self) -> list[str]:
        out = []
        for i in range(self.list.count()):
            item = self.list.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                out.append(str(item.data(_ROLE)))
        return out

    def _cost(self) -> None:
        n = len(self.chosen())
        self.cost.setText(f"{n} pose(s) · about {n * COST_PER_POSE_USD:.2f} USD")


class ReactionsView(QWidget):
    """My Reaction Library: photos and generated poses, reviewed one by one."""

    def __init__(self, vm: ReactionsViewModel, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._vm = vm
        self._rows: tuple[ReactionRow, ...] = ()
        self._current: ReactionRow | None = None
        self._build()
        self._wire()

    def _build(self) -> None:
        top = QHBoxLayout()
        self.add = action_button("Add photos of me…", self._add, "primary")
        self.gen = action_button("Generate poses…", self._generate)
        self.show_filter = QComboBox()
        self.show_filter.setAccessibleName("Show")
        for text, value in (
            ("All", ""),
            ("To review", "pending"),
            ("Approved", "approved"),
            ("Favourites", "fav"),
            ("Rejected", "rejected"),
        ):
            self.show_filter.addItem(text, value)
        self.expr_filter = QComboBox()
        self.expr_filter.addItem("Any expression", "")
        for e in EXPRESSIONS:
            self.expr_filter.addItem(e.capitalize(), e)
        top.addWidget(self.add)
        top.addWidget(self.gen)
        top.addStretch(1)
        top.addWidget(self.show_filter)
        top.addWidget(self.expr_filter)
        self.status = label(
            "Add 3-6 photos of yourself (front, both sides, profile). Then generate poses "
            "from them.",
            "muted",
            wrap=True,
        )
        self.progress = QProgressBar()
        self.progress.setVisible(False)
        self.error = label("", "error", wrap=True)
        self.grid = QListWidget()
        self.grid.setAccessibleName("Reactions")
        self.grid.setViewMode(QListWidget.ViewMode.IconMode)
        self.grid.setIconSize(_FACE)
        self.grid.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.grid.setMovement(QListWidget.Movement.Static)
        self.grid.setSpacing(Spacing.SMALL)
        self.grid.setWordWrap(True)
        self.grid.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        detail = QWidget()
        dv = QVBoxLayout(detail)
        self.big = PreviewLabel(QSize(240, 320), "Reaction preview")
        self.big.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        dv.addWidget(self.big, 1)
        form = QFormLayout()
        self.name = QLineEdit()
        self.expression = QComboBox()
        for e in EXPRESSIONS:
            self.expression.addItem(e.capitalize(), e)
        self.gaze = QComboBox()
        for g in GAZES:
            self.gaze.addItem(f"Looks {g}" if g != "camera" else "Looks into the camera", g)
        self.state = label("", "muted")
        form.addRow("Name", self.name)
        form.addRow("Expression", self.expression)
        form.addRow("Gaze", self.gaze)
        form.addRow("State", self.state)
        dv.addLayout(form)
        buttons = QGridLayout()
        self.approve = QPushButton("✓ Approve")
        self.reject = QPushButton("✗ Reject")
        self.fav = QPushButton("★ Favourite")
        self.fav.setCheckable(True)
        self.save = QPushButton("Save")
        self.remove = QPushButton("Remove")
        buttons.addWidget(self.approve, 0, 0)
        buttons.addWidget(self.reject, 0, 1)
        buttons.addWidget(self.fav, 1, 0)
        buttons.addWidget(self.save, 1, 1)
        buttons.addWidget(self.remove, 2, 0, 1, 2)
        dv.addLayout(buttons)
        split = QSplitter(Qt.Orientation.Horizontal)
        split.addWidget(self.grid)
        split.addWidget(_scroll(detail, 300))
        split.setStretchFactor(0, 1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(top)
        layout.addWidget(self.status)
        layout.addWidget(self.progress)
        layout.addWidget(self.error)
        layout.addWidget(split, 1)
        self._show(None)

    def _wire(self) -> None:
        vm = self._vm
        vm.rows_changed.connect(self._on_rows)
        vm.row_changed.connect(self._on_row)
        vm.status_changed.connect(self.status.setText)
        vm.error_changed.connect(self.error.setText)
        vm.busy_changed.connect(self._on_busy)
        vm.progress_changed.connect(self._on_progress)
        self.grid.currentItemChanged.connect(
            lambda item, _prev: self._show(item.data(_ROLE) if item else None)
        )
        self.show_filter.currentIndexChanged.connect(lambda _i: self._fill())
        self.expr_filter.currentIndexChanged.connect(lambda _i: self._fill())
        self.approve.clicked.connect(lambda: self._change(status="approved"))
        self.reject.clicked.connect(lambda: self._change(status="rejected"))
        self.fav.clicked.connect(lambda checked: self._change(favorite=checked))
        self.save.clicked.connect(
            lambda: self._change(
                name=self.name.text().strip(),
                expression=self.expression.currentData(),
                gaze=self.gaze.currentData(),
            )
        )
        self.remove.clicked.connect(self._remove)

    def _add(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Photos of you", "", "Pictures (*.png *.jpg *.jpeg *.webp)"
        )
        if paths:
            self._vm.add_photos(paths)

    def _generate(self) -> None:
        existing = {r.pose_id for r in self._rows if r.pose_id and r.status != "rejected"}
        dialog = PoseDialog(existing, self)
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.chosen():
            self._vm.generate(dialog.chosen())

    def _on_rows(self, rows: tuple[ReactionRow, ...]) -> None:
        self._rows = rows
        self._fill()

    def _on_row(self, row: ReactionRow) -> None:
        self._rows = tuple(row if r.asset_id == row.asset_id else r for r in self._rows)
        self._fill(select=row.asset_id)

    def _fill(self, select: str = "") -> None:
        keep = select or (self._current.asset_id if self._current else "")
        want = self.show_filter.currentData()
        expr = self.expr_filter.currentData()
        self.grid.clear()
        for r in self._rows:
            if want == "fav" and not r.favorite:
                continue
            if want and want != "fav" and r.status != want:
                continue
            if expr and r.expression != expr:
                continue
            mark = {"pending": "● to review", "approved": "✓", "rejected": "✗"}.get(r.status, "")
            item = QListWidgetItem(
                _icon(r.path, _FACE), f"{'★ ' if r.favorite else ''}{r.name}\n{mark}"
            )
            item.setData(_ROLE, r)
            self.grid.addItem(item)
            if r.asset_id == keep:
                self.grid.setCurrentItem(item)
        if self.grid.currentItem() is None:
            self._show(None)

    def _show(self, row: ReactionRow | None) -> None:
        self._current = row
        for w in (
            self.name,
            self.expression,
            self.gaze,
            self.approve,
            self.reject,
            self.fav,
            self.save,
            self.remove,
        ):
            w.setEnabled(row is not None)
        self.big.show_file(row.path if row else None)
        if row is None:
            self.state.setText("")
            return
        self.name.setText(row.name)
        self.expression.setCurrentIndex(max(0, self.expression.findData(row.expression)))
        self.gaze.setCurrentIndex(max(0, self.gaze.findData(row.gaze)))
        kind = "your photo" if row.kind == "original" else "generated"
        self.state.setText(f"{row.status} · {kind}")
        self.fav.setChecked(row.favorite)

    def _change(self, **changes: object) -> None:
        if self._current is not None:
            self._vm.update(self._current, **changes)

    def _remove(self) -> None:
        if self._current is not None:
            self._vm.remove(self._current.asset_id)

    def _on_busy(self, busy: bool) -> None:
        self.progress.setVisible(busy)
        self.add.setEnabled(not busy)
        self.gen.setEnabled(not busy)

    def _on_progress(self, current: int, total: int, message: str) -> None:
        self.progress.setRange(0, total or 0)
        self.progress.setValue(current)
        self.progress.setFormat(message or "%p%")


class ThumbnailStudioPage(QWidget):
    """The Thumbnail page: Create, My reactions, and the classic shop-phone designer."""

    def __init__(
        self,
        create: CreateView,
        reactions: ReactionsView,
        classic: QWidget,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.create_view = create
        self.reactions_view = reactions
        self.classic_view = classic
        self.tabs = QTabWidget()
        self.tabs.setAccessibleName("Thumbnail Studio sections")
        self.tabs.addTab(create, "Create")
        self.tabs.addTab(reactions, "My reactions")
        self.tabs.addTab(classic, "Classic A/B/C (shop phone)")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(Spacing.PAGE, Spacing.PAGE, Spacing.PAGE, Spacing.SECTION)
        layout.setSpacing(Spacing.SECTION)
        layout.addWidget(
            page_header(
                "Thumbnail Studio",
                "Your video idea becomes three concepts with your reaction; improve the best one "
                "with one click. Black grid, blue glow and your corner bars are always on.",
            )
        )
        layout.addWidget(self.tabs, 1)
