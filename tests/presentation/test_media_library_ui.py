"""Library browsing sends real query DTOs and rejects obsolete background results."""

import os
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import cast

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QFontDatabase
from pytestqt.qtbot import QtBot

from media_house.modules.media_library.application.contracts import (
    AssetRole,
    AssetStatus,
    MediaAssetDto,
    MediaLibrary,
    MediaQuery,
    MediaType,
    Page,
    SourceType,
)
from media_house.modules.media_library.presentation.viewmodels.media_library_viewmodel import (
    MediaLibraryViewModel,
)
from media_house.modules.media_library.presentation.views.media_library_view import MediaLibraryView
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
from media_house.shared.errors.handler import ErrorHandler, ErrorReport
from tests.support.fakes import T0, ImmediateJobScheduler

pytestmark = pytest.mark.presentation


def _asset(index: int, media_type: MediaType = MediaType.VIDEO) -> MediaAssetDto:
    return MediaAssetDto(
        id=f"asset-{index}",
        media_type=media_type,
        mime_type="video/mp4" if media_type is MediaType.VIDEO else "image/png",
        extension="mp4" if media_type is MediaType.VIDEO else "png",
        original_filename=f"take_{index:03d}.mp4",
        display_name=f"Take {index:03d}",
        file_size=1024**2,
        checksum=f"{index:064x}",
        role=AssetRole.ORIGINAL,
        status=AssetStatus.ACTIVE,
        is_favorite=False,
        source_type=SourceType.LOCAL_FILE,
        created_at=T0,
        updated_at=T0,
        width=3840,
        height=2160,
        duration_seconds=12.3,
        tags=("market", "camera"),
    )


class SearchLibrary:
    """Implements only search: any attempt to inspect files or probe media fails the test."""

    def __init__(self, assets: list[MediaAssetDto]) -> None:
        self.assets = assets
        self.queries: list[MediaQuery] = []
        self.fail = False

    def search(self, query: MediaQuery | None = None) -> Page[MediaAssetDto]:
        query = query or MediaQuery()
        self.queries.append(query)
        if self.fail or query.text == "old failure":
            raise OSError("private database failure details")
        rows = [
            asset
            for asset in self.assets
            if (
                not query.text
                or query.text in f"{asset.display_name} {asset.original_filename}".casefold()
            )
            and (not query.media_types or asset.media_type in query.media_types)
        ]
        return Page(
            rows[query.offset : query.offset + query.page_size],
            len(rows),
            query.page,
            query.page_size,
        )


@dataclass
class LibraryScreen:
    library: SearchLibrary
    viewmodel: MediaLibraryViewModel
    view: MediaLibraryView
    errors: list[ErrorReport]


@pytest.fixture
def screen(qtbot: QtBot, dispatcher: UiDispatcher) -> LibraryScreen:
    if not QFontDatabase.families():
        font = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "segoeui.ttf"
        if font.is_file():
            QFontDatabase.addApplicationFont(str(font))
    assets = [_asset(i) for i in range(70)] + [_asset(i, MediaType.IMAGE) for i in range(70, 101)]
    library = SearchLibrary(assets)
    errors: list[ErrorReport] = []
    runner = UiJobRunner(ImmediateJobScheduler(), dispatcher, errors.append)
    viewmodel = MediaLibraryViewModel(cast("MediaLibrary", library), runner, StatusReporter())
    view = MediaLibraryView(viewmodel)
    qtbot.addWidget(view)
    view.show()
    viewmodel.refresh()
    return LibraryScreen(library, viewmodel, view, errors)


def test_pagination_requests_the_server_page_and_uses_its_total(screen: LibraryScreen) -> None:
    assert screen.viewmodel.state.total == 101
    assert screen.view._model.rowCount() == 50
    assert screen.view._page_label.text() == "Page 1 of 3"
    assert screen.view._next.isEnabled()
    assert not screen.view._previous.isEnabled()

    screen.view._next.click()

    assert screen.library.queries[-1].page == 2
    assert screen.library.queries[-1].offset == 50
    assert screen.view._page_label.text() == "Page 2 of 3"
    assert screen.view._previous.isEnabled()
    screen.view._next.click()
    assert screen.library.queries[-1].page == 3
    assert screen.view._model.rowCount() == 1
    assert not screen.view._next.isEnabled()
    screen.view._previous.click()
    assert screen.library.queries[-1].page == 2
    assert screen.errors == []


def test_search_and_type_filter_are_sent_to_the_backend_and_reset_pagination(
    screen: LibraryScreen, qtbot: QtBot
) -> None:
    screen.view._next.click()
    screen.view._search.setText("  TAKE 05  ")
    screen.view._type_filter.setCurrentIndex(screen.view._type_filter.findData(MediaType.VIDEO))
    qtbot.waitUntil(lambda: screen.viewmodel.state.text == "TAKE 05", timeout=1500)

    query = screen.library.queries[-1]
    assert query.text == "take 05"
    assert query.media_types == frozenset({MediaType.VIDEO})
    assert query.page == 1
    assert screen.viewmodel.state.total == 10
    assert screen.view._model.rowCount() == 10
    assert screen.view._count.text() == "10 matching assets"
    assert all(asset.media_type is MediaType.VIDEO for asset in screen.viewmodel.state.assets)
    assert screen.errors == []


def test_selecting_an_asset_displays_saved_metadata_without_more_io(screen: LibraryScreen) -> None:
    asset = replace(screen.library.assets[0], display_name="<b>Original market recording</b>")
    screen.library.assets[0] = asset
    screen.viewmodel.refresh()
    searches = len(screen.library.queries)

    screen.view._list.setCurrentIndex(screen.view._model.index(0))

    assert screen.view._detail_content.isVisibleTo(screen.view)
    assert screen.view._detail_fields["Name"].toPlainText() == asset.display_name
    assert not screen.view._detail_fields["Name"].acceptRichText()
    assert screen.view._detail_fields["Filename"].toPlainText() == asset.original_filename
    assert screen.view._detail_fields["Duration"].toPlainText() == "12.3 seconds"
    assert screen.view._detail_fields["Dimensions"].toPlainText() == "3840 x 2160"
    assert screen.view._detail_fields["Size"].toPlainText() == "1.0 MB"
    assert screen.view._detail_fields["Tags"].toPlainText() == "market, camera"
    assert screen.view._detail_fields["Origin"].toPlainText() == "Original"
    assert len(screen.library.queries) == searches
    assert screen.errors == []


def test_failed_loading_hides_old_results_and_retry_restores_them(screen: LibraryScreen) -> None:
    screen.view._list.setCurrentIndex(screen.view._model.index(0))
    screen.library.fail = True

    screen.view._refresh_button.click()

    assert screen.viewmodel.state.error
    assert "private database failure details" not in screen.view._error.text()
    assert screen.view._error.isVisibleTo(screen.view)
    assert screen.view._retry_button.isVisibleTo(screen.view)
    assert not screen.view._detail_content.isVisibleTo(screen.view)
    assert screen.view._results.currentIndex() == 1
    assert not screen.view._next.isEnabled()
    assert screen.view._refresh_button.isEnabled()
    assert not screen.view._loading.isVisibleTo(screen.view)

    screen.library.fail = False
    screen.view._retry_button.click()

    assert not screen.viewmodel.state.error
    assert screen.view._results.currentWidget() is screen.view._list
    assert not screen.view._retry_button.isVisibleTo(screen.view)
    assert screen.view._next.isEnabled()
    assert screen.view._model.rowCount() == 50
    assert screen.errors == []


def test_no_matches_offers_a_working_clear_filters_action(
    screen: LibraryScreen, qtbot: QtBot
) -> None:
    screen.view._search.setText("missing recording")
    qtbot.waitUntil(lambda: screen.viewmodel.state.total == 0, timeout=1500)
    assert screen.view._empty_title.text() == "No matching assets"
    assert screen.view._empty_action.text() == "Clear filters"

    screen.view._empty_action.click()

    assert screen.view._search.text() == ""
    assert not screen.viewmodel.state.filtered
    assert screen.viewmodel.state.total == 101
    assert screen.library.queries[-1].text is None


def test_refresh_preserves_selection_by_identity_after_reordering(screen: LibraryScreen) -> None:
    screen.view._list.setCurrentIndex(screen.view._model.index(7))
    selected = screen.viewmodel.state.assets[7]
    screen.library.assets.insert(0, screen.library.assets.pop(7))

    screen.viewmodel.refresh()

    assert screen.view._list.currentIndex().row() == 0
    assert screen.view._detail_content.isVisibleTo(screen.view)
    assert screen.view._detail_fields["Name"].toPlainText() == selected.display_name


def test_filtering_out_the_selection_clears_details_without_selecting_another_asset(
    screen: LibraryScreen,
) -> None:
    screen.view._list.setCurrentIndex(screen.view._model.index(0))
    screen.viewmodel.set_filter("Take 050")

    assert not screen.view._list.currentIndex().isValid()
    assert not screen.view._detail_content.isVisibleTo(screen.view)


def test_long_asset_names_remain_available_without_horizontal_scrolling(
    screen: LibraryScreen, qtbot: QtBot
) -> None:
    long_name = "Studio_" + "W" * 300
    screen.library.assets[0] = replace(screen.library.assets[0], display_name=long_name)
    screen.view.resize(740, 600)
    screen.viewmodel.refresh()
    screen.view._list.setCurrentIndex(screen.view._model.index(0))
    qtbot.wait(30)

    assert screen.view._list.horizontalScrollBar().maximum() == 0
    assert (
        screen.view._list.visualRect(screen.view._model.index(0)).width()
        <= screen.view._list.viewport().width()
    )
    assert long_name in screen.view._model.index(0).data(Qt.ItemDataRole.ToolTipRole)
    field = screen.view._detail_fields["Name"]
    assert field.toPlainText() == long_name
    assert field.document().size().width() <= field.viewport().width() + 1
    assert field.height() >= field.document().size().height()


class DeferredScheduler:
    """Delivers completed jobs in a chosen order, exercising the actual UiJobRunner callbacks."""

    def __init__(self) -> None:
        self.pending: list[Callable[[], None]] = []
        self._errors = ErrorHandler()

    def submit[T](
        self,
        name: str,
        work: Callable[[JobContext], T],
        *,
        callbacks: JobCallbacks[T] | None = None,
    ) -> JobHandle[T]:
        handle: JobHandle[T] = JobHandle(f"deferred-{len(self.pending)}", name, CancellationToken())

        def finish() -> None:
            handle.mark_running()
            if callbacks and callbacks.on_started:
                callbacks.on_started(handle)
            try:
                outcome: JobOutcome[T] = JobOutcome(
                    JobState.SUCCEEDED, value=work(JobContext.detached())
                )
            except Exception as exc:  # noqa: BLE001 - mirrors the scheduler's exception boundary
                outcome = JobOutcome(JobState.FAILED, error=self._errors.handle(exc))
            handle.complete(outcome)
            if callbacks and callbacks.on_finished:
                callbacks.on_finished(handle, outcome)

        self.pending.append(finish)
        return handle

    def shutdown(self, *, timeout: float) -> None:
        return None


@pytest.mark.parametrize("obsolete_query", ["old recording", "old failure"])
def test_obsolete_success_or_failure_cannot_replace_the_latest_query(
    qtbot: QtBot, dispatcher: UiDispatcher, obsolete_query: str
) -> None:
    library = SearchLibrary(
        [
            replace(_asset(1), display_name="old recording"),
            replace(_asset(2), display_name="new recording"),
        ]
    )
    scheduler = DeferredScheduler()
    errors: list[ErrorReport] = []
    runner = UiJobRunner(scheduler, dispatcher, errors.append)
    viewmodel = MediaLibraryViewModel(cast("MediaLibrary", library), runner, StatusReporter())
    view = MediaLibraryView(viewmodel)
    qtbot.addWidget(view)
    view.show()
    viewmodel.set_filter(obsolete_query)
    viewmodel.set_filter("new recording")
    pending_state = viewmodel.state
    assert pending_state.loading

    scheduler.pending[1]()
    accepted_state = viewmodel.state
    assert [asset.id for asset in accepted_state.assets] == ["asset-2"]
    assert not accepted_state.loading
    scheduler.pending[0]()

    assert viewmodel.state.text == "new recording"
    assert [asset.id for asset in viewmodel.state.assets] == ["asset-2"]
    assert not viewmodel.state.error
    assert view._model.index(0).data() == "new recording"
    assert not view._error.isVisibleTo(view)
    assert view._import_button.isEnabled()
    assert errors == []
