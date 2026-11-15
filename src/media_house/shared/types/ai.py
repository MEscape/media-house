"""Shared value objects describing AI execution policies and host device capabilities."""

from dataclasses import dataclass
from enum import StrEnum


class AiPreset(StrEnum):
    """High-level cost/quality routing policy for remote and local models."""

    QUALITY = "quality"
    BALANCED = "balanced"
    FREE_ONLY = "free_only"
    LOCAL_ONLY = "local_only"


class AiPolicyMode(StrEnum):
    """Activation policy controlling cloud/local vs. offline vs. deterministic operation."""

    AUTO = "auto"
    OFFLINE = "offline"
    DETERMINISTIC = "deterministic"


class HardwareTier(StrEnum):
    """Discrete compute tier used for device-matched local model selection."""

    GPU_HIGH = "gpu_high"
    GPU_MID = "gpu_mid"
    GPU_LOW = "gpu_low"
    CPU_RICH = "cpu_rich"
    CPU_MINIMAL = "cpu_minimal"


@dataclass(frozen=True, slots=True)
class GpuPressureSnapshot:
    """Concurrent GPU pressure reported by active pipeline stages (e.g. WhisperX, CLIP, NVENC)."""

    active_gpu_tasks: int = 0
    reserved_vram_bytes: int = 0


@dataclass(frozen=True, slots=True)
class DeviceCapabilities:
    """Host compute capabilities collected by infrastructure probes for local tier matching."""

    hardware_tier: HardwareTier
    cuda_available: bool = False
    gpu_name: str | None = None
    vram_total_bytes: int = 0
    vram_free_bytes: int = 0
    compute_capability: tuple[int, int] | None = None
    ram_total_bytes: int = 0
    ram_free_bytes: int = 0
    cpu_physical_cores: int = 1
    cpu_logical_cores: int = 1
    cache_disk_free_bytes: int = 0
    gpu_pressure: GpuPressureSnapshot = GpuPressureSnapshot()

    @property
    def effective_free_vram_bytes(self) -> int:
        """Free CUDA VRAM after accounting for reserved co-tenancy headroom."""
        if not self.cuda_available:
            return 0
        return max(0, self.vram_free_bytes - self.gpu_pressure.reserved_vram_bytes)
