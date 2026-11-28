"""A project's limit on hosted models holds for every route of the failover, not only the first."""

import json
from dataclasses import dataclass, field

from media_house.modules.content_intelligence.application.contracts import (
    RemotePolicy,
    TaskProfile,
)
from media_house.modules.production_project.application.structured import (
    check_allowed,
    generate_structured,
    remote_policy_for,
)
from media_house.modules.production_project.domain.project import ProjectSettings
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import Err, Ok


@dataclass
class _Reply:
    text: str


@dataclass
class _Router:
    identity_text: str = "openai-compatible-chat/openai-chat-v1/qwen2.5:7b"
    policies: list[object] = field(default_factory=list)

    def identity(self) -> str:
        return self.identity_text

    def unavailable(self) -> str | None:
        return None

    def generate(self, system: str, user: str, cancellation: CancellationToken) -> str:
        raise AssertionError("the task path must be used")

    def generate_for_task(
        self,
        profile: TaskProfile,
        system: str,
        user: str,
        cancellation: CancellationToken,
        **kw: object,
    ) -> _Reply:
        self.policies.append(kw.get("remote_policy", RemotePolicy.ALLOWED))
        return _Reply(json.dumps({"word": "ok"}))


@dataclass(frozen=True, slots=True)
class _Schema:
    word: str


def _settings(**changes: object) -> ProjectSettings:
    return ProjectSettings("p", "P", "ALDI", "generic", 2026, **changes)  # type: ignore[arg-type]


def test_the_policy_follows_the_project_settings() -> None:
    assert remote_policy_for(_settings()) is RemotePolicy.ALLOWED
    assert remote_policy_for(_settings(confidential=True)) is RemotePolicy.LOCAL_ONLY
    assert (
        remote_policy_for(_settings(confidential=True, remote_ai_allowed=True))
        is RemotePolicy.ALLOWED
    )
    assert remote_policy_for(_settings(zero_data_retention=True)) is RemotePolicy.ZERO_RETENTION


def test_a_confidential_project_with_a_local_first_route_keeps_the_whole_failover_local() -> None:
    router = _Router()
    allowed = check_allowed(_settings(confidential=True), router)
    assert isinstance(allowed, Ok)

    result = generate_structured(allowed.value, "s", "u", _Schema, CancellationToken())

    assert isinstance(result, Ok)
    assert router.policies == [RemotePolicy.LOCAL_ONLY]


def test_a_confidential_project_still_refuses_a_hosted_first_route() -> None:
    router = _Router(identity_text="openai-compatible-chat/openai-chat-v1@openrouter.ai/x")
    assert isinstance(check_allowed(_settings(confidential=True), router), Err)


def test_an_ordinary_project_sends_no_policy() -> None:
    router = _Router()
    allowed = check_allowed(_settings(), router)
    assert isinstance(allowed, Ok) and allowed.value is router
    generate_structured(allowed.value, "s", "u", _Schema, CancellationToken())
    assert router.policies == [RemotePolicy.ALLOWED]
