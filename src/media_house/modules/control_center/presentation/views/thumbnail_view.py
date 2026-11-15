"""The Thumbnail page: the brief on the left, the variants and the feed preview on the right."""

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QPixmap, QResizeEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from media_house.modules.control_center.application.thumbnail_studio import (
    AssetRow,
    StudioCatalogue,
    ThumbnailForm,
    VariantRow,
    brief_of,
)
from media_house.modules.control_center.presentation import strings
from media_house.modules.control_center.presentation.viewmodels.thumbnail_viewmodel import (
    ThumbnailViewModel,
)
from media_house.modules.control_center.presentation.widgets import label, page_header
from media_house.presentation.components.studio import Disclosure, Spacing
from media_house.shared.errors import InvariantViolation

_ICON = QSize(160, 90)
_ROLE_ID = Qt.ItemDataRole.UserRole


class PreviewLabel(QLabel):
    """A picture scaled to the label, aspect kept (16:9 thumbnails)."""

    def __init__(self, minimum: QSize, accessible_name: str) -> None:
        super().__init__()
        self.setProperty("role", "preview")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumSize(minimum)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.setWordWrap(True)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setAccessibleName(accessible_name)
        self._pixmap = QPixmap()

    def show_file(self, path: str | None) -> None:
        self._pixmap = QPixmap(path) if path else QPixmap()
        self._fit()

    def has_picture(self) -> bool:
        return not self._pixmap.isNull()

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 (Qt API)
        super().resizeEvent(event)
        self._fit()

    def _fit(self) -> None:
        if self._pixmap.isNull():
            self.setText("Your thumbnail preview\nDesign a variant to see it here.")
            return
        self.setPixmap(
            self._pixmap.scaled(
                self.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )


def _combo(accessible_name: str) -> QComboBox:
    combo = QComboBox()
    combo.setAccessibleName(accessible_name)
    return combo


def _fill(combo: QComboBox, rows: tuple[AssetRow, ...], *, none: str | None) -> None:
    keep = combo.currentData()
    combo.blockSignals(True)
    combo.clear()
    if none is not None:
        combo.addItem(none, "")
    for row in rows:
        combo.addItem(row.name, row.asset_id)
    index = combo.findData(keep)
    combo.setCurrentIndex(max(index, 0))
    combo.blockSignals(False)


def _select(combo: QComboBox, asset_id: str) -> None:
    index = combo.findData(asset_id)
    if index >= 0:
        combo.setCurrentIndex(index)


class ThumbnailView(QWidget):
    def __init__(self, viewmodel: ThumbnailViewModel, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._vm = viewmodel
        #: A reaction just uploaded: selected once the refreshed catalogue arrives.
        self._pending_reaction = ""
        self._is_busy = False
        self._build()
        self._wire()
        self._update_actions()

    # --- layout --------------------------------------------------------------------------------

    def _build(self) -> None:
        self.video = _combo(strings.THUMB_VIDEO)
        self.line1 = QLineEdit()
        self.line1.setPlaceholderText(strings.THUMB_LINE1)
        self.line2 = QLineEdit()
        self.line2.setPlaceholderText(strings.THUMB_LINE2)
        self.accent = QCheckBox(strings.THUMB_ACCENT)
        self.accent.setChecked(True)
        self.alt1, self.alt2 = QLineEdit(), QLineEdit()
        self.alt1.setPlaceholderText(strings.THUMB_LINE1)
        self.alt2.setPlaceholderText(strings.THUMB_LINE2)

        self.reaction = _combo(strings.THUMB_REACTION)
        self.upload_reaction = QPushButton(strings.THUMB_UPLOAD_REACTION)
        self.from_footage = QPushButton(strings.THUMB_FROM_FOOTAGE)
        self.flip = QCheckBox(strings.THUMB_FLIP)
        self.candidates = QListWidget()
        self.candidates.setAccessibleName(strings.THUMB_CANDIDATES)
        self.candidates.setViewMode(QListWidget.ViewMode.IconMode)
        self.candidates.setIconSize(_ICON)
        self.candidates.setFixedHeight(_ICON.height() + 46)
        self.candidates.setFlow(QListWidget.Flow.LeftToRight)
        self.candidates.setWrapping(False)
        self.candidates.hide()

        self.products = QListWidget()
        self.products.setAccessibleName(strings.THUMB_PRODUCTS)
        self.products.setIconSize(QSize(64, 36))
        self.products.setMinimumHeight(150)
        self.import_picture = QPushButton(strings.THUMB_IMPORT_PICTURE)
        self.logo = _combo(strings.THUMB_LOGO)

        self.device = QGroupBox(strings.THUMB_DEVICE)
        self.device.setCheckable(True)
        self.device.setChecked(False)
        self.device_product = _combo(strings.THUMB_DEVICE_PRODUCT)
        self.device_name = QLineEdit()
        self.device_price = QLineEdit()
        self.device_price.setPlaceholderText("79,99 €")
        self.device_button = QLineEdit("In den Warenkorb")
        self.device_screen = _combo(strings.THUMB_DEVICE_SCREEN)
        device_form = QFormLayout(self.device)
        device_form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        device_form.addRow(strings.THUMB_DEVICE_PRODUCT, self.device_product)
        device_form.addRow(strings.THUMB_DEVICE_NAME, self.device_name)
        device_form.addRow(strings.THUMB_DEVICE_PRICE, self.device_price)
        device_form.addRow(strings.THUMB_DEVICE_BUTTON, self.device_button)
        device_form.addRow(strings.THUMB_DEVICE_SCREEN, self.device_screen)

        self.badge = QLineEdit()
        self.badge.setPlaceholderText("04:30")
        self.badge.setMaxLength(6)
        self.plate = _combo(strings.THUMB_PLATE)
        self.design_button = QPushButton(strings.THUMB_DESIGN)
        self.design_button.setProperty("role", "primary")
        self.export_button = QPushButton(strings.THUMB_EXPORT)
        self.export_button.setEnabled(False)

        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        form.setSpacing(Spacing.CONTROL)
        form.addRow(strings.THUMB_VIDEO, self.video)
        headline = QVBoxLayout()
        headline.addWidget(self.line1)
        headline.addWidget(self.line2)
        headline.addWidget(self.accent)
        form.addRow(strings.THUMB_HEADLINE, headline)
        alt = QHBoxLayout()
        alt.addWidget(self.alt1)
        alt.addWidget(self.alt2)
        reaction_row = QHBoxLayout()
        reaction_row.addWidget(self.upload_reaction)
        reaction_row.addWidget(self.from_footage)
        reaction = QVBoxLayout()
        reaction.addWidget(self.reaction)
        reaction.addLayout(reaction_row)
        reaction.addWidget(self.flip)
        reaction.addWidget(self.candidates)
        form.addRow(strings.THUMB_REACTION, reaction)
        product_options = QWidget()
        products = QVBoxLayout(product_options)
        products.setContentsMargins(0, 0, 0, 0)
        products.addWidget(self.products)
        products.addWidget(self.import_picture)
        self.product_options = Disclosure("Product images", product_options)
        self.product_options.toggle.setToolTip(strings.THUMB_PRODUCTS)
        self.product_options.toggle.setAccessibleDescription(strings.THUMB_PRODUCTS)
        form.addRow(self.product_options)
        options = QWidget()
        advanced = QFormLayout(options)
        advanced.setContentsMargins(0, 0, 0, 0)
        advanced.setSpacing(Spacing.CONTROL)
        advanced.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        advanced.addRow(strings.THUMB_ALT, alt)
        advanced.addRow(strings.THUMB_LOGO, self.logo)
        advanced.addRow(self.device)
        advanced.addRow(strings.THUMB_BADGE, self.badge)
        advanced.addRow(strings.THUMB_PLATE, self.plate)
        self.more_options = Disclosure("More design options", options)
        form.addRow(self.more_options)
        buttons = QVBoxLayout()
        buttons.setSpacing(Spacing.SMALL)
        buttons.addWidget(self.design_button)
        buttons.addWidget(self.export_button)
        brief = QWidget()
        brief.setLayout(form)
        self._brief_fields = brief
        for field, name in (
            (self.line1, "Headline, first line"),
            (self.line2, "Headline, second line (optional)"),
            (self.alt1, "Alternate headline, first line"),
            (self.alt2, "Alternate headline, second line"),
            (self.device_name, "Product name"),
            (self.device_price, "Product price"),
            (self.device_button, "Shop button text"),
            (self.badge, "Story badge (optional)"),
        ):
            field.setAccessibleName(name)
        for fields, field_layout, target in (
            (form, headline, self.line1),
            (form, reaction, self.reaction),
            (advanced, alt, self.alt1),
        ):
            field_label = fields.labelForField(field_layout)
            if isinstance(field_label, QLabel):
                field_label.setBuddy(target)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(brief)
        controls = QWidget()
        controls.setMinimumWidth(340)
        controls_layout = QVBoxLayout(controls)
        controls_layout.setContentsMargins(0, 0, 0, 0)
        controls_layout.setSpacing(Spacing.CONTROL)
        controls_layout.addWidget(scroll, 1)
        self.form_hint = label("", "muted", wrap=True)
        controls_layout.addWidget(self.form_hint)
        controls_layout.addLayout(buttons)

        self.preview = PreviewLabel(QSize(240, 135), strings.THUMB_TITLE)
        self.preview.show_file(None)
        self.feed = PreviewLabel(QSize(160, 90), strings.THUMB_FEED)
        self.feed.setMaximumSize(320, 180)
        self.variant_list = QListWidget()
        self.variant_list.setAccessibleName(strings.THUMB_VARIANTS)
        self.variant_list.setMaximumHeight(110)
        self.issues = label("", "note", wrap=True)
        self.issues.hide()
        self.empty = label(strings.THUMB_EMPTY, "empty", wrap=True)
        right = QVBoxLayout()
        right.addWidget(self.preview, 1)
        right.addWidget(self.empty)
        feed_row = QVBoxLayout()
        self._feed_box = QWidget()
        feed_box = QVBoxLayout(self._feed_box)
        feed_box.setContentsMargins(0, 0, 0, 0)
        feed_box.addWidget(label(strings.THUMB_FEED, "muted"))
        feed_box.addWidget(self.feed)
        feed_row.addWidget(self._feed_box)
        variants = QVBoxLayout()
        variants.addWidget(label(strings.THUMB_VARIANTS, "heading"))
        variants.addWidget(self.variant_list)
        variants.addWidget(self.issues)
        feed_row.addLayout(variants)
        self._result_details = QWidget()
        self._result_details.setLayout(feed_row)
        self._result_details.hide()
        right.addWidget(self._result_details)
        result = QWidget()
        result.setLayout(right)

        self._splitter = QSplitter()
        self._splitter.setChildrenCollapsible(False)
        self._splitter.addWidget(controls)
        self._splitter.addWidget(result)
        self._splitter.setStretchFactor(0, 1)
        self._splitter.setStretchFactor(1, 2)
        self._splitter.setSizes([360, 720])

        self.error = label("", "alert", wrap=True)
        self.error.hide()
        self.progress = QProgressBar()
        self.progress.hide()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.addWidget(page_header(strings.THUMB_TITLE, strings.THUMB_SUBTITLE))
        layout.addWidget(self.error)
        layout.addWidget(self.progress)
        layout.addWidget(self._splitter, 1)

    def _wire(self) -> None:
        self.upload_reaction.clicked.connect(self._upload_reaction)
        self.from_footage.clicked.connect(lambda: self._vm.suggest(self.video.currentData() or ""))
        self.import_picture.clicked.connect(self._import_picture)
        self.candidates.itemClicked.connect(
            lambda item: _select(self.reaction, item.data(_ROLE_ID))
        )
        self.design_button.clicked.connect(lambda: self._vm.design(self.form()))
        self.export_button.clicked.connect(self._export)
        self.variant_list.currentRowChanged.connect(self._show_variant)
        self.device_product.currentIndexChanged.connect(self._name_device)
        for field in self.findChildren(QLineEdit):
            field.textChanged.connect(self._update_actions)
        for combo in self.findChildren(QComboBox):
            combo.currentIndexChanged.connect(self._update_actions)
        for check in self.findChildren(QCheckBox):
            check.toggled.connect(self._update_actions)
        self.device.toggled.connect(self._update_actions)
        self.products.itemChanged.connect(self._update_actions)

        self._vm.catalogue_changed.connect(self._show_catalogue)
        self._vm.candidates_changed.connect(self._show_candidates)
        self._vm.variants_changed.connect(self._show_variants)
        self._vm.picture_added.connect(self._on_added)
        self._vm.busy_changed.connect(self._busy)
        self._vm.progress_changed.connect(self._progress)
        self._vm.error_changed.connect(self._show_error)

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 (Qt API)
        super().resizeEvent(event)
        self._adapt_layout()

    def _adapt_layout(self) -> None:
        compact = self.width() < 700
        orientation = Qt.Orientation.Vertical if compact else Qt.Orientation.Horizontal
        if self._splitter.orientation() != orientation:
            self._splitter.setOrientation(orientation)
            self._splitter.setSizes([360, 220] if compact else [360, 720])
        self._feed_box.setVisible(self.width() >= 1100 and self.preview.has_picture())

    def _update_actions(self) -> None:
        message = ""
        try:
            brief_of(self.form())
        except InvariantViolation as error:
            message = error.user_message
        self.design_button.setEnabled(not self._is_busy and not message)
        self.design_button.setToolTip(message or "Create thumbnail variants from your choices.")
        self.design_button.setAccessibleDescription(message)
        self.from_footage.setEnabled(not self._is_busy and bool(self.video.currentData()))
        self.from_footage.setToolTip(
            "Choose a video first." if not self.video.currentData() else "Find reaction moments."
        )
        self._brief_fields.setEnabled(not self._is_busy)
        row = self._current_variant()
        self.export_button.setVisible(row is not None)
        self.export_button.setEnabled(not self._is_busy and bool(row and row.asset_id))
        self.export_button.setToolTip(
            "Export the selected finished variant."
            if row and row.asset_id
            else "A finished variant is needed before export."
        )
        self.form_hint.setText(
            "Working… Your choices are preserved."
            if self._is_busy
            else message or "Ready to design. Your source pictures stay unchanged."
        )

    # --- the brief -----------------------------------------------------------------------------

    def form(self) -> ThumbnailForm:
        products = tuple(
            self.products.item(i).data(_ROLE_ID)
            for i in range(self.products.count())
            if self.products.item(i).checkState() == Qt.CheckState.Checked
        )
        return ThumbnailForm(
            video_id=self.video.currentData() or "",
            line1=self.line1.text(),
            line2=self.line2.text(),
            accent_second=self.accent.isChecked(),
            alt_line1=self.alt1.text(),
            alt_line2=self.alt2.text(),
            reaction_id=self.reaction.currentData() or "",
            flip_reaction=self.flip.isChecked(),
            product_ids=products,
            logo_id=self.logo.currentData() or "",
            device=self.device.isChecked(),
            device_product_id=self.device_product.currentData() or "",
            device_name=self.device_name.text(),
            device_price=self.device_price.text(),
            device_button=self.device_button.text(),
            device_screen_id=self.device_screen.currentData() or "",
            badge=self.badge.text(),
            plate_id=self.plate.currentData() or "",
        )

    def pick_file(self) -> str:
        """Overridable in tests: the picture to import ("" = cancelled)."""
        path, _ = QFileDialog.getOpenFileName(
            self, strings.THUMB_PICK_IMAGE, "", strings.THUMB_IMAGE_FILTER
        )
        return path

    def save_file(self, suggested: str) -> str:
        """Overridable in tests: where to save the upload copy ("" = cancelled)."""
        path, _ = QFileDialog.getSaveFileName(
            self, strings.THUMB_SAVE_TITLE, suggested, strings.THUMB_SAVE_FILTER
        )
        return path

    def _upload_reaction(self) -> None:
        if path := self.pick_file():
            self._vm.add_reaction(path)

    def _import_picture(self) -> None:
        if path := self.pick_file():
            self._vm.import_picture(path, "product")

    def _name_device(self) -> None:
        if not self.device_name.text().strip():
            self.device_name.setText(self.device_product.currentText()[:20])

    def _export(self) -> None:
        row = self._current_variant()
        if row is None or row.asset_id is None:
            return
        if path := self.save_file(f"thumbnail_{row.name}.jpg"):
            self._vm.export(row.asset_id, path)

    # --- results -------------------------------------------------------------------------------

    def _show_catalogue(self, catalogue: StudioCatalogue) -> None:
        _fill(self.video, catalogue.videos, none=strings.THUMB_NO_VIDEO)
        reactions = catalogue.reactions + tuple(
            p
            for p in catalogue.pictures
            if p.asset_id not in {r.asset_id for r in catalogue.reactions}
        )
        _fill(self.reaction, reactions, none=None)
        if self._pending_reaction:
            _select(self.reaction, self._pending_reaction)
            self._pending_reaction = ""
        _fill(self.logo, catalogue.pictures, none=strings.THUMB_NONE)
        _fill(self.device_product, catalogue.pictures, none=strings.THUMB_NONE)
        _fill(self.device_screen, catalogue.pictures, none=strings.THUMB_NONE)
        _fill(self.plate, catalogue.pictures + catalogue.videos, none=strings.THUMB_NONE)
        checked = {
            self.products.item(i).data(_ROLE_ID)
            for i in range(self.products.count())
            if self.products.item(i).checkState() == Qt.CheckState.Checked
        }
        self.products.clear()
        for row in catalogue.pictures:
            item = QListWidgetItem(row.name)
            item.setData(_ROLE_ID, row.asset_id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(
                Qt.CheckState.Checked if row.asset_id in checked else Qt.CheckState.Unchecked
            )
            if row.path:
                item.setIcon(QIcon(row.path))
            self.products.addItem(item)
        self._update_actions()

    def _show_candidates(self, rows: tuple[AssetRow, ...]) -> None:
        self.candidates.clear()
        for row in rows:
            item = QListWidgetItem(QIcon(row.path or ""), row.name)
            item.setData(_ROLE_ID, row.asset_id)
            item.setToolTip(row.note)
            self.candidates.addItem(item)
        self.candidates.setVisible(bool(rows))

    def _on_added(self, role: str, row: AssetRow) -> None:
        if role == "reaction":
            self._pending_reaction = row.asset_id

    def _show_variants(self, rows: tuple[VariantRow, ...]) -> None:
        self.variant_list.clear()
        for row in rows:
            text = row.label if row.asset_id else f"{row.label} (refused)"
            self.variant_list.addItem(text)
        if rows:
            self.variant_list.setCurrentRow(0)
        self._result_details.setVisible(bool(rows))
        self._adapt_layout()

    def _current_variant(self) -> VariantRow | None:
        index = self.variant_list.currentRow()
        rows = self._vm.variants
        return rows[index] if 0 <= index < len(rows) else None

    def _show_variant(self, _index: int) -> None:
        row = self._current_variant()
        path = row.path if row else None
        self.preview.show_file(path)
        self.feed.show_file(path)
        self.empty.setVisible(not self.preview.has_picture())
        self.issues.setText("\n".join(row.issues) if row else "")
        self.issues.setVisible(bool(row and row.issues))
        self._update_actions()
        self._adapt_layout()

    def _busy(self, busy: bool) -> None:
        self._is_busy = busy
        self._update_actions()
        self.progress.setVisible(busy)
        if busy:
            self.progress.setRange(0, 0)

    def _progress(self, current: int, total: int, message: str) -> None:
        self.progress.setRange(0, total)
        self.progress.setValue(current)
        self.progress.setFormat(message)

    def _show_error(self, message: str) -> None:
        self.error.setText(message)
        self.error.setVisible(bool(message))
