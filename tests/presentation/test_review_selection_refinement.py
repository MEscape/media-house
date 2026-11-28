"""Late background results must not replace the review the person selected most recently."""

import pytest
from PySide6.QtWidgets import QMessageBox
from pytestqt.qtbot import QtBot

from media_house.modules.control_center.presentation.viewmodels.review_viewmodel import (
    ReviewViewModel,
)
from media_house.modules.control_center.presentation.views.review_view import ReviewView
from media_house.presentation.qt.dispatcher import UiDispatcher
from media_house.presentation.qt.job_bridge import UiJobRunner
from media_house.presentation.qt.status import StatusReporter
from media_house.shared.errors.handler import ErrorReport
from tests.presentation.test_brief_planning_refinement import QueuedScheduler
from tests.unit.control_center.fakes import ReviewBackend, build_workspace, session

pytestmark = pytest.mark.presentation


def _review(
    qtbot: QtBot, dispatcher: UiDispatcher
) -> tuple[ReviewView, ReviewViewModel, QueuedScheduler, ReviewBackend]:
    backend = ReviewBackend(
        sessions_by_id={
            "s-1": session(),
            "s-2": session(session_id="s-2", anchor_asset_id="asset-2"),
        }
    )
    scheduler = QueuedScheduler()
    errors: list[ErrorReport] = []
    runner = UiJobRunner(scheduler, dispatcher, errors.append)
    vm = ReviewViewModel(build_workspace(backend), runner, StatusReporter())
    view = ReviewView(vm)
    qtbot.addWidget(view)
    return view, vm, scheduler, backend


def test_late_session_response_cannot_replace_new_selection(
    qtbot: QtBot, dispatcher: UiDispatcher
) -> None:
    _view, vm, scheduler, _backend = _review(qtbot, dispatcher)
    vm.select_session("s-1")
    vm.select_session("s-2")
    scheduler.pending.pop(1)()
    assert vm.snapshot is not None and vm.snapshot.session.session_id == "s-2"
    scheduler.pending.pop(0)()
    assert vm.snapshot is not None and vm.snapshot.session.session_id == "s-2"


def test_late_anchor_response_cannot_restore_previous_sessions(
    qtbot: QtBot, dispatcher: UiDispatcher
) -> None:
    view, vm, scheduler, _backend = _review(qtbot, dispatcher)
    vm.select_anchor("asset-1")
    vm.select_anchor("asset-2")
    scheduler.pending.pop(1)()
    assert view.sessions.count() == 1
    assert view.sessions.item(0).toolTip() == "s-2"
    scheduler.pending.pop(0)()
    assert view.sessions.count() == 1
    assert view.sessions.item(0).toolTip() == "s-2"


def test_feedback_submits_once_and_late_completion_preserves_new_session_draft(
    qtbot: QtBot, dispatcher: UiDispatcher
) -> None:
    view, vm, scheduler, backend = _review(qtbot, dispatcher)
    vm.select_session("s-1")
    scheduler.pending.pop(0)()
    vm.set_reviewer("Bo")
    view.feedback_text.setPlainText("Keep this feedback draft visible.")
    vm.add_feedback("Feedback for the first session", None)
    vm.add_feedback("Duplicate click", None)
    assert len(scheduler.pending) == 1
    assert not view.feedback_button.isEnabled()
    assert view.feedback_text.isReadOnly()
    vm.select_session("s-2")
    scheduler.pending.pop(1)()
    assert not view.feedback_text.toPlainText()
    view.feedback_text.setPlainText("Feedback for the second review.")
    scheduler.pending.pop(0)()
    assert vm.snapshot is not None and vm.snapshot.session.session_id == "s-2"
    assert view.feedback_text.toPlainText() == "Feedback for the second review."
    assert len([name for name, _args in backend.calls if name == "add_feedback"]) == 1
    assert not view.feedback_text.isReadOnly()


def test_feedback_text_and_section_are_scoped_to_their_review(
    qtbot: QtBot, dispatcher: UiDispatcher
) -> None:
    view, vm, scheduler, _backend = _review(qtbot, dispatcher)
    vm.select_session("s-1")
    scheduler.pending.pop(0)()
    view.feedback_text.setPlainText("Feedback about the first intro.")
    view.feedback_section.setCurrentIndex(view.feedback_section.findData("intro"))
    vm.select_session("s-2")
    scheduler.pending.pop(0)()
    assert not view.feedback_text.toPlainText()
    assert view.feedback_section.currentData() is None
    view.feedback_text.setPlainText("Feedback about the second main section.")
    view.feedback_section.setCurrentIndex(view.feedback_section.findData("main"))
    vm.select_session("s-1")
    scheduler.pending.pop(0)()
    assert view.feedback_text.toPlainText() == "Feedback about the first intro."
    assert view.feedback_section.currentData() == "intro"
    vm.reload()
    scheduler.pending.pop(0)()
    assert view.feedback_text.toPlainText() == "Feedback about the first intro."


@pytest.mark.parametrize("refused", [False, True])
def test_submission_acknowledges_only_originating_session_draft(
    qtbot: QtBot, dispatcher: UiDispatcher, refused: bool
) -> None:
    view, vm, scheduler, backend = _review(qtbot, dispatcher)
    messages: list[str] = []
    vm._status.message.connect(lambda text, _duration: messages.append(text))
    vm.select_session("s-1")
    scheduler.pending.pop(0)()
    vm.set_reviewer("Bo")
    view.feedback_text.setPlainText("Submitted for the first review.")
    vm.add_feedback(view.feedback_text.toPlainText(), None)
    backend.refuse = "Feedback could not be saved." if refused else ""
    vm.select_session("s-2")
    scheduler.pending.pop(1)()
    view.feedback_text.setPlainText("Keep this second draft.")
    scheduler.pending.pop(0)()
    assert view.feedback_text.toPlainText() == "Keep this second draft."
    vm.select_session("s-1")
    scheduler.pending.pop(0)()
    assert view.feedback_text.toPlainText() == (
        "Submitted for the first review." if refused else ""
    )
    if refused:
        assert any("Feedback could not be saved" in message for message in messages)


@pytest.mark.parametrize(
    ("answer", "expected"),
    [(QMessageBox.StandardButton.Cancel, False), (QMessageBox.StandardButton.Discard, True)],
)
def test_closing_detects_feedback_in_a_different_cached_session(
    qtbot: QtBot,
    dispatcher: UiDispatcher,
    monkeypatch: pytest.MonkeyPatch,
    answer: QMessageBox.StandardButton,
    expected: bool,
) -> None:
    view, vm, scheduler, _backend = _review(qtbot, dispatcher)
    vm.select_session("s-1")
    scheduler.pending.pop(0)()
    view.feedback_text.setPlainText("An unsent first-session draft.")
    vm.select_session("s-2")
    scheduler.pending.pop(0)()
    assert not view.feedback_text.toPlainText()
    monkeypatch.setattr(QMessageBox, "warning", lambda *_args: answer)
    assert view.confirm_close() is expected
    vm.select_session("s-1")
    scheduler.pending.pop(0)()
    assert view.feedback_text.toPlainText() == "An unsent first-session draft."
