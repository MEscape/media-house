"""Thumbnail Studio state: concepts, the picture being refined (with undo/redo), the reactions.

Every library or pixel call runs as a job; results come back on the UI thread as plain rows.
"""

from collections.abc import Callable, Sequence
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from media_house.modules.control_center.application.creative_studio import (
    CreativeStudio,
    DesignRow,
    DesignState,
    IdeaForm,
    ReactionRow,
)
from media_house.presentation.qt.job_bridge import UiJobRunner
from media_house.presentation.qt.status import StatusReporter
from media_house.shared.concurrency import JobContext, JobProgress
from media_house.shared.errors import Err, Ok, Result
from media_house.shared.errors.handler import ErrorReport

_MAX_HISTORY = 40


class _Jobs(QObject):
    busy_changed = Signal(bool)
    progress_changed = Signal(int, int, str)
    error_changed = Signal(str)  # empty clears

    def __init__(self, jobs: UiJobRunner, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._jobs = jobs
        self._pending = 0

    def run[T](
        self, name: str, work: Callable[[JobContext], Result[T, str]], done: Callable[[T], None]
    ) -> None:
        self.error_changed.emit("")
        self._pending += 1
        self.busy_changed.emit(True)

        def finish(result: Result[T, str]) -> None:
            match result:
                case Ok(value):
                    done(value)
                case Err(message):
                    self.error_changed.emit(message)

        self._jobs.submit(
            name,
            work,
            on_success=finish,
            on_error=self._on_error,
            on_progress=self._on_progress,
            on_finished=self._end,
        )

    def _on_progress(self, progress: JobProgress) -> None:
        self.progress_changed.emit(progress.current, progress.total or 0, progress.message)

    def _on_error(self, report: ErrorReport) -> None:
        self.error_changed.emit(report.user_message)

    def _end(self) -> None:
        self._pending = max(0, self._pending - 1)
        self.busy_changed.emit(self._pending > 0)


class StudioViewModel(_Jobs):
    catalogue_changed = Signal(object, object)  # videos, pictures (tuple[AssetRow, ...])
    reactions_changed = Signal(object)  # tuple[ReactionRow, ...]
    picture_added = Signal(str, object)  # role, AssetRow
    concepts_changed = Signal(str, object)  # headline, tuple[DesignRow, ...]
    current_changed = Signal(object)  # DesignRow | None
    note_changed = Signal(str)
    critique_changed = Signal(object)  # tuple[str, ...]
    reference_changed = Signal(str)  # description of the read reference
    history_changed = Signal(bool, bool)  # can undo, can redo

    def __init__(
        self,
        studio: CreativeStudio,
        jobs: UiJobRunner,
        status: StatusReporter,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(jobs, parent)
        self.studio = studio
        self._status = status
        self.current: DesignRow | None = None
        self.video_id = ""
        self._undo: list[object] = []
        self._redo: list[object] = []
        self._reference: object | None = None

    # --- catalogue -----------------------------------------------------------------------------

    def load(self) -> None:
        self.run(
            "Load studio pictures",
            lambda _ctx: Ok(
                (self.studio.videos(), self.studio.pictures(), self.studio.reactions())
            ),
            self._loaded,
        )

    def _loaded(self, value: tuple[object, object, tuple[ReactionRow, ...]]) -> None:
        videos, pictures, reactions = value
        self.catalogue_changed.emit(videos, pictures)
        self.reactions_changed.emit(reactions)

    def import_picture(self, path: str, role: str) -> None:
        self.run(
            "Import picture",
            lambda _ctx: self.studio.import_picture(Path(path)),
            lambda row: self._added(role, row),
        )

    def _added(self, role: str, row: object) -> None:
        self.picture_added.emit(role, row)
        self.load()

    def detect(self, title: str) -> tuple[str, str, float]:
        return self.studio.detect(title)

    # --- concepts ------------------------------------------------------------------------------

    def propose(self, form: IdeaForm) -> None:
        self.video_id = form.video_id
        self.run(
            "Create thumbnail concepts", lambda ctx: self.studio.propose(form, ctx), self._proposed
        )

    def _proposed(self, value: tuple[str, tuple[DesignRow, ...]]) -> None:
        head, rows = value
        self.concepts_changed.emit(head, rows)
        if rows:
            best = max(rows, key=lambda r: r.score or 0)
            self._undo.clear()
            self._redo.clear()
            self._set(best)
        self._status.show(f"{len(rows)} concepts ready", 5000)

    def select(self, row: DesignRow) -> None:
        if self.current is not None and row.asset_id != self.current.asset_id:
            self._push(self.current.design)
        self._set(row)

    def _set(self, row: DesignRow | None) -> None:
        self.current = row
        self.current_changed.emit(row)
        self.critique_changed.emit(())
        self.history_changed.emit(bool(self._undo), bool(self._redo))

    # --- refinement ----------------------------------------------------------------------------

    def refine(self, action: str) -> None:
        if self.current is None:
            return
        design, note = self.studio.refine(self.current.design, action)
        self.note_changed.emit(note)
        if design == self.current.design:
            return
        self._render(design, push=True)

    def apply_state(self, state: DesignState) -> None:
        if self.current is None:
            return
        edited = self.studio.edit(self.current.design, state)
        if isinstance(edited, Err):
            self.error_changed.emit(edited.error)
            return
        if edited.value != self.current.design:
            self._render(edited.value, push=True)

    def _render(self, design: object, *, push: bool, label: str = "") -> None:
        if push and self.current is not None:
            self._push(self.current.design)
        name = label or (self.current.label if self.current else "")
        self.run(
            "Render thumbnail",
            lambda ctx: self.studio.render(design, self.video_id, ctx, label=name),
            self._set,
        )

    def _push(self, design: object) -> None:
        self._undo.append(design)
        del self._undo[:-_MAX_HISTORY]
        self._redo.clear()

    def undo(self) -> None:
        if not self._undo or self.current is None:
            return
        self._redo.append(self.current.design)
        self._render(self._undo.pop(), push=False)

    def redo(self) -> None:
        if not self._redo or self.current is None:
            return
        self._undo.append(self.current.design)
        self._render(self._redo.pop(), push=False)

    def variations(self) -> None:
        if self.current is None:
            return
        design = self.current.design
        self.run(
            "Create variations",
            lambda ctx: self.studio.variations(design, self.video_id, ctx),
            lambda rows: self.concepts_changed.emit("Variations of your pick", rows),
        )

    def critique(self) -> None:
        row = self.current
        if row is None:
            return
        self.run("AI critique", lambda _ctx: Ok(self.studio.critique(row)), self._critiqued)

    def _critiqued(self, notes: tuple[str, ...]) -> None:
        self.critique_changed.emit(
            notes or ("No AI critique available (no vision model enabled, or nothing to say).",)
        )

    # --- reference -----------------------------------------------------------------------------

    def read_reference(self, asset_id: str) -> None:
        self.run(
            "Read reference thumbnail",
            lambda ctx: self.studio.read_reference(asset_id, ctx),
            self._referenced,
        )

    def _referenced(self, reading: object) -> None:
        self._reference = reading
        self.reference_changed.emit(self.studio.describe_reference(reading))

    def apply_reference(self, influence: str) -> None:
        if self.current is None or self._reference is None:
            return
        design, note = self.studio.apply_reference(self.current.design, self._reference, influence)
        self.note_changed.emit(note)
        if design != self.current.design:
            self._render(design, push=True)

    # --- export --------------------------------------------------------------------------------

    def export(self, destination: str) -> None:
        if self.current is None:
            return
        asset_id = self.current.asset_id
        self.run(
            "Export thumbnail",
            lambda _ctx: self.studio.export(asset_id, Path(destination)),
            lambda path: self._status.show(f"Exported to {path}", 6000),
        )


class ReactionsViewModel(_Jobs):
    rows_changed = Signal(object)  # tuple[ReactionRow, ...]
    row_changed = Signal(object)  # ReactionRow
    status_changed = Signal(str)

    def __init__(
        self, studio: CreativeStudio, jobs: UiJobRunner, parent: QObject | None = None
    ) -> None:
        super().__init__(jobs, parent)
        self.studio = studio

    def load(self) -> None:
        self.run("Load reactions", lambda _ctx: Ok(self.studio.reactions()), self.rows_changed.emit)

    def add_photos(self, paths: Sequence[str]) -> None:
        self.run(
            "Add photos",
            lambda ctx: self.studio.add_photos([Path(p) for p in paths], ctx),
            self._photos_added,
        )

    def _photos_added(self, count: int) -> None:
        self.status_changed.emit(f"{count} photo(s) added.")
        self.load()

    def generate(self, pose_ids: Sequence[str]) -> None:
        self.run(
            "Generate reaction poses",
            lambda ctx: self.studio.generate(pose_ids, ctx),
            self._generated,
        )

    def _generated(self, value: tuple[int, tuple[str, ...]]) -> None:
        made, failed = value
        text = f"{made} pose(s) made — approve the ones that look like you."
        if failed:
            text += "\nNot made: " + "; ".join(failed)
        self.status_changed.emit(text)
        self.load()

    def update(self, row: ReactionRow, **changes: object) -> None:
        self.run(
            "Update reaction",
            lambda _ctx: self.studio.update_reaction(row, **changes),  # type: ignore[arg-type]
            self.row_changed.emit,
        )

    def remove(self, asset_id: str) -> None:
        self.run(
            "Remove reaction",
            lambda _ctx: self.studio.remove_reaction(asset_id),
            lambda _none: self.load(),
        )
