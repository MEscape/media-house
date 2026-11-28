"""The Thumbnail Design PUBLIC API for other modules.

Other modules may import this file (and only this file) from ``thumbnail_design``. Every call is
blocking (cut-outs, compositing, file I/O): run it as a job.

* ``ThumbnailDesigner``: a brief -> its A/B/C thumbnails, stored as derived pictures of the video
  (``created`` is ``False`` when the identical thumbnail already existed).
* ``ReactionSuggester``: good reaction moments of recordings, from their STORED video analyses,
  as exact frames to pick from.
* ``ReactionCollection``: the owner's reaction pictures (library pictures tagged ``reaction``).
* ``ThumbnailExporter``: the 1280x720 JPEG upload copy.
* ``ThumbnailStudioService`` (Thumbnail Studio): video idea -> three concepts -> refinements ->
  variations, each a scored, cached, derived picture that remembers its design.
* ``ReactionLibrary`` (My Reaction Library): the owner's photos and the poses generated from them.

Typical use::

    brief = ThumbnailBrief(
        headline=Headline(("Erstmals", "online!")),
        reaction_asset_id=reaction_id,
        products=(seven_kings_id, armageddon_id),
        logo_asset_id=lidl_logo_id,
        device=DeviceCard(product_asset_id=pure_impact_id, product_name="Pure Impact",
                          price="79,99 €", screen_asset_id=shop_frame_id),
        badge=StoryBadge("04:30"),
    )
    result = designer.execute(DesignThumbnailsCommand(brief=brief, anchor_asset_id=video_id), ctx)
"""

from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

from media_house.modules.media_library.application.contracts import MediaAssetDto, MediaError
from media_house.modules.thumbnail_design.application.advisor import (
    Advice,
    ThumbnailAdvisorSlot,
    ThumbnailCopyAdvisor,
    ThumbnailCreativeAdvisor,
)
from media_house.modules.thumbnail_design.application.design_thumbnails import (
    OPERATION,
    DesignedThumbnails,
    DesignedVariant,
    DesignError,
    DesignThumbnailsCommand,
)
from media_house.modules.thumbnail_design.application.export import (
    UPLOAD_MAX_BYTES,
    UPLOAD_WIDTH,
)
from media_house.modules.thumbnail_design.application.reaction_library import (
    GenerationOutcome,
    ReactionEntry,
    ReactionLibrary,
)
from media_house.modules.thumbnail_design.application.reactions import (
    REACTION_TAG,
    ReactionCandidate,
)
from media_house.modules.thumbnail_design.application.review import (
    BENCHMARK_TAG,
    Focus,
    Iteration,
    RefinementRun,
    ReviewContext,
    ReviewOptions,
    ThumbnailReviewService,
    reference_focus,
)
from media_house.modules.thumbnail_design.application.studio import (
    ConceptResult,
    Preset,
    Proposal,
    ReferenceInfluence,
    ReferenceReading,
    RenderedDesign,
    StudioError,
    ThumbnailStudioService,
    apply_reference,
)
from media_house.modules.thumbnail_design.application.studio_plates import studio_plate_tag
from media_house.modules.thumbnail_design.domain.brief import (
    MAX_CHARS_PER_LINE,
    MAX_LINES,
    MAX_PRODUCTS,
    MAX_WORDS_PER_LINE,
    DeviceCard,
    Headline,
    StoryBadge,
    ThumbnailBrief,
)
from media_house.modules.thumbnail_design.domain.concepts import (
    REFINEMENT_LABELS,
    Concept,
    Refinement,
    VideoIdea,
)
from media_house.modules.thumbnail_design.domain.design import (
    MAX_CAPTION_LINES,
    MAX_DESIGN_PRODUCTS,
    Accent,
    Caption,
    Concealment,
    Element,
    ElementKind,
    Emphasis,
    Side,
    TextPosition,
    ThumbnailDesign,
)
from media_house.modules.thumbnail_design.domain.errors import (
    InputUnusable,
    StyleUnavailable,
    ThumbnailFailed,
)
from media_house.modules.thumbnail_design.domain.formats import (
    STRATEGIES,
    FormatGuess,
    FormatStrategy,
    ThumbnailFormat,
)
from media_house.modules.thumbnail_design.domain.qc import QcIssue, Severity
from media_house.modules.thumbnail_design.domain.reaction_library import (
    POSES,
    Expression,
    Gaze,
    PoseSpec,
    ReactionInfo,
    ReactionKind,
    ReactionStatus,
)
from media_house.modules.thumbnail_design.domain.reactions import ReactionMoment
from media_house.modules.thumbnail_design.domain.review import (
    BAND_LABELS,
    DIMENSION_LABELS,
    FIX_LABELS,
    REVIEWER_LABELS,
    AgentReview,
    Band,
    ComparisonRow,
    Dimension,
    DimensionScore,
    Fix,
    MergedIssue,
    PlannedFix,
    QualityReview,
    Reviewer,
)
from media_house.modules.thumbnail_design.domain.review import Issue as ReviewIssue
from media_house.modules.thumbnail_design.domain.review import Severity as ReviewSeverity
from media_house.modules.thumbnail_design.domain.scoring import DISCLAIMER, Category, ScoreCard
from media_house.modules.visual_asset_generation.application.contracts import FrameError
from media_house.shared.concurrency import JobContext
from media_house.shared.errors import Result


class ThumbnailDesigner(Protocol):
    def execute(
        self, command: DesignThumbnailsCommand, ctx: JobContext
    ) -> Result[DesignedThumbnails, DesignError]: ...


class ReactionSuggester(Protocol):
    def execute(
        self, video_asset_ids: Sequence[str], ctx: JobContext, limit: int = 6
    ) -> Result[tuple[ReactionCandidate, ...], MediaError | FrameError]: ...


class ReactionCollection(Protocol):
    def list(self) -> tuple[MediaAssetDto, ...]: ...

    def add(self, path: Path) -> Result[MediaAssetDto, MediaError]: ...

    def mark(self, asset_id: str) -> Result[MediaAssetDto, MediaError]: ...


class ThumbnailExporter(Protocol):
    def execute(self, asset_id: str, destination: Path) -> Result[Path, MediaError]: ...


__all__ = [
    "BAND_LABELS",
    "BENCHMARK_TAG",
    "DIMENSION_LABELS",
    "DISCLAIMER",
    "FIX_LABELS",
    "MAX_CAPTION_LINES",
    "MAX_CHARS_PER_LINE",
    "MAX_DESIGN_PRODUCTS",
    "MAX_LINES",
    "MAX_PRODUCTS",
    "MAX_WORDS_PER_LINE",
    "OPERATION",
    "POSES",
    "REACTION_TAG",
    "REFINEMENT_LABELS",
    "REVIEWER_LABELS",
    "STRATEGIES",
    "UPLOAD_MAX_BYTES",
    "UPLOAD_WIDTH",
    "Accent",
    "Advice",
    "AgentReview",
    "Band",
    "Caption",
    "Category",
    "ComparisonRow",
    "Concealment",
    "Concept",
    "ConceptResult",
    "DesignError",
    "DesignThumbnailsCommand",
    "DesignedThumbnails",
    "DesignedVariant",
    "DeviceCard",
    "Dimension",
    "DimensionScore",
    "Element",
    "ElementKind",
    "Emphasis",
    "Expression",
    "Fix",
    "Focus",
    "FormatGuess",
    "FormatStrategy",
    "Gaze",
    "GenerationOutcome",
    "Headline",
    "InputUnusable",
    "Iteration",
    "MergedIssue",
    "PlannedFix",
    "PoseSpec",
    "Preset",
    "Proposal",
    "QcIssue",
    "QualityReview",
    "ReactionCandidate",
    "ReactionCollection",
    "ReactionEntry",
    "ReactionInfo",
    "ReactionKind",
    "ReactionLibrary",
    "ReactionMoment",
    "ReactionStatus",
    "ReactionSuggester",
    "ReferenceInfluence",
    "ReferenceReading",
    "Refinement",
    "RefinementRun",
    "RenderedDesign",
    "ReviewContext",
    "ReviewIssue",
    "ReviewOptions",
    "ReviewSeverity",
    "Reviewer",
    "ScoreCard",
    "Severity",
    "Side",
    "StoryBadge",
    "StudioError",
    "StyleUnavailable",
    "TextPosition",
    "ThumbnailAdvisorSlot",
    "ThumbnailBrief",
    "ThumbnailCopyAdvisor",
    "ThumbnailCreativeAdvisor",
    "ThumbnailDesign",
    "ThumbnailDesigner",
    "ThumbnailExporter",
    "ThumbnailFailed",
    "ThumbnailFormat",
    "ThumbnailReviewService",
    "ThumbnailStudioService",
    "VideoIdea",
    "apply_reference",
    "reference_focus",
    "studio_plate_tag",
]
