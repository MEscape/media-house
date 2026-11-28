"""The Media Library page. A passive view: it renders view-model state and forwards intent."""

from collections.abc import Sequence
from math import ceil
from typing import override

from PySide6.QtCore import QModelIndex, Qt, QTimer
from PySide6.QtGui import QResizeEvent, QTextOption
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListView,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from media_house.modules.media_library.application.contracts import MediaAssetDto, MediaType
from media_house.modules.media_library.presentation import strings
from media_house.modules.media_library.presentation.models.media_asset_list_model import (
    MediaAssetListModel,
)
from media_house.modules.media_library.presentation.viewmodels.media_library_viewmodel import (
    LibraryPageState,
    MediaLibraryViewModel,
)


class _AssetDetailText(QTextBrowser):
    """Selectable metadata that wraps long identifiers inside the outer details scroll area."""

    def __init__(self, name: str) -> None:
        super().__init__()
        self.setAccessibleName(name)
        self.setAcceptRichText(False)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setStyleSheet("QTextBrowser { background: transparent; border: none; padding: 0; }")
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setWordWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.document().setDocumentMargin(0)
        self.document().documentLayout().documentSizeChanged.connect(self._update_height)

    @override
    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._update_height()

    def _update_height(self) -> None:
        self.document().setTextWidth(max(1, self.viewport().width()))
        height = ceil(self.document().size().height()) + self.frameWidth() * 2
        if self.height() != height:
            self.setFixedHeight(height)


class MediaLibraryView(QWidget):
    def __init__(self, viewmodel: MediaLibraryViewModel) -> None:
        super().__init__()
        self._vm = viewmodel
        self._model = MediaAssetListModel(self)
        self._selected_asset_id: str | None = None

        self._import_button = QPushButton("Import media…")
        self._import_button.setProperty("role", "primary")
        self._import_button.setToolTip("Add a file to your library. Original files stay unchanged.")
        self._refresh_button = QPushButton("Refresh")
        self._refresh_button.setToolTip("Reload the current search results")
        title = QLabel(strings.NAV_TITLE)
        title.setProperty("role", "title")
        helper = QLabel("Find your recordings, images, and production assets in one place.")
        helper.setProperty("role", "muted")
        helper.setWordWrap(True)
        heading = QVBoxLayout()
        heading.setSpacing(4)
        heading.addWidget(title)
        heading.addWidget(helper)
        header = QHBoxLayout()
        header.addLayout(heading, 1)
        header.addWidget(self._refresh_button)
        header.addWidget(self._import_button)

        self._error = QLabel()
        self._error.setProperty("role", "alert")
        self._error.setAccessibleName("Form error")
        self._error.setTextFormat(Qt.TextFormat.PlainText)
        self._error.setWordWrap(True)
        self._error.hide()
        self._retry_button = QPushButton("Retry loading")
        self._retry_button.hide()
        errors = QHBoxLayout()
        errors.addWidget(self._error, 1)
        errors.addWidget(self._retry_button)

        self._search = QLineEdit()
        self._search.setPlaceholderText("Search by name or filename…")
        self._search.setAccessibleName("Search media")
        self._search.setClearButtonEnabled(True)
        self._type_filter = QComboBox()
        self._type_filter.setAccessibleName("Media type")
        self._type_filter.addItem("All media", None)
        for label, media_type in (
            ("Videos", MediaType.VIDEO),
            ("Audio", MediaType.AUDIO),
            ("Images", MediaType.IMAGE),
            ("Other files", MediaType.OTHER),
        ):
            self._type_filter.addItem(label, media_type)
        filters = QHBoxLayout()
        filters.addWidget(self._search, 1)
        filters.addWidget(self._type_filter)
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(250)

        self._loading = QProgressBar()
        self._loading.setRange(0, 0)
        self._loading.setTextVisible(False)
        self._loading.setMaximumHeight(3)
        self._loading.setAccessibleName("Loading media")
        self._loading.hide()

        self._list = QListView()
        self._list.setModel(self._model)
        self._list.setAccessibleName(strings.LIST_LABEL)
        self._list.setUniformItemSizes(True)
        self._list.setTextElideMode(Qt.TextElideMode.ElideRight)
        self._list.setResizeMode(QListView.ResizeMode.Adjust)
        self._list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._list.setSpacing(4)
        self._empty_title = QLabel()
        self._empty_title.setProperty("role", "heading")
        self._empty_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty = QLabel()
        self._empty.setProperty("role", "empty")
        self._empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty.setWordWrap(True)
        self._empty_action = QPushButton()
        self._empty_action.setProperty("role", "primary")
        empty_page = QWidget()
        empty_layout = QVBoxLayout(empty_page)
        empty_layout.addStretch(1)
        empty_layout.addWidget(self._empty_title)
        empty_layout.addWidget(self._empty)
        empty_layout.addWidget(self._empty_action, 0, Qt.AlignmentFlag.AlignHCenter)
        empty_layout.addStretch(1)
        self._results = QStackedWidget()
        self._results.addWidget(self._list)
        self._results.addWidget(empty_page)

        details = QFrame()
        details.setProperty("role", "card")
        details.setAccessibleName("Asset details")
        details.setMinimumWidth(230)
        detail_layout = QVBoxLayout(details)
        detail_layout.setContentsMargins(20, 20, 20, 20)
        detail_layout.setSpacing(16)
        detail_heading = QLabel("Asset details")
        detail_heading.setProperty("role", "heading")
        self._detail_hint = QLabel("Select an asset to see its details.")
        self._detail_hint.setProperty("role", "muted")
        self._detail_hint.setWordWrap(True)
        detail_layout.addWidget(detail_heading)
        detail_layout.addWidget(self._detail_hint)
        self._detail_content = QWidget()
        metadata = QFormLayout(self._detail_content)
        metadata.setContentsMargins(0, 0, 0, 0)
        metadata.setVerticalSpacing(12)
        metadata.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        self._detail_fields: dict[str, _AssetDetailText] = {}
        for field in (
            "Name",
            "Filename",
            "Type",
            "Status",
            "Size",
            "Duration",
            "Dimensions",
            "Tags",
            "Origin",
        ):
            field_label = QLabel(field)
            field_label.setProperty("role", "muted")
            value = _AssetDetailText(field)
            self._detail_fields[field] = value
            metadata.addRow(field_label, value)
        detail_layout.addWidget(self._detail_content)
        detail_layout.addStretch(1)
        self._detail_content.hide()
        detail_scroll = QScrollArea()
        detail_scroll.setWidgetResizable(True)
        detail_scroll.setMinimumWidth(260)
        detail_scroll.setFrameShape(QFrame.Shape.NoFrame)
        detail_scroll.setWidget(details)
        body = QSplitter()
        body.addWidget(self._results)
        body.addWidget(detail_scroll)
        body.setStretchFactor(0, 3)
        body.setStretchFactor(1, 1)
        body.setSizes([650, 260])
        body.setChildrenCollapsible(False)

        self._count = QLabel()
        self._count.setProperty("role", "muted")
        self._previous = QPushButton("Previous")
        self._next = QPushButton("Next")
        self._page_label = QLabel()
        self._page_label.setProperty("role", "muted")
        pagination = QHBoxLayout()
        pagination.addWidget(self._count, 1)
        pagination.addWidget(self._previous)
        pagination.addWidget(self._page_label)
        pagination.addWidget(self._next)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(16)
        layout.addLayout(header)
        layout.addLayout(filters)
        layout.addLayout(errors)
        layout.addWidget(self._loading)
        layout.addWidget(body, 1)
        layout.addLayout(pagination)

        # view -> view model (intent)
        self._import_button.clicked.connect(self._on_import_clicked)
        self._refresh_button.clicked.connect(self._vm.refresh)
        self._retry_button.clicked.connect(self._vm.refresh)
        self._previous.clicked.connect(self._vm.previous_page)
        self._next.clicked.connect(self._vm.next_page)
        self._search.textChanged.connect(lambda _text: self._debounce.start())
        self._type_filter.currentIndexChanged.connect(lambda _index: self._debounce.start())
        self._debounce.timeout.connect(self._apply_filter)
        self._empty_action.clicked.connect(self._on_empty_action)
        self._list.selectionModel().currentChanged.connect(self._on_selected)

        # view model -> view (state)
        self._vm.assets_changed.connect(self._set_assets)
        self._vm.busy_changed.connect(lambda busy: self._import_button.setEnabled(not busy))
        self._vm.error_changed.connect(self._show_error)
        self._vm.state_changed.connect(self._render_state)
        self._model.set_assets(self._vm.state.assets)
        self._render_state(self._vm.state)

    def _apply_filter(self) -> None:
        media_type = self._type_filter.currentData()
        self._vm.set_filter(
            self._search.text(), MediaType(media_type) if isinstance(media_type, str) else None
        )

    def _on_empty_action(self) -> None:
        if self._vm.state.error:
            self._vm.refresh()
        elif self._vm.state.filtered:
            self._search.clear()
            self._type_filter.setCurrentIndex(0)
            self._debounce.stop()
            self._apply_filter()
        else:
            self._on_import_clicked()

    def _render_state(self, state: LibraryPageState) -> None:
        self._loading.setVisible(state.loading)
        self._refresh_button.setEnabled(not state.loading)
        self._retry_button.setVisible(bool(state.error) and not state.loading)
        self._previous.setEnabled(not state.loading and not state.error and state.page > 1)
        self._next.setEnabled(
            not state.loading and not state.error and state.page < state.page_count
        )
        self._page_label.setText(f"Page {state.page} of {state.page_count}")
        self._page_label.setVisible(bool(state.total) and not state.error)
        self._count.setText(
            "Loading media…" if state.loading else f"{state.total:,} matching assets"
        )
        self._results.setCurrentIndex(1 if state.loading or state.error or not state.assets else 0)
        self._empty_action.setVisible(not state.loading)
        if state.loading:
            self._empty_title.setText("Loading your library")
            self._empty.setText("Your assets will appear here when the search finishes.")
        elif state.error:
            self._empty_title.setText("The library could not load")
            self._empty.setText("Your files are unchanged. Retry loading to continue.")
            self._empty_action.setText("Retry loading")
            self._count.setText("Library unavailable")
        elif not state.assets:
            self._empty_title.setText(
                "No matching assets" if state.filtered else "Your library starts here"
            )
            self._empty.setText(
                "Try another name or clear your filters."
                if state.filtered
                else "Import a recording, image, or audio file to start creating."
            )
            self._empty_action.setText("Clear filters" if state.filtered else "Import media…")
        if state.loading or state.error or not state.assets:
            self._show_asset(None)

    def _on_selected(self, current: QModelIndex, _previous: QModelIndex) -> None:
        assets = self._vm.state.assets
        asset = assets[current.row()] if 0 <= current.row() < len(assets) else None
        self._selected_asset_id = asset.id if asset is not None else None
        self._show_asset(asset)

    def _set_assets(self, assets: Sequence[MediaAssetDto]) -> None:
        selected_id = self._selected_asset_id
        self._model.set_assets(assets)
        for row, asset in enumerate(assets):
            if asset.id == selected_id:
                self._list.setCurrentIndex(self._model.index(row))
                return
        self._selected_asset_id = None
        self._show_asset(None)

    def _show_asset(self, asset: MediaAssetDto | None) -> None:
        self._detail_hint.setVisible(asset is None)
        self._detail_content.setVisible(asset is not None)
        if asset is None:
            return
        duration = asset.duration_seconds
        dimensions = (
            f"{asset.width} x {asset.height}" if asset.width and asset.height else "Not available"
        )
        values = {
            "Name": asset.display_name,
            "Filename": asset.original_filename,
            "Type": asset.media_type.value.title(),
            "Status": asset.status.value.title(),
            "Size": _file_size(asset.file_size),
            "Duration": f"{duration:.1f} seconds" if duration is not None else "Not available",
            "Dimensions": dimensions,
            "Tags": ", ".join(asset.tags) or "No tags",
            "Origin": (
                f"Derived · {asset.derivation.operation.replace('_', ' ')}"
                if asset.derivation is not None
                else "Original"
            ),
        }
        for field, value in values.items():
            self._detail_fields[field].setPlainText(value)

    def _on_import_clicked(self) -> None:
        from PySide6.QtWidgets import QFileDialog

        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Import Media",
            "",
            "Media Files (*.png *.jpg *.jpeg *.webp *.gif *.mp4 *.mov *.mkv *.mp3 *.wav *.flac)"
            ";;All Files (*)",
        )
        if file_path:
            self._vm.import_media(file_path)

    def _show_error(self, message: str) -> None:
        self._error.setText(message)
        self._error.setVisible(bool(message))
        self._retry_button.setVisible(bool(message) and bool(self._vm.state.error))


def _file_size(size: int) -> str:
    value = float(size)
    for unit in ("bytes", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:,.1f} {unit}"
        value /= 1024
    return f"{value:,.1f} GB"
