"""Presentation state + intents of the asset vault page (assets kept across projects)."""

from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from media_house.modules.media_library.application.contracts import (
    AddToVault,
    AssetVault,
    Hit,
    Recommendation,
    VaultEntry,
    VaultKind,
    VaultQuery,
)
from media_house.presentation.qt.job_bridge import UiJobRunner
from media_house.presentation.qt.status import StatusReporter
from media_house.shared.errors import Err, Ok, Result, ValidationError
from media_house.shared.errors.handler import ErrorReport

#: Recommendations at or above this score are ticked when they arrive.
TICK_AT = 0.55


@dataclass(frozen=True, slots=True)
class VaultPageState:
    hits: tuple[Hit, ...] = ()
    text: str = ""
    kind: VaultKind | None = None
    era: str = ""
    recommendations: tuple[Recommendation, ...] = ()
    ticked: frozenset[str] = frozenset()  # candidate paths
    folder: str = ""
    loading: bool = False
    error: str = ""


class AssetVaultViewModel(QObject):
    state_changed = Signal(object)
    busy_changed = Signal(bool)

    def __init__(
        self, vault: AssetVault, jobs: UiJobRunner, status: StatusReporter,
        parent: QObject | None = None,
    ) -> None:  # fmt: skip
        super().__init__(parent)
        self._vault = vault
        self._jobs = jobs
        self._status = status
        self._state = VaultPageState()
        self._pending = 0
        self._mutation_pending = False
        self._search_generation = 0
        self._recommendation_generation = 0

    @property
    def state(self) -> VaultPageState:
        return self._state

    @property
    def root(self) -> str:
        return str(self._vault.root)

    # --- browsing ---------------------------------------------------------------------------
    def set_filter(self, text: str, kind: VaultKind | None, era: str = "") -> None:
        self._state = replace(self._state, text=text.strip(), kind=kind, era=era)
        self.refresh()

    def refresh(self, *, preserve_error: bool = False) -> None:
        self._search_generation += 1
        generation = self._search_generation
        s = self._state
        query = VaultQuery(
            text=s.text, kinds=frozenset({s.kind}) if s.kind else frozenset(), era=s.era,
            limit=1000,
        )  # fmt: skip
        self._run(
            "Asset-Bibliothek laden",
            lambda: self._vault.search(query),
            self._on_hits,
            current=lambda: generation == self._search_generation,
            clear_error=not preserve_error,
        )

    def _on_hits(self, hits: list[Hit]) -> None:
        self._set(hits=tuple(hits))

    # --- adding -----------------------------------------------------------------------------
    def add_files(self, paths: list[str], kind: VaultKind, entity: str = "", era: str = "") -> None:
        commands = tuple(AddToVault(path=Path(p), kind=kind, entity=entity, era=era) for p in paths)

        def work() -> list[Result[VaultEntry, ValidationError]]:
            return [self._vault.add(command) for command in commands]

        self._run("In die Asset-Bibliothek aufnehmen", work, self._on_added, mutation=True)

    def _on_added(self, results: list[Result[VaultEntry, ValidationError]]) -> None:
        ok = [r.value for r in results if isinstance(r, Ok)]
        bad = [r.error.user_message for r in results if isinstance(r, Err)]
        self._status.show(
            f"{len(ok)} Datei(en) aufgenommen" + (f", {len(bad)} Fehler" if bad else "")
        )
        self._set(error="; ".join(bad))
        self.refresh(preserve_error=True)

    def set_licence(self, key: str, cleared: bool | None, licence: str = "") -> None:
        self._run(
            "Lizenz speichern",
            lambda: self._vault.update(key, commercial_use=cleared, licence=licence),
            self._on_licence_saved,
            mutation=True,
        )

    def _on_licence_saved(self, result: Result[VaultEntry, ValidationError]) -> None:
        if isinstance(result, Err):
            self._set(error=result.error.user_message)
            return
        self.refresh(preserve_error=True)

    def remove(self, key: str) -> None:
        self._run(
            "Eintrag entfernen",
            lambda: self._vault.remove(key),
            lambda _r: self.refresh(preserve_error=True),
            mutation=True,
        )

    # --- recommendations --------------------------------------------------------------------
    def check_folder(self, folder: str, script: str = "") -> None:
        self._recommendation_generation += 1
        generation = self._recommendation_generation

        def work() -> list[Recommendation]:
            text = Path(script).read_text(encoding="utf-8") if script else ""
            return self._vault.recommend(Path(folder), text=text)

        self._set(folder=folder)
        self._run(
            "Projektordner prüfen",
            work,
            self._on_recommended,
            current=lambda: generation == self._recommendation_generation,
        )

    def _on_recommended(self, recs: list[Recommendation]) -> None:
        shown = tuple(r for r in recs if r.status != "duplicate")
        ticked = frozenset(
            r.candidate.path for r in shown
            if r.score >= TICK_AT and r.status in {"new", "new_version"}
        )  # fmt: skip
        self._set(recommendations=shown, ticked=ticked)

    def tick(self, path: str, on: bool) -> None:
        t = set(self._state.ticked)
        (t.add if on else t.discard)(path)
        self._set(ticked=frozenset(t))

    def accept_ticked(self) -> None:
        picks = tuple(
            r for r in self._state.recommendations if r.candidate.path in self._state.ticked
        )
        if not picks:
            return
        self._run(
            "Empfehlungen übernehmen",
            lambda: self._vault.accept(picks),
            self._on_accepted,
            mutation=True,
        )

    def _on_accepted(self, kept: list[VaultEntry]) -> None:
        self._status.show(f"{len(kept)} Asset(s) dauerhaft gespeichert")
        done = {e.source for e in kept}
        self._set(
            recommendations=tuple(
                r for r in self._state.recommendations if r.candidate.path not in done
            ),
            ticked=self._state.ticked - done,
        )  # fmt: skip
        self.refresh(preserve_error=True)

    # --- plumbing ---------------------------------------------------------------------------
    def _set(self, **changes: object) -> None:
        self._state = replace(self._state, **changes)  # type: ignore[arg-type]
        self.state_changed.emit(self._state)

    def _run[T](
        self,
        name: str,
        work: Callable[[], T],
        done: Callable[[T], None],
        *,
        current: Callable[[], bool] | None = None,
        clear_error: bool = True,
        mutation: bool = False,
    ) -> None:
        if mutation and self._mutation_pending:
            return
        if mutation:
            self._mutation_pending = True
        self._pending += 1
        if self._pending == 1:
            self.busy_changed.emit(True)
        self._set(loading=True, error="" if clear_error else self._state.error)

        def success(value: T) -> None:
            if current is None or current():
                done(value)

        def failed(report: ErrorReport) -> None:
            if current is None or current():
                self._on_error(report)

        def cancelled() -> None:
            if current is None or current():
                self._set(
                    error=f"Abgebrochen: {name}. Bereits gespeicherte Assets bleiben erhalten."
                )

        def finished() -> None:
            if mutation:
                self._mutation_pending = False
            self._end()

        self._jobs.submit(
            name,
            lambda _ctx: work(),
            on_success=success,
            on_error=failed,
            on_cancelled=cancelled,
            on_finished=finished,
        )

    def _on_error(self, report: ErrorReport) -> None:
        self._set(error=report.user_message)

    def _end(self) -> None:
        self._pending = max(0, self._pending - 1)
        if self._pending == 0:
            self.busy_changed.emit(False)
            self._set(loading=False)
