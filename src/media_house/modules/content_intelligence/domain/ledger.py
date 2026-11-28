"""Pure domain circuit-breaker health tracking and USD spend ledger."""

from dataclasses import dataclass, field
from enum import StrEnum

from media_house.modules.content_intelligence.domain.routing import (
    ProviderCostSpec,
    RouteTier,
    TaskProfile,
)
from media_house.shared.types.ai import AiPolicyMode, AiPreset, DeviceCapabilities

_MILLION = 1_000_000.0


class CircuitFailureKind(StrEnum):
    """Reason an endpoint + model was placed on temporary cooldown."""

    RATE_LIMIT = "rate_limit"
    QUOTA_EXHAUSTED = "quota_exhausted"
    AUTH_DENIED = "auth_denied"
    SERVER_ERROR = "server_error"
    INVALID_OUTPUT = "invalid_output"
    LOCAL_UNAVAILABLE = "local_unavailable"


@dataclass(frozen=True, slots=True)
class ProviderHealthEntry:
    """Snapshot of one (endpoint, model) pair's circuit-breaker state."""

    provider: str
    endpoint: str
    model: str
    consecutive_failures: int = 0
    cooldown_until_monotonic: float = 0.0
    last_failure_kind: CircuitFailureKind | None = None
    last_error: str | None = None

    @property
    def healthy(self) -> bool:
        return self.consecutive_failures == 0

    def remaining_seconds(self, now_monotonic: float) -> float:
        return max(0.0, self.cooldown_until_monotonic - now_monotonic)


class RequestWindow:
    """Requests per model in a sliding minute, so a burst waits instead of drawing 429s.

    Measured 2026-11-17: a new OpenRouter account gets 20 requests per minute per model
    (HTTP 429 ``new-account-rpm``); 8 parallel fact checks hit it within seconds.
    """

    def __init__(self, per_minute: int) -> None:
        self.per_minute = per_minute
        self._sent: dict[tuple[str | None, str], list[float]] = {}

    def reserve(self, endpoint: str | None, model: str, now: float) -> float:
        """Seconds to wait before this request may go (0 = it is booked now)."""
        if self.per_minute <= 0:
            return 0.0
        key = (endpoint, model)
        recent = [t for t in self._sent.get(key, []) if now - t < 60.0]
        if len(recent) < self.per_minute:
            recent.append(now)
            self._sent[key] = recent
            return 0.0
        self._sent[key] = recent
        return max(0.0, 60.0 - (now - recent[0]))


class CircuitBreakerState:
    """Per-(endpoint, model) cooldown registry preventing repeated hits to dead routes."""

    def __init__(self) -> None:
        self._entries: dict[tuple[str, str], ProviderHealthEntry] = {}

    def is_open(self, endpoint: str | None, model: str, now_monotonic: float) -> bool:
        entry = self._entries.get((endpoint or "local", model))
        return entry is not None and entry.cooldown_until_monotonic > now_monotonic

    def remaining_cooldown(self, endpoint: str | None, model: str, now_monotonic: float) -> float:
        entry = self._entries.get((endpoint or "local", model))
        return 0.0 if entry is None else entry.remaining_seconds(now_monotonic)

    def record_success(self, provider: str, endpoint: str | None, model: str) -> None:
        key = (endpoint or "local", model)
        self._entries[key] = ProviderHealthEntry(
            provider=provider,
            endpoint=key[0],
            model=model,
            consecutive_failures=0,
            cooldown_until_monotonic=0.0,
        )

    def record_failure(
        self,
        provider: str,
        endpoint: str | None,
        model: str,
        kind: CircuitFailureKind,
        now_monotonic: float,
        *,
        retry_after_seconds: float | None = None,
        message: str | None = None,
    ) -> float:
        key = (endpoint or "local", model)
        prev = self._entries.get(key)
        failures = (prev.consecutive_failures if prev is not None else 0) + 1
        cooldown = _cooldown_seconds(kind, failures, retry_after_seconds)
        self._entries[key] = ProviderHealthEntry(
            provider=provider,
            endpoint=key[0],
            model=model,
            consecutive_failures=failures,
            cooldown_until_monotonic=now_monotonic + cooldown,
            last_failure_kind=kind,
            last_error=message[:160] if message else None,
        )
        return cooldown

    def snapshot(self) -> tuple[ProviderHealthEntry, ...]:
        return tuple(self._entries.values())


def _cooldown_seconds(
    kind: CircuitFailureKind, failures: int, retry_after_seconds: float | None
) -> float:
    if kind == CircuitFailureKind.AUTH_DENIED:
        return 3600.0
    if kind == CircuitFailureKind.QUOTA_EXHAUSTED:
        return 1800.0
    if kind == CircuitFailureKind.RATE_LIMIT:
        if retry_after_seconds is not None and retry_after_seconds > 0:
            return min(3600.0, retry_after_seconds)
        return float(min(900.0, 30.0 * (2 ** min(5, failures - 1))))
    if kind == CircuitFailureKind.INVALID_OUTPUT:
        # A refused answer is often our own strict check (a missing name, a wrong key), and the
        # caller asks again with the exact problem: only repeated refusals cool a route down.
        return 0.0 if failures < 3 else float(min(120.0, 20.0 * failures))
    if kind == CircuitFailureKind.LOCAL_UNAVAILABLE:
        return 60.0
    return float(min(300.0, 15.0 * (2 ** min(4, failures - 1))))


def classify_http_failure(
    status: int | None, retry_after_raw: str | None = None
) -> tuple[CircuitFailureKind, float | None]:
    """Map an HTTP status and optional Retry-After header to a circuit-breaker failure kind."""
    retry_after: float | None = None
    if retry_after_raw is not None:
        try:
            retry_after = float(retry_after_raw)
        except ValueError:
            retry_after = None
    if status == 402:
        return CircuitFailureKind.QUOTA_EXHAUSTED, retry_after
    if status in {401, 403}:
        return CircuitFailureKind.AUTH_DENIED, None
    if status == 429:
        return CircuitFailureKind.RATE_LIMIT, retry_after
    return CircuitFailureKind.SERVER_ERROR, retry_after


def estimate_cost_usd(
    prompt_tokens: int | None, completion_tokens: int | None, spec: ProviderCostSpec
) -> float:
    """Compute approximate USD cost for one completed request."""
    if spec.is_free:
        return 0.0
    p_toks = max(0, prompt_tokens or 0)
    c_toks = max(0, completion_tokens or 0)
    return (p_toks * spec.input_per_million_usd + c_toks * spec.output_per_million_usd) / _MILLION


@dataclass(frozen=True, slots=True)
class SpendRecord:
    """Single usage event persisted to the daily ledger."""

    day_utc: str
    run_id: str
    provider: str
    model: str
    route_tier: RouteTier
    task_profile: str
    prompt_tokens: int
    completion_tokens: int
    cost_usd: float


@dataclass
class SpendLedger:
    """Tracks session/run and daily USD spend and triggers soft warnings + paid downgrades."""

    day_utc: str
    daily_budget_usd: float = 2.0
    per_run_budget_usd: float = 0.5
    soft_warn_ratio: float = 0.8
    daily_spend_usd: float = 0.0
    run_spend_usd: float = 0.0
    call_count: int = 0
    cache_hits: int = 0
    soft_warned_daily: bool = False
    soft_warned_run: bool = False
    records: list[SpendRecord] = field(default_factory=list)

    def can_use_paid(self, estimated_next_usd: float = 0.0) -> bool:
        """True only while both daily and per-run caps retain headroom."""
        if self.daily_budget_usd <= 0.0 or self.per_run_budget_usd <= 0.0:
            return False
        return (
            self.daily_spend_usd + estimated_next_usd < self.daily_budget_usd
            and self.run_spend_usd + estimated_next_usd < self.per_run_budget_usd
        )

    def roll_day_if_needed(self, current_day_utc: str) -> None:
        if current_day_utc != self.day_utc:
            self.day_utc = current_day_utc
            self.daily_spend_usd = 0.0
            self.soft_warned_daily = False

    def record_spend(self, record: SpendRecord) -> tuple[bool, bool]:
        """Add ``record`` and return ``(hit_soft_warning, hit_hard_cap)``."""
        self.roll_day_if_needed(record.day_utc)
        self.daily_spend_usd += max(0.0, record.cost_usd)
        self.run_spend_usd += max(0.0, record.cost_usd)
        self.call_count += 1
        self.records.append(record)

        soft_triggered = False
        if (
            self.daily_budget_usd > 0
            and not self.soft_warned_daily
            and self.daily_spend_usd >= self.daily_budget_usd * self.soft_warn_ratio
        ):
            self.soft_warned_daily = True
            soft_triggered = True
        if (
            self.per_run_budget_usd > 0
            and not self.soft_warned_run
            and self.run_spend_usd >= self.per_run_budget_usd * self.soft_warn_ratio
        ):
            self.soft_warned_run = True
            soft_triggered = True

        hard_cap = not self.can_use_paid()
        return soft_triggered, hard_cap

    def record_cache_hit(self) -> None:
        self.cache_hits += 1


@dataclass(frozen=True, slots=True)
class ExecutionProvenance:
    """Exact execution metadata recorded alongside AI outputs and MediaLibrary documents."""

    provider: str
    model: str
    route_tier: RouteTier
    task_profile: TaskProfile
    device: str
    prompt_tokens: int
    completion_tokens: int
    cost_usd: float
    cache_hit: bool = False
    attempts: int = 1
    downgraded_due_to_budget: bool = False
    #: ``"billed"`` when ``cost_usd`` is what the provider charged, ``"estimate"`` when it comes
    #: from the catalog price (measured 2026-11-17: estimates were off by 0.3x to 4x).
    cost_source: str = "estimate"
    #: Model and upstream provider that actually answered, when the provider said.
    served_model: str | None = None
    served_provider: str | None = None


@dataclass(frozen=True, slots=True)
class AiRouterStatus:
    """Read-only status snapshot exposed to callers and Control Center."""

    preset: AiPreset
    policy_mode: AiPolicyMode
    device_caps: DeviceCapabilities
    local_fallback_model: str | None
    local_fallback_via_server: bool
    provider_health: tuple[ProviderHealthEntry, ...]
    run_spend_usd: float
    daily_spend_usd: float
    per_run_budget_usd: float
    daily_budget_usd: float
    budget_downgraded: bool
    soft_warning_active: bool
    cache_hits: int
    total_calls: int
