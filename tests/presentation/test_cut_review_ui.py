"""Cut review page (A09): the view model sends the editor's verdict commands, the passive view
renders the queue and the waveform (offscreen), and the keys drive it."""

from dataclasses import replace
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from pytestqt.qtbot import QtBot

from media_house.modules.control_center.presentation.contributor import (
    ControlCenterUiContributor,
)
from media_house.modules.control_center.presentation.viewmodels.cut_review_viewmodel import (
    CutReviewViewModel,
)
from media_house.modules.control_center.presentation.views.cut_review_view import CutReviewView
from media_house.modules.editing_intelligence.application.contracts import ReviewVerdict
from media_house.presentation.extension import UiRegistry
from media_house.presentation.qt.dispatcher import UiDispatcher
from media_house.presentation.qt.job_bridge import UiJobRunner
from media_house.presentation.qt.status import StatusReporter
from media_house.shared.errors.handler import ErrorReport
from tests.support.fakes import ImmediateJobScheduler
from tests.unit.control_center.cut_review_fakes import Queues, build, item, queue

pytestmark = pytest.mark.presentation

SECOND = item(key="a1:20/1-21/1:filler", kind="filler", start=20.0, end=21.0, words=())


@pytest.fixture
def jobs(dispatcher: UiDispatcher, unhandled_errors: list[ErrorReport]) -> UiJobRunner:
    return UiJobRunner(
        ImmediateJobScheduler(), dispatcher, on_unhandled_error=unhandled_errors.append
    )


class Page:
    def __init__(self, qtbot: QtBot, jobs: UiJobRunner, tmp_path: Path, queues: Queues) -> None:
        review, self.queues, self.reviewer, self.clips = build(tmp_path, queues=queues)
        self.played: list[Path] = []
        self.vm = CutReviewViewModel(review, jobs, StatusReporter(), player=self._play)
        self.view = CutReviewView(self.vm)
        qtbot.addWidget(self.view)
        self.vm.load()
        self.view.recording.setCurrentIndex(0)

    def _play(self, path: Path) -> bool:
        self.played.append(path)
        return True

    def cell(self, row: int, column: int) -> str:
        found = self.view.items.item(row, column)
        assert found is not None
        return found.text()


@pytest.fixture
def page(qtbot: QtBot, jobs: UiJobRunner, tmp_path: Path) -> Page:
    return Page(qtbot, jobs, tmp_path, Queues(queue(item(), SECOND)))


def test_the_queue_is_listed_and_the_first_cut_previewed(page: Page) -> None:
    view = page.view
    assert view.items.rowCount() == 2
    assert page.cell(0, 0) == "pending" and page.cell(0, 6) == "moves too"
    assert view.items.currentRow() == 0
    assert page.vm.preview is not None and view.play_original.isEnabled()
    assert "version 2" in view.summary.text() and "1 pending" not in view.summary.text()
    assert not view.restore_button.isEnabled()  # nothing to restore on a pending cut


def test_buttons_send_the_verdict_and_reload_the_plan(page: Page) -> None:
    page.view.approve_button.click()
    page.view.reject_button.click()

    assert [c.verdict for c in page.reviewer.commands] == [
        ReviewVerdict.APPROVE,
        ReviewVerdict.REJECT,
    ]
    assert all(c.key == item().key for c in page.reviewer.commands)
    assert page.queues.asked == ["a1", "a1", "a1"]  # reloaded after each verdict


def test_adjust_is_checked_against_word_boundaries(page: Page) -> None:
    view = page.view
    view.start.setValue(9.3)
    assert not view.adjust_button.isEnabled() and "inside a word" in view.adjust_problem.text()
    view.start.setValue(9.7)
    view.end.setValue(11.2)
    assert view.adjust_button.isEnabled()

    view.adjust_button.click()

    (command,) = page.reviewer.commands
    assert command.verdict is ReviewVerdict.ADJUST and command.start is not None
    assert command.start.value == pytest.approx(9.7)


def test_restore_forgets_a_verdict_and_a_stale_one_is_warned(
    qtbot: QtBot, jobs: UiJobRunner, tmp_path: Path
) -> None:
    decided = item(pending=False, verdict=ReviewVerdict.REJECT, review="rejected by a person")
    stale = replace(SECOND, stale="the evidence changed since it was given")
    p = Page(qtbot, jobs, tmp_path, Queues(queue(decided, stale)))

    assert p.cell(0, 0) == "rejected"
    assert p.view.restore_button.isEnabled()
    p.view.restore_button.click()
    p.vm.step(1)

    assert p.reviewer.commands[0].verdict is None
    assert p.view.stale.isVisibleTo(p.view) and "evidence changed" in p.view.stale.text()
    assert p.cell(1, 0) == "pending (verdict stale)"


def test_an_old_plan_that_cannot_be_replayed_exactly_is_warned(
    qtbot: QtBot, jobs: UiJobRunner, tmp_path: Path, page: Page
) -> None:
    assert not page.view.inexact.isVisibleTo(page.view)
    old = replace(queue(item()), inexact="this plan does not store how it was made")
    p = Page(qtbot, jobs, tmp_path, Queues(old))

    assert p.view.inexact.isVisibleTo(p.view) and "how it was made" in p.view.inexact.text()


def test_keys_navigate_play_and_decide(qtbot: QtBot, page: Page) -> None:
    view = page.view
    view.show()
    view.activateWindow()
    view.items.setFocus()
    qtbot.waitUntil(lambda: view.items.hasFocus())

    QTest.keyClick(view.items, Qt.Key.Key_Space)
    QTest.keyClick(view.items, Qt.Key.Key_Space, Qt.KeyboardModifier.ShiftModifier)
    QTest.keyClick(view.items, Qt.Key.Key_A)
    QTest.keyClick(view.items, Qt.Key.Key_Right)

    assert page.vm.preview is not None
    assert [p.name.split("-")[-1] for p in page.played] == ["original.wav", "proposed.wav"]
    assert [c.verdict for c in page.reviewer.commands] == [ReviewVerdict.APPROVE]
    assert page.vm.item is not None and page.vm.item.key == SECOND.key


def test_the_waveform_marks_the_cut_and_the_kept_beat(page: Page) -> None:
    waveform = page.view.waveform
    waveform.resize(700, 140)
    image = waveform.grab().toImage()
    preview = page.vm.preview
    assert preview is not None

    cut = image.pixelColor(round(waveform.x_of(10.5)), 5)
    kept = image.pixelColor(round(waveform.x_of(9.8)), 5)
    outside = image.pixelColor(round(waveform.x_of(8.0)), 5)

    assert cut.red() > cut.green() and kept.green() > kept.red()
    assert outside != QColor(cut)


def test_the_contributor_adds_the_page_only_when_wired(qtbot: QtBot) -> None:
    registry = UiRegistry()
    ControlCenterUiContributor(
        resolve=lambda: pytest.fail("built lazily"),
        sounds=lambda: pytest.fail("built lazily"),
        review=lambda: pytest.fail("built lazily"),
        thumbnail=lambda: pytest.fail("built lazily"),
        cut_review=lambda: pytest.fail("built lazily"),
    ).contribute(registry)

    assert "control_center.cut_review" in [v.id for v in registry.views]
