"""Cut review page. A passive view: it renders the removals of an edit plan and forwards a
person's verdict. Keys: A approve, R reject, Space play original, Shift+Space play proposed,
Left/Right previous/next removal."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from media_house.modules.control_center.application.cut_review import (
    CutPreview,
    Recording,
    ReviewItem,
    ReviewQueue,
)
from media_house.modules.control_center.presentation.viewmodels.cut_review_viewmodel import (
    CutReviewViewModel,
)
from media_house.modules.control_center.presentation.waveform import WaveformView
from media_house.modules.control_center.presentation.widgets import (
    WARN,
    fill,
    label,
    page_header,
    set_status,
    table,
)

ITEM_COLUMNS = ("Status", "Kind", "Start", "End", "Length", "Confidence", "Picture", "Reason")
HISTORY_COLUMNS = ("Plan version", "Removal", "Verdict", "Boundaries", "Note", "Warning")
_VERDICT_TEXT = {"approve": "approved", "reject": "rejected", "adjust": "adjusted"}


def _status(item: ReviewItem) -> str:
    if item.stale:
        return "pending (verdict stale)"
    if item.pending:
        return "pending"
    if item.verdict is not None:
        return _VERDICT_TEXT.get(item.verdict.value, item.verdict.value)
    return item.review or ("runs" if item.applied else "kept")


def _seconds(value: float | None) -> str:
    return "" if value is None else f"{value:.3f} s"


def _row(item: ReviewItem) -> list[str]:
    picture = {True: "moves too", False: "sound only", None: "unknown"}[item.moves_video]
    return [
        _status(item),
        item.kind,
        _seconds(item.start),
        _seconds(item.end),
        _seconds(item.seconds),
        "no evidence" if item.confidence is None else f"{item.confidence:.2f}",
        picture,
        item.reason,
    ]


class CutReviewView(QWidget):
    def __init__(self, viewmodel: CutReviewViewModel) -> None:
        super().__init__()
        self._vm = viewmodel
        self._filling = False

        self.recording = QComboBox()
        self.recording.setAccessibleName("Recording")
        self.recording.setPlaceholderText("Choose a recording with an edit plan")
        self.refresh_button = QPushButton("Refresh")
        bar = QHBoxLayout()
        bar.addWidget(QLabel("Recording"))
        bar.addWidget(self.recording, 1)
        bar.addWidget(self.refresh_button)
        self.error = label("", "alert", wrap=True)
        self.error.setAccessibleName("Cut review error")
        self.error.hide()
        self.summary = label("", "muted", wrap=True)
        self.orphaned = label("", wrap=True)
        self.orphaned.hide()
        self.inexact = label("", wrap=True)
        self.inexact.hide()

        self.items = table(ITEM_COLUMNS, "Proposed cuts, pending first")
        self.history = table(HISTORY_COLUMNS, "Verdicts per plan version")

        self.waveform = WaveformView()
        self.legend = label(
            "Red: the removal. Green: the part of the pause that stays. Ticks: word edges.",
            "muted",
            wrap=True,
        )
        self.detail = label("", wrap=True)
        self.stale = label("", wrap=True)
        self.stale.hide()
        self.play_original = QPushButton("Play original (Space)")
        self.play_proposed = QPushButton("Play proposed (Shift+Space)")
        for button in (self.play_original, self.play_proposed):
            button.setToolTip("Opens the preview in the system's audio player.")
        self.approve_button = QPushButton("Accept (A)")
        self.reject_button = QPushButton("Reject (R)")
        self.restore_button = QPushButton("Restore")
        self.restore_button.setToolTip("Forget the verdict: the removal is pending again.")
        self.start = self._spin("Adjusted start")
        self.end = self._spin("Adjusted end")
        self.adjust_button = QPushButton("Adjust")
        self.adjust_problem = label("", "muted", wrap=True)

        play = QHBoxLayout()
        play.addWidget(self.play_original)
        play.addWidget(self.play_proposed)
        play.addStretch(1)
        verdicts = QHBoxLayout()
        for button in (self.approve_button, self.reject_button, self.restore_button):
            verdicts.addWidget(button)
        verdicts.addStretch(1)
        adjust = QHBoxLayout()
        adjust.addWidget(QLabel("Start"))
        adjust.addWidget(self.start)
        adjust.addWidget(QLabel("End"))
        adjust.addWidget(self.end)
        adjust.addWidget(self.adjust_button)
        adjust.addStretch(1)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.addWidget(self.waveform)
        right_layout.addWidget(self.legend)
        right_layout.addWidget(self.detail)
        right_layout.addWidget(self.stale)
        right_layout.addLayout(play)
        right_layout.addLayout(verdicts)
        right_layout.addLayout(adjust)
        right_layout.addWidget(self.adjust_problem)
        right_layout.addWidget(label("History", "heading"))
        right_layout.addWidget(self.history, 1)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.addWidget(self.items)
        split.addWidget(right)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)

        root = QVBoxLayout(self)
        root.addWidget(
            page_header("Cut review", "Hear each proposed cut in context and decide on it.")
        )
        root.addLayout(bar)
        root.addWidget(self.error)
        root.addWidget(self.summary)
        root.addWidget(self.orphaned)
        root.addWidget(self.inexact)
        root.addWidget(split, 1)

        for key, slot in (
            ("A", viewmodel.approve),
            ("R", viewmodel.reject),
            ("Space", lambda: viewmodel.play(False)),
            ("Shift+Space", lambda: viewmodel.play(True)),
            ("Left", lambda: viewmodel.step(-1)),
            ("Right", lambda: viewmodel.step(1)),
        ):
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            shortcut.activated.connect(slot)

        self.recording.currentIndexChanged.connect(self._recording_chosen)
        self.refresh_button.clicked.connect(viewmodel.reload)
        self.items.currentCellChanged.connect(self._row_chosen)
        self.play_original.clicked.connect(lambda: viewmodel.play(False))
        self.play_proposed.clicked.connect(lambda: viewmodel.play(True))
        self.approve_button.clicked.connect(viewmodel.approve)
        self.reject_button.clicked.connect(viewmodel.reject)
        self.restore_button.clicked.connect(viewmodel.restore)
        self.adjust_button.clicked.connect(
            lambda: viewmodel.adjust(self.start.value(), self.end.value())
        )
        self.start.valueChanged.connect(self._check_adjust)
        self.end.valueChanged.connect(self._check_adjust)
        viewmodel.recordings_changed.connect(self._show_recordings)
        viewmodel.queue_changed.connect(self._show_queue)
        viewmodel.selection_changed.connect(self._show_item)
        viewmodel.preview_changed.connect(self._show_preview)
        viewmodel.error_changed.connect(self._show_error)
        viewmodel.busy_changed.connect(lambda busy: self.refresh_button.setDisabled(busy))
        self._show_item(None)

    @staticmethod
    def _spin(name: str) -> QDoubleSpinBox:
        spin = QDoubleSpinBox()
        spin.setAccessibleName(name)
        spin.setDecimals(3)
        spin.setSingleStep(0.01)
        spin.setSuffix(" s")
        spin.setRange(0.0, 1e7)
        return spin

    # --- rendering ------------------------------------------------------------------------------
    def _show_recordings(self, recordings: list[Recording]) -> None:
        self.recording.blockSignals(True)
        self.recording.clear()
        for r in recordings:
            self.recording.addItem(r.name, r.asset_id)
        self.recording.setCurrentIndex(-1)
        self.recording.blockSignals(False)

    def _show_queue(self, queue: ReviewQueue | None) -> None:
        self._filling = True
        items = queue.items if queue else ()
        fill(self.items, [_row(i) for i in items])
        fill(
            self.history,
            [
                [
                    str(r.plan_version),
                    r.key,
                    r.verdict.value,
                    "" if r.start is None else f"{_seconds(r.start)} to {_seconds(r.end)}",
                    r.note,
                    r.stale,
                ]
                for r in (queue.history if queue else ())
            ],
        )
        self._filling = False
        if queue is None:
            self.summary.setText("No edit plan for this recording yet." if self._chosen() else "")
        else:
            pending = sum(1 for i in items if i.pending)
            self.summary.setText(
                f"Edit plan version {queue.plan_version} ({queue.profile}): "
                f"{pending} pending, {len(items) - pending} decided or automatic."
            )
        orphaned = queue.orphaned if queue else ()
        self.orphaned.setVisible(bool(orphaned))
        if orphaned:
            set_status(
                self.orphaned,
                WARN,
                "Verdicts that no longer match a proposed cut (ignored): "
                + "; ".join(f"{key}: {why}" for key, why in orphaned),
            )
        # an old plan that does not store its request replays with defaults: say so
        inexact = queue.inexact if queue else ""
        self.inexact.setVisible(bool(inexact))
        if inexact:
            set_status(self.inexact, WARN, inexact)

    def _show_item(self, item: ReviewItem | None) -> None:
        queue = self._vm.queue
        row = queue.items.index(item) if queue and item in queue.items else -1
        if row >= 0 and self.items.currentRow() != row:
            self._filling = True
            self.items.setCurrentCell(row, 0)
            self._filling = False
        for widget in (
            self.approve_button,
            self.reject_button,
            self.restore_button,
            self.adjust_button,
            self.start,
            self.end,
        ):
            widget.setEnabled(item is not None)
        if item is None:
            self.detail.setText("Choose a proposed cut.")
            self.stale.hide()
            self.adjust_problem.setText("")
            return
        self.restore_button.setEnabled(item.verdict is not None or bool(item.stale))
        trim = item.kind != "sentence"
        for widget in (self.adjust_button, self.start, self.end):
            widget.setEnabled(trim)
        proposed = (
            f"\nFirst proposed: {_seconds(item.proposed[0])} to {_seconds(item.proposed[1])}"
            if item.proposed
            else ""
        )
        self.detail.setText(
            f"{item.kind}: {_seconds(item.start)} to {_seconds(item.end)} "
            f"({_seconds(item.seconds)}), {_status(item)}\n"
            f"Why: {item.reason}\nProvenance: {item.provenance}{proposed}"
        )
        self.stale.setVisible(bool(item.stale))
        if item.stale:
            set_status(self.stale, WARN, f"A verdict on this cut is ignored: {item.stale}")
        self.start.blockSignals(True)
        self.end.blockSignals(True)
        self.start.setValue(item.start)
        self.end.setValue(item.end)
        self.start.blockSignals(False)
        self.end.blockSignals(False)
        self._check_adjust()

    def _show_preview(self, preview: CutPreview | None) -> None:
        self.waveform.set_preview(preview)
        for button in (self.play_original, self.play_proposed):
            button.setEnabled(preview is not None)

    def _show_error(self, message: str) -> None:
        self.error.setText(message)
        self.error.setVisible(bool(message))

    # --- intents --------------------------------------------------------------------------------
    def _chosen(self) -> str:
        data = self.recording.currentData()
        return data if isinstance(data, str) else ""

    def _recording_chosen(self, _index: int) -> None:
        self._vm.select_recording(self._chosen())

    def _row_chosen(self, row: int, _column: int, _previous_row: int, _previous: int) -> None:
        if not self._filling:
            self._vm.select(row)

    def _check_adjust(self) -> None:
        problem = self._vm.adjust_problem(self.start.value(), self.end.value())
        self.adjust_problem.setText(problem or "")
        item = self._vm.item
        self.adjust_button.setEnabled(
            item is not None and item.kind != "sentence" and problem is None
        )
