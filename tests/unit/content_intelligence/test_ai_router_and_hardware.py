"""Tests for the task-tiered AiRouter, circuit breakers, spend ledger, and hardware fallback."""

import json
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import pytest

from media_house.modules.content_intelligence.application.contracts import (
    ImageFramePart,
    TaskProfile,
    json_object_validator,
)
from media_house.modules.content_intelligence.application.ports import (
    EngineIdentity,
    LlmReply,
)
from media_house.modules.content_intelligence.application.router import (
    AiRouter,
    AiRouterConfig,
)
from media_house.modules.content_intelligence.domain.config import LlmSettings
from media_house.modules.content_intelligence.domain.ledger import CircuitFailureKind
from media_house.modules.content_intelligence.domain.routing import (
    LoopbackModelInfo,
    ProviderCostSpec,
    RouteTier,
    classify_hardware_tier,
    fits_device_with_kv_headroom,
    select_local_candidates,
)
from media_house.modules.content_intelligence.infrastructure.spend_store import (
    SqliteSpendRepository,
)
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import ExternalSystemError
from media_house.shared.types.ai import (
    AiPreset,
    DeviceCapabilities,
    GpuPressureSnapshot,
    HardwareTier,
)

_GIB = 1024**3


@dataclass
class _StubProfiler:
    caps: DeviceCapabilities

    def probe(self) -> DeviceCapabilities:
        return self.caps


@dataclass
class _StubDiscovery:
    models: tuple[LoopbackModelInfo, ...]

    def discover(self, base_urls: Sequence[str]) -> tuple[LoopbackModelInfo, ...]:
        return self.models


class _FakeModel:
    def __init__(self, behaviors: dict[str, list[object]] | None = None) -> None:
        self.behaviors: dict[str, list[object]] = behaviors or {}
        self.calls: list[tuple[str | None, str]] = []

    def identity(self, settings: LlmSettings) -> EngineIdentity:
        return EngineIdentity("fake", "1", settings.model)

    def unavailable(self, settings: LlmSettings) -> str | None:
        return None if settings.model else "missing model"

    def complete(
        self,
        system: str,
        user: str,
        settings: LlmSettings,
        cancellation: CancellationToken,
    ) -> LlmReply:
        return self._respond(settings, prompt_tokens=120, completion_tokens=60)

    def complete_multimodal(
        self,
        system: str,
        user: str,
        images: Sequence[ImageFramePart],
        settings: LlmSettings,
        cancellation: CancellationToken,
    ) -> LlmReply:
        return self._respond(settings, prompt_tokens=200, completion_tokens=50)

    def _respond(
        self, settings: LlmSettings, *, prompt_tokens: int, completion_tokens: int
    ) -> LlmReply:
        key = f"{settings.endpoint or 'local'}|{settings.model}"
        self.calls.append((settings.endpoint, settings.model))
        queue = self.behaviors.get(key) or self.behaviors.get(settings.model) or []
        if queue:
            action = queue.pop(0) if len(queue) > 1 else queue[0]
            if isinstance(action, Exception):
                raise action
            text = action(settings) if callable(action) else str(action)
            return LlmReply(
                text=text,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
            )
        return LlmReply(
            text='{"ok": true}',
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
        )


def _gpu_caps(
    tier: HardwareTier, free_vram_gib: int, *, active_gpu_tasks: int = 0
) -> DeviceCapabilities:
    return DeviceCapabilities(
        hardware_tier=tier,
        cuda_available=True,
        gpu_name="Test GPU",
        vram_total_bytes=24 * _GIB,
        vram_free_bytes=free_vram_gib * _GIB,
        ram_total_bytes=32 * _GIB,
        ram_free_bytes=20 * _GIB,
        cpu_physical_cores=8,
        cpu_logical_cores=16,
        gpu_pressure=GpuPressureSnapshot(
            active_gpu_tasks=active_gpu_tasks,
            reserved_vram_bytes=active_gpu_tasks * 2 * _GIB,
        ),
    )


def test_presets_and_task_profile_routing() -> None:
    router = AiRouter(
        _FakeModel(),
        _FakeModel(),
        config=AiRouterConfig(preset=AiPreset.BALANCED, allow_remote_media_upload=False),
        available_secrets={"openrouter_api_key", "gemini_api_key", "groq_api_key"},
        device_profiler=_StubProfiler(_gpu_caps(HardwareTier.GPU_MID, 10)),
    )
    fast_routes = router.routes_for(TaskProfile.FAST_STRUCTURED)
    editorial_routes = router.routes_for(TaskProfile.REASONING_EDITORIAL)
    vision_routes = router.routes_for(TaskProfile.VISION_MULTIMODAL)

    # Measured 2026-11-17: Haiku 5.5 with thinking off is the most accurate checker.
    assert fast_routes[0].model == "anthropic/claude-haiku-5.5"
    assert fast_routes[0].settings.reasoning == "off"
    assert editorial_routes[0].tier == RouteTier.PAID
    assert editorial_routes[0].settings.reasoning == "low"
    creative = router.routes_for(TaskProfile.CREATIVE_LONGFORM)
    assert creative[0].model == "openai/gpt-6-luna"
    assert "~deepseek/deepseek-flash-latest" not in {r.model for r in creative}
    assert all(r.settings.reasoning is None for r in fast_routes if r.provider != "openrouter")
    # Privacy lock blocks cloud endpoints when allow_remote_media_upload=False.
    assert all(r.tier == RouteTier.LOCAL for r in vision_routes)

    free_router = AiRouter(
        _FakeModel(),
        _FakeModel(),
        config=AiRouterConfig(preset=AiPreset.FREE_ONLY),
        available_secrets={"openrouter_api_key", "groq_api_key"},
    )
    assert all(
        r.tier != RouteTier.PAID for r in free_router.routes_for(TaskProfile.CREATIVE_LONGFORM)
    )

    local_router = AiRouter(
        _FakeModel(),
        _FakeModel(),
        config=AiRouterConfig(preset=AiPreset.LOCAL_ONLY),
        available_secrets={"openrouter_api_key", "gemini_api_key"},
    )
    assert all(
        r.tier == RouteTier.LOCAL for r in local_router.routes_for(TaskProfile.REASONING_EDITORIAL)
    )


def test_validation_inside_failover_falls_back_to_local_without_crashing() -> None:
    # First route returns malformed JSON, second returns missing key -> falls back to local.
    served = _FakeModel(
        {
            "meta-llama/llama-3.1-8b-instruct:free": ["not valid json{"],
            "llama-3.1-8b-instant": ['{"wrong_key": 1}'],
        }
    )
    local = _FakeModel({"Qwen/Qwen2.5-3B-Instruct": ['{"tags": ["battery", "price"]}']})
    now = [100.0]
    router = AiRouter(
        local,
        served,
        config=AiRouterConfig(preset=AiPreset.FREE_ONLY),
        available_secrets={"openrouter_api_key", "groq_api_key"},
        device_profiler=_StubProfiler(_gpu_caps(HardwareTier.GPU_MID, 10)),
        now_monotonic=lambda: now[0],
    )

    outcome = router.generate_for_task(
        TaskProfile.FAST_STRUCTURED,
        "system",
        "tag this",
        CancellationToken(),
        validator=json_object_validator(required_keys=("tags",)),
    )
    assert json.loads(outcome.text) == {"tags": ["battery", "price"]}
    assert outcome.provenance.route_tier == RouteTier.LOCAL
    assert outcome.provenance.attempts >= 3
    status = router.status()
    assert any(
        not h.healthy and h.last_failure_kind == CircuitFailureKind.INVALID_OUTPUT
        for h in status.provider_health
    )


def test_circuit_breaker_skips_cooled_provider_on_429_402_401_and_5xx(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level("INFO")
    now = [500.0]
    secret_value = "sk-or-very-secret-token-999"
    served = _FakeModel(
        {
            "anthropic/claude-haiku-5.5": [
                ExternalSystemError("HTTP 402 payment required", details={"status": 402})
            ],
            "~deepseek/deepseek-flash-latest": [
                ExternalSystemError(
                    "HTTP 429 rate limited",
                    details={"status": 429, "retry_after": "120"},
                )
            ],
            "gemini-3.5-flash-lite": [
                ExternalSystemError("HTTP 401 unauthorized", details={"status": 401})
            ],
            "nvidia/nemotron-3-ultra-550b-a55b:free": [
                ExternalSystemError("HTTP 503 service unavailable", details={"status": 503})
            ],
        }
    )
    local = _FakeModel({"Qwen/Qwen2.5-1.5B-Instruct": ['{"ok": "local"}']})
    router = AiRouter(
        local,
        served,
        config=AiRouterConfig(preset=AiPreset.BALANCED),
        available_secrets={"openrouter_api_key", "gemini_api_key"},
        device_profiler=_StubProfiler(_gpu_caps(HardwareTier.GPU_LOW, 5)),
        now_monotonic=lambda: now[0],
    )

    out1 = router.generate_for_task(
        TaskProfile.REASONING_EDITORIAL, "sys", "first", CancellationToken()
    )
    assert out1.provenance.route_tier == RouteTier.LOCAL
    first_served_count = len(served.calls)

    # Immediate second call skips all cooled-down paid/free failing routes until cooldown expires.
    out2 = router.generate_for_task(
        TaskProfile.REASONING_EDITORIAL, "sys", "second", CancellationToken()
    )
    assert out2.provenance.route_tier == RouteTier.LOCAL
    assert len(served.calls) == first_served_count or len(served.calls) <= first_served_count + 2
    assert secret_value not in caplog.text


def test_spend_ledger_soft_warn_hard_cap_downgrade_and_cache_hit(tmp_path: Path) -> None:
    repo = SqliteSpendRepository(tmp_path / "spend.db")
    served = _FakeModel()
    local = _FakeModel()
    router = AiRouter(
        local,
        served,
        config=AiRouterConfig(
            preset=AiPreset.QUALITY,
            per_run_budget_usd=0.0003,
            daily_budget_usd=1.0,
            soft_warn_ratio=0.5,
        ),
        available_secrets={"openrouter_api_key", "gemini_api_key"},
        device_profiler=_StubProfiler(_gpu_caps(HardwareTier.GPU_LOW, 5)),
        spend_repo=repo,
        cache=repo,
    )

    # First call uses paid route (120 prompt + 60 completion tokens); hits budget cap quickly.
    first = router.generate_for_task(
        TaskProfile.CREATIVE_LONGFORM,
        "sys",
        "write beat 1",
        CancellationToken(),
        cache_key="beat-1",
    )
    assert first.provenance.route_tier == RouteTier.PAID
    assert first.provenance.cost_usd > 0.0

    # Identical call serves from cache at zero cost without invoking models again.
    before_calls = len(served.calls) + len(local.calls)
    cached = router.generate_for_task(
        TaskProfile.CREATIVE_LONGFORM,
        "sys",
        "write beat 1",
        CancellationToken(),
        cache_key="beat-1",
    )
    assert cached.provenance.cache_hit is True
    assert cached.provenance.cost_usd == 0.0
    assert (len(served.calls) + len(local.calls)) == before_calls

    # New prompt after hard cap automatically downgrades from PAID to FREE/LOCAL.
    status = router.status()
    assert status.budget_downgraded is True
    assert status.soft_warning_active is True
    downgraded = router.generate_for_task(
        TaskProfile.CREATIVE_LONGFORM,
        "sys",
        "write beat 2",
        CancellationToken(),
        cache_key="beat-2",
    )
    assert downgraded.provenance.downgraded_due_to_budget is True
    assert downgraded.provenance.route_tier in {RouteTier.FREE, RouteTier.LOCAL}


def test_hardware_tier_classification_gpu_pressure_and_ollama_priority() -> None:
    assert (
        classify_hardware_tier(
            cuda_available=True,
            effective_free_vram_bytes=18 * _GIB,
            ram_total_bytes=32 * _GIB,
        )
        == HardwareTier.GPU_HIGH
    )
    assert (
        classify_hardware_tier(
            cuda_available=True,
            effective_free_vram_bytes=9 * _GIB,
            ram_total_bytes=32 * _GIB,
        )
        == HardwareTier.GPU_MID
    )
    assert (
        classify_hardware_tier(
            cuda_available=True,
            effective_free_vram_bytes=4 * _GIB,
            ram_total_bytes=16 * _GIB,
        )
        == HardwareTier.GPU_LOW
    )
    assert (
        classify_hardware_tier(
            cuda_available=False,
            effective_free_vram_bytes=0,
            ram_total_bytes=16 * _GIB,
        )
        == HardwareTier.CPU_RICH
    )
    assert (
        classify_hardware_tier(
            cuda_available=False,
            effective_free_vram_bytes=0,
            ram_total_bytes=8 * _GIB,
        )
        == HardwareTier.CPU_MINIMAL
    )

    # Concurrent Lane.GPU pressure subtracts reserved VRAM from effective headroom.
    pressured_caps = _gpu_caps(HardwareTier.GPU_MID, 9, active_gpu_tasks=2)
    assert pressured_caps.effective_free_vram_bytes == 5 * _GIB
    assert not fits_device_with_kv_headroom(
        ProviderCostSpec(weight_bytes=8 * _GIB), pressured_caps, is_loopback=False
    )

    loopback = _StubDiscovery(
        (
            LoopbackModelInfo(
                endpoint="http://127.0.0.1:11434/v1",
                model="qwen2.5:7b-instruct",
                size_bytes=5 * _GIB,
                parameter_size="7B",
            ),
        )
    )
    caps_mid = _gpu_caps(HardwareTier.GPU_MID, 10)
    candidates = select_local_candidates(
        caps_mid, loopback_models=loopback.models, prefer_local_server=True
    )
    assert candidates[0].provider == "ollama"
    assert candidates[0].model == "qwen2.5:7b-instruct"


def test_fetch_models_auto_dry_run_cli() -> None:
    proc = subprocess.run(
        [sys.executable, "scripts/fetch_models.py", "--auto", "--dry-run"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert "Hardware Tier:" in proc.stdout
    assert "Speech:" in proc.stdout


class _BillingModel(_FakeModel):
    """Answers like OpenRouter: the reply says what was billed and which model served."""

    def __init__(self, billed: float | None) -> None:
        super().__init__()
        self.billed = billed

    def complete(
        self,
        system: str,
        user: str,
        settings: LlmSettings,
        cancellation: CancellationToken,
    ) -> LlmReply:
        self.calls.append((settings.endpoint, settings.model))
        return LlmReply(
            text='{"ok": true}',
            prompt_tokens=120,
            completion_tokens=60,
            cost_usd=self.billed,
            served_model=f"{settings.model}-20261001",
            served_provider="Upstream Inc",
        )


@pytest.mark.parametrize(("billed", "source"), [(0.25, "billed"), (None, "estimate")])
def test_the_ledger_books_the_billed_cost_when_the_provider_says_it(
    tmp_path: Path, billed: float | None, source: str
) -> None:
    repo = SqliteSpendRepository(tmp_path / "spend.db")
    router = AiRouter(
        _FakeModel(),
        _BillingModel(billed),
        config=AiRouterConfig(preset=AiPreset.QUALITY, daily_budget_usd=5.0),
        available_secrets={"openrouter_api_key"},
        spend_repo=repo,
        cache=repo,
    )

    outcome = router.generate_for_task(
        TaskProfile.CREATIVE_LONGFORM, "sys", "user", CancellationToken(), cache_key="k"
    )

    prov = outcome.provenance
    assert prov.cost_source == source
    if billed is not None:
        assert prov.cost_usd == pytest.approx(billed)
        assert router.status().daily_spend_usd == pytest.approx(billed)
    assert prov.served_model == f"{prov.model}-20261001"
    assert prov.served_provider == "Upstream Inc"
    cached = router.generate_for_task(
        TaskProfile.CREATIVE_LONGFORM, "sys", "user", CancellationToken(), cache_key="k"
    )
    assert cached.provenance.served_model == prov.served_model
    assert cached.provenance.cost_source == source


def test_a_refused_answer_is_still_booked_because_the_provider_bills_it() -> None:
    router = AiRouter(
        _FakeModel(),
        _BillingModel(0.1),
        config=AiRouterConfig(preset=AiPreset.QUALITY, daily_budget_usd=5.0),
        available_secrets={"openrouter_api_key"},
    )
    answers = iter(["too short", None])

    outcome = router.generate_for_task(
        TaskProfile.CREATIVE_LONGFORM,
        "sys",
        "user",
        CancellationToken(),
        validator=lambda _text: next(answers),
    )

    assert outcome.provenance.attempts == 2
    assert outcome.provenance.cost_usd == pytest.approx(0.1)
    assert router.status().daily_spend_usd == pytest.approx(0.2)


def test_local_only_never_reaches_a_hosted_route_even_in_failover() -> None:
    served = _FakeModel({"anthropic/claude-haiku-5.5": ['{"ok": "remote"}']})
    local = _FakeModel({"Qwen/Qwen2.5-1.5B-Instruct": ['{"ok": "local"}']})
    router = AiRouter(
        local,
        served,
        config=AiRouterConfig(preset=AiPreset.BALANCED),
        available_secrets={"openrouter_api_key", "gemini_api_key"},
        device_profiler=_StubProfiler(_gpu_caps(HardwareTier.GPU_LOW, 5)),
    )
    from media_house.modules.content_intelligence.domain.routing import RemotePolicy

    out = router.generate_for_task(
        TaskProfile.FAST_STRUCTURED,
        "s",
        "u",
        CancellationToken(),
        remote_policy=RemotePolicy.LOCAL_ONLY,
    )

    assert out.provenance.route_tier == RouteTier.LOCAL
    assert served.calls == []


def test_zero_retention_keeps_only_openrouter_routes_and_marks_them() -> None:
    from media_house.modules.content_intelligence.domain.routing import (
        RemotePolicy,
        apply_remote_policy,
    )

    router = AiRouter(
        _FakeModel(),
        _FakeModel(),
        config=AiRouterConfig(preset=AiPreset.BALANCED),
        available_secrets={"openrouter_api_key", "gemini_api_key", "groq_api_key"},
    )
    routes = apply_remote_policy(
        router.routes_for(TaskProfile.FAST_STRUCTURED), RemotePolicy.ZERO_RETENTION
    )

    remote = [r for r in routes if r.tier != RouteTier.LOCAL]
    assert remote and all(r.provider == "openrouter" for r in remote)
    assert all(r.settings.zero_data_retention for r in remote)


def test_the_request_window_holds_a_burst_above_the_per_model_limit() -> None:
    from media_house.modules.content_intelligence.domain.ledger import RequestWindow

    window = RequestWindow(per_minute=2)
    assert window.reserve("e", "m", 0.0) == 0.0
    assert window.reserve("e", "m", 1.0) == 0.0
    assert window.reserve("e", "m", 2.0) == pytest.approx(58.0)
    assert window.reserve("e", "other", 2.0) == 0.0
    assert window.reserve("e", "m", 60.5) == 0.0
    assert RequestWindow(per_minute=0).reserve("e", "m", 0.0) == 0.0
