"""Configuration and execution profiles. Everything here is part of a result's identity.

Profiles describe measurable differences in work, not labels:

* ``fast``      lexical similarity only, no language model, few neighbours per sentence.
* ``standard``  sentence embeddings when an engine is available (lexical otherwise) and the
                language model only for passages the deterministic pass leaves ambiguous, with
                one passage of preceding context per request.
* ``deep``      more neighbours per sentence, a wider similarity window, a language-model pass
                over every passage with two passages of preceding context per request, so the
                model can see (and link to) content further back.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, replace
from enum import StrEnum
from typing import TYPE_CHECKING, Any, Final

from media_house.modules.content_intelligence.domain.errors import InvalidConfiguration
from media_house.modules.content_intelligence.domain.values import (
    PROCESSING_VERSION,
    VOCABULARY_VERSION,
)

if TYPE_CHECKING:
    from collections.abc import Collection

type Json = str | int | float | bool | list[Json] | dict[str, Json] | None

LOOPBACK_HOSTS: Final = frozenset({"127.0.0.1", "localhost", "::1"})


class Profile(StrEnum):
    FAST = "fast"
    STANDARD = "standard"
    DEEP = "deep"


class LlmScope(StrEnum):
    NONE = "none"
    AMBIGUOUS = "ambiguous"  # segments the deterministic pass could not classify or summarise
    ALL = "all"


@dataclass(frozen=True, slots=True)
class ProfileSettings:
    name: Profile
    prefer_embeddings: bool
    #: Units on each side of a gap compared by the segmentation.
    similarity_window: int
    #: Nearest neighbours kept per unit for redundancy and uniqueness.
    neighbours_k: int
    llm_scope: LlmScope
    #: Preceding passages shown to the language model as read-only context in each request.
    context_segments: int
    max_relationships: int


PROFILES: Final = {
    Profile.FAST: ProfileSettings(Profile.FAST, False, 3, 4, LlmScope.NONE, 1, 400),
    Profile.STANDARD: ProfileSettings(Profile.STANDARD, True, 4, 8, LlmScope.AMBIGUOUS, 1, 1500),
    Profile.DEEP: ProfileSettings(Profile.DEEP, True, 5, 16, LlmScope.ALL, 2, 4000),
}


@dataclass(frozen=True, slots=True)
class Thresholds:
    """The tunable numbers behind segmentation, redundancy and the scores."""

    #: Smallest leaf segment, in sentences.
    min_segment_units: int = 3
    #: A gap this long before a sentence adds boundary evidence (it is evidence, never a cut).
    pause_evidence_seconds: float = 1.2
    #: Depth-score cut-offs (in standard deviations above the mean depth).
    topic_depth_sigma: float = 0.5
    section_depth_sigma: float = 1.2
    leaf_depth_sigma: float = -0.2
    #: Similarity at which two sentences count as semantic overlap, per similarity kind.
    overlap_lexical: float = 0.55
    overlap_embedding: float = 0.80
    #: Shingle overlap at which an overlap counts as near-verbatim repetition.
    near_verbatim: float = 0.80
    #: A sentence longer than this is split at pauses or clause punctuation.
    max_sentence_words: int = 60
    #: How far ahead (in sentences) a question may still be answered.
    answer_horizon: int = 40
    #: Sentences picked for an extractive summary, per level.
    summary_sentences_segment: int = 1
    summary_sentences_topic: int = 2
    summary_sentences_recording: int = 4
    key_takeaways: int = 5


@dataclass(frozen=True, slots=True)
class EmbeddingSettings:
    #: A sentence-embedding model name or local directory; ``None`` selects lexical similarity.
    model: str | None = None
    device: str = "auto"  # auto | cpu | cuda
    batch_size: int = 64


@dataclass(frozen=True, slots=True)
class LlmSettings:
    """Which instruct model to use and how.

    ``endpoint=None`` runs ``model`` (a Hugging Face repo name or a folder) in this process.
    With an ``endpoint`` the model is served by an OpenAI-compatible chat API instead (Ollama,
    llama.cpp server, vLLM); ``model`` is then the name that server knows.
    """

    model: str = ""
    endpoint: str | None = None
    timeout_seconds: float = 120.0
    max_output_tokens: int = 1500
    temperature: float = 0.0
    seed: int | None = 7
    #: Only with this set may the endpoint be another machine. Transcripts then leave this one.
    allow_remote_endpoint: bool = False
    #: Name of the secret holding the bearer API key (``MEDIA_HOUSE_SECRET_<NAME>``, lower-case
    #: here, e.g. ``groq_api_key``). ``None`` sends no key (local servers need none).
    api_key_secret: str | None = None
    #: Attempts per request; 429 and 5xx answers are retried, honouring ``Retry-After``.
    max_attempts: int = 3
    #: Ordered backup models/providers tried when this provider hits a quota, rate limit or error.
    fallbacks: tuple[LlmSettings, ...] = ()
    #: OpenRouter only. ``"off"`` switches the model's own thinking off; ``"minimal"``, ``"low"``,
    #: ``"medium"``, ``"high"`` set its effort; ``None`` sends nothing. Measured 2026-11-17
    #: (docs/model-selection MS-05): with nothing sent, Claude Haiku 5.5 thinks until the whole
    #: output budget is used and returns an empty answer on long prompts.
    reasoning: str | None = None
    #: OpenRouter only: answer only from providers with zero data retention that do not train on
    #: prompts (``provider: {zdr: true, data_collection: "deny"}``).
    zero_data_retention: bool = False


#: Values :attr:`LlmSettings.reasoning` accepts.
REASONING_LEVELS: Final = frozenset({"off", "minimal", "low", "medium", "high"})


@dataclass(frozen=True, slots=True)
class LlmProvider:
    """Where an OpenAI-compatible provider answers and which secret holds its key."""

    endpoint: str
    api_key_secret: str | None


#: Known OpenAI-compatible chat providers. The model id is always chosen by the caller (they
#: change too often to default here). Every one but ``ollama`` is remote: text leaves the machine.
LLM_PROVIDERS: Final[dict[str, LlmProvider]] = {
    "groq": LlmProvider("https://api.groq.com/openai/v1", "groq_api_key"),
    "cerebras": LlmProvider("https://api.cerebras.ai/v1", "cerebras_api_key"),
    "openrouter": LlmProvider("https://openrouter.ai/api/v1", "openrouter_api_key"),
    "gemini": LlmProvider(
        "https://generativelanguage.googleapis.com/v1beta/openai", "gemini_api_key"
    ),
    "ollama": LlmProvider("http://127.0.0.1:11434/v1", None),
}

#: Hosted models answer fast and bill by use, so they get room for a full script.
REMOTE_MAX_OUTPUT_TOKENS: Final = 16_000
REMOTE_TIMEOUT_SECONDS: Final = 300.0

#: Recommended default model per provider preset (verified JSON-capable models).
DEFAULT_REMOTE_MODELS: Final[dict[str, str]] = {
    "gemini": "gemini-3.5-flash-lite",
    "groq": "openai/gpt-oss-120b",
    "openrouter": "nvidia/nemotron-3-ultra-550b-a55b:free",
    "cerebras": "gpt-oss-120b",
    "ollama": "qwen2.5:7b-instruct",
}

#: Free-tier failover order: high-TPM permanent free primary -> fast backup -> free router.
RECOMMENDED_PROVIDER_ORDER: Final[tuple[tuple[str, str], ...]] = (
    ("gemini", "gemini-3.5-flash-lite"),
    ("groq", "openai/gpt-oss-120b"),
    ("openrouter", "nvidia/nemotron-3-ultra-550b-a55b:free"),
    ("openrouter", "openrouter/free"),
    ("cerebras", "gpt-oss-120b"),
)


def _remote_budget(is_remote: bool) -> dict[str, Any]:
    if not is_remote:
        return {}
    return {
        "max_output_tokens": REMOTE_MAX_OUTPUT_TOKENS,
        "timeout_seconds": REMOTE_TIMEOUT_SECONDS,
    }


def provider_llm_settings(
    provider: str,
    model: str | None = None,
    *,
    allow_remote_endpoint: bool = True,
    max_attempts: int = 3,
) -> LlmSettings:
    """Build :class:`LlmSettings` for a named preset in :data:`LLM_PROVIDERS`."""
    preset = LLM_PROVIDERS.get(provider)
    if preset is None:
        raise InvalidConfiguration(f"Unknown LLM provider {provider!r}")
    chosen_model = (model or DEFAULT_REMOTE_MODELS.get(provider, "")).strip()
    is_remote = provider != "ollama"
    return LlmSettings(
        model=chosen_model,
        endpoint=preset.endpoint,
        # A whole spoken script is thousands of tokens: the default 1500 cut every answer off in
        # the middle of the JSON, so the script step silently fell back to its template.
        **_remote_budget(is_remote),
        allow_remote_endpoint=allow_remote_endpoint and is_remote,
        api_key_secret=preset.api_key_secret,
        seed=None if provider == "gemini" else 7,
        max_attempts=max_attempts,
    )


def build_llm_chain(
    available_secrets: Collection[str],
    *,
    preferred_provider: str = "auto",
    preferred_model: str | None = None,
    custom_endpoint: str | None = None,
    local_fallback_model: str | None = None,
) -> LlmSettings | None:
    """Build primary + backup :class:`LlmSettings` from configured secrets and preference."""
    mode = preferred_provider.strip().lower() or "auto"
    if mode == "local":
        model = preferred_model or local_fallback_model
        return LlmSettings(model=model) if model else None

    candidates: list[LlmSettings] = []
    if custom_endpoint:
        secret = LLM_PROVIDERS[mode].api_key_secret if mode in LLM_PROVIDERS else None
        candidates.append(
            LlmSettings(
                model=(preferred_model or DEFAULT_REMOTE_MODELS.get(mode, "")).strip(),
                endpoint=custom_endpoint,
                allow_remote_endpoint=True,
                api_key_secret=secret,
            )
        )
    elif mode != "auto":
        candidates.append(provider_llm_settings(mode, preferred_model))

    if mode != "ollama":
        for provider, default_model in RECOMMENDED_PROVIDER_ORDER:
            secret = LLM_PROVIDERS[provider].api_key_secret
            if secret is None or secret in available_secrets:
                entry = provider_llm_settings(provider, default_model)
                if not any(
                    c.endpoint == entry.endpoint and c.model == entry.model for c in candidates
                ):
                    candidates.append(entry)

    if not candidates:
        return None
    if mode == "auto" and preferred_model:
        candidates[0] = replace(candidates[0], model=preferred_model)
    if local_fallback_model:
        candidates.append(LlmSettings(model=local_fallback_model))
    return replace(candidates[0], fallbacks=tuple(candidates[1:]))


@dataclass(frozen=True, slots=True)
class ContentConfig:
    profile: Profile = Profile.STANDARD
    #: Overrides the transcript's language tag (``None`` = use the transcript's).
    language: str | None = None
    thresholds: Thresholds = field(default_factory=Thresholds)
    embedding: EmbeddingSettings = field(default_factory=EmbeddingSettings)
    #: ``None`` = the language model is not used.
    llm: LlmSettings | None = None
    #: Largest transcript analysed, in sentences (bounded work; larger input is refused).
    max_units: int = 40_000
    #: Largest prompt body sent to the language model, in characters.
    max_chunk_chars: int = 6_000

    @property
    def settings(self) -> ProfileSettings:
        return PROFILES[self.profile]

    def validate(self) -> None:
        t = self.thresholds
        problems = [
            (t.min_segment_units < 1, "min_segment_units must be at least 1"),
            (not 0.0 < t.overlap_lexical <= 1.0, "overlap_lexical must be in (0, 1]"),
            (not 0.0 < t.overlap_embedding <= 1.0, "overlap_embedding must be in (0, 1]"),
            (self.max_units < 1, "max_units must be positive"),
            (self.max_chunk_chars < 500, "max_chunk_chars must be at least 500"),
            (self.embedding.batch_size < 1, "embedding batch_size must be positive"),
            (self.embedding.device not in {"auto", "cpu", "cuda"}, "unknown embedding device"),
        ]
        if (llm := self.llm) is not None:
            problems.extend(_llm_problems(llm))
        for failed, message in problems:
            if failed:
                raise InvalidConfiguration(message)

    def analysis_fingerprint(self) -> dict[str, Json]:
        """What decides the deterministic part of a result (not the engines: they add their own)."""
        return {
            "processing_version": PROCESSING_VERSION,
            "vocabulary_version": VOCABULARY_VERSION,
            "profile": self.profile.value,
            "profile_settings": _plain(asdict(self.settings)),
            "language": self.language,
            "thresholds": _plain(asdict(self.thresholds)),
            "max_units": self.max_units,
        }


def _llm_problems(llm: LlmSettings) -> list[tuple[bool, str]]:
    problems: list[tuple[bool, str]] = []
    stack = [llm]
    seen: set[int] = set()
    while stack:
        current = stack.pop()
        ident = id(current)
        if ident in seen:
            continue
        seen.add(ident)
        problems.extend(
            [
                (not current.model, "llm.model must name a model"),
                (current.max_output_tokens < 64, "llm.max_output_tokens is too small"),
                (current.timeout_seconds <= 0, "llm.timeout_seconds must be positive"),
                (not 1 <= current.max_attempts <= 10, "llm.max_attempts must be 1-10"),
                (
                    current.reasoning is not None and current.reasoning not in REASONING_LEVELS,
                    "llm.reasoning must be one of off, minimal, low, medium, high",
                ),
            ]
        )
        stack.extend(current.fallbacks)
    return problems


def _plain(value: object) -> Json:
    """``asdict`` output with enums reduced to their values (JSON-safe, stable)."""
    if isinstance(value, dict):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_plain(v) for v in value]
    if isinstance(value, StrEnum):
        return value.value
    if isinstance(value, str | int | float | bool) or value is None:
        return value
    raise InvalidConfiguration(f"cannot fingerprint {type(value).__name__}")
