"""Guided brief writing saves real project data and keeps asynchronous navigation honest."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest
from PySide6.QtWidgets import QMessageBox, QPushButton
from pytestqt.qtbot import QtBot

from media_house.modules.control_center.presentation import strings
from media_house.modules.control_center.presentation.viewmodels.brief_to_cut_viewmodel import (
    BriefToCutViewModel,
)
from media_house.modules.control_center.presentation.views.brief_to_cut_view import BriefToCutView
from media_house.modules.production_project.application.contracts import GateReport, ProjectSettings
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
from media_house.shared.errors import NotFoundError, Ok, Result
from media_house.shared.errors.handler import ErrorReport
from tests.support.fakes import ImmediateJobScheduler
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
