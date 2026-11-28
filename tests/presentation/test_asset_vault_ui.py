"""The asset vault page: kept assets listed and filtered, recommendations ticked and kept."""

import os
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import cast

import pytest
from PIL import Image
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication, QPushButton
from pytestqt.qtbot import QtBot

from media_house.modules.media_library.application.contracts import (
    AddToVault,
    AssetVault,
    Hit,
    VaultKind,
    VaultQuery,
)
from media_house.modules.media_library.application.dto import MediaAssetDto
from media_house.modules.media_library.infrastructure.vault_store import (
    FileCandidateReader,
    JsonVaultStore,
)
from media_house.modules.media_library.presentation.viewmodels.asset_vault_viewmodel import (
    AssetVaultViewModel,
)
from media_house.modules.media_library.presentation.views.asset_vault_view import AssetVaultView
from media_house.presentation.qt.dispatcher import UiDispatcher
from media_house.presentation.qt.job_bridge import UiJobRunner
from media_house.presentation.qt.status import StatusReporter
from media_house.presentation.styling.theme import ThemeManager
from media_house.shared.concurrency import (
    CancellationToken,
    JobCallbacks,
    JobContext,
    JobHandle,
    JobOutcome,
    JobState,
)
from media_house.shared.configuration import Theme
from media_house.shared.errors import OperationCancelledError, ValidationError
from media_house.shared.errors.handler import ErrorHandler, ErrorReport
from tests.support.fakes import ImmediateJobScheduler

pytestmark = pytest.mark.presentation


class _Library:
    """Only what the vault calls: nothing is found, imports are refused (no home needed)."""

    def import_file(self, path: Path, **_: object) -> object:
        return _Refused()

    def find_by_checksum(self, checksum: str) -> MediaAssetDto | None:
        return None

    def add_tags(self, asset_id: str, tags: object) -> object:
        return _Refused()

    def update_metadata(self, asset_id: str, patch: object) -> object:
        return _Refused()


class _Refused:
    pass


def _project(root: Path) -> Path:
    (root / "03_pck").mkdir(parents=True)
    (root / "06_gfx").mkdir()
    (root / "01_cam").mkdir()
    Image.new("RGB", (1200, 1200), "white").save(root / "03_pck" / "golden-phoenix.png")
    Image.new("RGBA", (1200, 400), (0, 0, 0, 0)).save(root / "06_gfx" / "ALDI-Sued-Logo.png")
    (root / "01_cam" / "GX01.MP4").write_bytes(b"not a video")
    return root


def test_the_page_lists_kept_assets_and_keeps_ticked_recommendations(
    qtbot: QtBot, dispatcher: UiDispatcher, tmp_path: Path
) -> None:
    vault = AssetVault(JsonVaultStore(tmp_path / "vault"), _Library(), FileCandidateReader())  # type: ignore[arg-type]
    runner = UiJobRunner(ImmediateJobScheduler(), dispatcher, lambda _r: None)
    vm = AssetVaultViewModel(vault, runner, StatusReporter())
    view = AssetVaultView(vm)
    qtbot.addWidget(view)
    view.resize(1400, 800)

    vm.check_folder(str(_project(tmp_path / "proj")))
    names = [Path(r.candidate.path).name for r in vm.state.recommendations]
    assert "golden-phoenix.png" in names and "GX01.MP4" not in names  # presenter footage never
    assert vm.state.ticked  # strong ones arrive ticked

    vm.accept_ticked()
    kept = {e.entity for e in vault.entries()}
    assert "Golden Phoenix" in kept
    assert {h.entry.kind for h in vm.state.hits} >= {VaultKind.PACKSHOT}
    assert view._table.rowCount() == len(vm.state.hits)

    vm.set_filter("golden", None)
    assert [h.entry.entity for h in vm.state.hits] == ["Golden Phoenix"]
    if shot := os.environ.get("MH_UI_SHOT"):
        vm.set_filter("", None)
        vm.check_folder(str(tmp_path / "proj"))
        view._recs.setCurrentCell(0, 2)
        qtbot.wait(50)
        view.grab().save(shot)
    assert view._accept.isEnabled() is bool(vm.state.ticked)


@pytest.mark.parametrize("theme", [Theme.LIGHT, Theme.DARK])
def test_compact_vault_keeps_primary_actions_readable(
    qtbot: QtBot, qapp: QApplication, dispatcher: UiDispatcher, tmp_path: Path, theme: Theme
) -> None:
    # The Windows offscreen platform may start without its system font database.
    if os.name == "nt" and not QFontDatabase.families():
        fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        for filename in ("segoeui.ttf", "seguisb.ttf", "segoeuib.ttf"):
            QFontDatabase.addApplicationFont(str(fonts / filename))
    manager = ThemeManager(qapp, theme)
    vault = AssetVault(JsonVaultStore(tmp_path / "vault"), _Library(), FileCandidateReader())  # type: ignore[arg-type]
    runner = UiJobRunner(ImmediateJobScheduler(), dispatcher, lambda _r: None)
    view = AssetVaultView(AssetVaultViewModel(vault, runner, StatusReporter()))
    qtbot.addWidget(view)
    view.resize(730, 460)
    view.show()
    qtbot.waitExposed(view)

    for index in range(view._tabs.count()):
        view._tabs.setCurrentIndex(index)
        QApplication.processEvents()
        assert (view.width(), view.height()) == (730, 460)
        for button in view.findChildren(QPushButton):
            if button.isVisibleTo(view):
                assert button.width() >= button.minimumSizeHint().width(), button.text()
                assert button.height() >= button.minimumSizeHint().height(), button.text()
                parent = button.parentWidget()
                assert parent is not None
                assert parent.rect().contains(button.geometry()), button.text()
    assert manager.theme is theme


def test_vault_actions_follow_selection_and_busy_state(
    qtbot: QtBot, dispatcher: UiDispatcher, tmp_path: Path
) -> None:
    vault = AssetVault(JsonVaultStore(tmp_path / "vault"), _Library(), FileCandidateReader())  # type: ignore[arg-type]
    runner = UiJobRunner(ImmediateJobScheduler(), dispatcher, lambda _r: None)
    vm = AssetVaultViewModel(vault, runner, StatusReporter())
    view = AssetVaultView(vm)
    qtbot.addWidget(view)
    assert all(not button.isEnabled() for button in view._selection_actions)
    assert not view._accept.isEnabled()
    assert "noch leer" in view._library_hint.text()

    vm.check_folder(str(_project(tmp_path / "proj")))
    view._recs.setCurrentCell(0, 2)
    original_explanation = view._why.toPlainText()
    first = vm.state.recommendations[0].candidate.path
    vm.tick(first, first not in vm.state.ticked)
    assert view._why.toPlainText() == original_explanation
    vm.tick(first, True)
    vm.accept_ticked()
    view._table.setCurrentCell(0, 0)
    assert all(button.isEnabled() for button in view._selection_actions)
    selected = view._selected_key()

    view._render(replace(vm.state, loading=True))
    assert view._selected_key() == selected
    assert all(not button.isEnabled() for button in view._selection_actions)
    assert not view._add_button.isEnabled()
    assert not view._check_button.isEnabled()
    assert not view._accept.isEnabled()
    view._render(vm.state)
    assert view._selected_key() == selected
    assert all(button.isEnabled() for button in view._selection_actions)


class _QueuedScheduler:
    """Release actual job callbacks in a chosen order, including failure and cancellation."""

    def __init__(self) -> None:
        self.pending: list[Callable[[], None]] = []
        self.handles: list[JobHandle[object]] = []
        self._errors = ErrorHandler()

    def submit[T](
        self,
        name: str,
        work: Callable[[JobContext], T],
        *,
        callbacks: JobCallbacks[T] | None = None,
    ) -> JobHandle[T]:
        handle: JobHandle[T] = JobHandle(str(len(self.handles)), name, CancellationToken())
        self.handles.append(cast("JobHandle[object]", handle))

        def finish() -> None:
            handle.mark_running()
            try:
                handle.cancellation.raise_if_cancelled()
                outcome: JobOutcome[T] = JobOutcome(
                    JobState.SUCCEEDED, value=work(JobContext.detached())
                )
            except OperationCancelledError:
                outcome = JobOutcome(JobState.CANCELLED)
            except Exception as exc:  # noqa: BLE001 - actual scheduler exception boundary
                outcome = JobOutcome(JobState.FAILED, error=self._errors.handle(exc))
            handle.complete(outcome)
            if callbacks and callbacks.on_finished:
                callbacks.on_finished(handle, outcome)

        self.pending.append(finish)
        return handle

    def shutdown(self, *, timeout: float) -> None:
        return None


def test_partial_import_failure_remains_visible_after_automatic_refresh(
    dispatcher: UiDispatcher, tmp_path: Path
) -> None:
    folder = _project(tmp_path / "project")
    vault = AssetVault(JsonVaultStore(tmp_path / "vault"), _Library(), FileCandidateReader())  # type: ignore[arg-type]
    vm = AssetVaultViewModel(
        vault, UiJobRunner(ImmediateJobScheduler(), dispatcher, lambda _r: None), StatusReporter()
    )
    vm.add_files(
        [str(folder / "03_pck" / "golden-phoenix.png"), str(folder / "missing.png")],
        VaultKind.PACKSHOT,
    )
    assert not vm.state.loading
    assert len(vm.state.hits) == 1
    assert "Datei fehlt" in vm.state.error


class _FailingSearchVault(AssetVault):
    def search(self, query: VaultQuery) -> list[Hit]:
        if query.text == "old failure":
            raise ValidationError("obsolete search", user_message="Obsolete search failed.")
        return super().search(query)


@pytest.mark.parametrize("obsolete_query", ["golden", "old failure"])
def test_obsolete_vault_success_or_error_cannot_replace_latest_filter(
    dispatcher: UiDispatcher, tmp_path: Path, obsolete_query: str
) -> None:
    folder = _project(tmp_path / "project")
    vault = _FailingSearchVault(
        JsonVaultStore(tmp_path / "vault"),
        _Library(),
        FileCandidateReader(),  # type: ignore[arg-type]
    )
    vault.add(AddToVault(folder / "03_pck" / "golden-phoenix.png", VaultKind.PACKSHOT))
    vault.add(AddToVault(folder / "06_gfx" / "ALDI-Sued-Logo.png", VaultKind.LOGO))
    scheduler = _QueuedScheduler()
    errors: list[ErrorReport] = []
    vm = AssetVaultViewModel(
        vault, UiJobRunner(scheduler, dispatcher, errors.append), StatusReporter()
    )
    vm.set_filter(obsolete_query, VaultKind.PACKSHOT)
    vm.set_filter("", VaultKind.LOGO)
    scheduler.pending.pop(1)()
    assert {hit.entry.kind for hit in vm.state.hits} == {VaultKind.LOGO}
    scheduler.pending.pop(0)()
    assert {hit.entry.kind for hit in vm.state.hits} == {VaultKind.LOGO}
    assert vm.state.kind is VaultKind.LOGO
    assert not vm.state.error
    assert not vm.state.loading
    assert not errors


def test_cancelled_vault_mutation_unlocks_retry_and_does_not_duplicate_writes(
    dispatcher: UiDispatcher, tmp_path: Path
) -> None:
    folder = _project(tmp_path / "project")
    vault = AssetVault(JsonVaultStore(tmp_path / "vault"), _Library(), FileCandidateReader())  # type: ignore[arg-type]
    scheduler = _QueuedScheduler()
    vm = AssetVaultViewModel(
        vault, UiJobRunner(scheduler, dispatcher, lambda _r: None), StatusReporter()
    )
    paths = [str(folder / "03_pck" / "golden-phoenix.png")]
    vm.add_files(paths, VaultKind.PACKSHOT)
    vm.add_files(paths, VaultKind.PACKSHOT)
    vm.remove("some-entry")
    assert len(scheduler.pending) == 1
    scheduler.handles[0].cancel()
    scheduler.pending.pop(0)()
    assert "Abgebrochen" in vm.state.error
    assert not vm.state.loading
    assert not vault.entries()

    vm.add_files(paths, VaultKind.PACKSHOT)
    paths.append(str(folder / "not-submitted.png"))
    vm.refresh()
    assert len(scheduler.pending) == 2  # Reads remain available during a mutation.
    while scheduler.pending:
        scheduler.pending.pop(0)()
    assert len(vault.entries()) == 1
    assert len(vm.state.hits) == 1
    assert not vm.state.error
    assert not vm.state.loading


def test_acceptance_uses_submitted_selection_and_preserves_later_ticks(
    dispatcher: UiDispatcher, tmp_path: Path
) -> None:
    folder = _project(tmp_path / "project")
    vault = AssetVault(JsonVaultStore(tmp_path / "vault"), _Library(), FileCandidateReader())  # type: ignore[arg-type]
    scheduler = _QueuedScheduler()
    vm = AssetVaultViewModel(
        vault, UiJobRunner(scheduler, dispatcher, lambda _r: None), StatusReporter()
    )
    vm.check_folder(str(folder))
    scheduler.pending.pop(0)()
    first, second = vm.state.recommendations[:2]
    for recommendation in vm.state.recommendations:
        vm.tick(recommendation.candidate.path, recommendation is first)
    vm.accept_ticked()
    vm.tick(first.candidate.path, False)
    vm.tick(second.candidate.path, True)
    vm.accept_ticked()
    assert len(scheduler.pending) == 1
    while scheduler.pending:
        scheduler.pending.pop(0)()
    assert {entry.source for entry in vault.entries()} == {first.candidate.path}
    assert second.candidate.path in vm.state.ticked
    assert not vm.state.loading


def test_license_failure_is_visible_instead_of_refreshed_away(
    dispatcher: UiDispatcher, tmp_path: Path
) -> None:
    vault = AssetVault(JsonVaultStore(tmp_path / "vault"), _Library(), FileCandidateReader())  # type: ignore[arg-type]
    vm = AssetVaultViewModel(
        vault, UiJobRunner(ImmediateJobScheduler(), dispatcher, lambda _r: None), StatusReporter()
    )
    vm.set_licence("missing-entry", True)
    assert "Eintrag fehlt" in vm.state.error
    assert not vm.state.loading
