"""The Content Intelligence PUBLIC API for other modules.

Other modules may import this file (and only this file) from ``content_intelligence``.

``ContentAnalyzer.execute`` is blocking (it may ask Audio Intelligence for a transcript, run an
embedding model and call a language model): run it as a job. It returns a typed
``ContentAnalysis`` that UNDERSTANDS the recording (topics, key information, relationships,
scores, opportunities). Every score is advisory evidence, never an edit decision.
``created`` is ``False`` when the identical result already existed.

    result = analyzer.execute(AnalyzeContentCommand(source_asset_id=clip_id), ctx)
    if isinstance(result, Ok):
        analysis = result.value.analysis
        clips = highlights(analysis, minimum=0.6, limit=5)
        for segment in clips:
            ev = evidence_for(analysis, segment.segment_id)   # context a clip needs

Stored results are read without recomputation through ``ContentCatalog``.
"""

from typing import Protocol

from media_house.modules.content_intelligence.application.analyze_content import (
    AnalyzeContentCommand,
    AnalyzeContentError,
    AudioUse,
    CacheLayer,
    ContentAnalysisResult,
    VideoUse,
)
from media_house.modules.content_intelligence.application.ports import ImageFramePart
from media_house.modules.content_intelligence.application.router import (
    TextGenerationOutcome,
    TextValidationFn,
    json_object_validator,
)
from media_house.modules.content_intelligence.domain.commerce import (
    CommerceFact,
    CommerceKind,
    commerce_facts,
)
from media_house.modules.content_intelligence.domain.config import (
    PROFILES,
    ContentConfig,
    EmbeddingSettings,
    LlmScope,
    LlmSettings,
    Profile,
    ProfileSettings,
    Thresholds,
)
from media_house.modules.content_intelligence.domain.decisions import (
    DEFAULT_DECISION_MODEL,
    ChoiceQuestion,
    DecisionAnswer,
    DecisionOutcome,
    DecisionQuestion,
    DecisionQuestions,
    NoulQuestion,
)
from media_house.modules.content_intelligence.domain.errors import (
    ContentIntelligenceError,
    InvalidAnalysis,
    InvalidAnalysisDocument,
    InvalidConfiguration,
    InvalidTranscriptInput,
    TranscriptUnavailable,
)
from media_house.modules.content_intelligence.domain.ledger import (
    AiRouterStatus,
    CircuitFailureKind,
    ExecutionProvenance,
    ProviderHealthEntry,
)
from media_house.modules.content_intelligence.domain.model import (
    Boundary,
    ContentAnalysis,
    Evidence,
    InputRecord,
    KeyItem,
    Observation,
    Opportunity,
    Provenance,
    Ref,
    Relationship,
    RhetoricalMarker,
    RoleLabel,
    Score,
    SemanticSegment,
    SourceRecord,
    StageReport,
    Summary,
    Topic,
)
from media_house.modules.content_intelligence.domain.query import (
    SegmentEvidence,
    evidence_for,
    highlights,
    key_items,
    opportunities,
    ranked,
    redundancy_links,
    related_segments,
    relationships_of,
    removal_candidates,
    segments_between,
    segments_of_topic,
    standalone_candidates,
    topics_at,
)
from media_house.modules.content_intelligence.domain.references import (
    Designation,
    Reference,
    ReferenceKind,
    ReferenceState,
    designations,
    resolve_in_texts,
    resolve_references,
)
from media_house.modules.content_intelligence.domain.routing import (
    RemotePolicy,
    RouteTier,
    TaskProfile,
    model_family,
)
from media_house.modules.content_intelligence.domain.serialization import (
    analysis_from_json,
    analysis_to_json,
)
from media_house.modules.content_intelligence.domain.source import (
    SourceSegment,
    SourceTranscript,
    SourceWord,
)
from media_house.modules.content_intelligence.domain.span import Span
from media_house.modules.content_intelligence.domain.stance import Stance, stance_of
from media_house.modules.content_intelligence.domain.units import Unit
from media_house.modules.content_intelligence.domain.validation import validate_analysis
from media_house.modules.content_intelligence.domain.values import (
    PROCESSING_VERSION,
    SCHEMA_VERSION,
    VOCABULARY_VERSION,
    Adds,
    GraphicKind,
    KeyKind,
    Method,
    OpportunityKind,
    Origin,
    RelationKind,
    ResultState,
    RhetoricalKind,
    Role,
    ScoreName,
    SegmentLevel,
    StageState,
    TimeBasis,
    VisualCategory,
)
from media_house.modules.media_library.application.contracts import MediaAssetDto, MediaError
from media_house.shared.concurrency import CancellationToken, JobContext
from media_house.shared.errors import Result
from media_house.shared.types.ai import (
    AiPolicyMode,
    AiPreset,
    DeviceCapabilities,
    GpuPressureSnapshot,
    HardwareTier,
)


class ContentAnalyzer(Protocol):
    """Analyse a recording (or a supplied transcript) into a ``ContentAnalysis``."""

    def execute(
        self,
        command: AnalyzeContentCommand,
        ctx: JobContext,
    ) -> Result[ContentAnalysisResult, AnalyzeContentError]: ...


class ContentCatalog(Protocol):
    """Read stored analyses. Nothing is computed."""

    def latest(
        self, asset_id: str
    ) -> Result[
        tuple[ContentAnalysis, MediaAssetDto] | None, MediaError | InvalidAnalysisDocument
    ]: ...

    def load(
        self, analysis_asset_id: str
    ) -> Result[ContentAnalysis, MediaError | InvalidAnalysisDocument]: ...


class TextEncoder(Protocol):
    """Short texts to multilingual sentence vectors (the engine Content Intelligence uses).

    ``unavailable`` says why it cannot run now (library, model files), else ``None``. Nothing is
    ever downloaded; ``identity`` names the engine and model for cache keys. Blocking.
    """

    def identity(self) -> str: ...

    def unavailable(self) -> str | None: ...

    def embed(self, texts: list[str], cancellation: CancellationToken) -> list[list[float]]: ...


class TextGenerator(Protocol):
    """A grounded-prompt chat model for other modules (the engine Content Intelligence uses).

    ``unavailable`` says why it cannot run now (library, model files), else ``None``. Nothing is
    ever downloaded; ``identity`` names the engine and model for cache keys. Blocking. Decoding is
    deterministic. Raises ``ExternalSystemError`` for a failure of the model runtime.
    """

    def identity(self) -> str: ...

    def unavailable(self) -> str | None: ...

    def generate(self, system: str, user: str, cancellation: CancellationToken) -> str: ...


class TaskTextGenerator(Protocol):
    """Task-profiled text and multimodal generation with budget caps and validation failover."""

    def is_enabled(self, profile: TaskProfile = TaskProfile.FAST_STRUCTURED) -> bool: ...

    def identity(self, profile: TaskProfile = TaskProfile.FAST_STRUCTURED) -> str: ...

    def unavailable(self, profile: TaskProfile = TaskProfile.FAST_STRUCTURED) -> str | None: ...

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
        images: tuple[ImageFramePart, ...] = (),
        media_consent: bool = False,
        remote_policy: RemotePolicy = RemotePolicy.ALLOWED,
        avoid_families: tuple[str, ...] = (),
    ) -> TextGenerationOutcome: ...


class DecisionService(Protocol):
    """Typed decision-model service (e.g. OpenRouter ``typesafe/jev-1.14``) for fast screening."""

    def is_enabled(self) -> bool: ...

    def unavailable(self) -> str | None: ...

    def identity(self) -> str: ...

    def decide(
        self,
        state: object,
        questions: DecisionQuestions,
        cancellation: CancellationToken,
        *,
        source_asset_id: str | None = None,
        prompt_version: str = "1",
        remote_policy: RemotePolicy = RemotePolicy.ALLOWED,
    ) -> DecisionOutcome: ...


class PaidSpend(Protocol):
    """The AI spend budget for paid work outside the text router (e.g. image generation)."""

    def can_spend(self, estimated_usd: float) -> bool: ...

    def record_spend(self, provider: str, model: str, purpose: str, cost_usd: float) -> None: ...


class AiStatusProvider(Protocol):
    """Read-only AI network routing, hardware tier, health, and spend ledger status."""

    def status(self) -> AiRouterStatus: ...


class GpuPressureProvider(Protocol):
    """Callable returning concurrent GPU pressure snapshot from pipeline orchestration."""

    def __call__(self) -> GpuPressureSnapshot: ...


class GpuPressureBridge(Protocol):
    """Receives live concurrent GPU lane pressure from orchestration."""

    def set_pressure_provider(self, provider: GpuPressureProvider | None) -> None: ...


__all__ = [
    "DEFAULT_DECISION_MODEL",
    "PROCESSING_VERSION",
    "PROFILES",
    "SCHEMA_VERSION",
    "VOCABULARY_VERSION",
    "Adds",
    "AiPolicyMode",
    "AiPreset",
    "AiRouterStatus",
    "AiStatusProvider",
    "AnalyzeContentCommand",
    "AnalyzeContentError",
    "AudioUse",
    "Boundary",
    "CacheLayer",
    "ChoiceQuestion",
    "CircuitFailureKind",
    "CommerceFact",
    "CommerceKind",
    "ContentAnalysis",
    "ContentAnalysisResult",
    "ContentAnalyzer",
    "ContentCatalog",
    "ContentConfig",
    "ContentIntelligenceError",
    "DecisionAnswer",
    "DecisionOutcome",
    "DecisionQuestion",
    "DecisionQuestions",
    "DecisionService",
    "Designation",
    "DeviceCapabilities",
    "EmbeddingSettings",
    "Evidence",
    "ExecutionProvenance",
    "GpuPressureBridge",
    "GpuPressureProvider",
    "GpuPressureSnapshot",
    "GraphicKind",
    "HardwareTier",
    "ImageFramePart",
    "InputRecord",
    "InvalidAnalysis",
    "InvalidAnalysisDocument",
    "InvalidConfiguration",
    "InvalidTranscriptInput",
    "KeyItem",
    "KeyKind",
    "LlmScope",
    "LlmSettings",
    "Method",
    "NoulQuestion",
    "Observation",
    "Opportunity",
    "OpportunityKind",
    "Origin",
    "PaidSpend",
    "Profile",
    "ProfileSettings",
    "Provenance",
    "ProviderHealthEntry",
    "Ref",
    "Reference",
    "ReferenceKind",
    "ReferenceState",
    "RelationKind",
    "Relationship",
    "RemotePolicy",
    "ResultState",
    "RhetoricalKind",
    "RhetoricalMarker",
    "Role",
    "RoleLabel",
    "RouteTier",
    "Score",
    "ScoreName",
    "SegmentEvidence",
    "SegmentLevel",
    "SemanticSegment",
    "SourceRecord",
    "SourceSegment",
    "SourceTranscript",
    "SourceWord",
    "Span",
    "StageReport",
    "StageState",
    "Stance",
    "Summary",
    "TaskProfile",
    "TaskTextGenerator",
    "TextEncoder",
    "TextGenerationOutcome",
    "TextGenerator",
    "TextValidationFn",
    "Thresholds",
    "TimeBasis",
    "Topic",
    "TranscriptUnavailable",
    "Unit",
    "VideoUse",
    "VisualCategory",
    "analysis_from_json",
    "analysis_to_json",
    "commerce_facts",
    "designations",
    "evidence_for",
    "highlights",
    "json_object_validator",
    "key_items",
    "model_family",
    "opportunities",
    "ranked",
    "redundancy_links",
    "related_segments",
    "relationships_of",
    "removal_candidates",
    "resolve_in_texts",
    "resolve_references",
    "segments_between",
    "segments_of_topic",
    "stance_of",
    "standalone_candidates",
    "topics_at",
    "validate_analysis",
]
