"""Chooses between the in-process Hugging Face model and a model served over HTTP, with failover."""

from media_house.modules.content_intelligence.application.ports import (
    EngineIdentity,
    LanguageModel,
    LlmReply,
)
from media_house.modules.content_intelligence.domain.config import LlmSettings
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import ExternalSystemError
from media_house.shared.logging import get_logger

_log = get_logger(__name__)


class RoutedLanguageModel:
    """``endpoint=None`` -> the local engine; an endpoint -> the HTTP engine, with backups."""

    def __init__(self, local: LanguageModel, served: LanguageModel) -> None:
        self._local = local
        self._served = served

    def _pick(self, settings: LlmSettings) -> LanguageModel:
        return self._local if settings.endpoint is None else self._served

    def identity(self, settings: LlmSettings) -> EngineIdentity:
        return self._pick(settings).identity(settings)

    def unavailable(self, settings: LlmSettings) -> str | None:
        candidates = _candidates(settings)
        if len(candidates) == 1:
            return self._pick(settings).unavailable(settings)
        reasons: list[str] = []
        for candidate in candidates:
            reason = self._pick(candidate).unavailable(candidate)
            if reason is None:
                return None
            reasons.append(f"{candidate.model}: {reason}")
        return "; ".join(reasons)

    def complete(
        self, system: str, user: str, settings: LlmSettings, cancellation: CancellationToken
    ) -> LlmReply:
        candidates = _candidates(settings)
        failures: list[tuple[LlmSettings, ExternalSystemError]] = []
        for index, candidate in enumerate(candidates):
            cancellation.raise_if_cancelled()
            try:
                reply = self._pick(candidate).complete(system, user, candidate, cancellation)
            except ExternalSystemError as exc:
                failures.append((candidate, exc))
                if index + 1 < len(candidates):
                    _log.warning(
                        "Language model provider failed, failing over to backup",
                        model=candidate.model,
                        endpoint=candidate.endpoint or "local",
                        reason=exc.user_message,
                    )
                continue
            if index > 0:
                _log.info(
                    "Language model failed over to backup provider",
                    primary_model=settings.model,
                    backup_model=candidate.model,
                    backup_endpoint=candidate.endpoint or "local",
                )
            return reply
        if len(failures) == 1:
            raise failures[0][1]
        primary_exc = failures[0][1]
        raise ExternalSystemError(
            f"All {len(failures)} language-model providers failed: {failures[-1][1]}",
            user_message=(
                f"{primary_exc.user_message} (All {len(failures)} backup providers failed.)"
            ),
            details={
                "attempts": [
                    {
                        "model": cand.model,
                        "endpoint": cand.endpoint or "local",
                        "error": str(err),
                    }
                    for cand, err in failures
                ]
            },
        ) from failures[-1][1]


def _candidates(settings: LlmSettings) -> tuple[LlmSettings, ...]:
    """Flatten ``settings`` and its ``fallbacks`` in priority order without duplicates."""
    ordered: list[LlmSettings] = []
    seen: set[tuple[str | None, str, str | None]] = set()
    stack = [settings]
    while stack:
        current = stack.pop(0)
        key = (current.endpoint, current.model, current.api_key_secret)
        if key in seen:
            continue
        seen.add(key)
        ordered.append(current)
        stack[0:0] = list(current.fallbacks)
    return tuple(ordered)
