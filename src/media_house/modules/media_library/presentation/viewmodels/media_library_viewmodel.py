"""Presentation state + intent handling for the Media Library page."""

from dataclasses import dataclass, replace
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from media_house.modules.media_library.application.contracts import (
    ImportResultDto,
    MediaAssetDto,
    MediaError,
    MediaLibrary,
    MediaQuery,
    MediaType,
    Page,
)
from media_house.presentation.qt.job_bridge import UiJobRunner
from media_house.presentation.qt.status import StatusReporter
from media_house.shared.errors import Err, Ok, Result
from media_house.shared.errors.handler import ErrorReport


@dataclass(frozen=True, slots=True)
class LibraryPageState:
    """The current query and its accepted result, independent of older background requests."""

    assets: tuple[MediaAssetDto, ...] = ()
    text: str = ""
    media_type: MediaType | None = None
    page: int = 1
    page_size: int = 50
    total: int = 0
    loading: bool = False
    error: str = ""

    @property
    def page_count(self) -> int:
        return max(1, (self.total + self.page_size - 1) // self.page_size)

    @property
    def filtered(self) -> bool:
        return bool(self.text) or self.media_type is not None


class MediaLibraryViewModel(QObject):
    assets_changed = Signal(object)  # Sequence[MediaAssetDto]
    state_changed = Signal(object)
    busy_changed = Signal(bool)
    error_changed = Signal(str)

    def __init__(
        self,
        library: MediaLibrary,
        jobs: UiJobRunner,
        status: StatusReporter,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._library = library
        self._jobs = jobs
        self._status = status
        self._pending = 0
        self._request = 0
        self._state = LibraryPageState()

    @property
    def state(self) -> LibraryPageState:
        return self._state

    def set_filter(self, text: str, media_type: MediaType | None = None) -> None:
        self._state = replace(self._state, text=text.strip(), media_type=media_type, page=1)
        self.refresh()

    def previous_page(self) -> None:
        if not self._state.loading and self._state.page > 1:
            self._state = replace(self._state, page=self._state.page - 1)
            self.refresh()

    def next_page(self) -> None:
        if not self._state.loading and self._state.page < self._state.page_count:
            self._state = replace(self._state, page=self._state.page + 1)
            self.refresh()

    def refresh(self) -> None:
        self._request += 1
        request = self._request
        state = self._state
        query = MediaQuery(
            text=state.text or None,
            media_types=frozenset({state.media_type})
            if state.media_type is not None
            else frozenset(),
            page=state.page,
            page_size=state.page_size,
        )
        self._state = replace(state, loading=True, error="")
        self.error_changed.emit("")
        self.state_changed.emit(self._state)
        self._begin()
        self._jobs.submit(
            "Load media assets",
            lambda _ctx: self._library.search(query),
            on_success=lambda page: self._on_page(request, page),
            on_error=lambda report: self._on_load_error(request, report.user_message),
            on_cancelled=lambda: self._on_load_error(
                request, "Loading was cancelled. Refresh the library to try again."
            ),
            on_finished=self._end,
        )

    def import_media(self, file_path: str) -> None:
        if not file_path:
            return
        self.error_changed.emit("")
        self._begin()
        self._jobs.submit(
            "Import media",
            lambda _ctx: self._library.import_file(Path(file_path)),
            on_success=self._on_imported,
            on_error=self._on_import_error,
            on_cancelled=lambda: self.error_changed.emit("Import cancelled. You can try again."),
            on_finished=self._end,
        )

    def _on_imported(self, result: Result[ImportResultDto, MediaError]) -> None:
        match result:
            case Ok(imported):
                self._status.show(
                    "Media imported successfully"
                    if imported.created
                    else "Media already in library"
                )
                self._state = replace(self._state, page=1)
                self.refresh()
            case Err(error):
                self.error_changed.emit(error.user_message)

    def _on_page(self, request: int, page: Page[MediaAssetDto]) -> None:
        if request != self._request:
            return
        last_page = max(1, (page.total + page.page_size - 1) // page.page_size)
        if page.page > last_page:
            self._state = replace(self._state, page=last_page)
            self.refresh()
            return
        self._state = replace(
            self._state,
            assets=tuple(page.items),
            page=page.page,
            page_size=page.page_size,
            total=page.total,
            loading=False,
            error="",
        )
        self.assets_changed.emit(self._state.assets)
        self.state_changed.emit(self._state)

    def _on_load_error(self, request: int, message: str) -> None:
        if request != self._request:
            return
        self._state = replace(self._state, loading=False, error=message)
        self.error_changed.emit(message)
        self.state_changed.emit(self._state)

    def _on_import_error(self, report: ErrorReport) -> None:
        self.error_changed.emit(report.user_message)

    # -- busy bookkeeping --------------------------------------------------- #
    def _begin(self) -> None:
        self._pending += 1
        if self._pending == 1:
            self.busy_changed.emit(True)

    def _end(self) -> None:
        self._pending = max(0, self._pending - 1)
        if self._pending == 0:
            self.busy_changed.emit(False)
