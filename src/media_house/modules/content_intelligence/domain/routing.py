"""Task-tiered model routing, cost specs, and hardware-matched local fallback selection."""

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Final

from media_house.modules.content_intelligence.domain.config import (
    LLM_PROVIDERS,
    REMOTE_MAX_OUTPUT_TOKENS,
    REMOTE_TIMEOUT_SECONDS,
    LlmSettings,
)
from media_house.shared.types.ai import (
    AiPolicyMode,
    AiPreset,
    DeviceCapabilities,
    HardwareTier,
)

_GIB = 1024**3


class TaskProfile(StrEnum):
    """Workload shape guiding model selection, timeout, and budget allocation."""

    FAST_STRUCTURED = "fast_structured"
    REASONING_EDITORIAL = "reasoning_editorial"
    CREATIVE_LONGFORM = "creative_longform"
    VISION_MULTIMODAL = "vision_multimodal"


class RemotePolicy(StrEnum):
    """Where one request may go, decided by the project (not by the route table).

    ``local_only``: no hosted route at all, failover included. ``zero_retention``: hosted only
    through OpenRouter providers with zero data retention that do not train on prompts.
    """

    ALLOWED = "allowed"
    ZERO_RETENTION = "zero_retention"
    LOCAL_ONLY = "local_only"


class RouteTier(StrEnum):
    """Cost and deployment class of a route candidate."""

    PAID = "paid"
    FREE = "free"
    LOCAL = "local"


@dataclass(frozen=True, slots=True)
class ProviderCostSpec:
    """Estimated pricing and capability envelope for one model."""

    input_per_million_usd: float = 0.0
    output_per_million_usd: float = 0.0
    max_context_tokens: int = 32_768
    max_output_tokens: int = 8_192
    supports_json_mode: bool = True
    supports_vision: bool = False
    is_free: bool = True
    weight_bytes: int = 0
    min_ram_bytes: int = 0


@dataclass(frozen=True, slots=True)
class LoopbackModelInfo:
    """Model advertised by an active local loopback server (Ollama or llama.cpp)."""

    endpoint: str
    model: str
    size_bytes: int | None = None
    parameter_size: str | None = None


@dataclass(frozen=True, slots=True)
class RouteCandidate:
    """One concrete endpoint + model entry evaluated by the router."""

    provider: str
    model: str
    tier: RouteTier
    settings: LlmSettings
    cost_spec: ProviderCostSpec
    device_hint: str = "remote"


#: Catalog of known remote and local models with pricing estimates (USD / 1M tokens).
MODEL_CATALOG: Final[dict[tuple[str, str], ProviderCostSpec]] = {
    # Gemini
    ("gemini", "gemini-2.5-flash"): ProviderCostSpec(
        0.15, 0.60, 1_000_000, 16_000, True, True, False
    ),
    ("gemini", "gemini-2.5-flash-lite"): ProviderCostSpec(
        0.075, 0.30, 1_000_000, 16_000, True, True, True
    ),
    ("gemini", "gemini-3.5-flash-lite"): ProviderCostSpec(
        0.0, 0.0, 1_000_000, 16_000, True, True, True
    ),
    # Free-tier flash models seen on a real key (2026-11-15). 20 requests per model per day, and
    # 503 "high demand" spikes: use them with failover, never as the only route.
    ("gemini", "gemini-3.8-flash"): ProviderCostSpec(0.0, 0.0, 1_000_000, 16_000, True, True, True),
    ("gemini", "gemini-3.7-flash"): ProviderCostSpec(0.0, 0.0, 1_000_000, 16_000, True, True, True),
    ("gemini", "gemini-3.6-flash"): ProviderCostSpec(0.0, 0.0, 1_000_000, 16_000, True, True, True),
    ("gemini", "gemini-3.5-flash"): ProviderCostSpec(0.0, 0.0, 1_000_000, 16_000, True, True, True),
    ("gemini", "gemini-3-flash-preview"): ProviderCostSpec(
        0.0, 0.0, 1_000_000, 16_000, True, True, True
    ),
    ("gemini", "gemini-2.5-pro"): ProviderCostSpec(
        1.25, 5.00, 1_000_000, 16_000, True, True, False
    ),
    # Groq (generous free rate limits)
    ("groq", "openai/gpt-oss-120b"): ProviderCostSpec(0.0, 0.0, 128_000, 16_000, True, False, True),
    ("groq", "llama-3.3-70b-versatile"): ProviderCostSpec(
        0.0, 0.0, 128_000, 16_000, True, False, True
    ),
    # Groq's free plan rejects large requests (413 above roughly 6-8k tokens): short prompts only.
    ("groq", "qwen/qwen3.8-27b"): ProviderCostSpec(0.0, 0.0, 131_072, 16_000, True, False, True),
    ("openrouter", "google/gemma-4-31b-it:free"): ProviderCostSpec(
        0.0, 0.0, 262_144, 16_000, True, True, True
    ),
    ("groq", "llama-3.1-8b-instant"): ProviderCostSpec(0.0, 0.0, 128_000, 8_192, True, False, True),
    # Cerebras (fast free inference)
    ("cerebras", "gpt-oss-120b"): ProviderCostSpec(0.0, 0.0, 128_000, 16_000, True, False, True),
    ("cerebras", "llama3.1-8b"): ProviderCostSpec(0.0, 0.0, 64_000, 8_192, True, False, True),
    # OpenRouter paid routes measured 2026-11-17 (docs/model-selection, list prices that day).
    ("openrouter", "anthropic/claude-haiku-5.5"): ProviderCostSpec(
        0.10, 0.50, 1_000_000, 16_000, True, True, False
    ),
    ("openrouter", "anthropic/claude-sonnet-5.5"): ProviderCostSpec(
        2.00, 10.00, 1_000_000, 16_000, True, True, False
    ),
    ("openrouter", "openai/gpt-6-luna"): ProviderCostSpec(
        0.10, 0.50, 1_050_000, 16_000, True, True, False
    ),
    ("openrouter", "~deepseek/deepseek-flash-latest"): ProviderCostSpec(
        0.036, 0.50, 1_048_576, 16_000, True, True, False
    ),
    # Older OpenRouter entries, kept so recorded runs and explicit overrides still price.
    ("openrouter", "google/gemini-2.5-flash"): ProviderCostSpec(
        0.15, 0.60, 1_000_000, 16_000, True, True, False
    ),
    ("openrouter", "anthropic/claude-3.5-haiku"): ProviderCostSpec(
        0.80, 4.00, 200_000, 8_192, True, True, False
    ),
    ("openrouter", "qwen/qwen-2.5-72b-instruct"): ProviderCostSpec(
        0.20, 0.60, 128_000, 16_000, True, False, False
    ),
    ("openrouter", "nvidia/nemotron-3-ultra-550b-a55b:free"): ProviderCostSpec(
        0.0, 0.0, 128_000, 16_000, True, False, True
    ),
    ("openrouter", "openrouter/free"): ProviderCostSpec(
        0.0, 0.0, 128_000, 16_000, True, False, True
    ),
    ("openrouter", "qwen/qwen2.5-vl-32b-instruct:free"): ProviderCostSpec(
        0.0, 0.0, 64_000, 8_192, True, True, True
    ),
    # Ollama GGUF Q4_K_M approximate footprints
    ("ollama", "qwen2.5:32b-instruct"): ProviderCostSpec(
        0.0, 0.0, 32_768, 4_096, True, False, True, weight_bytes=19 * _GIB, min_ram_bytes=24 * _GIB
    ),
    ("ollama", "qwen2.5:14b-instruct"): ProviderCostSpec(
        0.0, 0.0, 32_768, 4_096, True, False, True, weight_bytes=9 * _GIB, min_ram_bytes=16 * _GIB
    ),
    ("ollama", "qwen2.5:7b-instruct"): ProviderCostSpec(
        0.0, 0.0, 32_768, 4_096, True, False, True, weight_bytes=5 * _GIB, min_ram_bytes=10 * _GIB
    ),
    ("ollama", "llama3.1:8b"): ProviderCostSpec(
        0.0, 0.0, 32_768, 4_096, True, False, True, weight_bytes=5 * _GIB, min_ram_bytes=10 * _GIB
    ),
    ("ollama", "qwen2.5:3b-instruct"): ProviderCostSpec(
        0.0, 0.0, 32_768, 4_096, True, False, True, weight_bytes=2 * _GIB, min_ram_bytes=6 * _GIB
    ),
    ("ollama", "qwen2.5:1.5b-instruct"): ProviderCostSpec(
        0.0, 0.0, 32_768, 2_048, True, False, True, weight_bytes=1 * _GIB, min_ram_bytes=4 * _GIB
    ),
    # Local HuggingFace Transformers checkpoints (bf16/fp16/fp32 footprints)
    ("transformers", "Qwen/Qwen2.5-14B-Instruct"): ProviderCostSpec(
        0.0, 0.0, 32_768, 2_048, True, False, True, weight_bytes=28 * _GIB, min_ram_bytes=32 * _GIB
    ),
    ("transformers", "Qwen/Qwen2.5-7B-Instruct"): ProviderCostSpec(
        0.0, 0.0, 32_768, 2_048, True, False, True, weight_bytes=14 * _GIB, min_ram_bytes=16 * _GIB
    ),
    ("transformers", "Qwen/Qwen2.5-3B-Instruct"): ProviderCostSpec(
        0.0, 0.0, 32_768, 2_048, True, False, True, weight_bytes=6 * _GIB, min_ram_bytes=10 * _GIB
    ),
    ("transformers", "Qwen/Qwen2.5-1.5B-Instruct"): ProviderCostSpec(
        0.0, 0.0, 32_768, 1_500, True, False, True, weight_bytes=3 * _GIB, min_ram_bytes=6 * _GIB
    ),
    ("transformers", "Qwen/Qwen2.5-0.5B-Instruct"): ProviderCostSpec(
        0.0, 0.0, 32_768, 1_024, True, False, True, weight_bytes=1 * _GIB, min_ram_bytes=3 * _GIB
    ),
}

_HAIKU: Final = ("openrouter", "anthropic/claude-haiku-5.5")
_SONNET: Final = ("openrouter", "anthropic/claude-sonnet-5.5")
_LUNA: Final = ("openrouter", "openai/gpt-6-luna")
_DEEPSEEK: Final = ("openrouter", "~deepseek/deepseek-flash-latest")
_NEMOTRON: Final = ("openrouter", "nvidia/nemotron-3-ultra-550b-a55b:free")
_FLASH_LITE: Final = ("gemini", "gemini-3.5-flash-lite")
_VISION_FREE: Final = (
    # Vision-capable free flash models seen on the key (2026-11-15/17; gemini-2.5-flash and the
    # qwen free route answer 404 now). 20 requests per model per day: spread over several.
    ("gemini", "gemini-3.8-flash"),
    ("gemini", "gemini-3.7-flash"),
    ("gemini", "gemini-3.6-flash"),
    ("gemini", "gemini-3.5-flash"),
    ("gemini", "gemini-3-flash-preview"),
    ("openrouter", "google/gemma-4-31b-it:free"),
    ("gemini", "gemini-3.5-flash-lite"),
)

#: Ordered paid/free routes per (preset, task_profile). Local fallback is appended dynamically.
#: Measured 2026-11-17 on ALDI data (docs/model-selection/MODEL_BENCHMARK_RESULTS.md):
#: checks/structured (40 hard fact-check sentences): Haiku 5.5 0.975, DeepSeek Flash 0.95-0.975,
#: Nemotron free 0.975, Groq gpt-oss 0.90, Gemini 3.5 Flash-Lite 0.85.
#: Scripts (unsupported sentences per 100, n=1): GPT-6 Luna 11, Sonnet 5.5 14, Haiku 5.5 15-19,
#: Gemini 3.8 Flash 34, Nemotron free 38; DeepSeek Flash leaks its reasoning into long answers,
#: so it never writes scripts.
_REMOTE_MATRICES: Final[dict[tuple[AiPreset, TaskProfile], tuple[tuple[str, str], ...]]] = {
    # --- BALANCED (cents per run) ---
    (AiPreset.BALANCED, TaskProfile.FAST_STRUCTURED): (
        _HAIKU,
        _DEEPSEEK,
        _NEMOTRON,
        _FLASH_LITE,
        ("groq", "openai/gpt-oss-120b"),
        ("groq", "llama-3.1-8b-instant"),
        ("cerebras", "llama3.1-8b"),
        ("openrouter", "openrouter/free"),
    ),
    (AiPreset.BALANCED, TaskProfile.REASONING_EDITORIAL): (
        _HAIKU,
        _DEEPSEEK,
        _NEMOTRON,
        _FLASH_LITE,
        ("groq", "openai/gpt-oss-120b"),
        ("cerebras", "gpt-oss-120b"),
    ),
    (AiPreset.BALANCED, TaskProfile.CREATIVE_LONGFORM): (
        _LUNA,
        _HAIKU,
        _NEMOTRON,
        ("gemini", "gemini-3.8-flash"),
        ("gemini", "gemini-3.7-flash"),
        _FLASH_LITE,
        ("openrouter", "openrouter/free"),
    ),
    (AiPreset.BALANCED, TaskProfile.VISION_MULTIMODAL): _VISION_FREE,
    # --- QUALITY ---
    (AiPreset.QUALITY, TaskProfile.FAST_STRUCTURED): (
        _HAIKU,
        _DEEPSEEK,
        ("gemini", "gemini-3.8-flash"),
        _NEMOTRON,
        ("groq", "openai/gpt-oss-120b"),
    ),
    (AiPreset.QUALITY, TaskProfile.REASONING_EDITORIAL): (
        _HAIKU,
        _DEEPSEEK,
        ("gemini", "gemini-3.8-flash"),
        _NEMOTRON,
        ("groq", "openai/gpt-oss-120b"),
    ),
    (AiPreset.QUALITY, TaskProfile.CREATIVE_LONGFORM): (
        _SONNET,
        _HAIKU,
        _LUNA,
        ("gemini", "gemini-3.8-flash"),
        _NEMOTRON,
    ),
    (AiPreset.QUALITY, TaskProfile.VISION_MULTIMODAL): (
        ("gemini", "gemini-2.5-pro"),
        *_VISION_FREE,
    ),
    # --- FREE ONLY ($0 guaranteed) ---
    (AiPreset.FREE_ONLY, TaskProfile.FAST_STRUCTURED): (
        _NEMOTRON,
        _FLASH_LITE,
        ("groq", "openai/gpt-oss-120b"),
        ("groq", "llama-3.1-8b-instant"),
        ("cerebras", "llama3.1-8b"),
        ("openrouter", "openrouter/free"),
    ),
    (AiPreset.FREE_ONLY, TaskProfile.REASONING_EDITORIAL): (
        _NEMOTRON,
        ("groq", "openai/gpt-oss-120b"),
        _FLASH_LITE,
        ("cerebras", "gpt-oss-120b"),
        ("openrouter", "openrouter/free"),
    ),
    (AiPreset.FREE_ONLY, TaskProfile.CREATIVE_LONGFORM): (
        # The only free writer measured; it moves and invents details most often (38 unsupported
        # sentences per 100 on the ALDI brief), so its scripts need the fact gate.
        _NEMOTRON,
        ("gemini", "gemini-3.8-flash"),
        ("gemini", "gemini-3.7-flash"),
        ("gemini", "gemini-3-flash-preview"),
        ("openrouter", "google/gemma-4-31b-it:free"),
        _FLASH_LITE,
        ("openrouter", "openrouter/free"),
    ),
    (AiPreset.FREE_ONLY, TaskProfile.VISION_MULTIMODAL): _VISION_FREE,
}

#: OpenRouter ``reasoning`` per model: (structured/vision tasks, editorial and creative tasks).
#: Claude 5.x thinks by default and, with nothing sent, spends the whole output budget on it
#: (empty answer); switched off it answers the blueprint prompt in 14 s (MS-05).
_REASONING_BY_MODEL: Final[dict[str, tuple[str | None, str | None]]] = {
    "anthropic/claude-haiku-5.5": ("off", "low"),
    "anthropic/claude-sonnet-5.5": ("off", "low"),
    "openai/gpt-6-luna": ("low", "low"),
}


def reasoning_for(provider: str, model: str, profile: TaskProfile) -> str | None:
    """The ``reasoning`` setting a route sends; ``None`` leaves the model's default."""
    if provider != "openrouter":
        return None
    structured, other = _REASONING_BY_MODEL.get(model, (None, None))
    if profile in {TaskProfile.FAST_STRUCTURED, TaskProfile.VISION_MULTIMODAL}:
        return structured
    return other


_LOCAL_TRANSFORMERS_BY_TIER: Final[dict[HardwareTier, tuple[str, ...]]] = {
    HardwareTier.GPU_HIGH: (
        "Qwen/Qwen2.5-7B-Instruct",
        "Qwen/Qwen2.5-3B-Instruct",
        "Qwen/Qwen2.5-1.5B-Instruct",
    ),
    HardwareTier.GPU_MID: (
        "Qwen/Qwen2.5-3B-Instruct",
        "Qwen/Qwen2.5-1.5B-Instruct",
    ),
    HardwareTier.GPU_LOW: (
        "Qwen/Qwen2.5-1.5B-Instruct",
        "Qwen/Qwen2.5-0.5B-Instruct",
    ),
    HardwareTier.CPU_RICH: (
        "Qwen/Qwen2.5-1.5B-Instruct",
        "Qwen/Qwen2.5-0.5B-Instruct",
    ),
    HardwareTier.CPU_MINIMAL: ("Qwen/Qwen2.5-0.5B-Instruct",),
}

_OLLAMA_MODELS_BY_TIER: Final[dict[HardwareTier, tuple[str, ...]]] = {
    HardwareTier.GPU_HIGH: (
        "qwen2.5:32b-instruct",
        "qwen2.5:14b-instruct",
        "qwen2.5:7b-instruct",
        "llama3.1:8b",
        "qwen2.5:3b-instruct",
    ),
    HardwareTier.GPU_MID: (
        "qwen2.5:7b-instruct",
        "llama3.1:8b",
        "qwen2.5:3b-instruct",
        "qwen2.5:1.5b-instruct",
    ),
    HardwareTier.GPU_LOW: ("qwen2.5:3b-instruct", "qwen2.5:1.5b-instruct"),
    HardwareTier.CPU_RICH: (
        "qwen2.5:7b-instruct",
        "qwen2.5:3b-instruct",
        "qwen2.5:1.5b-instruct",
    ),
    HardwareTier.CPU_MINIMAL: ("qwen2.5:1.5b-instruct",),
}


def classify_hardware_tier(
    *,
    cuda_available: bool,
    effective_free_vram_bytes: int,
    ram_total_bytes: int,
) -> HardwareTier:
    """Classify host compute capacity into one of five local inference tiers."""
    if cuda_available:
        if effective_free_vram_bytes >= 16 * _GIB:
            return HardwareTier.GPU_HIGH
        if effective_free_vram_bytes >= 8 * _GIB:
            return HardwareTier.GPU_MID
        if effective_free_vram_bytes >= 4 * _GIB:
            return HardwareTier.GPU_LOW
    if ram_total_bytes >= 16 * _GIB:
        return HardwareTier.CPU_RICH
    return HardwareTier.CPU_MINIMAL


def cost_spec_for(provider: str, model: str) -> ProviderCostSpec:
    """Return cost & capability metadata for ``(provider, model)``, falling back safely."""
    exact = MODEL_CATALOG.get((provider, model))
    if exact is not None:
        return exact
    lowered = model.casefold()
    if provider == "openrouter" and ":free" in lowered:
        return ProviderCostSpec(0.0, 0.0, 128_000, 16_000, True, "vl" in lowered, True)
    if provider in {"groq", "cerebras", "ollama", "transformers"}:
        return ProviderCostSpec(0.0, 0.0, 32_768, 8_192, True, False, True)
    # Unknown paid model: conservative moderate estimate so spend guardrails still apply.
    return ProviderCostSpec(0.50, 1.50, 128_000, 8_192, True, False, False)


def fits_device_with_kv_headroom(
    spec: ProviderCostSpec,
    device_caps: DeviceCapabilities,
    *,
    is_loopback: bool,
) -> bool:
    """True when a model's weights plus KV-cache headroom fit the host tier."""
    if spec.weight_bytes <= 0:
        return True
    kv_multiplier = 1.25 if is_loopback else 1.35
    required_vram = int(spec.weight_bytes * kv_multiplier) + _GIB
    if device_caps.cuda_available and device_caps.effective_free_vram_bytes >= required_vram:
        return True
    if not is_loopback and device_caps.cuda_available and device_caps.effective_free_vram_bytes > 0:
        # In-process transformers on GPU with insufficient VRAM should not overshoot into swap/OOM.
        return False
    ram_budget = device_caps.ram_free_bytes or device_caps.ram_total_bytes
    required_ram = max(spec.min_ram_bytes, int(spec.weight_bytes * 1.6) + 2 * _GIB)
    return ram_budget >= required_ram


def select_local_candidates(
    device_caps: DeviceCapabilities,
    *,
    loopback_models: Sequence[LoopbackModelInfo] = (),
    prefer_local_server: bool = True,
    auto_select_local_model: bool = True,
    explicit_local_model: str | None = None,
) -> tuple[RouteCandidate, ...]:
    """Rank locally reachable models (loopback GGUF first, then device-matched Transformers)."""
    candidates: list[RouteCandidate] = []
    tier = device_caps.hardware_tier
    if device_caps.gpu_pressure.active_gpu_tasks > 0 and tier == HardwareTier.GPU_HIGH:
        # Step down one tier defensively when WhisperX / CLIP / NVENC shares the GPU.
        effective_tier = HardwareTier.GPU_MID
    else:
        effective_tier = tier

    loopback_candidates: list[RouteCandidate] = []
    if prefer_local_server and loopback_models:
        preferred_names = _OLLAMA_MODELS_BY_TIER[effective_tier]
        rank_index = {name: idx for idx, name in enumerate(preferred_names)}
        sorted_loopback = sorted(
            loopback_models,
            key=lambda m: (
                0 if m.model in rank_index else 1,
                rank_index.get(m.model, 999),
                -(m.size_bytes or 0),
            ),
        )
        for info in sorted_loopback:
            spec = cost_spec_for("ollama", info.model)
            if info.size_bytes and spec.weight_bytes == 0:
                spec = replace(
                    spec, weight_bytes=info.size_bytes, min_ram_bytes=info.size_bytes * 2
                )
            if fits_device_with_kv_headroom(spec, device_caps, is_loopback=True):
                loopback_candidates.append(
                    RouteCandidate(
                        provider="ollama",
                        model=info.model,
                        tier=RouteTier.LOCAL,
                        settings=LlmSettings(
                            model=info.model,
                            endpoint=info.endpoint,
                            max_output_tokens=min(4096, spec.max_output_tokens),
                            timeout_seconds=120.0,
                            allow_remote_endpoint=False,
                            max_attempts=1,
                        ),
                        cost_spec=spec,
                        device_hint=f"loopback:{effective_tier.value}",
                    )
                )

    transformer_candidates: list[RouteCandidate] = []
    if explicit_local_model:
        model_names: tuple[str, ...] = (explicit_local_model,)
    elif auto_select_local_model:
        model_names = _LOCAL_TRANSFORMERS_BY_TIER[effective_tier]
    else:
        model_names = ("Qwen/Qwen2.5-1.5B-Instruct",)

    for name in model_names:
        spec = cost_spec_for("transformers", name)
        if explicit_local_model or fits_device_with_kv_headroom(
            spec, device_caps, is_loopback=False
        ):
            transformer_candidates.append(
                RouteCandidate(
                    provider="transformers",
                    model=name,
                    tier=RouteTier.LOCAL,
                    settings=LlmSettings(
                        model=name,
                        max_output_tokens=spec.max_output_tokens,
                        timeout_seconds=120.0 if device_caps.cuda_available else 240.0,
                        max_attempts=1,
                    ),
                    cost_spec=spec,
                    device_hint="cuda" if device_caps.cuda_available else "cpu",
                )
            )
            break

    if prefer_local_server:
        candidates.extend(loopback_candidates)
        candidates.extend(transformer_candidates)
    else:
        candidates.extend(transformer_candidates)
        candidates.extend(loopback_candidates)
    return tuple(candidates)


def _remote_candidate(provider: str, model: str, profile: TaskProfile) -> RouteCandidate:
    preset = LLM_PROVIDERS[provider]
    spec = cost_spec_for(provider, model)
    tier = RouteTier.FREE if spec.is_free else RouteTier.PAID
    settings = LlmSettings(
        model=model,
        endpoint=preset.endpoint,
        max_output_tokens=min(REMOTE_MAX_OUTPUT_TOKENS, spec.max_output_tokens),
        timeout_seconds=REMOTE_TIMEOUT_SECONDS,
        allow_remote_endpoint=provider != "ollama",
        api_key_secret=preset.api_key_secret,
        seed=None if provider == "gemini" else 7,
        max_attempts=2,
        reasoning=reasoning_for(provider, model, profile),
    )
    return RouteCandidate(
        provider=provider,
        model=model,
        tier=tier,
        settings=settings,
        cost_spec=spec,
        device_hint="remote",
    )


def model_family(model: str) -> str:
    """The maker of a model id: ``anthropic/claude-haiku-5.5`` -> ``anthropic``,
    ``gemini-3.8-flash`` and ``google/gemini-3.8-flash`` -> ``gemini``. A checker of another
    family than the writer does not share the writer's blind spots."""
    text = model.strip().lstrip("~").casefold()
    head = text.split("/", 1)[0] if "/" in text else text.split("-", 1)[0]
    return "gemini" if head == "google" else head


def apply_remote_policy(
    routes: Sequence[RouteCandidate], policy: RemotePolicy
) -> tuple[RouteCandidate, ...]:
    """The routes one request may use under ``policy`` (order kept)."""
    if policy is RemotePolicy.ALLOWED:
        return tuple(routes)
    kept: list[RouteCandidate] = []
    for cand in routes:
        if cand.tier is RouteTier.LOCAL:
            kept.append(cand)
        elif policy is RemotePolicy.ZERO_RETENTION and cand.provider == "openrouter":
            kept.append(replace(cand, settings=replace(cand.settings, zero_data_retention=True)))
    return tuple(kept)


def _parse_override(raw: str) -> tuple[str | None, str]:
    text = raw.strip()
    if ":" in text and "/" not in text.split(":", 1)[0]:
        prov, model = text.split(":", 1)
        if prov.lower() in LLM_PROVIDERS:
            return prov.lower(), model.strip()
    if "/" in text:
        head, tail = text.split("/", 1)
        if head.lower() in LLM_PROVIDERS and tail.strip():
            return head.lower(), tail.strip()
    return None, text


def build_task_routes(
    *,
    profile: TaskProfile,
    preset: AiPreset,
    policy_mode: AiPolicyMode,
    available_secrets: Collection[str],
    device_caps: DeviceCapabilities,
    loopback_models: Sequence[LoopbackModelInfo] = (),
    task_overrides: Mapping[str, str] | None = None,
    preferred_provider: str = "auto",
    preferred_model: str | None = None,
    custom_endpoint: str | None = None,
    fallback_to_local: bool = True,
    prefer_local_server: bool = True,
    auto_select_local_model: bool = True,
    allow_remote_media_upload: bool = True,
) -> tuple[RouteCandidate, ...]:
    """Construct the ordered failover list for one ``TaskProfile``."""
    if policy_mode == AiPolicyMode.DETERMINISTIC:
        return ()

    candidates: list[RouteCandidate] = []
    seen: set[tuple[str | None, str]] = set()

    def _add(candidate: RouteCandidate) -> None:
        key = (candidate.settings.endpoint, candidate.model)
        if key not in seen and candidate.model:
            seen.add(key)
            candidates.append(candidate)

    privacy_blocks_remote = (
        profile == TaskProfile.VISION_MULTIMODAL and not allow_remote_media_upload
    )
    allow_remote = (
        policy_mode == AiPolicyMode.AUTO
        and preset != AiPreset.LOCAL_ONLY
        and not privacy_blocks_remote
    )
    mode = preferred_provider.strip().lower() or "auto"

    if allow_remote and mode != "local":
        # 1. Explicit per-task override
        if task_overrides and (override := task_overrides.get(profile.value)):
            ov_provider, ov_model = _parse_override(override)
            if ov_provider and ov_provider in LLM_PROVIDERS:
                secret = LLM_PROVIDERS[ov_provider].api_key_secret
                if secret is None or secret in available_secrets:
                    _add(_remote_candidate(ov_provider, ov_model, profile))

        # 2. Explicit custom endpoint or explicit provider setting
        if custom_endpoint:
            secret = LLM_PROVIDERS[mode].api_key_secret if mode in LLM_PROVIDERS else None
            if secret is None or secret in available_secrets:
                spec = cost_spec_for(mode, preferred_model or "")
                _add(
                    RouteCandidate(
                        provider=mode if mode != "auto" else "custom",
                        model=(preferred_model or "").strip(),
                        tier=RouteTier.FREE if spec.is_free else RouteTier.PAID,
                        settings=LlmSettings(
                            model=(preferred_model or "").strip(),
                            endpoint=custom_endpoint,
                            allow_remote_endpoint=True,
                            api_key_secret=secret,
                            max_output_tokens=REMOTE_MAX_OUTPUT_TOKENS,
                            timeout_seconds=REMOTE_TIMEOUT_SECONDS,
                        ),
                        cost_spec=spec,
                        device_hint="remote",
                    )
                )
        elif mode in LLM_PROVIDERS and mode != "ollama":
            secret = LLM_PROVIDERS[mode].api_key_secret
            if secret is None or secret in available_secrets:
                chosen = preferred_model or next(
                    (m for p, m in _REMOTE_MATRICES.get((preset, profile), ()) if p == mode),
                    "",
                )
                if chosen:
                    _add(_remote_candidate(mode, chosen, profile))

        # 3. Matrix routes filtered to configured secrets
        for provider, model in _REMOTE_MATRICES.get((preset, profile), ()):
            secret = LLM_PROVIDERS[provider].api_key_secret
            if secret is None or secret in available_secrets:
                _add(_remote_candidate(provider, model, profile))

    if fallback_to_local or preset == AiPreset.LOCAL_ONLY or policy_mode == AiPolicyMode.OFFLINE:
        explicit_local = preferred_model if mode in {"local", "transformers"} else None
        for local in select_local_candidates(
            device_caps,
            loopback_models=loopback_models,
            prefer_local_server=prefer_local_server,
            auto_select_local_model=auto_select_local_model,
            explicit_local_model=explicit_local,
        ):
            _add(local)

    return tuple(candidates)
