"""Pipeline overview state: the static, sourced module catalogue and live AI network status."""

from collections.abc import Callable
from typing import Protocol

from PySide6.QtCore import QObject, Signal

from media_house.modules.control_center.application.catalogue import (
    LAYERS,
    LayerEntry,
    ModuleEntry,
    all_modules,
    find_module,
)


class _AiHealthLike(Protocol):
    @property
    def provider(self) -> str: ...
    @property
    def model(self) -> str: ...
    @property
    def healthy(self) -> bool: ...


class _AiCapsLike(Protocol):
    @property
    def hardware_tier(self) -> object: ...
    @property
    def cuda_available(self) -> bool: ...
    @property
    def vram_free_bytes(self) -> int: ...
    @property
    def vram_total_bytes(self) -> int: ...
    @property
    def ram_free_bytes(self) -> int: ...
    @property
    def ram_total_bytes(self) -> int: ...


class AiStatusSnapshotLike(Protocol):
    @property
    def preset(self) -> object: ...
    @property
    def policy_mode(self) -> object: ...
    @property
    def device_caps(self) -> _AiCapsLike: ...
    @property
    def local_fallback_model(self) -> str | None: ...
    @property
    def local_fallback_via_server(self) -> bool: ...
    @property
    def provider_health(self) -> tuple[_AiHealthLike, ...]: ...
    @property
    def run_spend_usd(self) -> float: ...
    @property
    def daily_spend_usd(self) -> float: ...
    @property
    def per_run_budget_usd(self) -> float: ...
    @property
    def daily_budget_usd(self) -> float: ...
    @property
    def budget_downgraded(self) -> bool: ...
    @property
    def soft_warning_active(self) -> bool: ...
    @property
    def cache_hits(self) -> int: ...


class PipelineViewModel(QObject):
    module_selected = Signal(object)  # ModuleEntry | None
    ai_status_changed = Signal()

    def __init__(
        self,
        parent: QObject | None = None,
        *,
        ai_status: Callable[[], AiStatusSnapshotLike | None] | None = None,
    ) -> None:
        super().__init__(parent)
        self._selected: ModuleEntry | None = None
        self._ai_status_reader = ai_status
        self._cached_ai_status: AiStatusSnapshotLike | None = None
        self.refresh_ai_status()

    @property
    def layers(self) -> tuple[LayerEntry, ...]:
        return LAYERS

    @property
    def module_count(self) -> int:
        return len(all_modules())

    @property
    def selected(self) -> ModuleEntry | None:
        return self._selected

    def select(self, name: str | None) -> None:
        found = find_module(name) if name else None
        if found != self._selected:
            self._selected = found
            self.module_selected.emit(found)

    def refresh_ai_status(self) -> None:
        self._cached_ai_status = (
            self._ai_status_reader() if self._ai_status_reader is not None else None
        )
        self.ai_status_changed.emit()

    @property
    def ai_chip_level(self) -> str:
        s = self._cached_ai_status
        if s is None:
            return "neutral"
        if s.budget_downgraded:
            return "warn"
        if any(not p.healthy for p in s.provider_health):
            return "warn"
        return "ok"

    @property
    def ai_chip_text(self) -> str:
        s = self._cached_ai_status
        if s is None:
            return "AI network: standby"
        mode = f"{s.preset} / {s.policy_mode}"
        if s.budget_downgraded:
            return f"AI: {mode} (budget cap -> fallback)"
        if s.soft_warning_active:
            return f"AI: {mode} (near budget cap)"
        return f"AI: {mode}"

    @property
    def ai_summary(self) -> str:
        s = self._cached_ai_status
        if s is None:
            return "AI router status not attached in standalone view."
        caps = s.device_caps
        gib = 1024**3
        hw = f"Hardware: {caps.hardware_tier}"
        if caps.cuda_available and caps.vram_total_bytes > 0:
            vfree, vtot = caps.vram_free_bytes / gib, caps.vram_total_bytes / gib
            hw += f" ({vfree:.1f}/{vtot:.1f} GB VRAM free)"
        else:
            rfree, rtot = caps.ram_free_bytes / gib, caps.ram_total_bytes / gib
            hw += f" ({rfree:.1f}/{rtot:.1f} GB RAM free)"
        local_src = "loopback server" if s.local_fallback_via_server else "local transformers"
        fallback = (
            f"Fallback: {s.local_fallback_model} ({local_src})"
            if s.local_fallback_model
            else "Fallback: none downloaded"
        )
        healthy = sum(1 for p in s.provider_health if p.healthy)
        cooled = sum(1 for p in s.provider_health if not p.healthy)
        health = f"Providers: {healthy} healthy, {cooled} cooled-down"
        spend = (
            f"Spend: ${s.run_spend_usd:.3f}/${s.per_run_budget_usd:.2f} run | "
            f"${s.daily_spend_usd:.3f}/${s.daily_budget_usd:.2f} day | "
            f"{s.cache_hits} cache hits"
        )
        return f"{hw}  •  {fallback}  •  {health}  •  {spend}"
