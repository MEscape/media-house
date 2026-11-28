import threading

import pytest
from PySide6.QtCore import Qt
from pytestqt.qtbot import QtBot

from media_house.presentation.components.jobs_panel import JobsPanel
from media_house.presentation.models.job_list_model import IS_ACTIVE_ROLE, JobListModel
from media_house.presentation.qt.dispatcher import UiDispatcher
from media_house.presentation.qt.job_bridge import UiJobRunner
from media_house.shared.concurrency import JobContext, JobProgress, ThreadPoolJobScheduler
from media_house.shared.errors import Err, ErrorCategory, ValidationError
from media_house.shared.errors.handler import ErrorHandler, ErrorReport
from tests.support.fakes import ImmediateJobScheduler

pytestmark = pytest.mark.presentation
MAIN = threading.main_thread()


def test_dispatcher_runs_work_posted_from_another_thread_on_the_ui_thread(
    qtbot: QtBot,
    dispatcher: UiDispatcher,
) -> None:
    ran_on: list[threading.Thread] = []
    thread = threading.Thread(
        target=lambda: dispatcher.post(lambda: ran_on.append(threading.current_thread()))
    )
    thread.start()
    thread.join()
    qtbot.waitUntil(lambda: bool(ran_on), timeout=3000)
    assert ran_on == [MAIN]


def test_work_runs_off_the_ui_thread_and_results_come_back_on_it(
    qtbot: QtBot,
    runner: UiJobRunner,
) -> None:
    worker: list[threading.Thread] = []
    delivered: list[tuple[int, threading.Thread]] = []
    finished: list[bool] = []

    def work(_ctx: JobContext) -> int:
        worker.append(threading.current_thread())
        return 42

    runner.submit(
        "answer",
        work,
        on_success=lambda value: delivered.append((value, threading.current_thread())),
        on_finished=lambda: finished.append(True),
    )
    qtbot.waitUntil(lambda: bool(finished), timeout=3000)
    assert delivered == [(42, MAIN)]
    assert worker[0] is not MAIN


def test_failures_reach_the_default_error_presenter_and_on_finished_still_runs(
    qtbot: QtBot,
    runner: UiJobRunner,
    unhandled_errors: list[ErrorReport],
) -> None:
    finished: list[bool] = []

    def boom(_ctx: JobContext) -> None:
        raise RuntimeError("kaput /secret/path")

    runner.submit("boom", boom, on_finished=lambda: finished.append(True))
    qtbot.waitUntil(lambda: bool(finished), timeout=3000)
    (report,) = unhandled_errors
    assert report.category is ErrorCategory.UNEXPECTED
    assert "secret" not in report.user_message


def test_explicit_error_handler_replaces_the_default(
    qtbot: QtBot,
    runner: UiJobRunner,
    unhandled_errors: list[ErrorReport],
) -> None:
    own: list[ErrorReport] = []

    def boom(_ctx: JobContext) -> None:
        raise RuntimeError("x")

    runner.submit("boom", boom, on_error=own.append)
    qtbot.waitUntil(lambda: bool(own), timeout=3000)
    assert unhandled_errors == []


def test_cancellation_and_progress(qtbot: QtBot, runner: UiJobRunner) -> None:
    progress: list[JobProgress] = []
    cancelled: list[bool] = []

    def loop(ctx: JobContext) -> None:
        ctx.progress.report(1, 10, "started")
        while True:
            ctx.raise_if_cancelled()
            ctx.cancellation.wait(0.01)

    handle = runner.submit(
        "loop", loop, on_progress=progress.append, on_cancelled=lambda: cancelled.append(True)
    )
    qtbot.waitUntil(lambda: bool(progress), timeout=3000)
    runner.cancel(handle.id)
    qtbot.waitUntil(lambda: bool(cancelled), timeout=3000)
    assert progress[0] == JobProgress(1, 10, "started")


def test_job_list_model_tracks_job_lifecycle(qtbot: QtBot, runner: UiJobRunner) -> None:
    model = JobListModel(runner)
    done: list[bool] = []
    runner.submit("quick", lambda _c: None, on_finished=lambda: done.append(True))
    assert model.rowCount() == 1  # visible immediately after submit
    qtbot.waitUntil(lambda: bool(done), timeout=3000)
    index = model.index(0)
    assert "quick: succeeded" in index.data()
    assert index.data(IS_ACTIVE_ROLE) is False


def test_a_queued_job_becomes_running_without_reporting_progress(
    qtbot: QtBot, dispatcher: UiDispatcher, unhandled_errors: list[ErrorReport]
) -> None:
    scheduler = ThreadPoolJobScheduler(max_workers=1, error_handler=ErrorHandler())
    runner = UiJobRunner(scheduler, dispatcher, unhandled_errors.append)
    model = JobListModel(runner)
    release_worker = threading.Event()
    release_brief = threading.Event()
    started: list[threading.Thread] = []
    finished: list[bool] = []
    runner.job_started.connect(lambda _handle: started.append(threading.current_thread()))
    scheduler.submit("occupied worker", lambda _ctx: release_worker.wait(3))
    try:
        runner.submit(
            "Briefing einlesen",
            lambda _ctx: release_brief.wait(3),
            on_finished=lambda: finished.append(True),
        )
        assert "pending" in model.index(0).data()
        release_worker.set()
        qtbot.waitUntil(lambda: bool(started), timeout=3000)
        assert started == [MAIN]
        assert "running" in model.index(0).data()
        assert model.index(0).data(IS_ACTIVE_ROLE) is True
        release_brief.set()
        qtbot.waitUntil(lambda: bool(finished), timeout=3000)
        assert finished == [True]
        assert "succeeded" in model.index(0).data()
        assert unhandled_errors == []
    finally:
        release_worker.set()
        release_brief.set()
        scheduler.shutdown(timeout=3)


@pytest.mark.parametrize("outcome", ["failed", "cancelled"])
def test_a_started_job_finishes_once_after_failure_or_cancellation(
    qtbot: QtBot, runner: UiJobRunner, outcome: str
) -> None:
    model = JobListModel(runner)
    release = threading.Event()
    started: list[bool] = []
    finished: list[bool] = []
    errors: list[ErrorReport] = []
    cancelled: list[bool] = []
    runner.job_started.connect(lambda _handle: started.append(True))

    def work(ctx: JobContext) -> None:
        while not release.wait(0.01):
            ctx.raise_if_cancelled()
        raise RuntimeError("brief failed")

    handle = runner.submit(
        "Briefing einlesen",
        work,
        on_error=errors.append,
        on_cancelled=lambda: cancelled.append(True),
        on_finished=lambda: finished.append(True),
    )
    try:
        qtbot.waitUntil(lambda: bool(started), timeout=3000)
        assert "running" in model.index(0).data()
        if outcome == "cancelled":
            runner.cancel(handle.id)
        else:
            release.set()
        qtbot.waitUntil(lambda: bool(finished), timeout=3000)
        assert finished == [True]
        assert len(errors) == (outcome == "failed")
        assert cancelled == ([True] if outcome == "cancelled" else [])
        assert outcome in model.index(0).data()
        assert model.index(0).data(IS_ACTIVE_ROLE) is False
    finally:
        runner.cancel(handle.id)
        release.set()


def test_submitting_from_a_worker_thread_is_rejected_loudly(runner: UiJobRunner) -> None:
    errors: list[BaseException] = []

    def misuse() -> None:
        try:
            runner.submit("bad", lambda _c: None)
        except RuntimeError as exc:
            errors.append(exc)

    thread = threading.Thread(target=misuse)
    thread.start()
    thread.join()
    assert len(errors) == 1
    assert "UI thread" in str(errors[0])


def test_job_list_keeps_real_operation_details_with_progress_counts(
    qtbot: QtBot,
    runner: UiJobRunner,
) -> None:
    model = JobListModel(runner)
    finished: list[bool] = []

    def work(ctx: JobContext) -> None:
        ctx.progress.report(2, 10, "Reading the next recording")

    runner.submit("Inspect media", work, on_finished=lambda: finished.append(True))
    qtbot.waitUntil(lambda: bool(finished), timeout=3000)
    display = str(model.index(0).data())
    assert "2/10" in display
    assert "Reading the next recording" in display
    assert "%" not in display


@pytest.mark.parametrize(
    ("problem", "expected"),
    [
        ("Add a source picture", "Add a source picture"),
        (ValidationError("private path", user_message="Choose a recording"), "Choose a recording"),
        (object(), "The operation could not be completed"),
    ],
)
def test_rejected_result_is_failed_in_jobs_without_changing_result_callbacks(
    qtbot: QtBot, runner: UiJobRunner, problem: object, expected: str
) -> None:
    model = JobListModel(runner)
    delivered: list[object] = []
    errors: list[ErrorReport] = []
    finished: list[bool] = []
    result = Err(problem)
    runner.submit(
        "Prepare production",
        lambda _ctx: result,
        on_success=delivered.append,
        on_error=errors.append,
        on_finished=lambda: finished.append(True),
    )
    qtbot.waitUntil(lambda: bool(finished), timeout=3000)

    assert delivered == [result]
    assert errors == []
    assert finished == [True]
    assert "failed" in model.index(0).data()
    assert expected in model.index(0).data()
    assert "private path" not in model.index(0).data()
    assert model.index(0).data(IS_ACTIVE_ROLE) is False


def test_synchronous_rejection_keeps_full_safe_reason_in_tooltip(dispatcher: UiDispatcher) -> None:
    runner = UiJobRunner(ImmediateJobScheduler(), dispatcher, lambda _report: None)
    model = JobListModel(runner)
    reason = "Choose a recording. " * 30
    runner.submit("Readiness", lambda _ctx: Err(reason))

    assert "failed" in model.index(0).data()
    assert len(model.index(0).data()) < 250
    assert reason in model.index(0).data(Qt.ItemDataRole.ToolTipRole)


def test_failed_job_retains_safe_error_reason_after_leaving_its_page(
    qtbot: QtBot, runner: UiJobRunner
) -> None:
    model = JobListModel(runner)
    reports: list[ErrorReport] = []

    def fail(_ctx: JobContext) -> None:
        raise ValidationError("private diagnostic", user_message="Select a valid source file.")

    runner.submit("Import", fail, on_error=reports.append)
    qtbot.waitUntil(lambda: bool(reports), timeout=3000)

    assert "Select a valid source file." in model.index(0).data()
    assert "private diagnostic" not in model.index(0).data(Qt.ItemDataRole.ToolTipRole)


def test_jobs_follow_latest_until_user_selects_an_older_task(
    qtbot: QtBot, dispatcher: UiDispatcher
) -> None:
    runner = UiJobRunner(ImmediateJobScheduler(), dispatcher, lambda _report: None)
    model = JobListModel(runner)
    panel = JobsPanel(model, runner)
    qtbot.addWidget(panel)
    panel.show()
    runner.submit("Load projects", lambda _ctx: None)
    runner.submit("Import recording", lambda _ctx: Err("Choose a readable file"))

    assert panel._view.currentIndex().row() == 1
    assert "failed" in panel._detail.text()
    assert "Choose a readable file" in panel._detail.toolTip()
    panel._view.setCurrentIndex(model.index(0))
    runner.submit("Load references", lambda _ctx: None)
    assert panel._view.currentIndex().row() == 0


def test_opening_jobs_reveals_current_task_after_hidden_background_work(
    qtbot: QtBot, dispatcher: UiDispatcher
) -> None:
    runner = UiJobRunner(ImmediateJobScheduler(), dispatcher, lambda _report: None)
    model = JobListModel(runner)
    panel = JobsPanel(model, runner)
    qtbot.addWidget(panel)
    panel.resize(800, 250)
    for index in range(20):
        runner.submit(f"Task {index}", lambda _ctx: None)
    panel.show()

    qtbot.waitUntil(
        lambda: (
            panel._view.viewport()
            .rect()
            .contains(panel._view.visualRect(panel._view.currentIndex()))
        )
    )
    assert panel._view.currentIndex().row() == 19
