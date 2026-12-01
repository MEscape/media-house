"""Unit tests for OpenRouter Jev typed decision domain and infrastructure adapter."""

import json
from dataclasses import dataclass, field
from typing import Any

import pytest

from media_house.modules.content_intelligence.application.ports import CachedAiReply
from media_house.modules.content_intelligence.domain.decisions import (
    DEFAULT_DECISION_MODEL,
    ChoiceQuestion,
    NoulQuestion,
    build_decision_payload,
    decision_cache_key,
    outcome_from_json,
    outcome_to_json,
    parse_decision_response,
)
from media_house.modules.content_intelligence.domain.routing import RemotePolicy
from media_house.modules.content_intelligence.infrastructure.openrouter_decisions import (
    OpenRouterDecisionService,
)
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import (
    ExternalSystemError,
    InvariantViolation,
    OperationCancelledError,
)
from media_house.shared.types.ai import AiPolicyMode, AiPreset


@dataclass
class _FakeCache:
    entries: dict[tuple[str | None, str], CachedAiReply] = field(default_factory=dict)

    def get(self, cache_key: str, *, source_asset_id: str | None = None) -> CachedAiReply | None:
        return self.entries.get((source_asset_id, cache_key))

    def put(
        self, cache_key: str, entry: CachedAiReply, *, source_asset_id: str | None = None
    ) -> None:
        self.entries[(source_asset_id, cache_key)] = entry


@dataclass
class _FakeSpend:
    allowed: bool = True
    recorded: list[tuple[str, str, str, float]] = field(default_factory=list)

    def can_spend(self, estimated_usd: float) -> bool:
        return self.allowed

    def record_spend(self, provider: str, model: str, purpose: str, cost_usd: float) -> None:
        self.recorded.append((provider, model, purpose, cost_usd))


def _question() -> dict[str, NoulQuestion]:
    return {
        "has_edit": NoulQuestion(
            instructions="Does this passage have a mistake?",
            criteria={"true": "Mistake present", "false": "Clean speech"},
        )
    }


def _ok_body(prob: float = 0.96, cost: float = 0.000019) -> bytes:
    return json.dumps(
        {
            "model": "typesafe/jev-1.14-20261014",
            "provider": "TypeSafe",
            "answers": {"has_edit": {"type": "noul", "noul": prob}},
            "usage": {"input_tokens": 412, "output_tokens": 20, "cost": cost},
        }
    ).encode("utf-8")


def test_parse_openrouter_noul_and_choice_responses() -> None:
    qs = {
        "cut": NoulQuestion("Cut?"),
        "kind": ChoiceQuestion("Kind?", {"mistake": "Mistake", "clean": "Clean"}),
    }
    payload: dict[str, Any] = {
        "model": "typesafe/jev-1.14-20261014",
        "provider": "TypeSafe",
        "answers": {
            "cut": {"type": "noul", "noul": 0.94},
            "kind": {
                "type": "choice",
                "choice": "mistake",
                "probabilities": {"mistake": 0.91, "clean": 0.09},
            },
        },
        "usage": {"input_tokens": 300, "output_tokens": 18, "cost": 0.000015},
    }
    outcome = parse_decision_response(payload, qs)
    assert outcome.model == "typesafe/jev-1.14-20261014"
    assert outcome.provider == "TypeSafe"
    assert outcome.answers["cut"].probability == pytest.approx(0.94)
    assert outcome.answers["kind"].choice == "mistake"
    assert outcome.answers["kind"].probability == pytest.approx(0.91)
    assert outcome.cost_usd == pytest.approx(0.000015)

    roundtrip = outcome_from_json(outcome_to_json(outcome), qs)
    assert roundtrip.cached is True
    assert roundtrip.answers["cut"].probability == pytest.approx(0.94)
    assert roundtrip.answers["kind"].choice == "mistake"


def test_question_invariants_and_cache_key_stability() -> None:
    with pytest.raises(InvariantViolation):
        NoulQuestion("   ")
    with pytest.raises(InvariantViolation):
        ChoiceQuestion("pick", {"only_one": "nope"})

    q = _question()
    k1 = decision_cache_key(DEFAULT_DECISION_MODEL, {"transcript": "hello"}, q)
    k2 = decision_cache_key(DEFAULT_DECISION_MODEL, {"transcript": "hello"}, q)
    k3 = decision_cache_key(DEFAULT_DECISION_MODEL, {"transcript": "world"}, q)
    assert k1 == k2 and k1 != k3

    body = build_decision_payload(DEFAULT_DECISION_MODEL, {"t": "a"}, q, zero_data_retention=True)
    assert body["provider"] == {"zdr": True, "data_collection": "deny"}


@pytest.mark.parametrize(
    ("policy", "preset", "secret", "expected_enabled"),
    [
        (AiPolicyMode.AUTO, AiPreset.BALANCED, "sk-or-test", True),
        (AiPolicyMode.AUTO, AiPreset.QUALITY, "sk-or-test", True),
        (AiPolicyMode.AUTO, AiPreset.FREE_ONLY, "sk-or-test", False),
        (AiPolicyMode.AUTO, AiPreset.LOCAL_ONLY, "sk-or-test", False),
        (AiPolicyMode.OFFLINE, AiPreset.BALANCED, "sk-or-test", False),
        (AiPolicyMode.DETERMINISTIC, AiPreset.BALANCED, "sk-or-test", False),
    ],
)
def test_service_policy_and_preset_gating(
    policy: AiPolicyMode, preset: AiPreset, secret: str, expected_enabled: bool
) -> None:
    svc = OpenRouterDecisionService(
        secret=lambda _name: secret,
        policy_mode=policy,
        preset=preset,
    )
    assert svc.is_enabled() is expected_enabled
    assert (svc.unavailable() is None) is expected_enabled


def test_service_caches_in_media_library_and_records_spend() -> None:
    cache = _FakeCache()
    spend = _FakeSpend()
    calls: list[dict[str, Any]] = []

    def fake_post(
        scheme: str,
        host: str,
        port: int,
        path: str,
        body: bytes,
        headers: dict[str, str],
        timeout: float,
    ) -> tuple[int, str | None, bytes]:
        calls.append({"url": f"{scheme}://{host}:{port}{path}", "body": json.loads(body)})
        assert headers["Authorization"] == "Bearer sk-or-123"
        return 200, None, _ok_body(0.95, 0.000021)

    svc = OpenRouterDecisionService(
        secret=lambda _name: "sk-or-123",
        cache=cache,
        spend=spend,
        post=fake_post,
    )
    first = svc.decide(
        {"transcript": "49 Euro nein 39 Euro"},
        _question(),
        CancellationToken(),
        source_asset_id="asset-1",
    )
    second = svc.decide(
        {"transcript": "49 Euro nein 39 Euro"},
        _question(),
        CancellationToken(),
        source_asset_id="asset-1",
    )
    assert len(calls) == 1
    assert first.cached is False
    assert second.cached is True
    assert first.answers["has_edit"].probability == pytest.approx(0.95)
    assert second.answers["has_edit"].probability == pytest.approx(0.95)
    assert spend.recorded == [
        ("openrouter", "typesafe/jev-1.14-20261014", "decision_screen", 0.000021)
    ]


def test_service_retries_on_429_and_respects_budget_and_policies() -> None:
    attempts = 0

    def flaky_post(*_args: Any) -> tuple[int, str | None, bytes]:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return 429, "0.01", b'{"error":"rate limit"}'
        return 200, None, _ok_body(0.12)

    svc = OpenRouterDecisionService(
        secret=lambda _name: "sk-or-123",
        post=flaky_post,
    )
    outcome = svc.decide({"transcript": "clean"}, _question(), CancellationToken())
    assert attempts == 2
    assert outcome.answers["has_edit"].probability == pytest.approx(0.12)

    with pytest.raises(ExternalSystemError, match="local-only"):
        svc.decide(
            {"transcript": "clean"},
            _question(),
            CancellationToken(),
            remote_policy=RemotePolicy.LOCAL_ONLY,
        )

    capped = OpenRouterDecisionService(
        secret=lambda _name: "sk-or-123",
        spend=_FakeSpend(allowed=False),
        post=flaky_post,
    )
    with pytest.raises(ExternalSystemError, match="budget"):
        capped.decide({"transcript": "clean"}, _question(), CancellationToken())

    cancelled = CancellationToken()
    cancelled.cancel()
    with pytest.raises(OperationCancelledError):
        svc.decide({"transcript": "clean"}, _question(), cancelled)
