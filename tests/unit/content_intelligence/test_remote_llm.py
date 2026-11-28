"""The OpenAI-compatible chat adapter against hosted providers, with a fake HTTP transport."""

import json
import logging

import pytest

from media_house.modules.content_intelligence.application.ports import EngineIdentity, LlmReply
from media_house.modules.content_intelligence.domain.config import (
    LLM_PROVIDERS,
    ContentConfig,
    LlmSettings,
    build_llm_chain,
)
from media_house.modules.content_intelligence.domain.errors import InvalidConfiguration
from media_house.modules.content_intelligence.infrastructure import loopback_llm
from media_house.modules.content_intelligence.infrastructure.loopback_llm import (
    HttpAnswer,
    LoopbackChatModel,
)
from media_house.modules.content_intelligence.infrastructure.routed_llm import RoutedLanguageModel
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import ExternalSystemError, OperationCancelledError

KEY = "gsk_very-secret-value"
OK_BODY = json.dumps(
    {
        "choices": [{"message": {"content": '{"ok": true}'}}],
        "usage": {"prompt_tokens": 12, "completion_tokens": 3},
    }
).encode()


class FakePost:
    def __init__(self, *answers: HttpAnswer) -> None:
        self.answers = list(answers)
        self.calls: list[tuple[str, int, str, dict[str, str], float]] = []
        self.bodies: list[dict[str, object]] = []

    def __call__(
        self,
        scheme: str,
        host: str,
        port: int,
        path: str,
        body: bytes,
        headers: dict[str, str],
        timeout: float,
    ) -> HttpAnswer:
        self.calls.append((host, port, path, headers, timeout))
        self.bodies.append(json.loads(body))
        return self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]


def groq(**changes: object) -> LlmSettings:
    preset = LLM_PROVIDERS["groq"]
    base = {
        "model": "openai/gpt-oss-120b",
        "endpoint": preset.endpoint,
        "api_key_secret": preset.api_key_secret,
        "allow_remote_endpoint": True,
        "timeout_seconds": 30.0,
    }
    return LlmSettings(**{**base, **changes})  # type: ignore[arg-type]


def model(post: FakePost, secrets: dict[str, str] | None = None) -> LoopbackChatModel:
    found = {"groq_api_key": KEY} if secrets is None else secrets
    return LoopbackChatModel(found.get, post)


def test_a_hosted_provider_gets_the_bearer_key_and_usage_is_logged_without_it(
    caplog: pytest.LogCaptureFixture,
) -> None:
    post = FakePost((200, None, OK_BODY))
    with caplog.at_level(logging.DEBUG):
        reply = model(post).complete("sys", "user", groq(), CancellationToken())

    assert reply.text == '{"ok": true}'
    assert (reply.prompt_tokens, reply.completion_tokens) == (12, 3)
    host, port, path, headers, timeout = post.calls[0]
    assert (host, port, path, timeout) == ("api.groq.com", 443, "/openai/v1/chat/completions", 30)
    assert headers["Authorization"] == f"Bearer {KEY}"
    assert post.bodies[0]["model"] == "openai/gpt-oss-120b"
    assert post.bodies[0]["temperature"] == 0.0
    usage = [r for r in caplog.records if r.getMessage() == "Language model usage"]
    assert len(usage) == 1
    assert KEY not in caplog.text


def test_a_local_server_gets_no_key_and_keeps_its_old_identity() -> None:
    post = FakePost((200, None, OK_BODY))
    local = LlmSettings(model="qwen", endpoint=LLM_PROVIDERS["ollama"].endpoint)

    model(post).complete("s", "u", local, CancellationToken())

    assert "Authorization" not in post.calls[0][3]
    assert model(post).identity(local).version == "openai-chat-v1"
    assert model(post).identity(groq()).version == "openai-chat-v1@api.groq.com"


def test_a_missing_key_is_a_clear_reason_and_nothing_is_sent() -> None:
    post = FakePost((200, None, OK_BODY))
    engine = model(post, secrets={})

    with pytest.raises(ExternalSystemError) as raised:
        engine.complete("s", "u", groq(), CancellationToken())

    assert "MEDIA_HOUSE_SECRET_GROQ_API_KEY" in raised.value.user_message
    assert "MEDIA_HOUSE_SECRET_GROQ_API_KEY" in (engine.unavailable(groq()) or "")
    assert post.calls == []


def test_a_remote_provider_needs_explicit_consent() -> None:
    post = FakePost((200, None, OK_BODY))

    with pytest.raises(ExternalSystemError, match="Refused"):
        model(post).complete("s", "u", groq(allow_remote_endpoint=False), CancellationToken())
    assert post.calls == []


def test_rate_limits_are_retried_honouring_retry_after() -> None:
    post = FakePost((429, "0", b"{}"), (200, None, OK_BODY))

    reply = model(post).complete("s", "u", groq(), CancellationToken())

    assert reply.text == '{"ok": true}'
    assert len(post.calls) == 2


def test_a_long_retry_after_fails_at_once_with_a_rate_limit_message() -> None:
    post = FakePost((429, "3600", b"{}"))

    with pytest.raises(ExternalSystemError) as raised:
        model(post).complete("s", "u", groq(), CancellationToken())

    assert len(post.calls) == 1
    assert "rate limit" in raised.value.user_message


def test_server_errors_are_retried_a_bounded_number_of_times(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(loopback_llm, "_BACKOFF_SECONDS", 0.0)
    post = FakePost((503, None, b"busy"))

    with pytest.raises(ExternalSystemError, match="HTTP 503"):
        model(post).complete("s", "u", groq(max_attempts=3), CancellationToken())
    assert len(post.calls) == 3


def test_client_errors_are_not_retried() -> None:
    post = FakePost((400, None, b"bad request"))

    with pytest.raises(ExternalSystemError, match="HTTP 400"):
        model(post).complete("s", "u", groq(), CancellationToken())
    assert len(post.calls) == 1


def test_max_attempts_is_validated() -> None:
    with pytest.raises(InvalidConfiguration):
        ContentConfig(llm=groq(max_attempts=0)).validate()
    with pytest.raises(InvalidConfiguration):
        ContentConfig(llm=groq(fallbacks=(LlmSettings(model=""),))).validate()


def test_gemini_omits_seed_field() -> None:
    post = FakePost((200, None, OK_BODY))
    gemini = LlmSettings(
        model="gemini-3.5-flash-lite",
        endpoint=LLM_PROVIDERS["gemini"].endpoint,
        api_key_secret=LLM_PROVIDERS["gemini"].api_key_secret,
        allow_remote_endpoint=True,
    )

    reply = LoopbackChatModel({"gemini_api_key": KEY}.get, post).complete(
        "s", "u", gemini, CancellationToken()
    )

    assert reply.text == '{"ok": true}'
    assert "seed" not in post.bodies[0]


def test_http_400_unsupported_optional_fields_retry_without_them() -> None:
    post = FakePost(
        (400, None, b'{"error": {"message": "Unknown field: seed"}}'),
        (200, None, OK_BODY),
    )

    reply = model(post).complete("s", "u", groq(), CancellationToken())

    assert reply.text == '{"ok": true}'
    assert len(post.calls) == 2
    assert "seed" in post.bodies[0]
    assert "seed" not in post.bodies[1]


def test_transient_transport_error_is_retried(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(loopback_llm, "_BACKOFF_SECONDS", 0.0)
    calls = 0

    def flaky(
        scheme: str,
        host: str,
        port: int,
        path: str,
        body: bytes,
        headers: dict[str, str],
        timeout: float,
    ) -> HttpAnswer:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise TimeoutError("timed out")
        return (200, None, OK_BODY)

    reply = LoopbackChatModel({"groq_api_key": KEY}.get, flaky).complete(
        "s", "u", groq(max_attempts=2), CancellationToken()
    )

    assert reply.text == '{"ok": true}'
    assert calls == 2


def test_blank_reply_raises_so_backup_can_take_over() -> None:
    blank = json.dumps({"choices": [{"message": {"content": "   "}}]}).encode()
    post = FakePost((200, None, blank))

    with pytest.raises(ExternalSystemError, match="no text"):
        model(post).complete("s", "u", groq(), CancellationToken())


def test_routed_model_fails_over_to_backup_on_rate_limit() -> None:
    calls: list[str] = []

    def post(
        scheme: str,
        host: str,
        port: int,
        path: str,
        body: bytes,
        headers: dict[str, str],
        timeout: float,
    ) -> HttpAnswer:
        calls.append(host)
        if host == "generativelanguage.googleapis.com":
            return (429, "3600", b'{"error": {"message": "Daily quota exceeded"}}')
        return (200, None, OK_BODY)

    secrets = {"gemini_api_key": KEY, "groq_api_key": KEY}
    chain = build_llm_chain(secrets.keys())
    assert chain is not None
    routed = RoutedLanguageModel(_UnavailableLocal(), LoopbackChatModel(secrets.get, post))

    reply = routed.complete("s", "u", chain, CancellationToken())

    assert reply.text == '{"ok": true}'
    assert calls == ["generativelanguage.googleapis.com", "api.groq.com"]


def test_routed_model_does_not_fail_over_on_cancellation() -> None:
    class _Cancelling:
        def identity(self, settings: LlmSettings) -> EngineIdentity:
            return EngineIdentity("fake", "1", settings.model)

        def unavailable(self, settings: LlmSettings) -> str | None:
            return None

        def complete(
            self,
            system: str,
            user: str,
            settings: LlmSettings,
            cancellation: CancellationToken,
        ) -> LlmReply:
            raise OperationCancelledError("cancelled")

    routed = RoutedLanguageModel(_Cancelling(), _Cancelling())
    chain = LlmSettings(model="a", fallbacks=(LlmSettings(model="b"),))

    with pytest.raises(OperationCancelledError):
        routed.complete("s", "u", chain, CancellationToken())


def test_routed_model_reports_all_attempts_when_every_provider_fails() -> None:
    post = FakePost((401, None, b'{"error": {"message": "Invalid key"}}'))
    secrets = {"gemini_api_key": KEY, "groq_api_key": KEY}
    chain = build_llm_chain(secrets.keys())
    assert chain is not None
    routed = RoutedLanguageModel(_UnavailableLocal(), LoopbackChatModel(secrets.get, post))

    with pytest.raises(ExternalSystemError) as raised:
        routed.complete("s", "u", chain, CancellationToken())

    assert "backup providers failed" in raised.value.user_message
    attempts = raised.value.details["attempts"]
    assert isinstance(attempts, list) and len(attempts) == 2


def test_build_llm_chain_respects_secrets_and_local_only_modes() -> None:
    assert build_llm_chain(()) is None

    chain = build_llm_chain(
        {"gemini_api_key", "groq_api_key", "openrouter_api_key"},
        local_fallback_model="Qwen/Qwen2.5-1.5B-Instruct",
    )
    assert chain is not None
    assert chain.api_key_secret == "gemini_api_key"
    assert [fb.api_key_secret for fb in chain.fallbacks] == [
        "groq_api_key",
        "openrouter_api_key",
        "openrouter_api_key",
        None,
    ]
    assert chain.fallbacks[-1].endpoint is None

    ollama = build_llm_chain({"gemini_api_key"}, preferred_provider="ollama")
    assert ollama is not None
    assert ollama.endpoint == LLM_PROVIDERS["ollama"].endpoint
    assert ollama.fallbacks == ()


class _UnavailableLocal:
    def identity(self, settings: LlmSettings) -> EngineIdentity:
        return EngineIdentity("local", "1", settings.model)

    def unavailable(self, settings: LlmSettings) -> str | None:
        return "not downloaded"

    def complete(
        self,
        system: str,
        user: str,
        settings: LlmSettings,
        cancellation: CancellationToken,
    ) -> LlmReply:
        raise ExternalSystemError("not downloaded", user_message="Local model is not downloaded.")


def openrouter(**changes: object) -> LlmSettings:
    preset = LLM_PROVIDERS["openrouter"]
    base = {
        "model": "anthropic/claude-haiku-5.5",
        "endpoint": preset.endpoint,
        "api_key_secret": preset.api_key_secret,
        "allow_remote_endpoint": True,
    }
    return LlmSettings(**{**base, **changes})  # type: ignore[arg-type]


OPENROUTER_BODY = json.dumps(
    {
        "model": "anthropic/claude-5.5-haiku-20261001",
        "provider": "Amazon Bedrock",
        "choices": [{"message": {"content": '{"ok": true}'}}],
        "usage": {"prompt_tokens": 12, "completion_tokens": 3, "cost": 0.00042},
    }
).encode()


@pytest.mark.parametrize(
    ("reasoning", "expected"),
    [
        ("off", {"enabled": False}),
        ("low", {"effort": "low"}),
        (None, None),
    ],
)
def test_openrouter_gets_the_routes_reasoning_setting_and_asks_for_the_billed_cost(
    reasoning: str | None, expected: dict[str, object] | None
) -> None:
    post = FakePost((200, None, OPENROUTER_BODY))
    model(post, {"openrouter_api_key": KEY}).complete(
        "sys", "user", openrouter(reasoning=reasoning), CancellationToken()
    )

    body = post.bodies[0]
    assert body.get("reasoning") == expected
    assert body["usage"] == {"include": True}
    assert "provider" not in body


def test_zero_data_retention_constrains_the_openrouter_providers() -> None:
    post = FakePost((200, None, OPENROUTER_BODY))
    model(post, {"openrouter_api_key": KEY}).complete(
        "sys", "user", openrouter(zero_data_retention=True), CancellationToken()
    )

    assert post.bodies[0]["provider"] == {"zdr": True, "data_collection": "deny"}


def test_other_providers_never_get_openrouter_fields() -> None:
    post = FakePost((200, None, OK_BODY))
    model(post).complete(
        "sys", "user", groq(reasoning="off", zero_data_retention=True), CancellationToken()
    )

    assert not {"reasoning", "usage", "provider"} & set(post.bodies[0])


def test_the_reply_carries_the_billed_cost_and_the_model_that_served() -> None:
    post = FakePost((200, None, OPENROUTER_BODY))
    reply = model(post, {"openrouter_api_key": KEY}).complete(
        "sys", "user", openrouter(), CancellationToken()
    )

    assert reply.cost_usd == pytest.approx(0.00042)
    assert reply.served_model == "anthropic/claude-5.5-haiku-20261001"
    assert reply.served_provider == "Amazon Bedrock"


def test_a_reply_without_billing_data_leaves_the_cost_unknown() -> None:
    reply = model(FakePost((200, None, OK_BODY))).complete(
        "sys", "user", groq(), CancellationToken()
    )

    assert (reply.cost_usd, reply.served_model, reply.served_provider) == (None, None, None)


def test_an_unknown_reasoning_level_is_refused() -> None:
    with pytest.raises(InvalidConfiguration, match="reasoning"):
        ContentConfig(llm=openrouter(reasoning="max")).validate()
