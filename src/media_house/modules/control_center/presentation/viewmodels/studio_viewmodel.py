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
    ReviewRow,
    RoundRow,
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
        self,
        name: str,
        work: Callable[[JobContext], Result[T, str]],
        done: Callable[[T], None],
        *,
        on_finished: Callable[[], None] | None = None,
        is_current: Callable[[], bool] | None = None,
        clear_error: bool = True,
    ) -> None:
        if clear_error:
            self.error_changed.emit("")
        self._pending += 1
        self.busy_changed.emit(True)
        self.progress_changed.emit(0, 0, name)

        def current() -> bool:
            return is_current is None or is_current()

        def finish(result: Result[T, str]) -> None:
            if not current():
                return
            match result:
                case Ok(value):
                    done(value)
                case Err(message):
                    self.error_changed.emit(message)

        def ended() -> None:
            if on_finished is not None:
                on_finished()
            self._end()

        def failed(report: ErrorReport) -> None:
            if current():
                self._on_error(report)

        def progressed(progress: JobProgress) -> None:
            if current():
                self._on_progress(progress)

        def cancelled() -> None:
            if current():
                self.error_changed.emit(
                    "Operation cancelled. Completed assets remain in the Media Library. "
                    "Check them before retrying."
                )

        self._jobs.submit(
            name,
            work,
            on_success=finish,
            on_error=failed,
            on_cancelled=cancelled,
            on_progress=progressed,
            on_finished=ended,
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
    elements_changed = Signal(object)  # tuple[AssetRow, ...]: the owner's own element pictures
    presets_changed = Signal(object)  # tuple[AssetRow, ...]: saved looks
    preset_saved = Signal(str)
    review_changed = Signal(object)  # ReviewRow | None: the AI quality review of the picture
    rounds_changed = Signal(object)  # tuple[RoundRow, ...]: critique -> correction rounds
    benchmark_changed = Signal(str)  # name of the quality benchmark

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
        self.background_formats: frozenset[str] = frozenset()
        self._design_pending = False
        self._undo: list[object] = []
        self._redo: list[object] = []
        self._reference: object | None = None
        self._reference_id = ""
        self._catalogue_generation = 0
        self._benchmark_generation = 0
        self._benchmark_name = ""
        self.review: ReviewRow | None = None
        self.rounds: tuple[RoundRow, ...] = ()
        self.title = ""
        #: Let the vision reviewers look (the owner allowed it in the settings).
        self.vision = True
        #: Autonomous refinement: several critique -> correction rounds without asking.
        self.autonomous = True

    # --- catalogue -----------------------------------------------------------------------------

    def load(self) -> None:
        self._catalogue_generation += 1
        generation = self._catalogue_generation
        benchmark_generation = self._benchmark_generation
        self.run(
            "Load studio pictures",
            lambda _ctx: Ok(
                (
                    self.studio.videos(),
                    self.studio.pictures(),
                    self.studio.reactions(),
                    self.studio.elements(),
                    self.studio.presets(),
                    self.studio.background_formats(),
                    self.studio.benchmark_name(),
                )
            ),
            lambda value: self._loaded(value, generation, benchmark_generation),
            is_current=lambda: generation == self._catalogue_generation,
            clear_error=False,
        )

    def _loaded(
        self,
        value: tuple[object, object, tuple[ReactionRow, ...], object, object, frozenset[str], str],
        generation: int,
        benchmark_generation: int,
    ) -> None:
        if generation != self._catalogue_generation:
            return
        videos, pictures, reactions, elements, presets, self.background_formats, benchmark = value
        if benchmark_generation == self._benchmark_generation:
            self._benchmark_name = benchmark
            self.benchmark_changed.emit(benchmark)
        self.catalogue_changed.emit(videos, pictures)
        self.reactions_changed.emit(reactions)
        self.elements_changed.emit(elements)
        self.presets_changed.emit(presets)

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

    def _design_job[T](
        self, name: str, work: Callable[[JobContext], Result[T, str]], done: Callable[[T], None]
    ) -> None:
        if self._design_pending:
            self.error_changed.emit("A thumbnail operation is running. Wait for it to finish.")
            return
        self._design_pending = True
        self.run(name, work, done, on_finished=lambda: setattr(self, "_design_pending", False))

    def propose(self, form: IdeaForm) -> None:
        def accepted(value: tuple[str, tuple[DesignRow, ...]]) -> None:
            if not value[1]:
                self.error_changed.emit(
                    "No concepts were created. Your current design is preserved."
                )
                return
            self.video_id = form.video_id
            self.title = form.title
            self.rounds = ()
            self.rounds_changed.emit(())
            self._proposed(value)

        self._design_job(
            "Create thumbnail concepts", lambda ctx: self.studio.propose(form, ctx), accepted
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
        if self._design_pending:
            return
        if self.current is not None and row.asset_id != self.current.asset_id:
            self._push(self.current.design)
        self._set(row)

    def _set(self, row: DesignRow | None, review: ReviewRow | None = None) -> None:
        self.current = row
        self.current_changed.emit(row)
        self.critique_changed.emit(())
        self.review = (
            review
            if review is not None and row is not None and (review.asset_id == row.asset_id)
            else None
        )
        self.review_changed.emit(self.review)
        self.history_changed.emit(bool(self._undo), bool(self._redo))

    # --- refinement ----------------------------------------------------------------------------

    def refine(self, action: str) -> None:
        self._transform("Refine thumbnail", lambda design: Ok(self.studio.refine(design, action)))

    def _transform(
        self,
        name: str,
        change: Callable[[object], Result[tuple[object, str], str]],
    ) -> None:
        previous, video_id = self.current, self.video_id
        if previous is None:
            return

        def work(ctx: JobContext) -> Result[tuple[DesignRow | None, str], str]:
            changed = change(previous.design)
            if isinstance(changed, Err):
                return changed
            design, note = changed.value
            if design == previous.design:
                return Ok((None, note))
            ctx.raise_if_cancelled()
            rendered = self.studio.render(design, video_id, ctx, label=previous.label)
            if isinstance(rendered, Err):
                return rendered
            return Ok((rendered.value, note))

        def committed(value: tuple[DesignRow | None, str]) -> None:
            row, note = value
            if row is not None:
                self._push(previous.design)
                self._set(row)
            if note:
                self.note_changed.emit(note)

        self._design_job(name, work, committed)

    def apply_state(self, state: DesignState) -> None:
        if self.current is None:
            return
        edited = self.studio.edit(self.current.design, state)
        if isinstance(edited, Err):
            self.error_changed.emit(edited.error)
            return
        if edited.value != self.current.design:
            self._render(edited.value, push=True)

    # --- canvas --------------------------------------------------------------------------------

    def place(self, layer: str, dx: float, dy: float, scale: float, turn: float) -> None:
        if self.current is not None:
            design = self.studio.place(
                self.current.design, layer, dx=dx, dy=dy, scale=scale, turn=turn
            )
            self._changed(design)

    def hide_layer(self, layer: str) -> None:
        if self.current is not None and layer:
            self._changed(self.studio.hide(self.current.design, layer))

    def reset_layer(self, layer: str = "") -> None:
        """One layer back to the automatic layout (shown again if hidden); all without a name."""
        if self.current is not None:
            self._changed(self.studio.reset(self.current.design, layer))

    def add_element(self, asset_id: str) -> None:
        if self.current is None or not asset_id:
            return
        added = self.studio.add_element(self.current.design, asset_id)
        if isinstance(added, Err):
            self.error_changed.emit(added.error)
            return
        self.note_changed.emit("Element added: drag it where you want it.")
        self._changed(added.value)

    def import_element(self, path: str) -> None:
        self.run(
            "Import element",
            lambda _ctx: self.studio.import_element(Path(path)),
            self._element_imported,
        )

    def _element_imported(self, row: object) -> None:
        self.load()
        self.add_element(getattr(row, "asset_id", ""))

    def _changed(self, design: object) -> None:
        if self.current is not None and design != self.current.design:
            self._render(design, push=True)

    # --- presets -------------------------------------------------------------------------------

    def save_preset(self, name: str) -> None:
        if self.current is None:
            return
        asset_id = self.current.asset_id

        def saved(row: object) -> None:
            self.preset_saved.emit(name)
            self._presets_saved(f"Preset “{getattr(row, 'name', name)}” saved.")

        self.run(
            "Save preset",
            lambda _ctx: self.studio.save_preset(asset_id, name),
            saved,
        )

    def delete_preset(self, preset_id: str) -> None:
        if preset_id:
            self.run(
                "Delete preset",
                lambda _ctx: self.studio.delete_preset(preset_id),
                lambda _none: self._presets_saved("Preset deleted (the picture stays)."),
            )

    def _presets_saved(self, text: str) -> None:
        self._status.show(text, 5000)
        self.load()

    def apply_preset(self, preset_id: str) -> None:
        if not preset_id:
            return
        self._transform(
            "Apply thumbnail preset", lambda design: self.studio.apply_preset(design, preset_id)
        )

    def _render(
        self,
        design: object,
        *,
        push: bool,
        label: str = "",
        on_committed: Callable[[], None] | None = None,
    ) -> None:
        previous, video_id = self.current, self.video_id
        name = label or (self.current.label if self.current else "")

        def committed(row: DesignRow) -> None:
            if push and previous is not None:
                self._push(previous.design)
            if on_committed is not None:
                on_committed()
            self._set(row)

        self._design_job(
            "Render thumbnail",
            lambda ctx: self.studio.render(design, video_id, ctx, label=name),
            committed,
        )

    def _push(self, design: object) -> None:
        self._undo.append(design)
        del self._undo[:-_MAX_HISTORY]
        self._redo.clear()

    def undo(self) -> None:
        if not self._undo or self.current is None:
            return
        previous = self.current.design

        def committed() -> None:
            self._undo.pop()
            self._redo.append(previous)

        self._render(self._undo[-1], push=False, on_committed=committed)

    def redo(self) -> None:
        if not self._redo or self.current is None:
            return
        previous = self.current.design

        def committed() -> None:
            self._redo.pop()
            self._undo.append(previous)

        self._render(self._redo[-1], push=False, on_committed=committed)

    def variations(self) -> None:
        if self.current is None:
            return
        design, video_id = self.current.design, self.video_id
        self._design_job(
            "Create variations",
            lambda ctx: self.studio.variations(design, video_id, ctx),
            lambda rows: self.concepts_changed.emit("Variations of your pick", rows),
        )

    # --- AI quality review ------------------------------------------------------------------

    def run_review(self) -> None:
        row = self.current
        if row is None:
            return
        title, vision, video = self.title, self.vision, self.video_id
        self._design_job(
            "AI quality review",
            lambda ctx: self.studio.review(row, video, ctx, title=title, vision=vision),
            self._reviewed,
        )

    def _reviewed(self, review: ReviewRow) -> None:
        if self.current is not None and review.asset_id == self.current.asset_id:
            self.review = review
            self.review_changed.emit(review)
            verdict = "passes the quality gate" if review.passed else review.band
            self._status.show(f"Quality review: {review.total}/100 · {verdict}", 6000)

    def fix_selected(self, indexes: Sequence[int]) -> None:
        row, review = self.current, self.review
        if row is None or review is None:
            return
        if not indexes:
            self.error_changed.emit("Tick the issues to fix first.")
            return
        title, vision, video = self.title, self.vision, self.video_id
        self._design_job(
            "Fix selected issues",
            lambda ctx: self.studio.fix_selected(
                row, review, indexes, video, ctx, title=title, vision=vision
            ),
            self._rounds_done,
        )

    def improve(self, focus: str) -> None:
        row = self.current
        if row is None:
            return
        title, vision, video = self.title, self.vision, self.video_id
        rounds = 3 if self.autonomous else 1
        self._design_job(
            "Improve with the review team",
            lambda ctx: self.studio.improve(
                row, focus, video, ctx, title=title, vision=vision, rounds=rounds
            ),
            self._rounds_done,
        )

    def _rounds_done(self, rounds: tuple[RoundRow, ...]) -> None:
        self.rounds = rounds
        self.rounds_changed.emit(rounds)
        best = next((r for r in rounds if r.best), rounds[-1] if rounds else None)
        if best is None:
            return
        if self.current is not None and best.row.asset_id != self.current.asset_id:
            self._push(self.current.design)
        self._set(best.row, best.review)
        first = rounds[0].review.total
        self.note_changed.emit(
            f"{len(rounds) - 1} round(s): {first} -> {best.review.total}/100 (best kept"
            + ("" if best.index == rounds[-1].index else f": round {best.index}")
            + ")."
        )

    def show_round(self, index: int) -> None:
        """Go back to (or forward to) one round's picture; every round stays in the library."""
        if self._design_pending:
            return
        found = next((r for r in self.rounds if r.index == index), None)
        if found is None:
            return
        if self.current is not None and found.row.asset_id != self.current.asset_id:
            self._push(self.current.design)
        self._set(found.row, found.review)

    def set_benchmark(self, asset_id: str) -> None:
        def accepted(name: str) -> None:
            self._benchmark_generation += 1
            self._benchmark_name = name
            self.benchmark_changed.emit(name)

        self._design_job(
            "Set quality benchmark",
            lambda _ctx: self.studio.set_benchmark(asset_id),
            accepted,
        )

    def benchmark_name(self) -> str:
        return self._benchmark_name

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

    @property
    def reference_ready(self) -> bool:
        return self._reference is not None

    def select_reference(self, asset_id: str) -> None:
        if asset_id != self._reference_id:
            self._reference_id = asset_id
            self._reference = None
            self.reference_changed.emit("")

    def read_reference(self, asset_id: str) -> None:
        if not asset_id:
            self.error_changed.emit("Choose a reference picture first.")
            return
        self.select_reference(asset_id)
        self._reference = None
        self.reference_changed.emit("")
        self.run(
            "Read reference thumbnail",
            lambda ctx: self.studio.read_reference(asset_id, ctx),
            lambda reading: self._referenced(asset_id, reading),
        )

    def _referenced(self, asset_id: str, reading: object) -> None:
        if asset_id != self._reference_id:
            return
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
