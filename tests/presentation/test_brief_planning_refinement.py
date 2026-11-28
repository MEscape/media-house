"""Guided brief writing saves real project data and keeps asynchronous navigation honest."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest
from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
from PySide6.QtGui import QDropEvent
from PySide6.QtWidgets import QMessageBox, QPushButton
from pytestqt.qtbot import QtBot

from media_house.modules.control_center.presentation import strings
from media_house.modules.control_center.presentation.viewmodels.brief_to_cut_viewmodel import (
    BriefToCutViewModel,
)
from media_house.modules.control_center.presentation.views.brief_to_cut_view import BriefToCutView
from media_house.modules.production_project.application.contracts import (
    GateReport,
    ProjectSettings,
    RewriteProposal,
)
from media_house.presentation.qt.dispatcher import UiDispatcher
from media_house.presentation.qt.job_bridge import UiJobRunner
from media_house.presentation.qt.status import StatusReporter
from media_house.shared.concurrency import (
    CancellationToken,
    JobCallbacks,
    JobContext,
    JobHandle,
    JobOutcome,
    JobState,
)
from media_house.shared.errors import (
    Err,
    NotFoundError,
    Ok,
    OperationCancelledError,
    Result,
    ValidationError,
)
from media_house.shared.errors.handler import ErrorReport
from tests.support.fakes import HeldDeliveryScheduler, ImmediateJobScheduler
from tests.unit.production_project.fakes import FakeEvidence
from tests.unit.production_project.world import World, build_world

pytestmark = pytest.mark.presentation


@pytest.mark.parametrize(
    ("answer", "expected"),
    [(QMessageBox.StandardButton.Cancel, False), (QMessageBox.StandardButton.Discard, True)],
)
def test_closing_requires_an_explicit_discard_when_a_draft_exists(
    studio: "Studio",
    monkeypatch: pytest.MonkeyPatch,
    answer: QMessageBox.StandardButton,
    expected: bool,
) -> None:
    _create(studio)
    studio.view._brief.setPlainText("An unsaved video idea.")
    monkeypatch.setattr(QMessageBox, "warning", lambda *_args: answer)
    assert studio.view.confirm_close() is expected
    assert studio.view._brief.toPlainText() == "An unsaved video idea."


BRIEF = Path(__file__).resolve().parents[1] / "fixtures" / "brief_to_cut" / "lidl_brief.txt"


@dataclass(frozen=True)
class Studio:
    world: World
    viewmodel: BriefToCutViewModel
    view: BriefToCutView
    errors: list[ErrorReport]


@pytest.fixture
def studio(qtbot: QtBot, dispatcher: UiDispatcher) -> Studio:
    world = build_world(FakeEvidence({}, {}))
    errors: list[ErrorReport] = []
    jobs = UiJobRunner(ImmediateJobScheduler(), dispatcher, errors.append)
    viewmodel = BriefToCutViewModel(world.workflow, jobs, StatusReporter())
    view = BriefToCutView(viewmodel)
    qtbot.addWidget(view)
    return Studio(world, viewmodel, view, errors)


def _button(view: BriefToCutView, accessible_name: str) -> QPushButton:
    return next(b for b in view.findChildren(QPushButton) if b.accessibleName() == accessible_name)


def _create(studio: Studio) -> None:
    studio.viewmodel.create_project("Lidl Feuerwerk", "Lidl", "ranking", 2026, sponsored=False)
    assert studio.viewmodel.project_id


def test_guided_source_direction_and_review_save_the_original_brief_and_ideas(
    studio: Studio,
) -> None:
    _create(studio)
    planning = studio.view._brief_planning
    assert planning.stages.currentIndex() == 0
    assert not planning.continue_button.isEnabled()
    source = BRIEF.read_text(encoding="utf-8")
    planning.source.setPlainText(source)
    planning.continue_button.click()
    assert planning.stages.currentIndex() == 1
    ideas = "Ruhig und persönlich erzählen, mit einer Alltagsszene beginnen."
    planning.ideas.setPlainText(ideas)
    planning.continue_button.click()
    assert planning.stages.currentIndex() == 2
    assert source in planning.preview.toPlainText()
    assert ideas in planning.preview.toPlainText()
    planning.continue_button.click()

    opened = studio.world.workflow.open_project(studio.viewmodel.project_id)
    assert isinstance(opened, Ok)
    assert opened.value.brief_text == source
    assert opened.value.ideas == ideas
    assert opened.value.brief is not None
    assert planning.review_tabs.currentIndex() == 1
    assert planning.evidence.topLevelItemCount() > 0
    assert studio.view._steps[2].isEnabled()
    assert not studio.errors


def test_back_navigation_preserves_both_creative_drafts(studio: Studio) -> None:
    _create(studio)
    planning = studio.view._brief_planning
    planning.source.setPlainText("A new video about the local market.")
    planning.continue_button.click()
    planning.ideas.setPlainText("Start with the first stall.")
    planning.continue_button.click()
    planning.back_button.click()
    assert planning.stages.currentIndex() == 0
    assert planning.ideas.toPlainText() == "Start with the first stall."
    assert planning.source.toPlainText() == "A new video about the local market."
    opened = studio.world.workflow.open_project(studio.viewmodel.project_id)
    assert isinstance(opened, Ok) and opened.value.brief is None


def test_review_can_edit_each_section_without_losing_other_content(studio: Studio) -> None:
    _create(studio)
    planning = studio.view._brief_planning
    planning.source.setPlainText("An idea about a local workshop.")
    planning.ideas.setPlainText("Keep the opening quiet.")
    planning.go(2)
    planning.edit_direction.click()
    assert planning.stages.currentIndex() == 1
    planning.ideas.setPlainText("Open with the first customer.")
    planning.continue_button.click()
    assert "Open with the first customer." in planning.preview.toPlainText()
    planning.edit_source.click()
    assert planning.stages.currentIndex() == 0
    assert planning.source.toPlainText() == "An idea about a local workshop."
    assert planning.ideas.toPlainText() == "Open with the first customer."


def test_saving_brief_freezes_edits_and_explains_progress(studio: Studio) -> None:
    _create(studio)
    planning = studio.view._brief_planning
    planning.source.setPlainText("A new video.")
    planning.go(2)
    planning.set_busy(True)
    assert not planning.edit_direction.isEnabled()
    assert not planning.edit_source.isEnabled()
    assert not planning.import_button.isEnabled()
    assert "gespeichert" in planning.continue_button.text()
    assert "Eingaben bleiben erhalten" in planning.review_status.text()
    planning.set_busy(False)
    assert planning.source.toPlainText() == "A new video."
    assert planning.edit_source.isEnabled()


@pytest.mark.parametrize("cancelled", [False, True])
def test_unexpected_job_failure_and_cancellation_keep_local_drafts(
    studio: Studio, cancelled: bool
) -> None:
    _create(studio)
    studio.view._brief.setPlainText("An unsaved creative idea.")

    def fail(_context: JobContext) -> None:
        if cancelled:
            raise OperationCancelledError("Cancelled by the test")
        raise RuntimeError("An unexpected test failure")

    studio.viewmodel._run("Test operation", fail)
    assert studio.view._banner.text()
    assert studio.view._brief.toPlainText() == "An unsaved creative idea."
    assert studio.view._guidance_label.text()
    assert not studio.errors


def test_optional_direction_can_be_skipped_and_unrelated_updates_keep_unsaved_edits(
    studio: Studio,
) -> None:
    _create(studio)
    planning = studio.view._brief_planning
    planning.source.setPlainText("A visit to a local market.")
    planning.continue_button.click()
    assert planning.continue_button.isEnabled()
    planning.continue_button.click()
    planning.continue_button.click()
    planning.go(0)
    planning.source.setPlainText("A changed opening that is not saved yet.")
    planning.ideas.setPlainText("An unsaved personal angle.")
    studio.viewmodel.run_risks()
    assert planning.source.toPlainText() == "A changed opening that is not saved yet."
    assert planning.ideas.toPlainText() == "An unsaved personal angle."
    assert not planning.review_tabs.isTabEnabled(1)
    assert studio.view._has_unsaved_drafts()
    assert not studio.errors


def test_job_completion_does_not_enable_actions_without_prerequisites_or_a_proposal(
    studio: Studio,
) -> None:
    _create(studio)
    generate = _button(studio.view, strings.B2C_GENERATE)
    ingest = _button(studio.view, strings.B2C_PICK_FOLDER)
    assert not generate.isEnabled() and not ingest.isEnabled()
    studio.viewmodel.run_risks()
    assert not generate.isEnabled() and not ingest.isEnabled()
    assert not studio.view._apply.isEnabled()
    assert not studio.view._discard.isEnabled()
    studio.viewmodel.extract("", "")
    assert studio.view._banner.text()
    assert not generate.isEnabled() and not ingest.isEnabled()
    assert not studio.view._apply.isEnabled()
    assert not studio.errors


def test_successful_gate_is_invalidated_by_the_next_saved_project_edit(
    studio: Studio, monkeypatch: pytest.MonkeyPatch
) -> None:
    _create(studio)
    studio.viewmodel.extract(BRIEF.read_text(encoding="utf-8"), "")
    studio.viewmodel.generate_script()

    def approved(_project_id: str) -> Result[GateReport, NotFoundError]:
        return Ok(GateReport((), ()))

    monkeypatch.setattr(studio.world.workflow, "check_gate", approved)
    studio.viewmodel.check_gate()
    export = _button(studio.view, strings.B2C_EXPORT)
    assert export.isEnabled()
    script = studio.view._script.toPlainText() + "\nEine zusätzliche Regieanweisung."
    studio.viewmodel.save_script(script)
    assert not export.isEnabled()
    assert not studio.errors


def test_scene_rewrite_requires_an_existing_scene_not_just_nonempty_script_text(
    studio: Studio,
) -> None:
    _create(studio)
    studio.viewmodel.extract("A walk through the city.", "")
    studio.viewmodel.save_script("A draft paragraph without a scene heading.")
    assert studio.view._scene_pick.count() == 0
    rewrite = _button(studio.view, strings.B2C_REWRITE_RUN)
    assert not rewrite.isEnabled()
    studio.viewmodel.run_risks()
    assert not rewrite.isEnabled()
    assert not studio.view._apply.isEnabled()
    assert not studio.errors


def test_project_picker_returns_an_empty_project_to_its_brief(studio: Studio) -> None:
    _create(studio)
    studio.viewmodel.extract(BRIEF.read_text(encoding="utf-8"), "")
    studio.viewmodel.generate_script()
    studio.view._go(2)
    studio.view._story_tabs.setCurrentIndex(1)
    assert studio.view._stack.currentIndex() == 2
    assert not studio.view._has_unsaved_drafts()
    empty = studio.world.workflow.create_project(
        ProjectSettings("", "The next video", "", "generic", 2026, sponsored=False)
    )
    assert isinstance(empty, Ok)
    studio.viewmodel.refresh_projects()
    index = studio.view._projects.findData(empty.value.project_id)
    assert index >= 0

    studio.view._projects.setCurrentIndex(index)
    studio.view._projects.activated.emit(index)

    assert studio.viewmodel.project_id == empty.value.project_id
    assert studio.view._stack.currentIndex() == 0
    assert studio.view._brief_planning.stages.currentIndex() == 0
    assert not studio.view._brief.toPlainText()
    assert not studio.view._script.toPlainText()
    assert not studio.view._steps[2].isEnabled()
    assert not studio.errors


def test_unsaved_context_edits_disable_export_and_test_run_immediately(
    studio: Studio, monkeypatch: pytest.MonkeyPatch
) -> None:
    _create(studio)
    studio.viewmodel.extract(BRIEF.read_text(encoding="utf-8"), "")
    studio.viewmodel.generate_script()
    studio.viewmodel.build_context()

    def approved(_project_id: str) -> Result[GateReport, NotFoundError]:
        return Ok(GateReport((), ()))

    monkeypatch.setattr(studio.world.workflow, "check_gate", approved)
    studio.viewmodel.check_gate()
    export = _button(studio.view, strings.B2C_EXPORT)
    run = _button(studio.view, strings.B2C_VARIANT_RUN)
    assert export.isEnabled() and run.isEnabled()
    context = studio.view._context_views["normal"]
    saved = context.toPlainText()

    context.setPlainText(saved + "\nEine noch nicht gespeicherte Vorgabe.")

    assert studio.view._has_unsaved_drafts()
    assert not export.isEnabled() and not run.isEnabled()
    context.setPlainText(saved)
    assert not studio.view._has_unsaved_drafts()
    assert export.isEnabled() and run.isEnabled()
    assert not studio.errors


class QueuedScheduler:
    """Hold actual job callbacks until a test releases the operation."""

    def __init__(self) -> None:
        self.pending: list[Callable[[], None]] = []

    def submit[T](
        self,
        name: str,
        work: Callable[[JobContext], T],
        *,
        callbacks: JobCallbacks[T] | None = None,
    ) -> JobHandle[T]:
        handle: JobHandle[T] = JobHandle(str(len(self.pending)), name, CancellationToken())

        def finish() -> None:
            handle.mark_running()
            if callbacks and callbacks.on_started:
                callbacks.on_started(handle)
            outcome: JobOutcome[T] = JobOutcome(
                JobState.SUCCEEDED, value=work(JobContext.detached())
            )
            handle.complete(outcome)
            if callbacks and callbacks.on_finished:
                callbacks.on_finished(handle, outcome)

        self.pending.append(finish)
        return handle

    def shutdown(self, *, timeout: float) -> None:
        return None


def test_route_to_story_waits_for_the_project_to_load(
    qtbot: QtBot, dispatcher: UiDispatcher
) -> None:
    world = build_world(FakeEvidence({}, {}))
    created = world.workflow.create_project(ProjectSettings("", "My video", "", "generic", 2026))
    assert isinstance(created, Ok)
    extracted = world.workflow.extract_brief(created.value.project_id, "A walk through the city.")
    assert isinstance(extracted, Ok)
    scheduler = QueuedScheduler()
    errors: list[ErrorReport] = []
    jobs = UiJobRunner(scheduler, dispatcher, errors.append)
    viewmodel = BriefToCutViewModel(world.workflow, jobs, StatusReporter())
    view = BriefToCutView(viewmodel)
    qtbot.addWidget(view)
    scheduler.pending.pop(0)()
    assert view.open_project(created.value.project_id, step=2, tab=1)
    assert not viewmodel.project_id
    assert view._stack.currentIndex() == 0
    assert not view._apply.isEnabled()
    scheduler.pending.pop(0)()
    assert viewmodel.project_id == created.value.project_id
    assert view._stack.currentIndex() == 2
    assert view._story_tabs.currentIndex() == 1
    while scheduler.pending:
        scheduler.pending.pop(0)()
    assert not view._apply.isEnabled()
    assert not errors


def test_a_saved_brief_allows_manual_script_writing_without_generation(studio: Studio) -> None:
    _create(studio)
    studio.viewmodel.extract("A video about a quiet local workshop.", "")
    studio.view._go(2)
    assert studio.view._story_tabs.isTabVisible(1)
    studio.view._story_tabs.setCurrentIndex(1)
    script = "## S01: Im Laden\nANMOD:\nHeute besuchen wir eine kleine Werkstatt."
    studio.view._script.setPlainText(script)
    _button(studio.view, strings.B2C_SAVE_SCRIPT).click()
    project = studio.world.workflow.open_project(studio.viewmodel.project_id)
    assert isinstance(project, Ok) and project.value.script == script
    assert not studio.errors


def test_imported_brief_can_be_undone_without_losing_creative_direction(studio: Studio) -> None:
    _create(studio)
    studio.view._brief.setPlainText("An original unsaved idea.")
    studio.view._ideas.setPlainText("Keep the narration personal.")
    studio.view._replace_brief_text("A new imported commission.")
    assert studio.view._brief.toPlainText() == "A new imported commission."
    assert studio.view._brief.textCursor().position() == 0
    studio.view._brief.undo()
    assert studio.view._brief.toPlainText() == "An original unsaved idea."
    assert studio.view._ideas.toPlainText() == "Keep the narration personal."
    studio.view._brief.redo()
    assert studio.view._brief.toPlainText() == "A new imported commission."


def test_pending_work_freezes_inline_fields(studio: Studio) -> None:
    _create(studio)
    studio.viewmodel.extract(BRIEF.read_text(encoding="utf-8"), "")
    studio.viewmodel.generate_script()
    assert studio.view._slots.rowCount()
    studio.viewmodel.busy_changed.emit(True)
    assert not studio.view._slots.isEnabled()
    studio.viewmodel.busy_changed.emit(False)
    assert studio.view._slots.isEnabled()


def test_drop_and_picker_share_draft_requirements(studio: Studio, tmp_path: Path) -> None:
    _create(studio)
    studio.viewmodel.extract(BRIEF.read_text(encoding="utf-8"), "")
    studio.viewmodel.generate_script()
    studio.viewmodel.plan_material()
    original = studio.world.workflow.open_project(studio.viewmodel.project_id)
    assert isinstance(original, Ok)
    studio.view._brief.insertPlainText("A new unsaved requirement. ")
    assert not studio.view._drop_zone.isEnabled()
    assert not studio.view._drop_zone.acceptDrops()
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(tmp_path))])
    event = QDropEvent(
        QPointF(10, 10),
        Qt.DropAction.CopyAction,
        mime,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    studio.view._drop_zone.dropEvent(event)
    assert not event.isAccepted()
    studio.view._ingest_folder(tmp_path)
    current = studio.world.workflow.open_project(studio.viewmodel.project_id)
    assert isinstance(current, Ok) and current.value.manifest == original.value.manifest
    assert studio.view._banner.text()


def test_late_lint_does_not_replace_report_for_saved_script(
    studio: Studio, dispatcher: UiDispatcher
) -> None:
    _create(studio)
    studio.viewmodel.extract("A quiet workshop visit.", "")
    original = "## S01: Start\nANMOD:\nEin kurzer Einstieg."
    studio.viewmodel.save_script(original)
    scheduler = QueuedScheduler()
    studio.viewmodel._jobs = UiJobRunner(scheduler, dispatcher, studio.errors.append)
    reports = []
    studio.viewmodel.report_changed.connect(reports.append)
    studio.viewmodel.refresh_report(original)
    changed = "## S01: Start\nANMOD:\n" + "Wir besuchen die Werkstatt. " * 70
    studio.viewmodel.save_script(changed)
    scheduler.pending.pop(1)()
    scheduler.pending.pop(0)()
    assert not reports
    while scheduler.pending:
        scheduler.pending.pop(0)()
    expected = studio.world.workflow.lint(studio.viewmodel.project_id, text=changed)
    assert isinstance(expected, Ok) and reports[-1].seconds == expected.value.seconds
    assert studio.view._script.toPlainText() == changed
    assert not studio.errors


def _rewrite_proposal(studio: Studio, monkeypatch: pytest.MonkeyPatch) -> RewriteProposal:
    _create(studio)
    studio.viewmodel.extract("A quiet workshop visit.", "")
    before = "## S01: Start\nANMOD:\nHeute besuchen wir eine Werkstatt."
    studio.viewmodel.save_script(before)
    proposal = RewriteProposal(
        "S01", "Kürzer", before, before.replace("Heute besuchen", "Wir besuchen")
    )
    monkeypatch.setattr(studio.world.workflow, "propose_rewrite", lambda *_args: Ok(proposal))
    studio.viewmodel.propose_rewrite("S01", "Kürzer")
    assert studio.view._proposal is proposal
    return proposal


@pytest.mark.parametrize("failure", ["expected", "unexpected", "cancelled"])
def test_failed_rewrite_apply_keeps_the_diff_and_can_be_retried(
    studio: Studio, monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    proposal = _rewrite_proposal(studio, monkeypatch)
    original = studio.world.workflow.apply_proposal

    def fail(*_args: object) -> object:
        if failure == "unexpected":
            raise OSError("private failure detail")
        if failure == "cancelled":
            raise OperationCancelledError("Cancelled")
        return Err(ValidationError("private validation", user_message="Try applying again."))

    monkeypatch.setattr(studio.world.workflow, "apply_proposal", fail)
    studio.viewmodel.apply_proposal(proposal)

    assert studio.view._proposal is proposal
    assert studio.view._diff.toPlainText()
    assert studio.view._apply.isEnabled()
    assert studio.view._banner.text()
    monkeypatch.setattr(studio.world.workflow, "apply_proposal", original)
    studio.viewmodel.apply_proposal(proposal)

    current = studio.world.workflow.open_project(studio.viewmodel.project_id)
    assert isinstance(current, Ok) and current.value.script == proposal.after
    assert studio.view._proposal is None
    assert not studio.view._diff.toPlainText()


def test_a_rewrite_from_another_project_is_rejected_even_if_scripts_match(
    studio: Studio, monkeypatch: pytest.MonkeyPatch
) -> None:
    proposal = _rewrite_proposal(studio, monkeypatch)
    studio.viewmodel.create_project("Another video", "", "generic", 2026, sponsored=False)
    studio.viewmodel.save_script(proposal.before)
    calls: list[str] = []
    original = studio.world.workflow.apply_proposal

    def apply(project_id: str, value: RewriteProposal) -> object:
        calls.append(project_id)
        return original(project_id, value)

    monkeypatch.setattr(studio.world.workflow, "apply_proposal", apply)
    studio.viewmodel.apply_proposal(proposal)

    assert calls == []
    current = studio.world.workflow.open_project(studio.viewmodel.project_id)
    assert isinstance(current, Ok) and current.value.script == proposal.before
    assert studio.view._banner.text()


def test_late_project_catalogue_cannot_remove_the_newly_created_project(
    studio: Studio, dispatcher: UiDispatcher
) -> None:
    scheduler = HeldDeliveryScheduler()
    studio.viewmodel._jobs = UiJobRunner(scheduler, dispatcher, studio.errors.append)
    studio.viewmodel.refresh_projects()
    studio.viewmodel.create_project("New video", "", "generic", 2026, sponsored=False)
    scheduler.pending[1]()
    new_id = studio.viewmodel.project_id
    scheduler.pending[2]()
    scheduler.pending[0]()

    assert studio.view._projects.count() == 1
    assert studio.view._projects.currentData() == new_id
    assert studio.viewmodel.project_id == new_id
