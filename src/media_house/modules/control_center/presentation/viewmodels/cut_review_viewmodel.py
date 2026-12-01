"""Cut review state and intents. Every read, decode and verdict runs as a background job.

Playback: this install has no Qt Multimedia (PySide6-Essentials), so "play" opens the preview WAV
in the system's own player, and only when the person asks for it.
"""

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtGui import QDesktopServices

from media_house.modules.control_center.application.cut_review import (
    CutPreview,
    CutReview,
    ReviewItem,
    ReviewQueue,
    ReviewVerdict,
    adjust_problem,
)
from media_house.presentation.qt.job_bridge import UiJobRunner
from media_house.presentation.qt.status import StatusReporter
from media_house.shared.concurrency import JobContext
from media_house.shared.errors import Err, Ok, Result
from media_house.shared.errors.handler import ErrorReport


def _open_in_system_player(path: Path) -> bool:
    return QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


class CutReviewViewModel(QObject):
    recordings_changed = Signal(object)  # list[Recording]
    queue_changed = Signal(object)  # ReviewQueue | None
    selection_changed = Signal(object)  # ReviewItem | None
    preview_changed = Signal(object)  # CutPreview | None
    busy_changed = Signal(bool)
    error_changed = Signal(str)  # empty clears

    def __init__(
        self,
        review: CutReview,
        jobs: UiJobRunner,
        status: StatusReporter,
        parent: QObject | None = None,
        *,
        player: Callable[[Path], bool] = _open_in_system_player,
    ) -> None:
        super().__init__(parent)
        self._review = review
        self._jobs = jobs
        self._status = status
        self._player = player
        self._pending = 0
        self._asset = ""
        self._queue: ReviewQueue | None = None
        self._item: ReviewItem | None = None
        self._preview: CutPreview | None = None

    # --- state ----------------------------------------------------------------------------------
    @property
    def queue(self) -> ReviewQueue | None:
        return self._queue

    @property
    def item(self) -> ReviewItem | None:
        return self._item

    @property
    def preview(self) -> CutPreview | None:
        return self._preview

    def adjust_problem(self, start: float, end: float) -> str | None:
        return None if self._item is None else adjust_problem(self._item, start, end)

    # --- reads ----------------------------------------------------------------------------------
    def load(self) -> None:
        self._submit(
            "Load recordings", lambda _ctx: self._review.recordings(), self.recordings_changed.emit
        )

    def select_recording(self, asset_id: str) -> None:
        self._asset = asset_id
        self._set_queue(None)
        if asset_id:
            self.reload()

    def reload(self) -> None:
        asset, keep = self._asset, (self._item.key if self._item else None)
        if asset:
            self._submit(
                "Load proposed cuts",
                lambda _ctx: self._review.queue(asset),
                lambda result: self._on_queue(asset, keep, result),
            )

    def select(self, row: int) -> None:
        items = self._queue.items if self._queue else ()
        item = items[row] if 0 <= row < len(items) else None
        if item == self._item:
            return
        self._item = item
        self._set_preview(None)
        self.selection_changed.emit(item)
        if item is not None:
            self._submit(
                "Prepare cut preview",
                lambda ctx: self._review.preview(item, ctx),
                lambda result: self._on_preview(item.key, result),
            )

    def step(self, delta: int) -> None:
        """Select the next (``+1``) or previous (``-1``) removal."""
        items = self._queue.items if self._queue else ()
        if not items:
            return
        row = items.index(self._item) if self._item in items else -1
        self.select(max(0, min(len(items) - 1, row + delta)))

    # --- playback -------------------------------------------------------------------------------
    def play(self, proposed: bool) -> None:
        if self._preview is None:
            self.error_changed.emit("The preview is not ready yet.")
            return
        path = self._preview.proposed if proposed else self._preview.original
        if not self._player(path):
            self.error_changed.emit("No system player could open the preview.")

    # --- verdicts -------------------------------------------------------------------------------
    def approve(self) -> None:
        self._decide("Approve cut", ReviewVerdict.APPROVE)

    def reject(self) -> None:
        self._decide("Reject cut", ReviewVerdict.REJECT)

    def restore(self) -> None:
        self._decide("Restore cut proposal", None)

    def adjust(self, start: float, end: float) -> None:
        problem = self.adjust_problem(start, end)
        if problem is not None:
            self.error_changed.emit(problem)
            return
        self._decide("Adjust cut", ReviewVerdict.ADJUST, start, end)

    def _decide(
        self,
        name: str,
        verdict: ReviewVerdict | None,
        start: float | None = None,
        end: float | None = None,
    ) -> None:
        queue, item = self._queue, self._item
        if queue is None or item is None:
            self.error_changed.emit("Choose a proposed cut first.")
            return
        self.error_changed.emit("")

        def done(result: Result[int, str]) -> None:
            match result:
                case Ok(version):
                    self._status.show(f"Saved as edit plan version {version}.")
                    self.reload()
                case Err(message):
                    self.error_changed.emit(message)

        self._submit(
            name,
            lambda ctx: self._review.decide(queue, item, verdict, ctx, start=start, end=end),
            done,
        )

    # --- results --------------------------------------------------------------------------------
    def _on_queue(
        self, asset: str, keep: str | None, result: Result[ReviewQueue | None, str]
    ) -> None:
        if asset != self._asset:
            return  # the person chose another recording meanwhile
        match result:
            case Ok(queue):
                self._set_queue(queue)
                items = queue.items if queue else ()
                keys = [i.key for i in items]
                self.select(keys.index(keep) if keep in keys else 0)
            case Err(message):
                self._set_queue(None)
                self.error_changed.emit(message)

    def _on_preview(self, key: str, result: Result[CutPreview, str]) -> None:
        if self._item is None or self._item.key != key:
            return  # a later selection owns the preview
        match result:
            case Ok(preview):
                self._set_preview(preview)
            case Err(message):
                self.error_changed.emit(message)

    def _set_queue(self, queue: ReviewQueue | None) -> None:
        self._queue = queue
        self._item = None
        self._set_preview(None)
        self.queue_changed.emit(queue)
        self.selection_changed.emit(None)

    def _set_preview(self, preview: CutPreview | None) -> None:
        self._preview = preview
        self.preview_changed.emit(preview)

    # --- plumbing -------------------------------------------------------------------------------
    def _submit[T](
        self, name: str, work: Callable[[JobContext], T], on_success: Callable[[T], None]
    ) -> None:
        self._pending += 1
        if self._pending == 1:
            self.busy_changed.emit(True)
        self._jobs.submit(
            name, work, on_success=on_success, on_error=self._on_error, on_finished=self._end
        )

    def _on_error(self, report: ErrorReport) -> None:
        self.error_changed.emit(report.user_message)

    def _end(self) -> None:
        self._pending = max(0, self._pending - 1)
        if self._pending == 0:
            self.busy_changed.emit(False)
