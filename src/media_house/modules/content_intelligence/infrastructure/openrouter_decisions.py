"""OpenRouter ``/api/alpha/decisions`` adapter (Jev decision model) with caching and spend tracking.

Reuses the existing Media Library cache (``AiResponseCache``), ``PaidSpend`` budget ledger,
and ``AppSettings`` secret lookup — no new storage systems or duplicate HTTP stacks.
"""

import json
import time
from collections.abc import Mapping
from typing import Final
from urllib.parse import urlsplit

from media_house.modules.content_intelligence.application.contracts import PaidSpend
from media_house.modules.content_intelligence.application.ports import (
    AiResponseCache,
    CachedAiReply,
)
from media_house.modules.content_intelligence.domain.decisions import (
    DECISION_CLIENT_VERSION,
    DEFAULT_DECISION_MODEL,
    ESTIMATED_DECISION_COST_USD,
    OPENROUTER_DECISIONS_ENDPOINT,
    DecisionOutcome,
    DecisionQuestion,
    build_decision_payload,
    decision_cache_key,
    outcome_from_json,
    outcome_to_json,
    parse_decision_response,
)
from media_house.modules.content_intelligence.domain.ledger import ExecutionProvenance
from media_house.modules.content_intelligence.domain.routing import (
    RemotePolicy,
    RouteTier,
    TaskProfile,
)
from media_house.modules.content_intelligence.infrastructure.loopback_llm import (
    HttpPost,
    SecretLookup,
    http_post,
)
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import ExternalSystemError
from media_house.shared.logging import get_logger
from media_house.shared.types.ai import AiPolicyMode, AiPreset

_log = get_logger(__name__)
_RETRYABLE_STATUSES: Final = frozenset({408, 429, 500, 502, 503, 504})
_MAX_ATTEMPTS: Final = 3
_TIMEOUT_SECONDS: Final = 30.0
_MAX_BACKOFF_SECONDS: Final = 8.0


def _retry_delay(retry_after: str | None, attempt: int) -> float:
    if retry_after:
        try:
            parsed = float(retry_after.strip())
            if parsed > 0:
                return min(parsed, _MAX_BACKOFF_SECONDS)
        except ValueError:
            pass
    return min(float(2**attempt), _MAX_BACKOFF_SECONDS)


class OpenRouterDecisionService:
    """Calls OpenRouter's typed decision endpoint (default: ``typesafe/jev-1.14``)."""

    def __init__(
        self,
        *,
        secret: SecretLookup,
        policy_mode: AiPolicyMode = AiPolicyMode.AUTO,
        preset: AiPreset = AiPreset.BALANCED,
        model: str = DEFAULT_DECISION_MODEL,
        endpoint: str = OPENROUTER_DECISIONS_ENDPOINT,
        cache: AiResponseCache | None = None,
        spend: PaidSpend | None = None,
        post: HttpPost = http_post,
        timeout_seconds: float = _TIMEOUT_SECONDS,
        max_attempts: int = _MAX_ATTEMPTS,
    ) -> None:
        self._secret = secret
        self._policy_mode = policy_mode
        self._preset = preset
        self._model = model.strip() or DEFAULT_DECISION_MODEL
        self._endpoint = endpoint
        self._cache = cache
        self._spend = spend
        self._post = post
        self._timeout = timeout_seconds
        self._max_attempts = max(1, max_attempts)

    def is_enabled(self) -> bool:
        return self._policy_mode not in {
            AiPolicyMode.DETERMINISTIC,
            AiPolicyMode.OFFLINE,
        } and self._preset not in {AiPreset.FREE_ONLY, AiPreset.LOCAL_ONLY}

    def unavailable(self) -> str | None:
        if not self.is_enabled():
            return "decision model is disabled by AI policy or preset"
        key = self._secret("openrouter_api_key")
        if not key or not key.strip():
            return "MEDIA_HOUSE_SECRET_OPENROUTER_API_KEY is not configured"
        parts = urlsplit(self._endpoint)
        if parts.scheme not in {"http", "https"} or not parts.hostname:
            return f"invalid decision endpoint {self._endpoint!r}"
        return None

    def identity(self) -> str:
        if self.unavailable() is not None:
            return "openrouter-decisions/disabled"
        return f"openrouter-decisions/{self._model}/v{DECISION_CLIENT_VERSION}"

    def decide(
        self,
        state: object,
        questions: Mapping[str, DecisionQuestion],
        cancellation: CancellationToken,
        *,
        source_asset_id: str | None = None,
        prompt_version: str = "1",
        remote_policy: RemotePolicy = RemotePolicy.ALLOWED,
    ) -> DecisionOutcome:
        cancellation.raise_if_cancelled()
        if remote_policy is RemotePolicy.LOCAL_ONLY:
            raise ExternalSystemError(
                "Decision model refused under local-only policy",
                user_message="Remote decision models are disabled for local-only projects.",
            )
        reason = self.unavailable()
        if reason is not None:
            raise ExternalSystemError(reason, user_message=reason)
        zdr = remote_policy is RemotePolicy.ZERO_RETENTION
        key = decision_cache_key(
            self._model,
            state,
            questions,
            prompt_version=prompt_version,
            zero_data_retention=zdr,
        )
        if self._cache is not None:
            cached = self._cache.get(key, source_asset_id=source_asset_id)
            if cached is not None:
                try:
                    return outcome_from_json(cached.text, questions)
                except (ValueError, TypeError):
                    _log.warning("Ignoring corrupt cached decision entry", cache_key=key[:12])
        if self._spend is not None and not self._spend.can_spend(ESTIMATED_DECISION_COST_USD):
            raise ExternalSystemError(
                "AI spend budget reached before decision call",
                user_message="AI spend budget limit reached.",
            )
        api_key = (self._secret("openrouter_api_key") or "").strip()
        parts = urlsplit(self._endpoint)
        host = parts.hostname or ""
        port = parts.port or (443 if parts.scheme == "https" else 80)
        path = parts.path or "/api/alpha/decisions"
        if parts.query:
            path = f"{path}?{parts.query}"
        payload = build_decision_payload(self._model, state, questions, zero_data_retention=zdr)
        body = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        last_error: str = "unknown error"
        for attempt in range(self._max_attempts):
            cancellation.raise_if_cancelled()
            try:
                status, retry_after, raw_body = self._post(
                    parts.scheme, host, port, path, body, headers, self._timeout
                )
            except OSError as exc:
                last_error = f"network error: {exc}"
                if attempt + 1 < self._max_attempts:
                    self._sleep(_retry_delay(None, attempt), cancellation)
                    continue
                raise ExternalSystemError(
                    f"OpenRouter decisions request failed: {last_error}",
                    user_message="Could not reach OpenRouter decisions API.",
                ) from exc
            if status == 200:
                try:
                    decoded = json.loads(raw_body.decode("utf-8"))
                    if not isinstance(decoded, Mapping):
                        raise ValueError("response root must be a JSON object")
                    outcome = parse_decision_response(
                        decoded, questions, requested_model=self._model
                    )
                except (UnicodeDecodeError, ValueError, TypeError) as exc:
                    raise ExternalSystemError(
                        f"Invalid OpenRouter decision response: {exc}",
                        user_message="OpenRouter decision model returned an unreadable reply.",
                    ) from exc
                self._record_and_cache(key, outcome, source_asset_id)
                return outcome
            snippet = raw_body[:300].decode("utf-8", errors="replace")
            last_error = f"HTTP {status}: {snippet}"
            if status in _RETRYABLE_STATUSES and attempt + 1 < self._max_attempts:
                self._sleep(_retry_delay(retry_after, attempt), cancellation)
                continue
            raise ExternalSystemError(
                f"OpenRouter decisions request failed ({last_error})",
                user_message=f"OpenRouter decisions API returned HTTP {status}.",
            )
        raise ExternalSystemError(
            f"OpenRouter decisions request failed after retries ({last_error})",
            user_message="OpenRouter decisions API did not succeed after retries.",
        )

    def _record_and_cache(
        self, cache_key: str, outcome: DecisionOutcome, source_asset_id: str | None
    ) -> None:
        if self._spend is not None and outcome.cost_usd > 0.0:
            self._spend.record_spend(
                "openrouter", outcome.model, "decision_screen", outcome.cost_usd
            )
        if self._cache is not None:
            provenance = ExecutionProvenance(
                provider="openrouter",
                model=outcome.model,
                route_tier=RouteTier.PAID,
                task_profile=TaskProfile.FAST_STRUCTURED,
                device="remote",
                prompt_tokens=outcome.input_tokens,
                completion_tokens=outcome.output_tokens,
                cost_usd=outcome.cost_usd,
                served_model=outcome.model,
                served_provider=outcome.provider,
            )
            self._cache.put(
                cache_key,
                CachedAiReply(text=outcome_to_json(outcome), provenance=provenance),
                source_asset_id=source_asset_id,
            )

    @staticmethod
    def _sleep(seconds: float, cancellation: CancellationToken) -> None:
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            cancellation.raise_if_cancelled()
            time.sleep(min(0.05, max(0.0, deadline - time.monotonic())))
