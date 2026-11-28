"""Task-tiered AI router with validation-inside-failover, circuit breakers, and budget caps."""

import hashlib
import json
import threading
import time
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from media_house.modules.content_intelligence.application.ports import (
    AiResponseCache,
    CachedAiReply,
    DeviceCapabilitiesProvider,
    ImageFramePart,
    LanguageModel,
    LlmReply,
    LoopbackDiscovery,
    MultimodalLanguageModel,
    SpendLedgerRepository,
)
from media_house.modules.content_intelligence.domain.config import LlmSettings
from media_house.modules.content_intelligence.domain.ledger import (
    AiRouterStatus,
    CircuitBreakerState,
    CircuitFailureKind,
    ExecutionProvenance,
    RequestWindow,
    SpendLedger,
    SpendRecord,
    classify_http_failure,
    estimate_cost_usd,
)
from media_house.modules.content_intelligence.domain.routing import (
    LoopbackModelInfo,
    RemotePolicy,
    RouteCandidate,
    RouteTier,
    TaskProfile,
    apply_remote_policy,
    build_task_routes,
    model_family,
    select_local_candidates,
)
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import ExternalSystemError
from media_house.shared.logging import get_logger
from media_house.shared.types.ai import (
    AiPolicyMode,
    AiPreset,
    DeviceCapabilities,
    HardwareTier,
)

_log = get_logger(__name__)

type TextValidationFn = Callable[[str], str | None]


@dataclass(frozen=True, slots=True)
class TextGenerationOutcome:
    """Validated model output together with exact execution provenance."""

    text: str
    provenance: ExecutionProvenance


@dataclass(frozen=True, slots=True)
class AiRouterConfig:
    """Resolved AI settings supplied to :class:`AiRouter`."""

    preset: AiPreset = AiPreset.BALANCED
    policy_mode: AiPolicyMode = AiPolicyMode.AUTO
    preferred_provider: str = "auto"
    preferred_model: str | None = None
    custom_endpoint: str | None = None
    fallback_to_local: bool = True
    prefer_local_server: bool = True
    auto_select_local_model: bool = True
    local_server_urls: tuple[str, ...] = (
        "http://127.0.0.1:11434/v1",
        "http://127.0.0.1:8080/v1",
    )
    task_overrides: Mapping[str, str] | None = None
    daily_budget_usd: float = 2.0
    per_run_budget_usd: float = 0.5
    soft_warn_ratio: float = 0.8
    allow_remote_media_upload: bool = False
    #: OpenRouter requests per model per sliding minute; a burst above it waits (0 = no limit).
    #: 20 is what a new account gets (HTTP 429 ``new-account-rpm``, measured 2026-11-17).
    openrouter_requests_per_minute: int = 20


class AiRouter:
    """Orchestrates task-tiered routing, schema validation failover, cooldowns, and spend caps."""

    def __init__(
        self,
        local_model: LanguageModel,
        served_model: LanguageModel,
        *,
        config: AiRouterConfig,
        available_secrets: Collection[str],
        device_profiler: DeviceCapabilitiesProvider | None = None,
        loopback_discovery: LoopbackDiscovery | None = None,
        spend_repo: SpendLedgerRepository | None = None,
        cache: AiResponseCache | None = None,
        run_id: str = "session",
        now_monotonic: Callable[[], float] = time.monotonic,
        today_utc: Callable[[], str] | None = None,
    ) -> None:
        self._local = local_model
        self._served = served_model
        self._config = config
        self._secrets = frozenset(available_secrets)
        self._profiler = device_profiler
        self._loopback = loopback_discovery
        self._spend_repo = spend_repo
        self._cache = cache
        self._run_id = run_id
        self._now = now_monotonic
        self._today = today_utc or (lambda: datetime.now(UTC).strftime("%Y-%m-%d"))

        self._lock = threading.Lock()
        self._breaker = CircuitBreakerState()
        self._window = RequestWindow(config.openrouter_requests_per_minute)
        initial_day = self._today()
        initial_daily = spend_repo.load_daily_spend(initial_day) if spend_repo is not None else 0.0
        self._ledger = SpendLedger(
            day_utc=initial_day,
            daily_budget_usd=config.daily_budget_usd,
            per_run_budget_usd=config.per_run_budget_usd,
            soft_warn_ratio=config.soft_warn_ratio,
            daily_spend_usd=initial_daily,
        )
        self._last_downgraded = False

    def _device_caps(self) -> DeviceCapabilities:
        if self._profiler is not None:
            return self._profiler.probe()
        return DeviceCapabilities(hardware_tier=HardwareTier.CPU_RICH)

    def _loopback_models(self) -> tuple[LoopbackModelInfo, ...]:
        if (
            self._loopback is None
            or not self._config.prefer_local_server
            or self._config.policy_mode == AiPolicyMode.DETERMINISTIC
        ):
            return ()
        return self._loopback.discover(self._config.local_server_urls)

    def routes_for(
        self, profile: TaskProfile, *, media_consent: bool = False
    ) -> tuple[RouteCandidate, ...]:
        """``media_consent``: the caller's feature has the owner's own permission to upload its
        pictures (e.g. ``ai.allow_thumbnail_upload``), on top of the global setting."""
        return build_task_routes(
            profile=profile,
            preset=self._config.preset,
            policy_mode=self._config.policy_mode,
            available_secrets=self._secrets,
            device_caps=self._device_caps(),
            loopback_models=self._loopback_models(),
            task_overrides=self._config.task_overrides,
            preferred_provider=self._config.preferred_provider,
            preferred_model=self._config.preferred_model,
            custom_endpoint=self._config.custom_endpoint,
            fallback_to_local=self._config.fallback_to_local,
            prefer_local_server=self._config.prefer_local_server,
            auto_select_local_model=self._config.auto_select_local_model,
            allow_remote_media_upload=self._config.allow_remote_media_upload or media_consent,
        )

    def is_enabled(self, profile: TaskProfile = TaskProfile.FAST_STRUCTURED) -> bool:
        """True when policy is not deterministic and at least one candidate is currently usable."""
        if self._config.policy_mode == AiPolicyMode.DETERMINISTIC:
            return False
        return self.unavailable(profile) is None

    def unavailable(self, profile: TaskProfile = TaskProfile.FAST_STRUCTURED) -> str | None:
        if self._config.policy_mode == AiPolicyMode.DETERMINISTIC:
            return "AI policy mode is deterministic"
        routes = self.routes_for(profile)
        if not routes:
            return "no AI routes match the configured secrets or local device capabilities"
        now = self._now()
        reasons: list[str] = []
        with self._lock:
            can_paid = self._ledger.can_use_paid()
        for cand in routes:
            if cand.tier == RouteTier.PAID and not can_paid:
                reasons.append(f"{cand.model}: spend cap reached")
                continue
            with self._lock:
                if self._breaker.is_open(cand.settings.endpoint, cand.model, now):
                    rem = int(
                        self._breaker.remaining_cooldown(cand.settings.endpoint, cand.model, now)
                    )
                    reasons.append(f"{cand.model}: cooling down ({rem}s)")
                    continue
            engine = self._engine_for(cand.settings)
            if (why := engine.unavailable(cand.settings)) is None:
                return None
            reasons.append(f"{cand.model}: {why}")
        return "; ".join(reasons) if reasons else "no AI providers available"

    def identity(self, profile: TaskProfile = TaskProfile.FAST_STRUCTURED) -> str:
        routes = self.routes_for(profile)
        if not routes:
            return "ai-router/deterministic"
        head = routes[0]
        ident = self._engine_for(head.settings).identity(head.settings)
        return f"{ident.name}/{ident.version}/{ident.model}"

    # --- paid work outside the text router (image generation) ----------------------------------

    def can_spend(self, estimated_usd: float) -> bool:
        """True while the daily and per-run budgets still have room for ``estimated_usd``."""
        with self._lock:
            self._ledger.roll_day_if_needed(self._today())
            return self._ledger.can_use_paid(estimated_usd)

    def record_spend(self, provider: str, model: str, purpose: str, cost_usd: float) -> None:
        """Book paid work done elsewhere into the same ledger (and the persistent store)."""
        record = SpendRecord(
            day_utc=self._today(),
            run_id=self._run_id,
            provider=provider,
            model=model,
            route_tier=RouteTier.PAID,
            task_profile=purpose,
            prompt_tokens=0,
            completion_tokens=0,
            cost_usd=max(0.0, cost_usd),
        )
        with self._lock:
            self._ledger.record_spend(record)
        if self._spend_repo is not None:
            self._spend_repo.record(record)
        _log.info(
            "Paid work recorded", provider=provider, model=model, purpose=purpose, cost_usd=cost_usd
        )

    def status(self) -> AiRouterStatus:
        caps = self._device_caps()
        loopback = self._loopback_models()
        locals_ranked = select_local_candidates(
            caps,
            loopback_models=loopback,
            prefer_local_server=self._config.prefer_local_server,
            auto_select_local_model=self._config.auto_select_local_model,
        )
        local_head = locals_ranked[0] if locals_ranked else None
        with self._lock:
            self._ledger.roll_day_if_needed(self._today())
            return AiRouterStatus(
                preset=self._config.preset,
                policy_mode=self._config.policy_mode,
                device_caps=caps,
                local_fallback_model=local_head.model if local_head else None,
                local_fallback_via_server=bool(
                    local_head is not None and local_head.settings.endpoint is not None
                ),
                provider_health=self._breaker.snapshot(),
                run_spend_usd=self._ledger.run_spend_usd,
                daily_spend_usd=self._ledger.daily_spend_usd,
                per_run_budget_usd=self._ledger.per_run_budget_usd,
                daily_budget_usd=self._ledger.daily_budget_usd,
                budget_downgraded=not self._ledger.can_use_paid(),
                soft_warning_active=(
                    self._ledger.soft_warned_daily or self._ledger.soft_warned_run
                ),
                cache_hits=self._ledger.cache_hits,
                total_calls=self._ledger.call_count,
            )

    def generate_for_task(
        self,
        profile: TaskProfile,
        system: str,
        user: str,
        cancellation: CancellationToken,
        *,
        validator: TextValidationFn | None = None,
        cache_key: str | None = None,
        source_asset_id: str | None = None,
        prompt_version: str = "1",
        schema_version: str = "1",
        images: Sequence[ImageFramePart] = (),
        media_consent: bool = False,
        remote_policy: RemotePolicy = RemotePolicy.ALLOWED,
        avoid_families: Collection[str] = (),
    ) -> TextGenerationOutcome:
        """Execute task-profiled generation with cache reuse, failover, and budget enforcement.

        ``media_consent``: the caller's feature has the owner's own permission to send these
        images to a remote model (the global ``allow_remote_media_upload`` stays as it is).
        ``remote_policy``: the project's limit on hosted routes; it applies to every route of
        the failover, not only the first. ``avoid_families``: model makers to skip (a checker
        must not be of the writer's family); used only while another route is left."""
        cancellation.raise_if_cancelled()
        resolved_key = self._resolve_cache_key(
            profile=profile,
            system=system,
            user=user,
            prompt_version=prompt_version,
            schema_version=schema_version,
            cache_key=cache_key,
            has_images=bool(images),
            remote_policy=remote_policy,
            avoid_families=avoid_families,
        )
        if resolved_key is not None and self._cache is not None:
            cached = self._cache.get(resolved_key, source_asset_id=source_asset_id)
            if cached is not None and (validator is None or validator(cached.text) is None):
                with self._lock:
                    self._ledger.record_cache_hit()
                return TextGenerationOutcome(text=cached.text, provenance=cached.provenance)

        routes = apply_remote_policy(
            self.routes_for(profile, media_consent=media_consent), remote_policy
        )
        if avoid_families:
            avoided = {f.casefold() for f in avoid_families}
            others = tuple(r for r in routes if model_family(r.model) not in avoided)
            routes = others or routes
        if not routes:
            raise ExternalSystemError(
                "No AI routes available under current policy",
                user_message="No configured AI providers or local fallback models are available.",
            )

        failures: list[tuple[RouteCandidate, str]] = []
        downgraded = False
        attempts = 0

        for cand in routes:
            cancellation.raise_if_cancelled()
            if images and (
                (
                    cand.settings.endpoint is not None
                    and cand.tier != RouteTier.LOCAL
                    and not (self._config.allow_remote_media_upload or media_consent)
                )
                or not cand.cost_spec.supports_vision
            ):
                continue

            now = self._now()
            with self._lock:
                self._ledger.roll_day_if_needed(self._today())
                if cand.tier == RouteTier.PAID and not self._ledger.can_use_paid():
                    downgraded = True
                    continue
                if self._breaker.is_open(cand.settings.endpoint, cand.model, now):
                    continue

            self._wait_for_window(cand, cancellation)
            attempts += 1
            try:
                reply = self._invoke_candidate(cand, system, user, images, cancellation)
            except ExternalSystemError as exc:
                self._trip_breaker(cand, exc)
                failures.append((cand, exc.user_message))
                continue

            if not reply.text.strip():
                self._book_spend(cand, profile, reply)
                self._record_invalid_output(cand, "empty reply")
                failures.append((cand, "Model returned empty output"))
                continue

            if validator is not None and (validation_error := validator(reply.text)) is not None:
                self._book_spend(cand, profile, reply)
                self._record_invalid_output(cand, validation_error)
                _log.warning(
                    "Model reply failed schema/domain validation, failing over",
                    provider=cand.provider,
                    model=cand.model,
                    reason=validation_error[:160],
                )
                failures.append((cand, f"Validation failed: {validation_error}"))
                continue

            provenance = self._record_success(
                cand=cand,
                profile=profile,
                reply=reply,
                attempts=attempts,
                downgraded=downgraded,
            )
            outcome = TextGenerationOutcome(text=reply.text, provenance=provenance)
            if resolved_key is not None and self._cache is not None and not images:
                self._cache.put(
                    resolved_key,
                    CachedAiReply(text=reply.text, provenance=provenance),
                    source_asset_id=source_asset_id,
                )
            return outcome

        summary = (
            "; ".join(f"{c.provider}/{c.model}: {err}" for c, err in failures)
            or "all routes skipped"
        )
        raise ExternalSystemError(
            f"All AI routes failed for {profile.value}: {summary}",
            user_message=(
                failures[0][1]
                if failures
                else "No eligible AI providers could complete this request."
            ),
            details={
                "task_profile": profile.value,
                "downgraded_due_to_budget": downgraded,
                "failures": [
                    {"provider": c.provider, "model": c.model, "error": err} for c, err in failures
                ],
            },
        )

    def _wait_for_window(self, cand: RouteCandidate, cancellation: CancellationToken) -> None:
        if cand.provider != "openrouter":
            return
        while True:
            with self._lock:
                wait = self._window.reserve(cand.settings.endpoint, cand.model, self._now())
            if wait <= 0:
                return
            _log.info("Waiting for the per-model request window", model=cand.model, seconds=wait)
            if cancellation.wait(min(wait, 5.0)):
                cancellation.raise_if_cancelled()

    def _engine_for(self, settings: LlmSettings) -> LanguageModel:
        return self._local if settings.endpoint is None else self._served

    def _invoke_candidate(
        self,
        cand: RouteCandidate,
        system: str,
        user: str,
        images: Sequence[ImageFramePart],
        cancellation: CancellationToken,
    ) -> LlmReply:
        engine = self._engine_for(cand.settings)
        if images and isinstance(engine, MultimodalLanguageModel):
            return engine.complete_multimodal(system, user, images, cand.settings, cancellation)
        return engine.complete(system, user, cand.settings, cancellation)

    def _trip_breaker(self, cand: RouteCandidate, exc: ExternalSystemError) -> None:
        details = exc.details or {}
        status_raw = details.get("status")
        status = int(status_raw) if isinstance(status_raw, int) else None
        retry_raw = details.get("retry_after")
        retry_str = str(retry_raw) if retry_raw is not None else None
        if cand.settings.endpoint is None and status is None:
            kind = CircuitFailureKind.LOCAL_UNAVAILABLE
            retry_s: float | None = None
        else:
            kind, retry_s = classify_http_failure(status, retry_str)
        now = self._now()
        with self._lock:
            cooldown = self._breaker.record_failure(
                cand.provider,
                cand.settings.endpoint,
                cand.model,
                kind,
                now,
                retry_after_seconds=retry_s,
                message=exc.user_message,
            )
        _log.warning(
            "AI route placed on cooldown",
            provider=cand.provider,
            model=cand.model,
            failure_kind=kind.value,
            cooldown_seconds=round(cooldown, 1),
        )

    def _record_invalid_output(self, cand: RouteCandidate, reason: str) -> None:
        now = self._now()
        with self._lock:
            self._breaker.record_failure(
                cand.provider,
                cand.settings.endpoint,
                cand.model,
                CircuitFailureKind.INVALID_OUTPUT,
                now,
                message=reason,
            )

    def _book_spend(
        self, cand: RouteCandidate, profile: TaskProfile, reply: LlmReply
    ) -> tuple[int, int, float, bool]:
        """Book a reply's cost, refused ones too: the provider bills every answer it sends."""
        p_toks = reply.prompt_tokens if reply.prompt_tokens is not None else 0
        c_toks = reply.completion_tokens if reply.completion_tokens is not None else 0
        billed = reply.cost_usd is not None
        cost = (
            reply.cost_usd
            if reply.cost_usd is not None
            else estimate_cost_usd(p_toks, c_toks, cand.cost_spec)
        )
        record = SpendRecord(
            day_utc=self._today(),
            run_id=self._run_id,
            provider=cand.provider,
            model=cand.model,
            route_tier=cand.tier,
            task_profile=profile.value,
            prompt_tokens=p_toks,
            completion_tokens=c_toks,
            cost_usd=cost,
        )
        with self._lock:
            soft_hit, hard_hit = self._ledger.record_spend(record)
            run_spend = self._ledger.run_spend_usd
            daily_spend = self._ledger.daily_spend_usd
        if self._spend_repo is not None:
            self._spend_repo.record(record)
        if soft_hit:
            _log.warning(
                "AI spend reached soft warning threshold",
                run_spend_usd=round(run_spend, 4),
                daily_spend_usd=round(daily_spend, 4),
            )
        if hard_hit and not self._last_downgraded:
            self._last_downgraded = True
            _log.warning(
                "AI spend cap reached; future calls downgrade to free/local tiers",
                run_spend_usd=round(run_spend, 4),
                daily_spend_usd=round(daily_spend, 4),
            )
        return p_toks, c_toks, cost, billed

    def _record_success(
        self,
        *,
        cand: RouteCandidate,
        profile: TaskProfile,
        reply: LlmReply,
        attempts: int,
        downgraded: bool,
    ) -> ExecutionProvenance:
        p_toks, c_toks, cost, billed = self._book_spend(cand, profile, reply)
        with self._lock:
            self._breaker.record_success(cand.provider, cand.settings.endpoint, cand.model)
        return ExecutionProvenance(
            provider=cand.provider,
            model=cand.model,
            route_tier=cand.tier,
            task_profile=profile,
            device=cand.device_hint,
            prompt_tokens=p_toks,
            completion_tokens=c_toks,
            cost_usd=cost,
            cache_hit=False,
            attempts=attempts,
            downgraded_due_to_budget=downgraded,
            cost_source="billed" if billed else "estimate",
            served_model=reply.served_model,
            served_provider=reply.served_provider,
        )

    def _resolve_cache_key(
        self,
        *,
        profile: TaskProfile,
        system: str,
        user: str,
        prompt_version: str,
        schema_version: str,
        cache_key: str | None,
        has_images: bool,
        remote_policy: RemotePolicy = RemotePolicy.ALLOWED,
        avoid_families: Collection[str] = (),
    ) -> str | None:
        if has_images or self._cache is None:
            return None
        payload = json.dumps(
            {
                "profile": profile.value,
                "preset": self._config.preset.value,
                "remote_policy": remote_policy.value,
                "avoid": sorted(avoid_families),
                "prompt_version": prompt_version,
                "schema_version": schema_version,
                "override": (self._config.task_overrides or {}).get(profile.value),
                "cache_key": cache_key,
                "system": system,
                "user": user,
            },
            sort_keys=True,
            ensure_ascii=True,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def json_object_validator(required_keys: Sequence[str] = ()) -> TextValidationFn:
    """Validate that a model reply parses as a JSON object containing ``required_keys``."""

    def _check(text: str) -> str | None:
        stripped = text.strip()
        if stripped.startswith("```"):
            lines = stripped.splitlines()
            if len(lines) >= 2 and lines[0].startswith("```"):
                lines = lines[1:-1] if lines[-1].strip().startswith("```") else lines[1:]
                stripped = "\n".join(lines).strip()
        try:
            parsed = json.loads(stripped)
        except ValueError as exc:
            return f"invalid JSON: {exc}"
        if not isinstance(parsed, dict):
            return "expected JSON object"
        missing = [key for key in required_keys if key not in parsed]
        if missing:
            return f"missing keys: {', '.join(missing)}"
        return None

    return _check
