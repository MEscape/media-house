"""An instruct language model from Hugging Face, run in this process (``LanguageModel`` adapter).

Local-first and offline: the model comes from a directory the user names, from this module's model
folder (``scripts/fetch_models.py`` puts it there) or from the Hugging Face snapshot cache
with ``local_files_only``. It is downloaded only by that explicit script, never by a run.

Decoding is greedy (``temperature == 0``), so the same prompt gives the same reply on the same
hardware. The reply is primed with an opening brace so the model continues a JSON object; the
checks in ``domain/refine.py`` decide what is kept. Weights load once and stay loaded; inference
is serialised. On a CUDA device the weights run in fp16, on the CPU in bfloat16 (slow).
"""

import ctypes
import importlib.metadata
import importlib.util
import os
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from media_house.core.infrastructure.models import local_model_path
from media_house.modules.content_intelligence.application.ports import EngineIdentity, LlmReply
from media_house.modules.content_intelligence.domain.config import LlmSettings
from media_house.modules.content_intelligence.domain.routing import classify_hardware_tier
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import ExternalSystemError, OperationCancelledError
from media_house.shared.logging import get_logger
from media_house.shared.types.ai import DeviceCapabilities, GpuPressureSnapshot

_log = get_logger(__name__)

_PRIME = "{"
#: Weights are loaded in 16 bit; activations and the key/value cache need headroom on top.
_HEADROOM_FACTOR = 1.25
_HEADROOM_BYTES = 1_000_000_000


def fits_in_memory(weight_bytes: int, free_bytes: int) -> bool:
    """Whether a model of ``weight_bytes`` can run in ``free_bytes`` of device memory.

    A model that does not fit would not fail: the driver would page it through system memory and
    generation would crawl at a fraction of a token per second. It is refused up front instead.
    """
    return weight_bytes * _HEADROOM_FACTOR + _HEADROOM_BYTES <= free_bytes


def _system_memory_bytes() -> tuple[int, int]:
    """Return ``(total_bytes, free_bytes)`` of host RAM using OS APIs."""
    if sys.platform == "win32":

        class _MemoryStatusEx(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        status = _MemoryStatusEx()
        status.dwLength = ctypes.sizeof(_MemoryStatusEx)
        kernel32 = getattr(ctypes, "windll", None)
        if kernel32 is not None and kernel32.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return int(status.ullTotalPhys), int(status.ullAvailPhys)
    else:
        meminfo = Path("/proc/meminfo")
        if meminfo.exists():
            values: dict[str, int] = {}
            for line in meminfo.read_text(encoding="utf-8", errors="replace").splitlines():
                if ":" in line:
                    k, rest = line.split(":", 1)
                    parts = rest.strip().split()
                    if parts and parts[0].isdigit():
                        values[k] = int(parts[0]) * 1024
            total = values.get("MemTotal", 0)
            avail = values.get("MemAvailable", values.get("MemFree", 0))
            if total > 0:
                return total, avail
    return 8 * 1024**3, 4 * 1024**3


def _disk_free_bytes(path: Path | None) -> int:
    target = path if path is not None and path.exists() else Path.cwd()
    if sys.platform == "win32":
        kernel32 = getattr(ctypes, "windll", None)
        if kernel32 is not None:
            free = ctypes.c_ulonglong(0)
            if kernel32.kernel32.GetDiskFreeSpaceExW(str(target), ctypes.byref(free), None, None):
                return int(free.value)
    elif hasattr(os, "statvfs"):
        st = os.statvfs(str(target))
        return int(st.f_frsize * st.f_bavail)
    return 0


def probe_device_capabilities(
    cache_dir: Path | None = None,
    *,
    pressure: GpuPressureSnapshot | None = None,
) -> DeviceCapabilities:
    """Inspect CUDA VRAM, compute capability, RAM, CPU cores, and disk cache headroom."""
    ram_total, ram_free = _system_memory_bytes()
    logical_cores = os.cpu_count() or 1
    physical_cores = max(1, logical_cores // 2) if logical_cores > 1 else 1
    disk_free = _disk_free_bytes(cache_dir)
    gpu_pressure = pressure or GpuPressureSnapshot()

    cuda_ok = False
    gpu_name: str | None = None
    vram_total = 0
    vram_free = 0
    compute_cap: tuple[int, int] | None = None

    if importlib.util.find_spec("torch") is not None:
        try:
            import torch

            if torch.cuda.is_available():
                cuda_ok = True
                free_b, total_b = torch.cuda.mem_get_info()
                vram_free = int(free_b)
                vram_total = int(total_b)
                props = torch.cuda.get_device_properties(0)
                gpu_name = str(props.name)
                compute_cap = (int(props.major), int(props.minor))
        except Exception:  # noqa: BLE001 - treat broken CUDA probe as CPU-only
            cuda_ok = False

    effective_free_vram = max(0, vram_free - gpu_pressure.reserved_vram_bytes) if cuda_ok else 0
    tier = classify_hardware_tier(
        cuda_available=cuda_ok,
        effective_free_vram_bytes=effective_free_vram,
        ram_total_bytes=ram_total,
    )
    return DeviceCapabilities(
        hardware_tier=tier,
        cuda_available=cuda_ok,
        gpu_name=gpu_name,
        vram_total_bytes=vram_total,
        vram_free_bytes=vram_free,
        compute_capability=compute_cap,
        ram_total_bytes=ram_total,
        ram_free_bytes=ram_free,
        cpu_physical_cores=physical_cores,
        cpu_logical_cores=logical_cores,
        cache_disk_free_bytes=disk_free,
        gpu_pressure=gpu_pressure,
    )


class SystemDeviceProfiler:
    """Implements :class:`DeviceCapabilitiesProvider` with short TTL caching."""

    def __init__(
        self,
        cache_dir: Path | None = None,
        pressure_provider: Callable[[], GpuPressureSnapshot] | None = None,
        *,
        ttl_seconds: float = 5.0,
    ) -> None:
        self._cache_dir = cache_dir
        self._pressure_provider = pressure_provider
        self._ttl_seconds = ttl_seconds
        self._lock = threading.Lock()
        self._cached: tuple[float, DeviceCapabilities] | None = None

    def set_pressure_provider(self, provider: Callable[[], GpuPressureSnapshot] | None) -> None:
        with self._lock:
            self._pressure_provider = provider
            self._cached = None

    def probe(self) -> DeviceCapabilities:
        now = time.monotonic()
        pressure = self._pressure_provider() if self._pressure_provider is not None else None
        with self._lock:
            if (
                self._cached is not None
                and now - self._cached[0] < self._ttl_seconds
                and (pressure is None or pressure == self._cached[1].gpu_pressure)
            ):
                return self._cached[1]
            caps = probe_device_capabilities(self._cache_dir, pressure=pressure)
            self._cached = (now, caps)
            return caps


class TransformersLanguageModel:
    def __init__(self, model_dir: Path | None = None) -> None:
        self._model_dir = model_dir
        self._lock = threading.Lock()
        self._loaded: tuple[str, Any, Any, str] | None = None  # (name, tokenizer, model, device)

    # --- port --------------------------------------------------------------------------------
    def identity(self, settings: LlmSettings) -> EngineIdentity:
        try:
            version = importlib.metadata.version("transformers")
        except importlib.metadata.PackageNotFoundError:
            version = "missing"
        return EngineIdentity("transformers-causal-lm", f"{version}/greedy-prime1", settings.model)

    def unavailable(self, settings: LlmSettings) -> str | None:
        if not settings.model:
            return "no language model is configured"
        for library in ("torch", "transformers"):
            if importlib.util.find_spec(library) is None:
                return f"the '{library}' library is not installed"
        try:
            self._resolve(settings.model)
        except ExternalSystemError as exc:
            return exc.user_message
        return None

    def complete(
        self,
        system: str,
        user: str,
        settings: LlmSettings,
        cancellation: CancellationToken,
    ) -> LlmReply:
        cancellation.raise_if_cancelled()
        deadline = time.monotonic() + settings.timeout_seconds
        while not self._lock.acquire(timeout=min(0.05, _remaining(deadline))):
            cancellation.raise_if_cancelled()
        try:
            cancellation.raise_if_cancelled()
            tokenizer, model, device = self._load(settings.model)
            cancellation.raise_if_cancelled()
            _remaining(deadline)
            return self._generate(
                tokenizer, model, device, system, user, settings, cancellation, deadline=deadline
            )
        finally:
            self._lock.release()

    # --- model location and loading ----------------------------------------------------------
    def _resolve(self, name: str) -> Path:
        found = local_model_path(name, self._model_dir)
        if found is None:
            raise ExternalSystemError(
                f"Language model {name!r} is not available locally",
                user_message=(
                    f"The language model '{name}' is not downloaded. Run "
                    "'python scripts/fetch_models.py' or point to a model folder."
                ),
            )
        return found

    def _load(self, name: str) -> tuple[Any, Any, str]:
        if self._loaded is not None and self._loaded[0] == name:
            return self._loaded[1], self._loaded[2], self._loaded[3]
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        path = self._resolve(name)
        device = "cuda" if torch.cuda.is_available() else "cpu"
        dtype = torch.float16 if device == "cuda" else torch.float32
        weights = sum(f.stat().st_size for f in path.glob("*.safetensors"))
        if device == "cuda":
            free = int(torch.cuda.mem_get_info()[0])
            if weights and not fits_in_memory(weights, free):
                raise ExternalSystemError(
                    f"Language model {name!r} needs ~{weights / 1e9:.1f} GB, only "
                    f"{free / 1e9:.1f} GB of GPU memory is free",
                    user_message=(
                        f"The language model '{name}' does not fit into the free GPU memory "
                        f"({free / 1e9:.1f} GB). Use a smaller model or free GPU memory."
                    ),
                )
        else:
            _, ram_free = _system_memory_bytes()
            if weights and not fits_in_memory(weights, ram_free):
                raise ExternalSystemError(
                    f"Language model {name!r} needs ~{weights / 1e9:.1f} GB, only "
                    f"{ram_free / 1e9:.1f} GB of system RAM is free",
                    user_message=(
                        f"The language model '{name}' does not fit into available system RAM "
                        f"({ram_free / 1e9:.1f} GB)."
                    ),
                )
            _log.warning("No GPU: the language model runs on the CPU and will be slow", model=name)
        try:
            tokenizer = AutoTokenizer.from_pretrained(str(path), local_files_only=True)
            model = AutoModelForCausalLM.from_pretrained(
                str(path), local_files_only=True, dtype=dtype
            ).eval()
            model.to(device)
        except Exception as exc:
            raise ExternalSystemError(
                f"Could not load language model {name!r}: {exc}",
                user_message="The language model could not be loaded (not enough memory?).",
            ) from exc
        self._loaded = (name, tokenizer, model, device)
        _log.info("Language model loaded", model=name, device=device)
        return tokenizer, model, device

    # --- inference ---------------------------------------------------------------------------
    def _generate(
        self,
        tokenizer: Any,
        model: Any,
        device: str,
        system: str,
        user: str,
        settings: LlmSettings,
        cancellation: CancellationToken,
        *,
        deadline: float,
    ) -> LlmReply:
        import torch
        from transformers import StoppingCriteria, StoppingCriteriaList

        class StopRequested(StoppingCriteria):
            def __call__(self, input_ids: Any, scores: Any, **kwargs: Any) -> Any:
                return torch.full(
                    (input_ids.shape[0],),
                    cancellation.is_cancelled or time.monotonic() >= deadline,
                    dtype=torch.bool,
                    device=input_ids.device,
                )

        text = tokenizer.apply_chat_template(
            [{"role": "system", "content": system}, {"role": "user", "content": user}],
            tokenize=False,
            add_generation_prompt=True,
        )
        encoded = tokenizer(text + _PRIME, return_tensors="pt", add_special_tokens=False)
        limit = int(getattr(model.config, "max_position_embeddings", 4096))
        prompt_tokens = int(encoded["input_ids"].shape[1])
        if prompt_tokens + settings.max_output_tokens > limit:
            raise ExternalSystemError(
                f"Prompt of {prompt_tokens} tokens exceeds the model context of {limit}",
                user_message="The text is too long for this language model.",
            )
        encoded = {k: v.to(device) for k, v in encoded.items() if k != "token_type_ids"}
        sampling = settings.temperature > 0
        if sampling:
            torch.manual_seed(settings.seed)
        try:
            with torch.inference_mode():
                output = model.generate(
                    **encoded,
                    max_new_tokens=settings.max_output_tokens,
                    max_time=_remaining(deadline),
                    do_sample=sampling,
                    temperature=settings.temperature if sampling else None,
                    top_p=None,
                    top_k=None,
                    stopping_criteria=StoppingCriteriaList([StopRequested()]),
                    pad_token_id=tokenizer.pad_token_id or tokenizer.eos_token_id,
                )
        except RuntimeError as exc:
            if device == "cuda":
                torch.cuda.empty_cache()
            raise ExternalSystemError(
                f"Language model inference failed: {exc}",
                user_message="The language model ran out of memory or failed.",
            ) from exc
        cancellation.raise_if_cancelled()
        _remaining(deadline)
        new_tokens = output[0, prompt_tokens:]
        reply = tokenizer.decode(new_tokens, skip_special_tokens=True)
        if cancellation.is_cancelled:
            raise OperationCancelledError("Operation was cancelled")
        return LlmReply(_PRIME + reply, prompt_tokens, int(new_tokens.shape[0]))


def _remaining(deadline: float) -> float:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise ExternalSystemError(
            "Language model request exceeded its time budget",
            user_message=(
                "Das lokale Sprachmodell braucht zu lange. Versuch es erneut oder nutze "
                "ein schnelleres Modell."
            ),
        )
    return remaining
