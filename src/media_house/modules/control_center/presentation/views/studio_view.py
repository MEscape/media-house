"""Thumbnail Studio: Create (idea -> 3 concepts -> improve) and My reactions, plus the classic page.

Progressive disclosure: the left column asks only what is needed to start (title, pictures),
the right column shows one-click improvements first; fine-tuning, the score details and the
reference thumbnail stay folded until asked for.
"""

from typing import override

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QImageReader, QPixmap, QShowEvent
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
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSplitter,
    QStackedWidget,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from media_house.modules.control_center.application.creative_studio import (
    ACCENTS,
    COST_PER_POSE_USD,
    ELEMENT_CHOICES,
    EXPRESSIONS,
    FOCUS_CHOICES,
    FORMAT_CHOICES,
    GAZES,
    POSE_CHOICES,
    REFINEMENTS,
    DesignRow,
    DesignState,
    IdeaForm,
    IssueRow,
    ReactionRow,
    ReviewRow,
    RoundRow,
    creation_blocker,
)
from media_house.modules.control_center.application.thumbnail_studio import AssetRow
from media_house.modules.control_center.presentation.viewmodels.studio_viewmodel import (
    ReactionsViewModel,
    StudioViewModel,
)
from media_house.modules.control_center.presentation.views.layer_canvas import LayerCanvas
from media_house.modules.control_center.presentation.views.thumbnail_view import PreviewLabel
from media_house.modules.control_center.presentation.widgets import label, page_header
from media_house.presentation.components.studio import (
    Disclosure,
    EmptyState,
    Spacing,
    action_button,
)

_ROLE = Qt.ItemDataRole.UserRole
_CARD = QSize(144, 81)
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


def _scroll(inner: QWidget, width: int = 0) -> QScrollArea:
    area = QScrollArea()
    area.setWidget(inner)
    area.setWidgetResizable(True)
    area.setFrameShape(QScrollArea.Shape.NoFrame)
    if width:
        area.setMinimumWidth(width)
    area.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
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
        self._pending_reference = ""
        self._fine_tune_baseline: DesignState | None = None
        self._fine_tune_asset = ""
        self._filling_adjustments = False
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
        self.title.setPlaceholderText("What is your video about?")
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
        self.product_list.setMinimumHeight(80)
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
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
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
        self.input_hint = label(
            "Add a video title to get started. Pictures are optional.", "muted", wrap=True
        )
        lv.addStretch(1)

        # centre: the picture
        centre = QWidget()
        cv = QVBoxLayout(centre)
        cv.setSpacing(Spacing.CONTROL)
        self.status = label("", "muted", wrap=True)
        self.status.setAccessibleName("Thumbnail activity and next step")
        cv.addWidget(self.status)
        self.preview = LayerCanvas(QSize(300, 169), "Thumbnail canvas")
        self.preview_stack = QStackedWidget()
        self.preview_stack.setMinimumHeight(200)
        self.preview_stack.addWidget(
            EmptyState(
                "Create your first thumbnail",
                "1. Add a video title.\n2. Choose a picture, recording or approved reaction.\n"
                "3. Generate concepts, then choose one to refine.\n\n"
                "Your original pictures stay in the Media Library.",
                "Add a video title",
                self.title.setFocus,
            )
        )
        self.preview_stack.addWidget(self.preview)
        cv.addWidget(self.preview_stack, 4)
        self.layer_tools = QWidget()
        tools = QGridLayout(self.layer_tools)
        tools.setContentsMargins(0, 0, 0, 0)
        tools.setSpacing(Spacing.SMALL)
        self.layer_pick = QComboBox()
        self.layer_pick.setAccessibleName("Layer to place")
        self.layer_pick.setMinimumContentsLength(10)
        self.layer_pick.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        tools.addWidget(self.layer_pick, 0, 0, 1, 2)
        self.smaller = QPushButton("Smaller")
        self.bigger = QPushButton("Bigger")
        self.turn_left = QPushButton("Turn left")
        self.turn_right = QPushButton("Turn right")
        self.hide_layer = QPushButton("Hide")
        self.reset_layer = QPushButton("Reset")
        self.reset_layer.setToolTip("Back to the automatic place (shows a hidden layer again)")
        self.reset_all = QPushButton("Reset all")
        self.reset_all.setToolTip("Every layer back to the automatic layout")
        self.layer_buttons = (
            self.smaller,
            self.bigger,
            self.turn_left,
            self.turn_right,
            self.hide_layer,
            self.reset_layer,
        )
        adjustments = QWidget()
        adjustment_layout = QGridLayout(adjustments)
        adjustment_layout.setContentsMargins(0, 0, 0, 0)
        for i, b in enumerate(self.layer_buttons):
            adjustment_layout.addWidget(b, i // 3, i % 3)
        self.layer_controls = Disclosure("Arrange selected layer", adjustments)
        self.layer_controls.toggle.setToolTip(
            "Select a layer on the canvas or in the list, then adjust it here."
        )
        tools.addWidget(self.layer_controls, 1, 0, 1, 3)
        tools.addWidget(self.reset_all, 0, 2)
        cv.addWidget(self.layer_tools)
        self.output_info = QWidget()
        info_root = QVBoxLayout(self.output_info)
        info_root.setContentsMargins(0, 0, 0, 0)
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
        info_root.addLayout(info)
        self.phone_preview = Disclosure("Phone-size preview", self.output_info)
        cv.addWidget(self.phone_preview)
        self.strip_title = label("Concepts appear here", "muted")
        cv.addWidget(self.strip_title)
        self.strip = QListWidget()
        self.strip.setAccessibleName("Concepts and variations")
        self.strip.setViewMode(QListWidget.ViewMode.IconMode)
        self.strip.setFlow(QListWidget.Flow.LeftToRight)
        self.strip.setWrapping(True)
        self.strip.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.strip.setIconSize(_CARD)
        self.strip.setMovement(QListWidget.Movement.Static)
        self.strip.setFixedHeight(_CARD.height() + 60)
        self.strip.setWordWrap(True)
        cv.addWidget(self.strip)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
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
            grid.addWidget(b, i, 0)
            self.refine_buttons.append(b)
        quick = QWidget()
        quick.setLayout(grid)
        rv.addWidget(Disclosure("Quick adjustments", quick))
        hist = QHBoxLayout()
        self.undo = QPushButton("Undo")
        self.redo = QPushButton("Redo")
        hist.addWidget(self.undo)
        hist.addWidget(self.redo)
        rv.addLayout(hist)
        self.vary = action_button("Variations A-E", self._vm.variations)
        rv.addWidget(self.vary)
        rv.addWidget(self._review_panel())
        self.critique = label("", "muted", wrap=True)
        rv.addWidget(self.critique)
        self.fine_tune = self._fine_tune()
        rv.addWidget(Disclosure("Fine-tune", self.fine_tune))
        self.details = label("", "muted", wrap=True)
        rv.addWidget(Disclosure("Score details", self.details))
        rv.addWidget(Disclosure("My elements", self._elements()))
        rv.addWidget(Disclosure("My presets", self._presets()))
        rv.addWidget(Disclosure("Reference thumbnail", self._reference()))
        self.export = action_button("Export JPEG…", self._export)
        self.export.setToolTip(
            "Save the selected design as a 1280x720 JPEG. Originals remain unchanged."
        )
        self.output_actions = QWidget()
        output_actions = QVBoxLayout(self.output_actions)
        output_actions.setContentsMargins(0, 0, 0, 0)
        side.removeWidget(self.score)
        output_actions.addWidget(self.score)
        action_row = QHBoxLayout()
        self.compare = action_button("Compare concepts", self._show_concepts)
        action_row.addWidget(self.compare)
        action_row.addStretch(1)
        action_row.addWidget(self.export)
        action_row.addWidget(self.ft_apply)
        self.ft_reset = action_button("Reset", self._reset_fine_tune)
        self.ft_reset.setToolTip("Discard unapplied adjustments and keep the current design")
        action_row.addWidget(self.ft_reset)
        output_actions.addLayout(action_row)
        rv.addStretch(1)

        inputs = QWidget()
        input_layout = QVBoxLayout(inputs)
        input_layout.setContentsMargins(0, 0, 0, 0)
        input_layout.addWidget(_scroll(left), 1)
        input_layout.addWidget(self.input_hint)
        input_layout.addWidget(self.generate)
        self.inspector = QTabWidget()
        self.inspector.setAccessibleName("Thumbnail tools")
        self.inspector.addTab(inputs, "Video and pictures")
        self.inspector.addTab(_scroll(right), "Improve and review")
        self.inspector.setMinimumWidth(310)
        self.inspector.setMaximumWidth(420)
        split = QSplitter(Qt.Orientation.Horizontal)
        split.addWidget(self.inspector)
        output = QWidget()
        output_layout = QVBoxLayout(output)
        output_layout.setContentsMargins(Spacing.SMALL, 0, 0, 0)
        output_layout.setSpacing(Spacing.SMALL)
        for pinned in (self.status, self.error, self.progress):
            cv.removeWidget(pinned)
            output_layout.addWidget(pinned)
        output_layout.addWidget(self.output_actions)
        side.removeWidget(self.note)
        output_layout.addWidget(self.note)
        self.canvas_scroll = _scroll(centre)
        output_layout.addWidget(self.canvas_scroll, 1)
        split.addWidget(output)
        split.setStretchFactor(1, 1)
        split.setChildrenCollapsible(False)
        split.setSizes([340, 760])
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(split, 1)
        for combo in self.findChildren(QComboBox):
            combo.setMinimumContentsLength(12)
            combo.setSizeAdjustPolicy(
                QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
            )

    def _review_panel(self) -> QWidget:
        """AI Quality Review: seven independent reviewers, their findings on the canvas, and
        targeted corrections (each one a new picture; every round can be reopened)."""
        box = QWidget()
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(Spacing.CONTROL)
        v.addWidget(_section("4 · Quality review"))
        self.rv_score = label(
            "Run the review: seven specialists judge the finished picture.", "muted", wrap=True
        )
        self.rv_quality = label("", "muted", wrap=True)
        v.addWidget(self.rv_score)
        v.addWidget(self.rv_quality)
        self.rv_run = action_button("Run quality review", self._vm.run_review)
        v.addWidget(self.rv_run)
        self.rv_vision = QCheckBox("Use vision reviewers")
        self.rv_vision.setToolTip(
            "Seven vision-model calls (free Gemini tier when available). Off: measured checks "
            "only, nothing leaves the PC."
        )
        self.rv_vision.setChecked(self._vm.vision)
        self.rv_auto = QCheckBox("Auto-refine (up to 3 rounds)")
        self.rv_auto.setToolTip(
            "On: the team reviews, corrects and reviews again by itself and keeps the best "
            "round. Off: one correction round per click."
        )
        self.rv_auto.setChecked(self._vm.autonomous)
        v.addWidget(self.rv_vision)
        v.addWidget(self.rv_auto)
        self.rv_issues = QListWidget()
        self.rv_issues.setAccessibleName("Issues found by the review team")
        self.rv_issues.setMinimumHeight(170)
        self.rv_issues.setMaximumHeight(240)
        self.rv_issues.setWordWrap(True)
        v.addWidget(self.rv_issues)
        self.rv_detail = label("", "muted", wrap=True)
        v.addWidget(self.rv_detail)
        grid = QGridLayout()
        self.rv_fix = QPushButton("Fix selected issues")
        self.rv_fix.setAccessibleName("Fix selected issues")
        grid.addWidget(self.rv_fix, 0, 0)
        self.rv_focus: list[QPushButton] = []
        for i, (value, text) in enumerate(FOCUS_CHOICES):
            b = QPushButton(text)
            b.setAccessibleName(text)
            b.clicked.connect(lambda _c=False, f=value: self._vm.improve(f))
            grid.addWidget(b, 1 + i, 0)
            self.rv_focus.append(b)
        v.addLayout(grid)
        self.rv_plan = label("", "muted", wrap=True)
        v.addWidget(self.rv_plan)
        self.rv_agents = label("", "muted", wrap=True)
        v.addWidget(Disclosure("Reviewers", self.rv_agents))
        bench = QWidget()
        bv = QVBoxLayout(bench)
        bv.setContentsMargins(0, 0, 0, 0)
        self.rv_compare = label("", "muted", wrap=True)
        self.rv_bench = label(f"Benchmark: {self._vm.benchmark_name()}", "muted", wrap=True)
        self.rv_bench_set = QPushButton("Use reference as benchmark")
        self.rv_bench_set.setToolTip(
            "The picture chosen under 'Reference thumbnail' becomes the quality level every "
            "review compares against (measured; not a template)."
        )
        bv.addWidget(self.rv_compare)
        bv.addWidget(self.rv_bench)
        bv.addWidget(self.rv_bench_set)
        v.addWidget(Disclosure("Against the reference", bench))
        self.rv_rounds = QListWidget()
        self.rv_rounds.setAccessibleName("Review rounds (click to reopen)")
        self.rv_rounds.setMinimumHeight(110)
        self.rv_rounds.setWordWrap(True)
        v.addWidget(Disclosure("Rounds (click one to go back to it)", self.rv_rounds))
        return box

    def _fine_tune(self) -> QWidget:
        box = QWidget()
        form = QFormLayout(box)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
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
        self.ft_apply = action_button("Apply adjustments", self._apply_fine_tune, "primary")
        return box

    def _elements(self) -> QWidget:
        box = QWidget()
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 0, 0, 0)
        v.addWidget(
            label(
                "Your own stickers, emojis or arrows (PNG with transparency works best). "
                "Added elements can be moved and resized on the picture.",
                "muted",
                wrap=True,
            )
        )
        self.element_pick = QComboBox()
        self.element_pick.setAccessibleName("My element")
        self.element_pick.setIconSize(QSize(32, 32))
        v.addWidget(self.element_pick)
        row = QHBoxLayout()
        self.element_add = QPushButton("Add to thumbnail")
        self.element_import = QPushButton("Import…")
        row.addWidget(self.element_add)
        row.addWidget(self.element_import)
        v.addLayout(row)
        return box

    def _presets(self) -> QWidget:
        box = QWidget()
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 0, 0, 0)
        v.addWidget(
            label(
                "A preset keeps a look: colour, glow, punch, word position, face side and "
                "your hand placements. Your pictures and words stay.",
                "muted",
                wrap=True,
            )
        )
        row = QHBoxLayout()
        self.preset_name = QLineEdit()
        self.preset_name.setPlaceholderText("Preset name, e.g. Lidl ranking")
        self.preset_name.setAccessibleName("Preset name")
        self.preset_save = QPushButton("Save look")
        row.addWidget(self.preset_name, 1)
        row.addWidget(self.preset_save)
        v.addLayout(row)
        self.preset_pick = QComboBox()
        self.preset_pick.setAccessibleName("Preset")
        self.preset_pick.setIconSize(QSize(48, 27))
        v.addWidget(self.preset_pick)
        row2 = QHBoxLayout()
        self.preset_apply = QPushButton("Apply")
        self.preset_delete = QPushButton("Delete")
        row2.addWidget(self.preset_apply)
        row2.addWidget(self.preset_delete)
        v.addLayout(row2)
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
        vm.note_changed.connect(lambda text: self._set_detail(self.note, text))
        vm.critique_changed.connect(
            lambda notes: self._set_detail(self.critique, "\n".join(f"• {n}" for n in notes))
        )
        vm.reference_changed.connect(self.ref_text.setText)
        self.ref_pick.currentIndexChanged.connect(self._reference_selected)
        vm.review_changed.connect(self._on_review)
        vm.rounds_changed.connect(self._on_rounds)
        vm.benchmark_changed.connect(lambda name: self.rv_bench.setText(f"Benchmark: {name}"))
        self.rv_vision.toggled.connect(lambda on: setattr(vm, "vision", on))
        self.rv_auto.toggled.connect(lambda on: setattr(vm, "autonomous", on))
        self.rv_fix.clicked.connect(self._fix_selected)
        self.rv_issues.currentRowChanged.connect(self._on_issue)
        self.rv_issues.itemChanged.connect(lambda _item: self._update())
        self.rv_rounds.itemClicked.connect(lambda item: vm.show_round(int(item.data(_ROLE) or 0)))
        self.rv_bench_set.clicked.connect(
            lambda: vm.set_benchmark(self.ref_pick.currentData() or "")
        )
        vm.history_changed.connect(self._on_history)
        vm.busy_changed.connect(self._on_busy)
        vm.progress_changed.connect(self._on_progress)
        vm.error_changed.connect(self._on_error)
        self.title.editingFinished.connect(self._detect)
        self.title.textChanged.connect(lambda _t: self._update())
        self.video.currentIndexChanged.connect(lambda _i: self._update())
        self.format.currentIndexChanged.connect(lambda _i: self._update())
        self.use_face.toggled.connect(lambda _on: self._update())
        self.logo.currentIndexChanged.connect(lambda _i: self._update())
        self.add_product.clicked.connect(self._add_product)
        self.remove_product.clicked.connect(self._remove_product)
        self.product_list.currentRowChanged.connect(lambda _r: self._update())
        self.product_pick.currentIndexChanged.connect(lambda _i: self._update())
        self.import_product.clicked.connect(lambda: self._import("product"))
        self.strip.currentItemChanged.connect(
            lambda item, _previous: self._on_strip(item) if item else None
        )
        self.undo.clicked.connect(vm.undo)
        self.redo.clicked.connect(vm.redo)
        self.ref_import.clicked.connect(lambda: self._import("reference"))
        self.ref_read.clicked.connect(lambda: vm.read_reference(self.ref_pick.currentData() or ""))
        self.ref_apply.clicked.connect(lambda: vm.apply_reference(self.ref_influence.currentData()))
        # canvas
        self.preview.gesture.connect(vm.place)
        self.preview.hide_requested.connect(vm.hide_layer)
        self.preview.selection_changed.connect(self._on_canvas_selection)
        self.layer_pick.activated.connect(
            lambda _i: self.preview.select(self.layer_pick.currentData() or "")
        )
        self.smaller.clicked.connect(lambda: self.preview.nudge(scale=1 / 1.15))
        self.bigger.clicked.connect(lambda: self.preview.nudge(scale=1.15))
        self.turn_left.clicked.connect(lambda: self.preview.nudge(turn=5.0))
        self.turn_right.clicked.connect(lambda: self.preview.nudge(turn=-5.0))
        self.hide_layer.clicked.connect(lambda: vm.hide_layer(self._layer()))
        self.reset_layer.clicked.connect(lambda: vm.reset_layer(self._layer()))
        self.reset_all.clicked.connect(lambda: vm.reset_layer(""))
        # own elements and presets
        vm.elements_changed.connect(self._on_elements)
        vm.presets_changed.connect(self._on_presets)
        vm.preset_saved.connect(self._preset_saved)
        self.element_add.clicked.connect(lambda: vm.add_element(self.element_pick.currentData()))
        self.element_import.clicked.connect(self._import_element)
        self.preset_save.clicked.connect(self._save_preset)
        self.preset_name.textChanged.connect(lambda _t: self._update())
        self.preset_apply.clicked.connect(lambda: vm.apply_preset(self.preset_pick.currentData()))
        self.preset_delete.clicked.connect(lambda: vm.delete_preset(self.preset_pick.currentData()))
        for field in (self.ft_line1, self.ft_line2, self.ft_accent_word, self.ft_price):
            field.textChanged.connect(self._adjustments_changed)
        for combo in (self.ft_accent, self.ft_reaction, self.ft_face):
            combo.currentIndexChanged.connect(self._adjustments_changed)
        for checkbox in (self.ft_has_face, self.ft_top, *self.ft_elements.values()):
            checkbox.toggled.connect(self._adjustments_changed)
        for slider in (self.ft_glow, self.ft_punch):
            slider.valueChanged.connect(self._adjustments_changed)

    def _layer(self) -> str:
        return str(self.layer_pick.currentData() or "")

    def _show_concepts(self) -> None:
        self.canvas_scroll.ensureWidgetVisible(self.strip)
        self.strip.setFocus()

    def _reference_selected(self) -> None:
        self._vm.select_reference(str(self.ref_pick.currentData() or ""))
        self._update()

    @staticmethod
    def _set_detail(widget: QLabel, text: str) -> None:
        widget.setText(text)
        widget.setVisible(bool(text))

    def _on_canvas_selection(self, name: str) -> None:
        self.layer_pick.setCurrentIndex(max(0, self.layer_pick.findData(name)))
        self._update()

    def _fill_layers(self, row: DesignRow | None) -> None:
        keep = self.preview.selected or self._layer()
        self.layer_pick.clear()
        self.layer_pick.addItem("(click a part of the picture)", "")
        for layer in row.layers if row else ():
            self.layer_pick.addItem(layer.label, layer.name)
        self.layer_pick.setCurrentIndex(max(0, self.layer_pick.findData(keep)))

    def _on_elements(self, rows: tuple[AssetRow, ...]) -> None:
        keep = self.element_pick.currentData()
        self.element_pick.clear()
        for r in rows:
            self.element_pick.addItem(_icon(r.path, QSize(32, 32)), r.name, r.asset_id)
        self.element_pick.setCurrentIndex(max(0, self.element_pick.findData(keep)))
        self._update()

    def _on_presets(self, rows: tuple[AssetRow, ...]) -> None:
        keep = self.preset_pick.currentData()
        self.preset_pick.clear()
        for r in rows:
            self.preset_pick.addItem(_icon(r.path, QSize(48, 27)), r.name, r.asset_id)
        self.preset_pick.setCurrentIndex(max(0, self.preset_pick.findData(keep)))
        self._update()

    def _import_element(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose an element picture", "", "Pictures (*.png *.webp *.jpg *.jpeg)"
        )
        if path:
            self._vm.import_element(path)

    def _save_preset(self) -> None:
        name = self.preset_name.text().strip()
        if name:
            self._vm.save_preset(name)

    def _preset_saved(self, name: str) -> None:
        if self.preset_name.text().strip() == name:
            self.preset_name.clear()

    def _detect(self) -> None:
        text = self.title.text().strip()
        if not text:
            self.detected.setText("")
            return
        _, name, confidence = self._vm.detect(text)
        sure = "sure" if confidence >= 0.6 else "a guess"
        self.detected.setText(f"Detected: {name} ({sure}) — change it above if wrong.")
        self.detected.setVisible(True)

    def _on_catalogue(self, videos: tuple[AssetRow, ...], pictures: tuple[AssetRow, ...]) -> None:
        self._pictures = pictures
        for combo, rows, none in (
            (self.video, videos, "(no video)"),
            (self.product_pick, pictures, None),
            (self.logo, pictures, "(no logo)"),
            (self.ref_pick, pictures, None),
        ):
            keep = (
                self._pending_reference
                if combo is self.ref_pick and self._pending_reference
                else combo.currentData()
            )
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
                combo.setItemData(combo.count() - 1, r.name, Qt.ItemDataRole.ToolTipRole)
            index = combo.findData(keep)
            combo.setCurrentIndex(max(index, 0))
            combo.blockSignals(False)
        self._reference_selected()
        if self._pending_reference and self.ref_pick.currentData() == self._pending_reference:
            asset_id = self._pending_reference
            self._pending_reference = ""
            self._vm.read_reference(asset_id)
        self._update()

    def _on_reactions(self, rows: tuple[ReactionRow, ...]) -> None:
        dirty = self.has_unapplied_adjustments
        self._filling_adjustments = True
        self._reactions = tuple(r for r in rows if r.usable)
        keep = self.ft_reaction.currentData()
        self.ft_reaction.clear()
        for r in self._reactions:
            self.ft_reaction.addItem(
                _icon(r.path, QSize(36, 48)), f"{r.name} ({r.expression})", r.asset_id
            )
        index = self.ft_reaction.findData(keep)
        self.ft_reaction.setCurrentIndex(max(index, 0))
        self._filling_adjustments = False
        if not dirty and self._fine_tune_baseline is not None:
            self._fine_tune_baseline = self._fine_tune_state()
        if not self._reactions:
            self.use_face.setChecked(False)
        self.use_face.setToolTip("Add and approve your photos in My reactions to use your face.")
        self._update()

    def _on_picture_added(self, role: str, row: AssetRow) -> None:
        if role == "product":
            self._append_product(row)
        elif role == "reference":
            self._pending_reference = row.asset_id
            index = self.ref_pick.findData(row.asset_id)
            if index >= 0:
                self.ref_pick.setCurrentIndex(index)
                self._pending_reference = ""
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
        form = self._idea()
        if not self._busy and not self._creation_blocker(form):
            self._set_detail(self.note, "")
            self._vm.propose(form)

    def _creation_blocker(self, form: IdeaForm) -> str:
        return creation_blocker(
            form, self._reactions, automatic_background=self._automatic_background(form)
        )

    def _automatic_background(self, form: IdeaForm) -> bool:
        format_id = form.format or self._vm.detect(form.title)[0]
        return format_id in self._vm.background_formats

    def _idea(self) -> IdeaForm:
        return IdeaForm(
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

    def _on_concepts(self, head: str, rows: tuple[DesignRow, ...]) -> None:
        self.strip_title.setText(head)
        self.strip.blockSignals(True)
        self.strip.clear()
        for r in rows:
            score = f" · {r.score}" if r.score is not None else ""
            item = QListWidgetItem(_icon(r.path, _CARD), f"{r.label}{score}")
            item.setData(_ROLE, r)
            tip = "\n".join(x for x in (r.direction, r.hook, r.why, *r.notes) if x)
            item.setToolTip(tip)
            self.strip.addItem(item)
        self.strip.blockSignals(False)
        self.strip.setVisible(bool(rows))
        self.strip_title.setVisible(bool(rows))

    def _on_strip(self, item: QListWidgetItem) -> None:
        row = item.data(_ROLE)
        if isinstance(row, DesignRow):
            self._set_detail(self.note, "")
            self._vm.select(row)

    def _on_current(self, row: DesignRow | None) -> None:
        self.preview.show_picture(row.path if row else None, row.layers if row else ())
        self._fill_layers(row)
        if row is None:
            self._fine_tune_baseline = None
            self._fine_tune_asset = ""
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
        checks = [n for n in row.notes if n.startswith("Check the words")]
        if checks:
            self.note.setText("\n".join(checks))
        if self._fine_tune_asset != row.asset_id:
            self._fine_tune_asset = row.asset_id
            self._fill_fine_tune(self._vm.studio.state(row.design))
        self.strip.blockSignals(True)
        for index in range(self.strip.count()):
            item = self.strip.item(index)
            candidate = item.data(_ROLE)
            if isinstance(candidate, DesignRow) and candidate.asset_id == row.asset_id:
                self.strip.setCurrentItem(item)
                break
        self.strip.blockSignals(False)
        self._update()

    def _fill_fine_tune(self, s: DesignState) -> None:
        self._filling_adjustments = True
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
        self._fine_tune_baseline = self._fine_tune_state()
        self._filling_adjustments = False

    @property
    def has_unapplied_adjustments(self) -> bool:
        return (
            self._fine_tune_baseline is not None
            and self._fine_tune_state() != self._fine_tune_baseline
        )

    def _adjustments_changed(self, *_args: object) -> None:
        if not self._filling_adjustments:
            self._update()

    def _reset_fine_tune(self) -> None:
        if self._busy or self._vm.current is None:
            return
        self._fill_fine_tune(self._vm.studio.state(self._vm.current.design))
        self._update()

    def _fine_tune_state(self) -> DesignState:
        return DesignState(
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

    def _apply_fine_tune(self) -> None:
        if not self._busy and self.has_unapplied_adjustments:
            self._vm.apply_state(self._fine_tune_state())

    def _on_history(self, can_undo: bool, can_redo: bool) -> None:
        self._history = (can_undo, can_redo)
        self._update()

    def _export(self) -> None:
        if self._vm.current is None or self._busy or self.has_unapplied_adjustments:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export thumbnail", "thumbnail.jpg", "JPEG (*.jpg)"
        )
        if path:
            self._vm.export(path)

    def _on_busy(self, busy: bool) -> None:
        self._busy = busy
        self.progress.setVisible(busy)
        if busy:
            self.progress.setRange(0, 0)
        self._update()

    def _on_progress(self, current: int, total: int, message: str) -> None:
        self.progress.setRange(0, total or 0)
        self.progress.setValue(current)
        if message:
            self.status.setText(message)

    def _on_error(self, message: str) -> None:
        detail = message
        if message and self._vm.current is not None:
            detail += "\nYour current design is still available."
        self.error.setText(detail)
        self.error.setVisible(bool(message))

    def _update(self) -> None:
        has = self._vm.current is not None
        idle = not self._busy
        dirty = self.has_unapplied_adjustments
        ready = idle and has and not dirty
        self.preview_stack.setCurrentIndex(1 if has else 0)
        empty = self.preview_stack.widget(0)
        if isinstance(empty, EmptyState):
            source_instruction = (
                "2. Pictures are optional; an automatic background is available."
                if self._automatic_background(self._idea())
                else "2. Choose a picture, recording or approved reaction."
            )
            empty.detail.setText(
                "1. Add a video title.\n"
                + source_instruction
                + "\n3. Generate concepts, then choose one to refine.\n\n"
                "Your original pictures stay in the Media Library."
            )
        self.inspector.setTabVisible(1, has)
        self.layer_tools.setVisible(has)
        self.output_actions.setVisible(has)
        self.phone_preview.setVisible(has)
        self.strip.setVisible(self.strip.count() > 0)
        self.strip_title.setVisible(self.strip.count() > 0)
        self.error.setVisible(bool(self.error.text()))
        if idle:
            self.status.setText(
                "Apply adjustments to update the preview, or Reset to keep the current design."
                if dirty
                else "Choose a concept, refine it in Improve and review, or export this design."
                if has
                else "Start with your video idea. Generate three concepts when you are ready."
            )
        self.ft_apply.setVisible(dirty)
        self.ft_apply.setEnabled(idle and dirty)
        self.ft_reset.setVisible(dirty)
        self.ft_reset.setEnabled(idle and dirty)
        self.export.setVisible(not dirty)
        self.input_hint.setText(
            "Working… Your current design and inputs are preserved."
            if not idle
            else "Apply or reset your adjustments before generating new concepts."
            if dirty
            else self._creation_blocker(self._idea())
            or "Ready to generate. Each concept can be refined and exported."
        )
        for field in (
            self.title,
            self.price,
            self.line1,
            self.line2,
            self.accent_word,
            self.preset_name,
        ):
            field.setReadOnly(not idle)
        for control in (
            self.video,
            self.format,
            self.logo,
            self.use_face,
            self.product_pick,
            self.import_product,
        ):
            control.setEnabled(idle)
        self.strip.setEnabled(idle and not dirty)
        self.fine_tune.setEnabled(idle and has)
        self.rv_vision.setEnabled(idle)
        self.rv_auto.setEnabled(idle)
        self.compare.setVisible(has and not dirty and self.strip.count() > 0)
        self.compare.setEnabled(idle)
        self.compare.setText(f"Compare {self.strip.count()} concepts")
        self.rv_rounds.setEnabled(ready)
        self.ref_import.setEnabled(idle)
        self.ref_read.setEnabled(idle and self.ref_pick.count() > 0)
        self.ref_pick.setEnabled(idle)
        self.use_face.setEnabled(idle and bool(self._reactions))
        self.generate.setEnabled(idle and not dirty and not self._creation_blocker(self._idea()))
        for w in (
            *self.refine_buttons,
            self.vary,
            self.rv_run,
            *self.rv_focus,
            self.export,
            self.ref_apply,
            self.reset_all,
            self.element_import,
        ):
            w.setEnabled(ready)
        self.preview.set_interactive(ready)
        layer = bool(self._layer())
        for w in self.layer_buttons:
            w.setEnabled(ready and layer)
            w.setVisible(has)
        self.element_add.setEnabled(ready and self.element_pick.count() > 0)
        self.preset_save.setEnabled(ready and bool(self.preset_name.text().strip()))
        for w in (self.preset_apply, self.preset_delete):
            w.setEnabled(
                idle
                and self.preset_pick.count() > 0
                and ((has and not dirty) or w is self.preset_delete)
            )
        reviewed = self._vm.review is not None
        checked = any(
            self.rv_issues.item(i).checkState() == Qt.CheckState.Checked
            for i in range(self.rv_issues.count())
        )
        self.rv_fix.setEnabled(ready and reviewed and checked)
        self.rv_fix.setVisible(reviewed)
        for button in self.rv_focus:
            button.setVisible(reviewed)
        self.rv_issues.setVisible(reviewed and self.rv_issues.count() > 0)
        for detail in (
            self.detected,
            self.note,
            self.critique,
            self.rv_detail,
            self.rv_plan,
            self.rv_quality,
        ):
            detail.setVisible(bool(detail.text()))
        self.rv_bench_set.setEnabled(idle and self.ref_pick.count() > 0)
        self.ref_apply.setEnabled(ready and self._vm.reference_ready)
        self.ref_apply.setToolTip(
            "Read the selected reference first, then apply its style to this design."
        )
        self.undo.setEnabled(idle and not dirty and self._history[0])
        self.redo.setEnabled(idle and not dirty and self._history[1])
        self.remove_product.setEnabled(idle and self.product_list.currentRow() >= 0)
        selected = self.product_pick.currentData()
        self.add_product.setEnabled(
            idle
            and len(self._products) < 3
            and bool(selected)
            and all(p.asset_id != selected for p in self._products)
        )

    # --- AI quality review -----------------------------------------------------------------------

    def _on_review(self, review: ReviewRow | None) -> None:
        self.rv_issues.clear()
        self.rv_detail.setText("")
        if review is None:
            self.rv_score.setText("Run the review: seven specialists judge the finished picture.")
            for w in (self.rv_quality, self.rv_plan, self.rv_agents, self.rv_compare):
                w.setText("")
            self.preview.show_findings(())
            self._update()
            return
        seen = "with vision reviewers" if review.vision else "measured only"
        gate = "✓ quality gate passed" if review.passed else "quality gate needs changes"
        capped = " · capped by a critical defect" if review.capped else ""
        self.rv_score.setText(f"Quality {review.total}/100 · {review.band} · {gate}{capped}")
        self.rv_quality.setText(f"{review.quality} · {seen}")
        findings = []
        for issue in review.issues:
            text = f"{issue.severity.upper()} · {issue.title}"
            if issue.location:
                text += f" — {issue.location}"
            item = QListWidgetItem(text)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(
                Qt.CheckState.Checked
                if issue.fixable and issue.severity in ("critical", "high")
                else Qt.CheckState.Unchecked
            )
            if not issue.fixable:
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsUserCheckable)
            item.setToolTip(_issue_text(issue))
            item.setData(_ROLE, issue.index)
            self.rv_issues.addItem(item)
            if issue.box is not None:
                findings.append((issue.box, issue.severity, issue.title))
        self.preview.show_findings(tuple(findings))
        lines = []
        if review.plan:
            lines.append("Next: " + "; ".join(review.plan))
        lines += [f"Conflict settled: {c}" for c in review.conflicts]
        if review.keep:
            lines.append("Keep: " + ", ".join(review.keep))
        lines += review.advice[:4]
        self.rv_plan.setText("\n".join(lines))
        self.rv_agents.setText("\n\n".join([*review.agents, "", *review.dimensions]))
        self.rv_compare.setText("\n".join(review.comparison))
        self._update()

    def _on_issue(self, row: int) -> None:
        review = self._vm.review
        if review is None or not 0 <= row < len(review.issues):
            return
        issue = review.issues[row]
        self.rv_detail.setText(_issue_text(issue))
        self.rv_detail.setVisible(True)
        boxed = [i for i in review.issues if i.box is not None]
        focus = next((n for n, i in enumerate(boxed) if i.index == issue.index), -1)
        self.preview.show_findings(
            tuple((i.box, i.severity, i.title) for i in boxed if i.box is not None), focus
        )

    def _fix_selected(self) -> None:
        picked = [
            int(self.rv_issues.item(i).data(_ROLE))
            for i in range(self.rv_issues.count())
            if self.rv_issues.item(i).checkState() is Qt.CheckState.Checked
        ]
        self._vm.fix_selected(picked)

    def _on_rounds(self, rounds: tuple[RoundRow, ...]) -> None:
        self.rv_rounds.clear()
        for r in rounds:
            mark = "★ " if r.best else ""
            text = f"{mark}Round {r.index}: {r.review.total}/100"
            if r.applied:
                text += " · " + "; ".join(a for a in r.applied if not a.startswith("(no change)"))
            if r.resolved:
                text += f" · fixed {len(r.resolved)}"
            if r.introduced:
                text += f" · new {len(r.introduced)}"
            item = QListWidgetItem(_icon(r.row.path, QSize(96, 54)), text)
            item.setData(_ROLE, r.index)
            item.setToolTip(
                "\n".join(
                    [*(f"fixed: {x}" for x in r.resolved), *(f"new: {x}" for x in r.introduced)]
                )
            )
            self.rv_rounds.addItem(item)


def _issue_text(i: IssueRow) -> str:
    kind = "measured" if i.objective else "opinion"
    parts = [
        f"{i.severity.upper()} · {i.title} ({i.reviewers}, {kind})",
        f"Seen: {i.observation}",
        f"Why: {i.problem}",
        f"Do: {i.recommendation}",
    ]
    if i.expected:
        parts.append(f"Expect: {i.expected}")
    parts.append(f"Auto-fix: {i.fix}" if i.fixable else "No automatic fix: change it by hand.")
    return "\n".join(parts)


class PoseDialog(QDialog):
    """Choose which reaction poses to generate (with the cost up front)."""

    def __init__(
        self,
        existing: set[str],
        parent: QWidget | None = None,
        *,
        budget: tuple[str, int] = ("", 99),
    ) -> None:
        super().__init__(parent)
        self._room = budget[1]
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
        self.limits = label(budget[0], "muted", wrap=True)
        v.addWidget(self.limits)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.ok = buttons.button(QDialogButtonBox.StandardButton.Ok)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        v.addWidget(buttons)
        # never pre-select more than the budget allows
        checked = [
            i
            for i in range(self.list.count())
            if self.list.item(i).checkState() == Qt.CheckState.Checked
        ]
        for i in checked[max(0, self._room) :]:
            self.list.item(i).setCheckState(Qt.CheckState.Unchecked)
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
        over = n > self._room
        self.cost.setText(
            f"{n} pose(s) · about {n * COST_PER_POSE_USD:.2f} USD"
            + (f" — more than the budget allows ({self._room})" if over else "")
        )
        if hasattr(self, "ok"):
            self.ok.setEnabled(n > 0 and not over)


class ReactionsView(QWidget):
    """My Reaction Library: photos and generated poses, reviewed one by one."""

    def __init__(self, vm: ReactionsViewModel, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._vm = vm
        self._rows: tuple[ReactionRow, ...] = ()
        self._current: ReactionRow | None = None
        self._busy = False
        self._drafts: dict[str, tuple[str, str, str]] = {}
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
        filters = QHBoxLayout()
        filters.addWidget(label("Show", "muted"))
        filters.addWidget(self.show_filter, 1)
        filters.addWidget(self.expr_filter, 1)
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
        self.detail = _scroll(detail, 300)
        split.addWidget(self.detail)
        split.setStretchFactor(0, 1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(top)
        layout.addLayout(filters)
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
        self.name.textChanged.connect(self._update_details)
        self.expression.currentIndexChanged.connect(self._update_details)
        self.gaze.currentIndexChanged.connect(self._update_details)
        self.remove.clicked.connect(self._remove)

    def _add(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Photos of you", "", "Pictures (*.png *.jpg *.jpeg *.webp)"
        )
        if paths:
            self._vm.add_photos(paths)

    def _generate(self) -> None:
        existing = {r.pose_id for r in self._rows if r.pose_id and r.status != "rejected"}
        dialog = PoseDialog(existing, self, budget=self._vm.studio.budget())
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.chosen():
            self._vm.generate(dialog.chosen())

    def _on_rows(self, rows: tuple[ReactionRow, ...]) -> None:
        self._rows = rows
        self._fill()
        self._drafts = {
            key: value
            for key, value in self._drafts.items()
            if any(row.asset_id == key for row in rows)
        }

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
        if not self._busy:
            self.status.setText(
                "Add photos of yourself first. "
                "Then generate and approve the poses you want to reuse."
                if not self._rows
                else "No reactions match these filters. Change the filters to see your pictures."
                if not self.grid.count()
                else f"{self.grid.count()} reactions · Select a picture to review or edit it."
            )
        self.gen.setEnabled(
            not self._busy
            and any(r.kind == "original" and r.status != "rejected" for r in self._rows)
        )

    def _show(self, row: ReactionRow | None) -> None:
        if self._current is not None:
            values = self._detail_values()
            if values != (self._current.name, self._current.expression, self._current.gaze):
                self._drafts[self._current.asset_id] = values
            else:
                self._drafts.pop(self._current.asset_id, None)
        self._current = row
        self.detail.setVisible(row is not None)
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
            w.setEnabled(row is not None and not self._busy)
        self.big.show_file(row.path if row else None)
        if row is None:
            self.state.setText("")
            return
        saved = (row.name, row.expression, row.gaze)
        values = self._drafts.get(row.asset_id, saved)
        if values == saved:
            self._drafts.pop(row.asset_id, None)
        self.name.setText(values[0])
        self.expression.setCurrentIndex(max(0, self.expression.findData(values[1])))
        self.gaze.setCurrentIndex(max(0, self.gaze.findData(values[2])))
        self.fav.setChecked(row.favorite)
        self._update_details()

    def _detail_values(self) -> tuple[str, str, str]:
        return (
            self.name.text().strip(),
            str(self.expression.currentData() or ""),
            str(self.gaze.currentData() or ""),
        )

    def _update_details(self) -> None:
        row = self._current
        dirty = row is not None and self._detail_values() != (row.name, row.expression, row.gaze)
        self.save.setEnabled(dirty and not self._busy)
        if row is not None:
            kind = "your photo" if row.kind == "original" else "generated"
            self.state.setText(f"{row.status} · {kind}" + (" · Unsaved details" if dirty else ""))

    @property
    def has_unsaved_details(self) -> bool:
        row = self._current
        return bool(self._drafts) or (
            row is not None and self._detail_values() != (row.name, row.expression, row.gaze)
        )

    def _change(self, **changes: object) -> None:
        if self._current is not None:
            self._vm.update(self._current, **changes)

    def _remove(self) -> None:
        if self._current is not None:
            self._vm.remove(self._current.asset_id)

    def _on_busy(self, busy: bool) -> None:
        self._busy = busy
        self.progress.setVisible(busy)
        if busy:
            self.progress.setRange(0, 0)
        self.add.setEnabled(not busy)
        self.gen.setEnabled(
            not busy and any(r.kind == "original" and r.status != "rejected" for r in self._rows)
        )
        self.grid.setEnabled(not busy)
        for control in (
            self.name,
            self.expression,
            self.gaze,
            self.approve,
            self.reject,
            self.fav,
            self.save,
            self.remove,
        ):
            control.setEnabled(not busy and self._current is not None)
        self._update_details()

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
        self._visited = False
        self._refresh_create = False
        self._refresh_reactions = False
        create._vm.busy_changed.connect(self._create_idle)
        reactions._vm.busy_changed.connect(self._reactions_idle)
        self.tabs = QTabWidget()
        self.tabs.setAccessibleName("Thumbnail Studio sections")
        self.tabs.addTab(create, "Create")
        self.tabs.addTab(reactions, "My reactions")
        self.tabs.addTab(classic, "Advanced designer")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(Spacing.PAGE, Spacing.PAGE, Spacing.PAGE, Spacing.SECTION)
        layout.setSpacing(Spacing.SECTION)
        layout.addWidget(
            page_header(
                "Thumbnail Studio",
                "Turn a video idea into concepts. Compare, refine and export the strongest design.",
            )
        )
        layout.addWidget(self.tabs, 1)

    @override
    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        if self._visited:
            if not self.create_view._busy:
                self.create_view._vm.load()
            else:
                self._refresh_create = True
            if not self.reactions_view._busy:
                self.reactions_view._vm.load()
            else:
                self._refresh_reactions = True
        self._visited = True

    def _create_idle(self, busy: bool) -> None:
        if not busy and self._refresh_create:
            self._refresh_create = False
            if self.isVisible():
                self.create_view._vm.load()

    def _reactions_idle(self, busy: bool) -> None:
        if not busy and self._refresh_reactions:
            self._refresh_reactions = False
            if self.isVisible():
                self.reactions_view._vm.load()

    def confirm_close(self) -> bool:
        changes = []
        if self.create_view.has_unapplied_adjustments:
            changes.append("Thumbnail adjustments have not been applied.")
        if self.reactions_view.has_unsaved_details:
            changes.append("Reaction names or details have unsaved changes.")
        if not changes:
            return True
        result = QMessageBox.warning(
            self,
            "Unsaved thumbnail changes",
            "\n".join(changes) + "\nDiscard them and close?",
            QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        return result == QMessageBox.StandardButton.Discard
