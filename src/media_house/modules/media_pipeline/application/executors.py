"""Task executors: one thin adapter per task kind over the owning module's public contract.

Nothing here computes media results. Each executor calls the owner, which already reuses what it
stored, then states honestly whether it computed (``SUCCEEDED``), served a stored result
(``REUSED``), or produced a result with a missing part (``PARTIAL``). Typed results travel to the
tasks that need them as ``payload``, so downstream owners are never asked to find them again.
"""

import json
import re
import tempfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from media_house.core.application.ports import Clock, MediaAnalyzer, ProcessRunner, TimeSpan
from media_house.modules.asset_relationships.application.contracts import (
    DETECTOR_IDS,
    AnalyzeAssetCommand,
    RelationshipDetection,
)
from media_house.modules.audio_improvement.application.contracts import (
    AudioImprover,
    ImproveAudioCommand,
    ImprovementResult,
    ProcessingStage,
)
from media_house.modules.audio_intelligence.application.contracts import (
    AnalyzeAudioCommand,
    AudioAnalyzer,
    AudioIntelligenceConfig,
    AudioIntelligenceTimeline,
    TranscriptionConfig,
    confirmed_silences,
)
from media_house.modules.audio_mix_engine.application.contracts import (
    AttachMixCommand,
    AudioMixer,
    DialogueSource,
    JobState,
    MixAttacher,
    MixConfig,
    MixOverrides,
    MixRenderResult,
    NothingToMix,
    QuietRegion,
    RenderMixCommand,
)
from media_house.modules.audio_mix_engine.application.contracts import (
    Severity as MixSeverity,
)
from media_house.modules.audio_visual_alignment.application.contracts import (
    Acquire,
    AlignCommand,
    AlignmentDocument,
    AudioVisualAligner,
)
from media_house.modules.brochure_show.application.contracts import (
    BrochureFile,
    BrochureShowMaker,
    Look,
)
from media_house.modules.broll_intelligence.application.contracts import (
    AnalyzeBrollCommand,
    BrollAnalysis,
    BrollAnalyzer,
    BrollConfig,
)
from media_house.modules.broll_intelligence.application.contracts import (
    ResultState as BrollState,
)
from media_house.modules.caption_engine.application.contracts import (
    DOCUMENT_TYPE as CAPTION_DOCUMENT,
)
from media_house.modules.caption_engine.application.contracts import (
    CaptionConfig,
    CaptionPlan,
    CaptionPlanner,
    PlanCaptionsCommand,
)
from media_house.modules.content_intelligence.application.contracts import (
    AnalyzeContentCommand,
    AudioUse,
    ContentAnalysis,
    ContentAnalyzer,
    ContentConfig,
    EmbeddingSettings,
)
from media_house.modules.continuity_intelligence.application.contracts import (
    AnalyzeContinuityCommand,
    ContinuityAnalyzer,
    ContinuityConfig,
)
from media_house.modules.continuity_intelligence.application.contracts import (
    ResultState as ContinuityState,
)
from media_house.modules.edit_plan_compiler.application.contracts import (
    DOCUMENT_TYPE as TIMELINE_DOCUMENT,
)
from media_house.modules.edit_plan_compiler.application.contracts import (
    CompilerConfig,
    CompileTimelineCommand,
    DerivativePolicy,
    TimelineCompiler,
    TimelineSpecification,
)
from media_house.modules.editing_intelligence.application.contracts import (
    Acquire as EditAcquire,
)
from media_house.modules.editing_intelligence.application.contracts import (
    Action,
    ConformCut,
    CoverWish,
    DurationMode,
    EditConfig,
    EditPlan,
    EditPlanner,
    ExcerptMode,
    ManualOverride,
    PlanEditCommand,
    PlanState,
    TargetDuration,
)
from media_house.modules.media_inspection.application.contracts import (
    InspectionResult,
    InspectMediaCommand,
    MediaInspector,
)
from media_house.modules.media_library.application.contracts import (
    AssetStatus,
    AssetVault,
    JsonValue,
    MediaAssetDto,
    MediaLibrary,
)
from media_house.modules.media_pipeline.application.brochure_stage import (
    BrochureSettings,
    LibraryCutter,
    LibraryGlow,
    PipelineFaces,
    StageOutcome,
    run_stage,
    stage_events,
)
from media_house.modules.media_pipeline.application.compile_source import timeline_source
from media_house.modules.media_pipeline.application.edit_view import (
    EditView,
    fr,
    no_speech_view,
    view_of,
)
from media_house.modules.media_pipeline.application.fx_inputs import fx_orders
from media_house.modules.media_pipeline.application.layer4_inputs import (
    GraphicWish,
    ShowPicture,
    StillPicture,
    caption_timeline,
    direction_sounds,
    emotion_sounds,
    opening_sounds,
    graphics_brief,
    screen_click_events,
    soundtrack_timeline,
    sync_events,
    transition_sequence,
    vfx_shots,
)
from media_house.modules.media_pipeline.application.sequence import sequence_of
from media_house.modules.media_pipeline.application.short_review import (
    PlanCounts,
    ShortSources,
    fraction,
    full_screen,
    measure_short,
    seconds_outside,
)
from media_house.modules.media_pipeline.application.tasks import (
    TaskExecutor,
    TaskJob,
    TaskPeek,
    TaskResult,
)
from media_house.modules.media_pipeline.domain.cover_clips import cover_span
from media_house.modules.media_pipeline.domain.short_gate import ShortVerdict, judge_short
from media_house.modules.media_pipeline.domain.values import TaskId, TaskKind, TaskStatus
from media_house.modules.motion_graphics_engine.application.contracts import (
    DOCUMENT_TYPE as GRAPHICS_DOCUMENT,
)
from media_house.modules.motion_graphics_engine.application.contracts import (
    STORY_FORMAT_PROFILE as GRAPHICS_PROFILE_OF,
)
from media_house.modules.motion_graphics_engine.application.contracts import (
    GraphicsPlan,
    ItemStatus,
    MotionGraphicsConfig,
    MotionGraphicsPlanner,
    PlanGraphicsCommand,
)
from media_house.modules.music_and_sound_design.application.contracts import (
    PROFILES as SOUND_PROFILES,
)
from media_house.modules.music_and_sound_design.application.contracts import (
    SOUND_DESIGN_PLAN,
    PlanSoundDesignCommand,
    RenderSoundStemCommand,
    SoundDesignConfig,
    SoundDesignPlan,
    SoundDesignPlanner,
    SoundStemRenderer,
)
from media_house.modules.opportunity_engine.application.contracts import OpportunitySuggester
from media_house.modules.pacing_intelligence.application.contracts import (
    AnalyzePacingCommand,
    PacingAnalysis,
    PacingAnalyzer,
    PacingConfig,
    Strategy,
)
from media_house.modules.pacing_intelligence.application.contracts import (
    ResultState as PacingState,
)
from media_house.modules.pacing_intelligence.application.contracts import (
    TargetDuration as PacingTarget,
)
from media_house.modules.production_project.application.contracts import RetakeKind
from media_house.modules.proxy_manager.application.contracts import (
    EnsureProxyCommand,
    ProxyDto,
    ProxyManager,
)
from media_house.modules.quality_control.application.contracts import (
    AnalyzeQualityCommand,
    QualityAnalyzer,
)
from media_house.modules.reframing_intelligence.application.contracts import (
    AnalyzeReframingCommand,
    KeepOut,
    ReframingAnalysis,
    ReframingAnalyzer,
    ReframingConfig,
    SafeArea,
    TargetFormat,
)
from media_house.modules.reframing_intelligence.application.contracts import (
    ResultState as ReframingState,
)
from media_house.modules.resolve_adapter.application.contracts import (
    CaptionStrategy,
    ExecuteTimelineCommand,
    ExecutionPolicy,
    InvalidAdapterConfig,
    OperationStatus,
    Outcome,
    RenderCommand,
    RenderConfig,
    ResolveAdapterConfig,
    ResolveExecutor,
    ResolveRenderer,
    ResolveUnavailable,
)
from media_house.modules.story_architecture.application.contracts import (
    Acquire as StoryAcquire,
)
from media_house.modules.story_architecture.application.contracts import (
    PlanStoryCommand,
    StageState,
    StoryConfig,
    StoryPlan,
    StoryPlanner,
)
from media_house.modules.thumbnail_design.application.contracts import (
    DesignThumbnailsCommand,
    DeviceCard,
    Headline,
    ReactionCollection,
    ReactionSuggester,
    StoryBadge,
    ThumbnailBrief,
    ThumbnailDesigner,
)
from media_house.modules.timeline_builder.application.contracts import (
    DOCUMENT_TYPE as BUILT_DOCUMENT,
)
from media_house.modules.timeline_builder.application.contracts import (
    BuilderConfig,
    BuildStatus,
    BuildTimelineCommand,
    BuiltTimeline,
    ConflictPolicy,
    FitMode,
    Severity,
    TimelineBuilder,
)
from media_house.modules.transition_engine.application.contracts import (
    DOCUMENT_TYPE as TRANSITION_DOCUMENT,
)
from media_house.modules.transition_engine.application.contracts import (
    STYLE_PROFILE as TRANSITION_PROFILE_OF,
)
from media_house.modules.transition_engine.application.contracts import (
    PlanTransitionsCommand,
    TransitionConfig,
    TransitionPlan,
    TransitionPlanner,
)
from media_house.modules.vfx_engine.application.contracts import (
    DOCUMENT_TYPE as VFX_DOCUMENT,
)
from media_house.modules.vfx_engine.application.contracts import (
    FORMAT_PROFILE as VFX_PROFILE_OF,
)
from media_house.modules.vfx_engine.application.contracts import (
    PlanFx,
    PlanVfxCommand,
    VfxConfig,
    VfxPlan,
    VfxPlanner,
)
from media_house.modules.video_improvement.application.contracts import (
    ImproveVideoCommand,
    VideoImprover,
)
from media_house.modules.video_intelligence.application.contracts import (
    AnalyzerState,
    AnalyzeVideoCommand,
    DeviceKind,
    FaceFinder,
    RuntimeConfig,
    VideoAnalysis,
    VideoAnalyzer,
)
from media_house.modules.visual_asset_generation.application.contracts import ImageAdjuster
from media_house.modules.visual_style_engine.application.contracts import (
    CURRENT_IDENTITY_VERSION,
    DEFAULT_OUTPUT,
    BrandAssetBinding,
    FontFiles,
    ResolveStyleCommand,
    ResolveStyleResult,
    StyleConfig,
    StyleResolver,
)
from media_house.shared.errors import Err, InvariantViolation, Ok

_UNAVAILABLE_CODES = (
    "no_audio_track",
    "no_video_stream",
    "nothing_to_cover",
    "nothing_to_judge",
    "nothing_to_frame",
    "nothing_to_mix",
    "nothing_to_plan",  # no speech: a meme, a compilation or an uncut take has no story to plan
    "nothing_to_edit",
    "nothing_to_analyse",  # pacing: no speech and no shots (music, a still): nothing to pace
    "nothing_to_score",  # Layer 4: a timeline with nothing to place (no clip)
    "nothing_to_treat",
    "nothing_to_transition",
    "nothing_to_compile",  # Layer 5: an edit with no clip
)
_DEGRADED = {"not_available", "failed"}
_NO_AUDIO = TaskResult(TaskStatus.SKIPPED_UNAVAILABLE, "the inspection found no audio stream")
_DIALOGUE_SOURCES = ("auto", "original", "enhanced")
#: The improved audio is decoded from the source's first audio stream; the mix plays the first
#: audio stream of what it is given.
_STREAM_MAP = "0:a:0 -> 0:a:0"


@dataclass(frozen=True, slots=True)
class _DialogueChoice:
    use: DialogueSource | None
    reason: str
    warning: str = ""


def _dialogue_choice(
    setting: str,
    result: ImprovementResult,
    source_rate: int | None,
    source_offset: float | None = None,
) -> _DialogueChoice:
    """The audio the delivered dialogue plays. The enhanced asset only when it is PROVEN
    sample-aligned with the original's stream (measured shift, unchanged duration, same rate, and
    any leading pad exactly the inspected stream offset, so the asset starts at the container's
    origin and the mix cuts it from there), so word timings measured on the original address the
    same sound; with ``auto`` only when the improvement's binding checks also accepted it."""
    if setting == "original":
        return _DialogueChoice(None, "dialogue_source=original")
    p = result.provenance
    checks = {c.name: c for c in result.checks}
    unproven = [
        f"{name}: {checks[name].detail}" if name in checks else f"{name}: not checked"
        for name in ("sample_aligned", "timing_preserved")
        if name not in checks or not checks[name].passed
    ]
    tolerance = 1 / p.sample_rate if p.sample_rate else 0.0  # the pad is whole samples
    if p.leading_pad_seconds and (
        source_offset is None or abs(p.leading_pad_seconds - source_offset) > tolerance
    ):
        inspected = "not inspected" if source_offset is None else f"inspected {source_offset:.4f} s"
        unproven.append(f"timestamp offset {p.leading_pad_seconds:.4f} s, stream {inspected}")
    if source_rate is not None and p.sample_rate != source_rate:
        unproven.append(f"sample rate {p.sample_rate} Hz, source {source_rate} Hz")
    if unproven:
        reason = "enhanced audio not proven sample-aligned (" + "; ".join(unproven) + ")"
        return _DialogueChoice(None, reason, reason if setting == "enhanced" else "")
    verdict = f"{result.delivery.verdict.value}: " + "; ".join(result.delivery.reasons)
    if setting == "auto" and not result.delivery.accepted:
        return _DialogueChoice(None, f"original kept, enhanced audio {verdict}")
    reason = f"dialogue_source={setting}, enhanced audio {verdict}"
    warning = "" if result.delivery.accepted else f"enhanced audio used although {verdict}"
    use = DialogueSource(result.source_asset.id, result.asset.id, reason, p.leading_pad_seconds)
    return _DialogueChoice(use, reason, warning)


def _lineage(result: ImprovementResult, choice: _DialogueChoice) -> dict[str, JsonValue]:
    """Exactly how the improved asset relates to its source, and which one the dialogue plays."""
    p = result.provenance
    record = p.record(ProcessingStage.NOISE_REDUCTION)
    latency: JsonValue = None
    if record is not None and "latency_samples" in record.parameters:
        latency = {
            "samples": record.parameters["latency_samples"],
            "source": record.parameters.get("latency_source", "unknown"),
        }
    return {
        "improved_asset_id": result.asset.id,
        "parent_asset_id": result.source_asset.id,
        "delivery_verdict": result.delivery.verdict.value,
        "delivery_reasons": list(result.delivery.reasons),
        "stream_map": _STREAM_MAP,
        "sample_rate": p.sample_rate,
        "timestamp_offset_seconds": p.leading_pad_seconds,
        "latency_correction": latency,
        "dialogue_source": "original" if choice.use is None else "enhanced",
        "dialogue_asset_id": result.source_asset.id if choice.use is None else choice.use.asset_id,
        "dialogue_reason": choice.reason,
    }


@dataclass(frozen=True, slots=True)
class ExcludedSpeech:
    """Speech that must not be in the video: ``asset_id`` ``[start, end)`` seconds."""

    asset_id: str
    start: float
    end: float
    #: Why, for a person (the script's exclusion, the conform's retake reason, a hand entry).
    reason: str
    #: The script conform found it abandoned (``Take.retake``); ``None``: excluded for another
    #: reason, cut by a recorded override.
    retake: RetakeKind | None = None


def conform_cuts(excluded: Sequence[ExcludedSpeech]) -> tuple[ConformCut, ...]:
    """The excluded spans the script conform found abandoned (a retake, a false start): the editor
    cuts an exact retake itself and proposes a possible one for review."""
    return tuple(
        ConformCut(
            asset_id=e.asset_id,
            start=e.start,
            end=e.end,
            reason=e.reason,
            exact=e.retake is RetakeKind.EXACT,
        )
        for e in excluded
        if e.retake is not None
    )


def excluded_cuts(
    plan: EditPlan,
    excluded: Sequence[ExcludedSpeech],
    word_cuts: Sequence[tuple[str, float, float, str]] = (),
) -> tuple[ManualOverride, ...]:
    """A CUT override for every not-yet-cut decision whose source range lies mostly (over half)
    inside an excluded span of the same recording. Retakes are not overrides (``conform_cuts``).
    A sentence that the word cuts cover entirely (their words cannot be cut cleanly where the
    recogniser's timing is unsure) goes as a whole."""
    out: list[ManualOverride] = []
    for d in plan.decisions:
        if d.subject is None or d.action is Action.CUT:
            continue
        start, end = float(fr(d.subject.start)), float(fr(d.subject.end))
        for e in excluded:
            if e.retake is not None:
                continue
            inside = min(end, e.end) - max(start, e.start)
            if e.asset_id == d.asset_id and end > start and inside / (end - start) > 0.5:
                out.append(
                    ManualOverride(decision_id=d.decision_id, action=Action.CUT, note=e.reason)
                )
                break
        else:
            gone = sum(
                max(0.0, min(end, b) - max(start, a))
                for who, a, b, _why in _merged(word_cuts)
                if who == d.asset_id
            )
            if end > start and gone / (end - start) >= _WHOLE:
                why = next(
                    w for who, a, b, w in word_cuts if who == d.asset_id and a < end and b > start
                )
                out.append(ManualOverride(decision_id=d.decision_id, action=Action.CUT, note=why))
    return tuple(out)


#: How much of a sentence the word cuts must cover for the sentence to go as a whole.
_WHOLE = 0.95


def _merged(
    spans: Sequence[tuple[str, float, float, str]],
) -> list[tuple[str, float, float, str]]:
    """The word cuts with touching or overlapping spans of one recording joined."""
    out: list[tuple[str, float, float, str]] = []
    for who, a, b, why in sorted(spans, key=lambda s: (s[0], s[1])):
        if out and out[-1][0] == who and a <= out[-1][2] + 0.05:
            out[-1] = (who, out[-1][1], max(out[-1][2], b), out[-1][3])
        else:
            out.append((who, a, b, why))
    return out


@dataclass(frozen=True, slots=True)
class StageSettings:
    """Per-stage choices a run can make. ``None`` keeps the owning module's own default."""

    video_analysis_profile: str | None = None
    proxy_profile: str | None = None
    audio_improvement_profile: str | None = None
    video_source_profile: str | None = None
    video_processing_profile: str | None = None
    #: A story format name (``review``, ``tutorial`` ...); ``None`` keeps the planner's default.
    story_format: str | None = None
    #: Let a language model reword the story plan (off: the plan is fully deterministic).
    story_llm: bool | None = None
    #: The creator's per-video context (``pipeline-context.md``), background for the story model.
    story_context: str = ""
    #: The owner's script: figure text on screen is grounded in it (a misheard date is repaired,
    #: a number the script never says is withheld). Empty = no script.
    script_text: str = ""
    #: Brand slot -> Media Library asset id (``wolf_mascot``, ``fire_plate`` ...), sorted pairs.
    brand_assets: tuple[tuple[str, str], ...] = ()
    #: A project run: these recordings, in this order, make ONE video; the first is the anchor
    #: the story, edit and every later stage are planned on. Empty = every asset is its own video.
    project_assets: tuple[str, ...] = ()
    #: Speech that must not be in the video, e.g. a sentence the script allows only with the
    #: sponsor's approval. The edit cuts every decision that mostly covers such a span, as a
    #: recorded manual override (a replan keeps it); a retake goes to the editor (``conform_cuts``).
    excluded_speech: tuple[ExcludedSpeech, ...] = ()
    #: Screen recordings: (file name, start, end) source ranges never shown (other windows in
    #: front, private pages), from ``screen_recording_intelligence``'s shop capture.
    screen_skip: tuple[tuple[str, float, float], ...] = ()
    #: Screen recordings: (file name, spoken product name, start, end) of each product page.
    screen_pages: tuple[tuple[str, str, float, float], ...] = ()
    #: Screen recordings: (asset id, recording second) of a click the viewer should hear (a
    #: product put into the cart); heard only where the edit shows that moment.
    screen_clicks: tuple[tuple[str, float], ...] = ()
    #: Footage asked for over named speech: (footage asset, over asset, over start s, over end s,
    #: footage start s, most seconds, note). The edit places it as cover, never judged.
    cover_wishes: tuple[tuple[str, str, float, float, float, float, str], ...] = ()
    #: (footage asset id, phrase said, footage start, seconds): a clip over the sentence that
    #: says the phrase, the voice playing on (resolved against the take's words at edit time)
    cover_clips: tuple[tuple[str, str, float, float], ...] = ()
    #: The owner's fixes to the graphics of a finished Short (``graphic_patch``), as JSON objects
    graphic_patch: tuple[str, ...] = ()
    #: (footage asset id, emotion) of the cover clips that show one: their sound where they cut in
    cover_emotions: tuple[tuple[str, str], ...] = ()
    #: Spoken words the owner cuts out (a false start: "erwerblich," before "erhältlich"): the
    #: first time each is said, as a word cut of the edit
    cut_words: tuple[str, ...] = ()
    #: Product pictures by product name ("Pure Impact" -> library asset id) for stickers/cards.
    product_images: tuple[tuple[str, str], ...] = ()
    #: Pictures shown whenever their brand or product is named (asset vault, packshots, logos):
    #: the showcase decision engine places them as full-screen cards or stickers with shine.
    show_pictures: tuple[ShowPicture, ...] = ()
    #: Supplied stills with their printed text (shown and zoomed when talked about).
    stills: tuple[StillPicture, ...] = ()
    #: An editing profile name (``talking_head``, ``tutorial`` ...); ``None`` = the one named like
    #: the story's format.
    edit_profile: str | None = None
    #: Run policy: apply every removal that needs review (``EditConfig.accept_review_trims``); the
    #: proposals stay recorded in the plan. ``None`` = not set (the automatic brief may set it).
    edit_accept_review_trims: bool | None = None
    #: A target length for the edit in seconds (an upper bound); ``None`` = the story's own.
    edit_target_seconds: float | None = None
    #: Treat the target as a hard constraint instead of a preference.
    edit_target_hard: bool = False
    #: A pacing profile name (``tutorial``, ``talking_head`` ...); ``None`` = by the story's format.
    pacing_profile: str | None = None
    #: ``concise``, ``balanced``, ``detailed``, ``high_energy`` or ``cinematic``.
    pacing_strategy: str | None = None
    #: A B-roll profile name (``tutorial``, ``documentary`` ...); ``None`` = by the story's format.
    broll_profile: str | None = None
    #: A continuity profile name (``cinematic_dialogue`` ...); ``None`` = by the story's format.
    continuity_profile: str | None = None
    #: 0.5 lenient .. 1.5 strict.
    continuity_strictness: float = 1.0
    #: The output shape (``9:16``, ``16:9``, ``1:1`` or a custom ``W:H``) the reframing stage plans
    #: crops for. There is no default: a crop means nothing without a chosen format, so the stage
    #: is skipped (and says so) until one is given.
    reframing_target: str | None = None
    #: The output size in pixels (width, height); ``None`` = the standard size of the format.
    reframing_resolution: tuple[int, int] | None = None
    #: A reframing profile (``talking_head``, ``shorts_reels`` ...); ``None`` = by the story format.
    reframing_profile: str | None = None
    #: Reserved rectangles of the OUTPUT picture (captions, a title, an interface margin). Nothing
    #: is assumed: with none listed there is no safe-area constraint.
    reframing_safe_areas: tuple[SafeArea, ...] = ()
    #: Colours of the SOURCE picture that must not be on screen (the green wall of a set): the
    #: reframing crops in until they are gone. With no ``reframing_target`` the output format is
    #: the target (a 16:9 source is cropped in, not left alone).
    reframing_keep_out: tuple[KeepOut, ...] = ()
    #: Pin the transcription language (ISO code such as ``de``); ``None`` = auto-detect.
    transcription_language: str | None = None
    #: Names the recogniser must spell right (a brand it hears as another word).
    transcription_prompt: str = ""
    # --- Layer 4 ---------------------------------------------------------------------------
    #: The delivery shape every Layer 4 plan is made for (``16:9``, ``9:16`` or ``1:1``: the
    #: shapes the channel style defines). ``None`` = the reframing target, else the format
    #: profile's own shape.
    output_format: str | None = None
    #: The delivery size in pixels (width, height); ``None`` = the standard size of the shape.
    output_resolution: tuple[int, int] | None = None
    #: The channel format profile (``shorts_haul``, ``ranking`` ...: visual_style_engine's). The
    #: ONE place the format is chosen: every Layer 4 module maps it to its own profile.
    #: ``None`` = by the story format, then the output shape.
    format_profile: str | None = None
    #: A sponsored video (the "Werbung" label is mandatory over the whole timeline).
    sponsored: bool = False
    #: Overlapping voices: seconds the next sentence may start into the last word of the one before
    #: (0 = off, the default).
    voice_overlap: float = 0.0
    #: Carry the manual cuts of the earlier plans of the recording forward (off: the cuts of this
    #: run are the whole truth, e.g. a Short that names every stretch it cuts).
    carry_overrides: bool = True
    #: Words cut out of kept sentences: (asset id, start, end, reason), seconds.
    speech_cuts: tuple[tuple[str, float, float, str], ...] = ()
    #: Plan the graphics of the whole timeline with the Opportunity Engine (needs
    #: ``opportunity_script``: the owner's whole script with its facts table, the number truth).
    opportunities: bool = False
    #: ``craft.feel`` of the graphics (``comic`` or ``clean``); ``None`` = the profile's own.
    graphics_feel: str | None = None
    #: Overlay VFX style (``vfx_engine`` ``FX_STYLES``: off, clean, cinematic, creator_fun);
    #: ``None`` = off. The effect decisions (money rain, confetti ...) become overlay scene parts.
    fx_style: str | None = None
    #: Overlay categories that are the channel's own topic (``vfx_engine`` FxContext.topic):
    #: used only where a sentence is about exactly that picture.
    fx_topic: tuple[str, ...] = ()
    #: The shop or channel a Short is about, named on screen over its opening and its end.
    brand: str = ""
    brand_url: str = ""
    #: Lines added to the brief a take makes of itself ("Gutscheincode 5MESCYT", the shop address).
    brief_notes: str = ""
    #: The article pages of the shop recording (name, first, last second on screen), from the
    #: recording's capture: a cover of a named article is that article's page.
    shop_pages: tuple[tuple[str, float, float], ...] = ()
    opportunity_script: str = ""
    #: Per-module profiles; ``None`` = the module's own mapping of the style's format profile.
    graphics_profile: str | None = None
    caption_profile: str | None = None
    transition_profile: str | None = None
    vfx_profile: str | None = None
    sound_profile: str | None = None
    #: Project overrides by dotted path, sorted pairs: sound design
    #: (``music.max_tracks`` -> 1, ``mix.bed_below_speech_lu`` -> 14 ...) and VFX
    #: (``punch_in.apply`` -> ``never``). Each module validates its own paths.
    sound_overrides: tuple[tuple[str, str | int | float | bool | tuple[str, ...]], ...] = ()
    vfx_overrides: tuple[tuple[str, str | int | float | bool | tuple[str, ...]], ...] = ()
    #: Render Layer 4 assets (graphics, captions, transition overlays, VFX clips, the sound
    #: stem). Off = plans only (every plan is still complete and stored).
    layer4_render: bool = True
    #: Tightest framing of the camera moves on the talking picture; 1.0 = off, ``None`` = the
    #: format's default (a long video: ``_LONG_ZOOM``).
    jump_cut_zoom: float | None = None
    #: Every second clip of a jump-cut run framed this much tighter (0.08 = 108 %); 0 = off,
    #: ``None`` = the format's default.
    cut_punch: float | None = None
    #: Screen recordings shown as their page only: (asset id, x, y, w, h), sorted.
    screen_windows: tuple[tuple[str, float, float, float, float], ...] = ()
    #: ``crop`` (the page fills the frame) or ``card`` (the whole page floats over a ground).
    screen_style: str = "crop"
    #: Blur of the talking picture while a focus graphic is shown (0 = off).
    focus_blur: float = 0.0
    #: Moving footage under full-frame cards (a library asset id).
    background_footage: str | None = None
    #: The brochure show: the brochures (pdf path, tag, title), the plate behind it, the
    #: retailer's logo, extra spellings, and a preview length (seconds; None = whole video).
    brochures: tuple[tuple[str, str, str, tuple[str, ...]], ...] = ()
    #: Recordings that play right after the sentence saying their phrase: (asset id, phrase).
    edit_inserts: tuple[tuple[str, str], ...] = ()
    #: Whole clips (a montage, a screen capture, a recap) that play right after the sentence
    #: saying their phrase: (asset id, phrase).
    edit_interludes: tuple[tuple[str, str], ...] = ()
    #: Third-party clips of the run (asset id, creator): each gets a small credit while it plays.
    clip_credits: tuple[tuple[str, str], ...] = ()
    #: Re-recorded or dropped passages: (replacement asset id or "", first phrase, last phrase).
    edit_replaces: tuple[tuple[str, str, str], ...] = ()
    #: Product names the edit knows (a brochure's products): they end a passage.
    edit_entities: tuple[str, ...] = ()
    brochure_plate: str | None = None
    brochure_logo: str | None = None
    brochure_known_names: tuple[str, ...] = ()
    brochure_aliases: tuple[tuple[str, tuple[str, ...]], ...] = ()
    brochure_preview: float | None = None
    brochure_out: str = ""
    brochure_era: str = ""
    #: A gentle per-recording colour balance in Resolve (CDL).
    resolve_auto_grade: bool = False
    #: Graphics the owner's brief orders over named speech.
    graphic_wishes: tuple[GraphicWish, ...] = ()
    #: A short cut from the long edit: keep only the best (low, high) s highlight.
    edit_excerpt: tuple[float, float] | None = None
    #: ``narrative``: whole thoughts that follow from one another; ``condensed``: the hook, every
    #: item's strongest phrases and the verdict of the whole story; ``contiguous``: the single
    #: best stretch.
    edit_excerpt_mode: str = ExcerptMode.NARRATIVE.value
    #: Judge a delivered portrait video with the Short quality gate (``domain.short_gate``).
    short_gate: bool = True
    #: Bus level changes of the mix, ``(bus role, dB)`` (the quality gate's iterations set them).
    mix_bus_gain_db: tuple[tuple[str, float], ...] = ()
    #: Seconds between framing changes of a talking picture (``None``: the format's default,
    #: 2.2 s in a Short; the quality gate's iterations shorten it).
    camera_beat: float | None = None
    #: The channel's intro / outro clips (library asset ids), played whole.
    intro_asset_id: str | None = None
    outro_asset_id: str | None = None
    #: Products with a full-screen intro and data card: (name, cut-out asset id, (label, value)
    #: facts of the brief's table).
    product_cards: tuple[tuple[str, str, tuple[tuple[str, str], ...]], ...] = ()
    # --- thumbnails (thumbnail_design) ------------------------------------------------------
    #: The headline, one or two lines (the owner's words: without them no thumbnail is made).
    thumbnail_headline: tuple[str, ...] = ()
    #: A second headline for the C variant of the A/B test.
    thumbnail_alt_headline: tuple[str, ...] = ()
    #: The reaction picture (library asset id); ``None`` = the newest picture tagged ``reaction``,
    #: else the best moment of this video's recordings (from their stored video analyses).
    thumbnail_reaction: str | None = None
    #: Mirror the reaction so the creator looks into the picture.
    thumbnail_flip_reaction: bool = False
    #: Product NAMES of ``product_images`` shown as stickers; empty = the first two listed.
    thumbnail_products: tuple[str, ...] = ()
    #: The retailer logo (library asset id).
    thumbnail_logo: str | None = None
    #: The phone with the shop: a product name of ``product_images``, its price (``79,99 €``),
    #: the button text and a picture of the shop page (library asset id).
    thumbnail_device_product: str | None = None
    thumbnail_device_price: str | None = None
    thumbnail_device_button: str | None = None
    thumbnail_device_screen: str | None = None
    #: The struck-through story badge of the B variant (``04:30``).
    thumbnail_badge: str | None = None
    #: A fireworks picture or clip blended behind the products (library asset id).
    thumbnail_plate: str | None = None
    #: Which version of a recording the timeline points at: ``original`` (default) or
    #: ``prefer_improved`` (the stored improved audio / video where one exists).
    timeline_derivatives: str | None = None
    #: Which audio the delivered dialogue plays when audio improvement ran: ``original``,
    #: ``enhanced`` (whenever it is proven sample-aligned) or ``auto`` (enhanced only when it is
    #: also accepted by the improvement's binding checks; else the original). Analysis always
    #: reads the original.
    dialogue_source: str = "auto"
    #: What happens when a new specification changes what a person changed in the built timeline
    #: (``preserve`` / ``replace`` / ``review``, default ``review``), and how a source whose shape
    #: differs meets the frame (``contain`` / ``cover`` / ``stretch`` / ``none``).
    timeline_conflict_policy: str | None = None
    timeline_fit: str | None = None
    #: Rebuild every element of the timeline instead of carrying over the unchanged ones.
    timeline_full_rebuild: bool = False
    #: What may be done to a Resolve project that already holds work (create_new /
    #: update_managed_elements / preserve_manual_edits / require_conflict_review /
    #: full_rebuild_with_backup; default require_conflict_review) and which project it is.
    resolve_policy: str | None = None
    resolve_project: str = ""
    #: Use a project that exists and was not made here; switch away from the project that is open.
    resolve_adopt_project: bool = False
    resolve_allow_switch: bool = False
    #: ``rendered`` (default: the plan's caption clips) or ``rendered_with_editable_cues``.
    resolve_captions: str | None = None
    #: Render after the timeline is verified, with this profile (``youtube`` or ``master``).
    resolve_render_profile: str | None = None
    #: The audio mix: a mix profile (``generic`` / ``talking_head`` / ``tutorial`` /
    #: ``product_demo`` /
    #: ``cinematic``; default from the creator identity's format profile) and a delivery
    #: (``youtube`` / ``shorts`` / ``social`` / ``broadcast_r128``).
    mix_profile: str | None = None
    mix_delivery: str | None = None
    #: Never use the GPU. Only the device settings change; results keep their identity because
    #: the owners leave the device out of their cache keys.
    cpu_only: bool = False
    #: Video intelligence may download a model that is not on disk (pinned checksum). Off by
    #: default: without it a missing model makes that analyzer ``not_available``.
    allow_model_download: bool = False


_CODE = re.compile(r"\b(?=[A-Z0-9]*\d)(?=[A-Z0-9]*[A-Z])[A-Z0-9]{5,}\b")


def _codes_of(script: str) -> tuple[str, ...]:
    """The codes (a discount code: capitals and digits, 5+ characters) the script names."""
    return tuple(dict.fromkeys(_CODE.findall(script)))


#: A Short's default framing cut (share tighter on every second clip) and camera-path turn (s).
_SHORT_PUNCH = 0.09
_SHORT_BEAT = 2.6
#: A long video's default camera path (tightest framing) and framing cut (creators: 1.08-1.15).
_LONG_ZOOM = 1.10
_LONG_PUNCH = 0.06
#: A Short blurs the talking picture behind a floating screen recording (card).
_SHORT_CARD_BLUR = 9.0


def _portrait(shape: str | None) -> bool:
    """``W:H`` taller than wide (``9:16``): a Short."""
    width, _, height = (shape or "").partition(":")
    try:
        return float(height) > float(width)
    except ValueError:
        return False


def _given[T](asset_id: str, result: T | None) -> dict[str, T]:
    return {} if result is None else {asset_id: result}


def _outcome(created: bool, detail: str = "", **facts: JsonValue) -> TaskResult:
    return TaskResult(TaskStatus.SUCCEEDED if created else TaskStatus.REUSED, detail, facts=facts)


def _from_error(error: object) -> TaskResult:
    code = str(getattr(error, "code", "error"))
    message = str(getattr(error, "user_message", error))
    if code.endswith(_UNAVAILABLE_CODES):
        return TaskResult(TaskStatus.SKIPPED_UNAVAILABLE, message)
    return TaskResult(TaskStatus.FAILED, f"{code}: {message}")


@dataclass(frozen=True, slots=True)
class _Basis:
    """What every Layer 4 task works on: the edit (or the whole recording) and the style."""

    view: EditView
    style: ResolveStyleResult
    #: Why there is no edit (empty when there is one).
    note: str = ""

    @property
    def path(self) -> str:
        return "edit" if self.view.has_edit else "no_speech"


def _pick(explicit: str | None, mapping: Mapping[str, str], style_profile: str) -> str | None:
    """A module's profile: the explicit choice, else its mapping of the style's format profile
    (``None`` = the module decides from the story format)."""
    return explicit or mapping.get(style_profile)


def _inspection_outcome(result: InspectionResult, *, created: bool) -> TaskResult:
    """The inspection ran (or was found); what it says about the MEDIA is reported honestly.

    An ``error`` verdict (damaged or unusable media) fails the task, so the run is not ``ok`` and
    nothing treats the media as sound. Warnings travel with a successful task."""
    status = result.inspection.status
    problems = tuple(
        f"{f.code}: {f.message}"
        for f in result.inspection.findings
        if f.severity.value in ("warning", "error")
    )
    facts: dict[str, JsonValue] = {
        "inspection_asset_id": result.asset.id,
        "verdict": status.verdict.value,
    }
    if status.verdict.value == "error" or not status.usable:
        return TaskResult(
            TaskStatus.FAILED,
            f"inspection verdict {status.verdict.value}: the media is damaged or unusable",
            warnings=problems[:5],
            facts=facts,
        )
    return TaskResult(
        TaskStatus.SUCCEEDED if created else TaskStatus.REUSED,
        warnings=problems[:5],
        facts=facts,
        payload=result,
    )


class ModuleExecutors:
    """Builds the executor table from the module contracts (the only place that knows them)."""

    def __init__(
        self,
        *,
        library: MediaLibrary,
        clock: Clock,
        inspector: MediaInspector,
        proxies: ProxyManager,
        audio_improver: AudioImprover,
        video_improver: VideoImprover,
        audio_analyzer: AudioAnalyzer,
        video_analyzer: VideoAnalyzer,
        content_analyzer: ContentAnalyzer,
        aligner: AudioVisualAligner,
        story_planner: StoryPlanner,
        pacing_analyzer: PacingAnalyzer,
        broll_analyzer: BrollAnalyzer,
        continuity_analyzer: ContinuityAnalyzer,
        reframing_analyzer: ReframingAnalyzer,
        edit_planner: EditPlanner,
        relationships: RelationshipDetection,
        style_resolver: StyleResolver,
        graphics_planner: MotionGraphicsPlanner,
        caption_planner: CaptionPlanner,
        transition_planner: TransitionPlanner,
        vfx_planner: VfxPlanner,
        sound_planner: SoundDesignPlanner,
        stem_renderer: SoundStemRenderer,
        timeline_compiler: TimelineCompiler,
        timeline_builder: TimelineBuilder,
        resolve_executor: ResolveExecutor,
        resolve_renderer: ResolveRenderer,
        audio_mixer: AudioMixer,
        mix_attacher: MixAttacher,
        quality_analyzer: QualityAnalyzer,
        settings: StageSettings | None = None,
        thumbnail_designer: ThumbnailDesigner | None = None,
        reaction_suggester: ReactionSuggester | None = None,
        reactions: ReactionCollection | None = None,
        media_analyzer: MediaAnalyzer | None = None,
        opportunities: OpportunitySuggester | None = None,
        fx_planner: PlanFx | None = None,
        face_finder: FaceFinder | None = None,
        brochure_show: BrochureShowMaker | None = None,
        process_runner: ProcessRunner | None = None,
        vault: AssetVault | None = None,
        fonts: FontFiles | None = None,
        image_adjuster: ImageAdjuster | None = None,
    ) -> None:
        self._image_adjuster = image_adjuster
        self._library = library
        self._brochure_show = brochure_show
        self._process_runner = process_runner
        self._vault = vault
        self._fonts = fonts
        self._face_finder = face_finder
        self._media_analyzer = media_analyzer
        self._clock = clock
        self._inspector = inspector
        self._proxies = proxies
        self._audio_improver = audio_improver
        self._video_improver = video_improver
        self._audio_analyzer = audio_analyzer
        self._video_analyzer = video_analyzer
        self._content_analyzer = content_analyzer
        self._aligner = aligner
        self._story_planner = story_planner
        self._pacing_analyzer = pacing_analyzer
        self._broll_analyzer = broll_analyzer
        self._continuity_analyzer = continuity_analyzer
        self._reframing_analyzer = reframing_analyzer
        self._edit_planner = edit_planner
        self._relationships = relationships
        self._style_resolver = style_resolver
        self._graphics_planner = graphics_planner
        self._caption_planner = caption_planner
        self._transition_planner = transition_planner
        self._vfx_planner = vfx_planner
        self._sound_planner = sound_planner
        self._stem_renderer = stem_renderer
        self._timeline_compiler = timeline_compiler
        self._timeline_builder = timeline_builder
        self._resolve_executor = resolve_executor
        self._resolve_renderer = resolve_renderer
        self._audio_mixer = audio_mixer
        self._mix_attacher = mix_attacher
        self._quality_analyzer = quality_analyzer
        self._settings = settings or StageSettings()
        self._opportunities = opportunities
        self._fx_planner = fx_planner
        self._thumbnail_designer = thumbnail_designer
        self._reaction_suggester = reaction_suggester
        self._reactions = reactions

    def table(self) -> Mapping[TaskKind, TaskExecutor]:
        return {
            TaskKind.INSPECT: self.inspect,
            TaskKind.THUMBNAIL: self.thumbnail,
            TaskKind.PROXY: self.proxy,
            TaskKind.AUDIO_IMPROVEMENT: self.improve_audio,
            TaskKind.VIDEO_IMPROVEMENT: self.improve_video,
            TaskKind.AUDIO_ANALYSIS: self.analyze_audio,
            TaskKind.VIDEO_ANALYSIS: self.analyze_video,
            TaskKind.CONTENT_ANALYSIS: self.analyze_content,
            TaskKind.ALIGNMENT: self.align,
            TaskKind.STORY: self.story,
            TaskKind.PACING: self.pacing,
            TaskKind.BROLL: self.broll,
            TaskKind.CONTINUITY: self.continuity,
            TaskKind.REFRAMING: self.reframing,
            TaskKind.EDIT_PLAN: self.edit_plan,
            TaskKind.RELATIONSHIPS: self.relationships,
            TaskKind.VISUAL_STYLE: self.visual_style,
            TaskKind.GRAPHICS: self.graphics,
            TaskKind.CAPTIONS: self.captions,
            TaskKind.TRANSITIONS: self.transitions,
            TaskKind.VFX: self.vfx,
            TaskKind.SOUND_DESIGN: self.sound_design,
            TaskKind.THUMBNAIL_DESIGN: self.thumbnail_design,
            TaskKind.BROCHURE_STAGE: self.brochure_stage,
            TaskKind.TIMELINE: self.timeline,
            TaskKind.TIMELINE_BUILD: self.timeline_build,
            TaskKind.RESOLVE_EXECUTE: self.resolve_execute,
            TaskKind.AUDIO_MIX: self.audio_mix,
            TaskKind.DELIVER: self.deliver,
            TaskKind.QUALITY_CONTROL: self.quality_control,
        }

    def peeks(self) -> Mapping[TaskKind, TaskPeek]:
        """Pre-flight cache checks, only where an owner offers an exact, side-effect-free one."""
        return {
            TaskKind.INSPECT: self.peek_inspect,
            TaskKind.THUMBNAIL: self.peek_thumbnail,
            TaskKind.PROXY: self.peek_proxy,
        }

    def peek_inspect(self, job: TaskJob) -> TaskResult | None:
        found = self._inspector.find(job.id.asset_id)
        return None if found is None else _inspection_outcome(found, created=False)

    def peek_thumbnail(self, job: TaskJob) -> TaskResult | None:
        found = self._library.thumbnail(job.id.asset_id)
        if isinstance(found, Ok) and found.value is not None:
            return _outcome(False, thumbnail_asset_id=found.value.id)
        return None

    def peek_proxy(self, job: TaskJob) -> TaskResult | None:
        proxy = self._proxies.peek(self._proxy_command(job))
        return None if proxy is None else self._proxy_result(proxy)

    # --- foundation -----------------------------------------------------------------------
    def inspect(self, job: TaskJob) -> TaskResult:
        match self._inspector.execute(InspectMediaCommand(job.id.asset_id), job.ctx):
            case Ok(result):
                return _inspection_outcome(result, created=result.created)
            case Err(error):
                return _from_error(error)

    def thumbnail(self, job: TaskJob) -> TaskResult:
        asset_id = job.id.asset_id
        match self._library.thumbnail(asset_id):
            case Ok(existing) if existing is not None:
                return _outcome(False, thumbnail_asset_id=existing.id)
            case Err(error):
                return _from_error(error)
        began = self._clock.now()
        made = self._library.ensure_thumbnail(asset_id)
        if isinstance(made, Err):
            return _from_error(made.error)
        # ensure_thumbnail does not say whether it created the file; one that already existed
        # when this call began (made by a concurrent run) is a reuse, not new work.
        return _outcome(made.value.created_at >= began, thumbnail_asset_id=made.value.id)

    def _proxy_command(self, job: TaskJob) -> EnsureProxyCommand:
        profile = self._settings.proxy_profile
        if profile is None:
            return EnsureProxyCommand(job.id.asset_id)
        return EnsureProxyCommand(job.id.asset_id, profile=profile)

    @staticmethod
    def _proxy_result(proxy: ProxyDto) -> TaskResult:
        return TaskResult(
            TaskStatus.REUSED if proxy.reused else TaskStatus.SUCCEEDED,
            warnings=tuple(proxy.warnings),
            facts={
                "proxy_asset_id": proxy.proxy_asset_id,
                "profile": proxy.profile,
                "verdict": proxy.verdict.value,
                "evidence": proxy.evidence.value,
            },
        )

    def proxy(self, job: TaskJob) -> TaskResult:
        match self._proxies.execute(self._proxy_command(job), job.ctx):
            case Ok(proxy):
                return self._proxy_result(proxy)
            case Err(error):
                return _from_error(error)

    # --- improvement (derives new assets; the mix may play the improved dialogue) ----------
    def improve_audio(self, job: TaskJob) -> TaskResult:
        """Improve the recording and decide which audio the delivered dialogue plays (the
        payload: a ``DialogueSource`` when it is the enhanced asset, else ``None``)."""
        if self._lacks_audio(job):
            return _NO_AUDIO
        setting = self._settings.dialogue_source
        if setting not in _DIALOGUE_SOURCES:
            return TaskResult(
                TaskStatus.FAILED,
                f"unknown dialogue_source {setting!r} (auto, original or enhanced)",
            )
        profile = self._settings.audio_improvement_profile
        command = (
            ImproveAudioCommand(job.id.asset_id)
            if profile is None
            else ImproveAudioCommand(job.id.asset_id, profile=profile)
        )
        match self._audio_improver.execute(command, job.ctx):
            case Ok(result):
                inspected = self._upstream(job, TaskKind.INSPECT, InspectionResult)
                choice = _dialogue_choice(
                    setting, result, self._source_rate(job), audio_start(inspected)
                )
                return TaskResult(
                    TaskStatus.SUCCEEDED if result.created else TaskStatus.REUSED,
                    warnings=(*result.warnings, *((choice.warning,) if choice.warning else ())),
                    facts=_lineage(result, choice),
                    payload=choice.use,
                )
            case Err(error):
                return _from_error(error)

    def _source_rate(self, job: TaskJob) -> int | None:
        """The sample rate of the recording's first audio stream, as inspected (never probed)."""
        found = self._upstream(job, TaskKind.INSPECT, InspectionResult)
        stream = found.inspection.audio_stream() if found is not None else None
        return stream.sample_rate if stream is not None else None

    def improve_video(self, job: TaskJob) -> TaskResult:
        command = ImproveVideoCommand(
            job.id.asset_id,
            source_profile=self._settings.video_source_profile,
            processing_profile=self._settings.video_processing_profile,
        )
        match self._video_improver.execute(command, job.ctx):
            case Ok(result):
                return TaskResult(
                    TaskStatus.SUCCEEDED if result.created else TaskStatus.REUSED,
                    detail="" if result.changed else "footage needed nothing; source kept",
                    facts={"asset_id": result.asset.id, "changed": result.changed},
                )
            case Err(error):
                return _from_error(error)

    # --- analysis -------------------------------------------------------------------------
    def analyze_audio(self, job: TaskJob) -> TaskResult:
        """Analysis reads the ORIGINAL recording, never the enhanced asset: word timings are
        measured once on the source, and the enhanced dialogue is only played when it is proven
        sample-aligned with it (``_dialogue_choice``), so those timings stay valid 1:1."""
        if self._lacks_audio(job):
            return _NO_AUDIO
        transcription = TranscriptionConfig(
            language=self._settings.transcription_language,
            prompt=self._settings.transcription_prompt,
            device="cpu" if self._settings.cpu_only else "auto",
        )
        command = AnalyzeAudioCommand(
            job.id.asset_id, AudioIntelligenceConfig(transcription=transcription)
        )
        match self._audio_analyzer.execute(command, job.ctx):
            case Ok(result):
                return TaskResult(
                    TaskStatus.SUCCEEDED if result.created else TaskStatus.REUSED,
                    facts={
                        "timeline_asset_id": result.asset.id,
                        "transcript_asset_id": result.transcript_asset.id,
                    },
                    payload=result.timeline,
                )
            case Err(error):
                return _from_error(error)

    def analyze_video(self, job: TaskJob) -> TaskResult:
        profile = self._settings.video_analysis_profile
        runtime = RuntimeConfig(
            device=DeviceKind.CPU if self._settings.cpu_only else DeviceKind.AUTO,
            allow_model_download=self._settings.allow_model_download,
        )
        command = (
            AnalyzeVideoCommand(job.id.asset_id, runtime=runtime)
            if profile is None
            else AnalyzeVideoCommand(job.id.asset_id, profile=profile, runtime=runtime)
        )
        match self._video_analyzer.execute(command, job.ctx):
            case Ok(result):
                degraded = tuple(
                    f"{r.analyzer.value}: {r.state.value}"
                    for r in result.analysis.analyzers
                    if r.state in (AnalyzerState.NOT_AVAILABLE, AnalyzerState.FAILED)
                )
                base = _outcome(result.created, analysis_asset_id=result.asset.id)
                return TaskResult(
                    TaskStatus.PARTIAL if degraded else base.status,
                    "some analyzers did not run" if degraded else "",
                    warnings=degraded,
                    facts=base.facts,
                    payload=result.analysis,
                )
            case Err(error):
                return _from_error(error)

    def analyze_content(self, job: TaskJob) -> TaskResult:
        command = AnalyzeContentCommand(
            source_asset_id=job.id.asset_id,
            audio=AudioUse.TRANSCRIPT,
            config=ContentConfig(
                embedding=EmbeddingSettings(device="cpu" if self._settings.cpu_only else "auto")
            ),
            audio_timeline=self._upstream(job, TaskKind.AUDIO_ANALYSIS, AudioIntelligenceTimeline),
            video_analysis=self._upstream(job, TaskKind.VIDEO_ANALYSIS, VideoAnalysis),
        )
        match self._content_analyzer.execute(command, job.ctx):
            case Ok(result):
                degraded = tuple(
                    f"{s.stage}: {s.state.value}"
                    for s in result.analysis.stages
                    if s.state.value in _DEGRADED
                )
                base = _outcome(
                    result.created,
                    analysis_asset_id=result.asset.id if result.asset else None,
                )
                return TaskResult(
                    TaskStatus.PARTIAL if degraded else base.status,
                    "some stages did not run" if degraded else "",
                    warnings=degraded,
                    facts=base.facts,
                    payload=result.analysis,
                )
            case Err(error):
                return _from_error(error)

    def align(self, job: TaskJob) -> TaskResult:
        command = AlignCommand(
            job.id.asset_id,
            acquire=Acquire.STORED,
            audio_timeline=self._upstream(job, TaskKind.AUDIO_ANALYSIS, AudioIntelligenceTimeline),
            video_analysis=self._upstream(job, TaskKind.VIDEO_ANALYSIS, VideoAnalysis),
            content_analysis=self._upstream(job, TaskKind.CONTENT_ANALYSIS, ContentAnalysis),
        )
        match self._aligner.execute(command, job.ctx):
            case Ok(result):
                degraded = tuple(
                    f"{s.stage}: {s.state.value}"
                    for s in result.document.stages
                    if s.state.value in _DEGRADED
                )
                base = _outcome(result.created, alignment_asset_id=result.asset.id)
                return TaskResult(
                    TaskStatus.PARTIAL if degraded else base.status,
                    "some stages did not run" if degraded else "",
                    warnings=degraded,
                    facts=base.facts,
                    payload=result.document,
                )
            case Err(error):
                return _from_error(error)

    def relationships(self, job: TaskJob) -> TaskResult:
        """Propose claims for this asset from its STORED inspection (nothing is probed).

        Detection proposes only; a person decides. The result is the claims' business, not this
        task's: it reports how many were proposed or refreshed and whether the asset was new.
        """
        match self._relationships.analyze(
            AnalyzeAssetCommand(job.id.asset_id, frozenset(DETECTOR_IDS)), job.ctx
        ):
            case Ok(analysis):
                if not analysis.inspection_available:
                    return TaskResult(
                        TaskStatus.SKIPPED_UNAVAILABLE, "no stored inspection to read (not probed)"
                    )
                fresh = [r for r in analysis.results if not r.unchanged]
                base = _outcome(
                    bool(fresh),
                    proposed=sum(r.proposed for r in analysis.results),
                    made_stale=sum(r.made_stale for r in analysis.results),
                    capped=sum(r.capped for r in analysis.results),
                )
                capped = tuple(f"{r.detector}: capped" for r in analysis.results if r.capped)
                return TaskResult(
                    TaskStatus.PARTIAL if capped else base.status,
                    "more candidates than the cap allows" if capped else "",
                    warnings=capped,
                    facts=base.facts,
                )
            case Err(error):
                return _from_error(error)

    def _product_pages(self) -> tuple[tuple[str, str, float, float], ...]:
        """The article pages of the (one) shop screen recording of this edit."""
        recordings = {asset for asset, *_ in self._settings.screen_windows}
        if len(recordings) != 1:
            return ()
        (asset,) = recordings
        return tuple((asset, name, start, end) for name, start, end in self._settings.shop_pages)

    def _members(self, asset_id: str) -> tuple[str, ...]:
        """The recordings a project stage of ``asset_id`` plans over: the whole project, in its
        order, for the anchor; only the recording itself otherwise."""
        project = self._settings.project_assets
        return project if project and project[0] == asset_id else (asset_id,)

    def _transcripts(self, job: TaskJob) -> dict[str, AudioIntelligenceTimeline]:
        """The transcript of every recording the stage plans over (a project's members too)."""
        found = (
            (a, job.payload_as(TaskId(a, TaskKind.AUDIO_ANALYSIS), AudioIntelligenceTimeline))
            for a in self._members(job.id.asset_id)
        )
        return {a: t for a, t in found if t is not None}

    def story(self, job: TaskJob) -> TaskResult:
        asset_id = job.id.asset_id
        content = self._upstream(job, TaskKind.CONTENT_ANALYSIS, ContentAnalysis)
        alignment = self._upstream(job, TaskKind.ALIGNMENT, AlignmentDocument)
        command = PlanStoryCommand(
            self._members(asset_id),
            config=StoryConfig(self._settings.story_format or StoryConfig().format),
            acquire=StoryAcquire.STORED,
            llm=self._settings.story_llm,
            context=self._settings.story_context,
            content_analyses={} if content is None else {asset_id: content},
            alignments={} if alignment is None else {asset_id: alignment},
        )
        match self._story_planner.execute(command, job.ctx):
            case Ok(result):
                # The picture side is optional (an audio-only recording has none), so only a
                # stage that FAILED, or a model that was asked for and did not deliver, is a gap.
                degraded = tuple(
                    f"{s.stage}: {s.state.value}"
                    for s in result.plan.stages
                    if s.state is StageState.FAILED
                    or (s.stage == "refinement" and s.state is not StageState.OK)
                )
                base = _outcome(
                    result.created,
                    story_asset_id=result.asset.id,
                    plan_version=result.plan.plan_version,
                    sections=len(result.plan.sections),
                    issues=len(result.plan.completeness_issues),
                )
                return TaskResult(
                    TaskStatus.PARTIAL if degraded else base.status,
                    "some stages did not run" if degraded else "",
                    warnings=degraded,
                    facts=base.facts,
                    payload=result.plan,
                )
            case Err(error):
                return _from_error(error)

    def pacing(self, job: TaskJob) -> TaskResult:
        """Analyse the rhythm from the in-memory upstream results (nothing is recomputed). The
        story plan is read when one was made; pacing never asks for it. A target length given for
        the edit is the pacing target's maximum."""
        asset_id = job.id.asset_id
        seconds = self._settings.edit_target_seconds
        command = AnalyzePacingCommand(
            self._members(asset_id),
            config=PacingConfig(
                profile=self._settings.pacing_profile,
                strategy=Strategy(self._settings.pacing_strategy or Strategy.BALANCED.value),
                target=None if seconds is None else PacingTarget(maximum=seconds),
            ),
            story_format=self._settings.story_format,
            story_plan=self._upstream(job, TaskKind.STORY, StoryPlan),
            audio_timelines=_given(
                asset_id, self._upstream(job, TaskKind.AUDIO_ANALYSIS, AudioIntelligenceTimeline)
            ),
            content_analyses=_given(
                asset_id, self._upstream(job, TaskKind.CONTENT_ANALYSIS, ContentAnalysis)
            ),
            video_analyses=_given(
                asset_id, self._upstream(job, TaskKind.VIDEO_ANALYSIS, VideoAnalysis)
            ),
            alignments=_given(asset_id, self._upstream(job, TaskKind.ALIGNMENT, AlignmentDocument)),
        )
        match self._pacing_analyzer.execute(command, job.ctx):
            case Ok(result):
                analysis = result.analysis
                partial = analysis.state is PacingState.PARTIAL
                base = _outcome(
                    result.created,
                    pacing_asset_id=result.asset.id,
                    analysis_version=analysis.analysis_version,
                    profile=analysis.profile,
                    recommendations=len(analysis.recommendations),
                )
                return TaskResult(
                    TaskStatus.PARTIAL if partial else base.status,
                    "an input a whole level needs was missing" if partial else "",
                    warnings=tuple(
                        i.detail for i in analysis.issues if i.severity.value == "unresolved"
                    )[:5]
                    if partial
                    else (),
                    facts=base.facts,
                    payload=analysis,
                )
            case Err(error):
                return _from_error(error)

    def broll(self, job: TaskJob) -> TaskResult:
        """Find supplementary footage for the passages from the in-memory upstream results and the
        library's stored shot indexes (nothing is analysed). The story plan and pacing analysis are
        read when this run made them; B-roll never asks for them."""
        asset_id = job.id.asset_id
        command = AnalyzeBrollCommand(
            self._members(asset_id),
            config=BrollConfig(profile=self._settings.broll_profile),
            story_format=self._settings.story_format,
            story_plan=self._upstream(job, TaskKind.STORY, StoryPlan),
            content_analyses=_given(
                asset_id, self._upstream(job, TaskKind.CONTENT_ANALYSIS, ContentAnalysis)
            ),
            audio_timelines=_given(
                asset_id, self._upstream(job, TaskKind.AUDIO_ANALYSIS, AudioIntelligenceTimeline)
            ),
            video_analyses=_given(
                asset_id, self._upstream(job, TaskKind.VIDEO_ANALYSIS, VideoAnalysis)
            ),
            alignments=_given(asset_id, self._upstream(job, TaskKind.ALIGNMENT, AlignmentDocument)),
            pacing=self._upstream(job, TaskKind.PACING, PacingAnalysis),
        )
        match self._broll_analyzer.execute(command, job.ctx):
            case Ok(result):
                analysis = result.analysis
                partial = analysis.state is BrollState.PARTIAL
                base = _outcome(
                    result.created,
                    broll_asset_id=result.asset.id,
                    analysis_version=analysis.analysis_version,
                    profile=analysis.profile,
                    recommendations=len(analysis.recommendations),
                    covered=len(analysis.satisfied()),
                    gaps=len(analysis.gaps),
                    searched_assets=analysis.pool.assets,
                )
                return TaskResult(
                    TaskStatus.PARTIAL if partial else base.status,
                    "part of the library or a search model could not be used" if partial else "",
                    warnings=(
                        *(g.reason for g in analysis.gaps[:3]),
                        *(f"{a}: {why}" for a, why in analysis.pool.skipped[:2]),
                    ),
                    facts=base.facts,
                    payload=analysis,
                )
            case Err(error):
                return _from_error(error)

    def continuity(self, job: TaskJob) -> TaskResult:
        """Judge the cuts of the edit plan made in this run, from the in-memory upstream results
        (nothing is recomputed). The editing stage reads the stored result on its next planning."""
        asset_id = job.id.asset_id
        plan = self._upstream(job, TaskKind.EDIT_PLAN, EditPlan)
        if plan is None:
            return TaskResult(TaskStatus.SKIPPED_DEPENDENCY, "no edit plan to judge")
        command = AnalyzeContinuityCommand(
            sequence_of(plan),
            config=ContinuityConfig(
                profile=self._settings.continuity_profile,
                strictness=self._settings.continuity_strictness,
            ),
            video_analyses=_given(
                asset_id, self._upstream(job, TaskKind.VIDEO_ANALYSIS, VideoAnalysis)
            ),
            audio_timelines=_given(
                asset_id, self._upstream(job, TaskKind.AUDIO_ANALYSIS, AudioIntelligenceTimeline)
            ),
            alignments=_given(asset_id, self._upstream(job, TaskKind.ALIGNMENT, AlignmentDocument)),
            broll=self._upstream(job, TaskKind.BROLL, BrollAnalysis),
        )
        match self._continuity_analyzer.execute(command, job.ctx):
            case Ok(result):
                analysis = result.analysis
                partial = analysis.state is ContinuityState.PARTIAL
                base = _outcome(
                    result.created,
                    continuity_asset_id=result.asset.id,
                    analysis_version=analysis.analysis_version,
                    profile=analysis.profile,
                    transitions=analysis.metrics.transitions,
                    evaluated=analysis.metrics.evaluated,
                    reused_cuts=analysis.metrics.reused,
                    issues=len(analysis.issues),
                    surfaced=len(analysis.surfaced()),
                    unresolved=len(analysis.unresolved),
                )
                return TaskResult(
                    TaskStatus.PARTIAL if partial else base.status,
                    "some cuts had no picture evidence" if partial else "",
                    warnings=tuple(i.explanation for i in analysis.surfaced()[:3]),
                    facts=base.facts,
                    payload=analysis,
                )
            case Err(error):
                return _from_error(error)

    def reframing(self, job: TaskJob) -> TaskResult:
        """Recommend a crop per shot for the chosen target format from the in-memory upstream
        results (nothing is recomputed). The editing stage consumes the result of this run."""
        asset_id = job.id.asset_id
        s = self._settings
        # without a target of its own, the output is the target: a Short must fill 9:16
        wanted = s.reframing_target or s.output_format
        if wanted is None:
            return TaskResult(
                TaskStatus.SKIPPED_UNAVAILABLE,
                "no target format chosen: framing means nothing without one (reframing_target)",
            )
        try:
            width, height = s.reframing_resolution or (None, None)
            target = TargetFormat.of(wanted, width=width, height=height)
        except InvariantViolation as exc:
            return TaskResult(TaskStatus.FAILED, exc.user_message)
        command = AnalyzeReframingCommand(
            self._members(asset_id),
            target,
            config=ReframingConfig(
                # a vertical Short cut from a wide recording needs the face held in the middle
                profile=s.reframing_profile
                or ("shorts_talking_head" if _portrait(wanted) and not s.story_format else None),
                safe_areas=s.reframing_safe_areas,
                keep_out=s.reframing_keep_out,
            ),
            story_format=s.story_format,
            story_plan=self._upstream(job, TaskKind.STORY, StoryPlan),
            video_analyses=_given(
                asset_id, self._upstream(job, TaskKind.VIDEO_ANALYSIS, VideoAnalysis)
            ),
            alignments=_given(asset_id, self._upstream(job, TaskKind.ALIGNMENT, AlignmentDocument)),
        )
        match self._reframing_analyzer.execute(command, job.ctx):
            case Ok(result):
                analysis = result.analysis
                partial = analysis.state is ReframingState.PARTIAL
                base = _outcome(
                    result.created,
                    reframing_asset_id=result.asset.id,
                    analysis_version=analysis.analysis_version,
                    target=analysis.target.name,
                    profile=analysis.profile,
                    shots=analysis.metrics.shots,
                    reused_shots=analysis.metrics.reused,
                    unreframeable=analysis.metrics.unreframeable,
                    uncertain=analysis.metrics.uncertain,
                )
                return TaskResult(
                    TaskStatus.PARTIAL if partial else base.status,
                    "some shots had no subject or quality evidence" if partial else "",
                    warnings=tuple(r.reasons[0] for r in analysis.unreframeable() if r.reasons)[:3],
                    facts=base.facts,
                    payload=analysis,
                )
            case Err(error):
                return _from_error(error)

    def _take_audio(self, job: TaskJob, take_id: str) -> AudioIntelligenceTimeline | None:
        """The take's words: this run's analysis, else the stored one (a reused analysis hands no
        payload on; the analyser answers from the library at once)."""
        found = self._transcripts(job).get(take_id) or self._upstream(
            job, TaskKind.AUDIO_ANALYSIS, AudioIntelligenceTimeline
        )
        if found is not None:
            return found
        transcription = TranscriptionConfig(
            language=self._settings.transcription_language,
            prompt=self._settings.transcription_prompt,
            device="cpu" if self._settings.cpu_only else "auto",
        )
        match self._audio_analyzer.execute(
            AnalyzeAudioCommand(take_id, AudioIntelligenceConfig(transcription=transcription)),
            job.ctx,
        ):
            case Ok(result):
                return result.timeline
            case _:
                return None

    def _clip_wishes(
        self, job: TaskJob, take_id: str
    ) -> tuple[tuple[str, str, float, float, float, float, str], ...]:
        """The cover clips as cover wishes: each over the sentence of the take that says it."""
        audio = self._take_audio(job, take_id) if self._settings.cover_clips else None
        if audio is None:
            return ()
        words = [(w.raw_word, w.start, w.end) for w in audio.transcript.words]
        out: list[tuple[str, str, float, float, float, float, str]] = []
        for footage, phrase, offset, seconds in self._settings.cover_clips:
            span = cover_span(words, phrase)
            if span is None:  # nobody says it: the clip stays out (never placed by guess)
                continue
            out.append((footage, take_id, span.start, span.end, offset, seconds, phrase))
        return tuple(out)

    def _word_cuts(
        self, job: TaskJob, take_id: str
    ) -> tuple[tuple[str, float, float, str], ...]:
        """The owner's ``cut_words`` as word cuts: the first time each word is said in the take."""
        audio = self._take_audio(job, take_id) if self._settings.cut_words else None
        if audio is None:
            return ()
        out: list[tuple[str, float, float, str]] = []
        for want in self._settings.cut_words:
            key = "".join(c for c in want.casefold() if c.isalnum())
            hit = next(
                (
                    w
                    for w in audio.transcript.words
                    if "".join(c for c in w.raw_word.casefold() if c.isalnum()) == key
                ),
                None,
            )
            if hit is not None:
                out.append((take_id, hit.start, hit.end, f"owner: cut the false start {want!r}"))
        return tuple(out)

    def edit_plan(self, job: TaskJob) -> TaskResult:
        """Plan the edit from the story plan and the in-memory upstream results (nothing is
        recomputed). A hard target the material cannot meet is PARTIAL: a plan exists, a hard
        constraint is not met."""
        asset_id = job.id.asset_id
        story = self._upstream(job, TaskKind.STORY, StoryPlan)
        content = self._upstream(job, TaskKind.CONTENT_ANALYSIS, ContentAnalysis)
        audio = self._upstream(job, TaskKind.AUDIO_ANALYSIS, AudioIntelligenceTimeline)
        video = self._upstream(job, TaskKind.VIDEO_ANALYSIS, VideoAnalysis)
        alignment = self._upstream(job, TaskKind.ALIGNMENT, AlignmentDocument)
        seconds = self._settings.edit_target_seconds
        s_wishes = (
            *self._settings.cover_wishes,
            *self._clip_wishes(job, asset_id),
        )
        s_cuts = (*self._settings.speech_cuts, *self._word_cuts(job, asset_id))
        target = (
            None
            if seconds is None
            else TargetDuration(
                high=seconds,
                mode=DurationMode.HARD if self._settings.edit_target_hard else DurationMode.SOFT,
            )
        )
        command = PlanEditCommand(
            self._members(asset_id),
            config=EditConfig(
                profile=self._settings.edit_profile,
                target=target,
                excerpt=self._settings.edit_excerpt,
                excerpt_mode=ExcerptMode(self._settings.edit_excerpt_mode),
                codes=_codes_of(self._settings.script_text),
                brand=self._settings.brand,
                product_pages=self._product_pages(),
                inserts=self._settings.edit_inserts,
                interludes=self._settings.edit_interludes,
                voice_overlap=self._settings.voice_overlap,
                speech_cuts=s_cuts,
                intro_first=self._settings.story_format == "short",
                replaces=self._settings.edit_replaces,
                entities=tuple(
                    dict.fromkeys(
                        [n for n, _ in self._settings.product_images]
                        + [n for n, _, _ in self._settings.product_cards]
                        + list(self._settings.edit_entities)
                    )
                ),
                accept_review_trims=bool(self._settings.edit_accept_review_trims),
                conform_cuts=conform_cuts(self._settings.excluded_speech),
                intro_asset_id=self._settings.intro_asset_id,
                outro_asset_id=self._settings.outro_asset_id,
                cover_wishes=tuple(
                    CoverWish(
                        footage_asset_id=footage,
                        over_asset_id=over,
                        over_start=start,
                        over_end=end,
                        footage_start=offset,
                        max_seconds=most,
                        note=note,
                    )
                    for footage, over, start, end, offset, most, note in s_wishes
                ),
            ),
            story_format=self._settings.story_format,
            story_plan=story,
            acquire=EditAcquire.STORED,
            content_analyses={} if content is None else {asset_id: content},
            audio_timelines={} if audio is None else {asset_id: audio},
            video_analyses={} if video is None else {asset_id: video},
            alignments={} if alignment is None else {asset_id: alignment},
            pacing=self._upstream(job, TaskKind.PACING, PacingAnalysis),
            broll=self._upstream(job, TaskKind.BROLL, BrollAnalysis),
            reframing=self._upstream(job, TaskKind.REFRAMING, ReframingAnalysis),
            reframing_target=self._settings.reframing_target,
            carry_overrides=self._settings.carry_overrides,
        )
        result_or_error = self._edit_planner.execute(command, job.ctx)
        if isinstance(result_or_error, Ok) and (
            cuts := excluded_cuts(
                result_or_error.value.plan,
                self._settings.excluded_speech,
                s_cuts,
            )
        ):
            result_or_error = self._edit_planner.execute(
                replace(command, overrides=(*command.overrides, *cuts)), job.ctx
            )
        match result_or_error:
            case Ok(result):
                plan = result.plan
                unmet = plan.state is PlanState.UNMET_CONSTRAINTS
                base = _outcome(
                    result.created,
                    edit_plan_asset_id=result.asset.id,
                    plan_version=plan.plan_version,
                    profile=plan.profile,
                    placements=len(plan.placements),
                    decisions=len(plan.decisions),
                    issues=len(plan.issues),
                    # A condensed Short: the story parts it must carry and those it does.
                    short_parts_required=[p.part for p in plan.short_parts],
                    short_parts_present=[p.part for p in plan.short_parts if p.present],
                )
                return TaskResult(
                    TaskStatus.PARTIAL if unmet else base.status,
                    "a hard constraint is not met" if unmet else "",
                    warnings=tuple(
                        i.detail for i in plan.issues if i.kind.value == "target_not_met"
                    )
                    if unmet
                    else (),
                    facts=base.facts,
                    payload=plan,
                )
            case Err(error):
                return _from_error(error)

    # --- Layer 4: stored plans and rendered assets ------------------------------------------
    def _edit_state(self, job: TaskJob) -> EditPlan | TaskResult | str:
        """The edit plan of this run; else WHY there is none (a ``str`` note: no speech, or no
        edit was asked for). An edit that was asked for and did not deliver for any other reason
        (failed, cancelled, a failed upstream) is a ``TaskResult``: the whole recording never
        silently stands in for a failed edit."""
        found = job.upstream.get(TaskId(job.id.asset_id, TaskKind.EDIT_PLAN))
        if found is None:
            return "no edit plan in this run: planned on the whole recording (no-speech path)"
        plan = self._upstream(job, TaskKind.EDIT_PLAN, EditPlan)
        if plan is not None:
            return plan
        if TaskStatus.SKIPPED_UNAVAILABLE in (found.status, found.cause):
            why = found.detail or found.status.value
            return f"no edit plan ({why}): planned on the whole recording (no-speech path)"
        return TaskResult(
            TaskStatus.SKIPPED_DEPENDENCY,
            f"edit_plan {found.status.value}"
            + (f": {found.detail}" if found.detail else "")
            + "; the whole recording is never used in place of a failed edit",
        )

    def _basis(self, job: TaskJob) -> _Basis | TaskResult:
        style = self._upstream(job, TaskKind.VISUAL_STYLE, ResolveStyleResult)
        if style is None:
            return TaskResult(TaskStatus.SKIPPED_DEPENDENCY, "no resolved visual style")
        state = self._edit_state(job)
        if isinstance(state, TaskResult):
            return state
        if isinstance(state, EditPlan):
            return _Basis(view_of(state, self._upstream(job, TaskKind.STORY, StoryPlan)), style)
        inspection = self._upstream(job, TaskKind.INSPECT, InspectionResult)
        view = (
            None
            if inspection is None
            else no_speech_view(job.id.asset_id, inspection, self._settings.story_format)
        )
        if view is None:
            return TaskResult(
                TaskStatus.SKIPPED_UNAVAILABLE,
                "no edit plan and no inspected duration: there is nothing to place",
            )
        return _Basis(view, style, note=state)

    def _output_size(self) -> tuple[int, int] | None:
        """The delivery size: explicit, else the standard size of the delivery shape (the
        output format, else the reframing target), else ``None`` (the profile's own shape)."""
        s = self._settings
        if s.output_resolution is not None:
            return s.output_resolution
        shape = s.output_format or s.reframing_target
        if shape is None:
            return None
        size = DEFAULT_OUTPUT.get(shape)
        if size is None:
            raise InvariantViolation(
                f"unsupported output format {shape!r}",
                user_message=f"The channel style defines {', '.join(DEFAULT_OUTPUT)}, not {shape}.",
            )
        return size

    def visual_style(self, job: TaskJob) -> TaskResult:
        """Resolve (or reuse) the channel style for the delivery format: the one place the format
        profile is chosen. Its reference goes to every other Layer 4 task."""
        state = self._edit_state(job)
        if isinstance(state, TaskResult):
            return state
        plan = state if isinstance(state, EditPlan) else None
        s = self._settings
        try:
            size = self._output_size()
        except InvariantViolation as exc:
            return TaskResult(TaskStatus.FAILED, exc.user_message)
        command = ResolveStyleCommand(
            anchor_asset_id=job.id.asset_id,
            project_id=plan.project_id if plan else None,
            width=size[0] if size else None,
            height=size[1] if size else None,
            config=StyleConfig(profile=s.format_profile, sponsored=s.sponsored),
            story_format=plan.target_format if plan else s.story_format,
            # a Short is laid out on the portrait stage of the newest identity (centred stickers,
            # full cards); a project style pinned to an older version would keep the old zones
            identity_version=(
                CURRENT_IDENTITY_VERSION if size is not None and size[1] > size[0] else None
            ),
            brand_assets=tuple(BrandAssetBinding(slot, asset) for slot, asset in s.brand_assets),
        )
        match self._style_resolver.execute(command):
            case Ok(result):
                style = result.style
                errors = tuple(c.message for c in style.checks if c.severity.value == "error")
                return TaskResult(
                    TaskStatus.SUCCEEDED if result.created else TaskStatus.REUSED,
                    "" if plan else str(state),
                    warnings=errors[:3],
                    facts={
                        "plan_asset_id": result.document.id,
                        "document_type": "visual_style",
                        "plan_version": style.style_version,
                        "fingerprint": style.fingerprint,
                        "profile": style.profile,
                        "identity_version": style.identity_version,
                        "output": f"{style.output.width}x{style.output.height}",
                        "path": "edit" if plan else "no_speech",
                    },
                    payload=result,
                )
            case Err(error):
                return _from_error(error)

    @staticmethod
    def _planned(
        basis: _Basis,
        *,
        created: bool,
        state: str,
        document: MediaAssetDto,
        document_type: str,
        plan_version: int,
        rendered: list[str],
        payload: object,
        warnings: tuple[str, ...] = (),
        **facts: JsonValue,
    ) -> TaskResult:
        """One shape for every Layer 4 plan: the report's "Layer 4 package" reads these facts."""
        partial = state == "partial"
        view, ref = basis.view, basis.style.ref
        why = "some items fell back or could not be made" if partial else ""
        status = TaskStatus.SUCCEEDED if created else TaskStatus.REUSED
        return TaskResult(
            TaskStatus.PARTIAL if partial else status,
            "; ".join(d for d in (why, basis.note) if d),
            warnings=warnings[:5],
            facts={
                "plan_asset_id": document.id,
                "document_type": document_type,
                "plan_version": plan_version,
                "state": state,
                "path": basis.path,
                "anchor_asset_id": view.anchor_asset_id,
                "edit_plan_id": view.edit_plan_id,
                "edit_plan_version": view.plan_version,
                "style_asset_id": ref.document_id,
                "style_fingerprint": ref.fingerprint,
                "rendered_asset_ids": list(dict.fromkeys(rendered)),
                **facts,
            },
            payload=payload,
        )

    @staticmethod
    def _size(basis: _Basis) -> tuple[int, int]:
        output = basis.style.style.output
        return output.width, output.height

    def graphics(self, job: TaskJob) -> TaskResult:
        """Plan (and render) the graphics of the edit from its sections, editorial requests and
        the commerce facts heard in each section, in the resolved style."""
        basis = self._basis(job)
        if isinstance(basis, TaskResult):
            return basis
        s = self._settings
        width, height = self._size(basis)
        brief = graphics_brief(
            basis.view,
            width=width,
            height=height,
            sponsored=s.sponsored,
            transcript=self._transcripts(job),
            video=self._upstream(job, TaskKind.VIDEO_ANALYSIS, VideoAnalysis),
            script_text=s.script_text,
            opportunities=self._opportunities if s.opportunities else None,
            opportunity_script=s.opportunity_script,
            product_images=dict(s.product_images),
            wishes=s.graphic_wishes,
            product_cards=s.product_cards,
            show_pictures=s.show_pictures,
            stills=s.stills,
            # a full-screen card may sit on the fireworks footage only when a clean one is bound
            fire_plate=s.background_footage is not None,
            brand=s.brand,
            brand_url=s.brand_url,
            brief_notes=s.brief_notes,
            clip_credits=s.clip_credits,
            patch=tuple(json.loads(p) for p in s.graphic_patch),
            # the channel's own outro is the end screen; a Short ends on its payoff
            end_screen=(
                False if s.outro_asset_id or s.edit_excerpt or _portrait(s.output_format) else None
            ),
        )
        overlays, _ = fx_orders(
            basis.view,
            self._transcripts(job),
            self._fx_planner,
            s.fx_style or ("creator_fun" if _portrait(s.output_format) else "off"),
            brief.orders,
            topic=s.fx_topic,
        )
        if overlays:
            brief = replace(brief, orders=(*brief.orders, *overlays))
        profile = _pick(s.graphics_profile, GRAPHICS_PROFILE_OF, basis.style.style.profile)
        command = PlanGraphicsCommand(
            brief=brief,
            style=basis.style.ref,
            config=MotionGraphicsConfig(
                profile=profile,
                overrides={"craft.feel": s.graphics_feel} if s.graphics_feel else {},
            ),
            render=s.layer4_render,
        )
        match self._graphics_planner.execute(command, job.ctx):
            case Ok(result):
                plan = result.plan
                return self._planned(
                    basis,
                    created=result.created,
                    state=plan.state.value,
                    document=result.document,
                    document_type=GRAPHICS_DOCUMENT,
                    plan_version=plan.plan_version,
                    rendered=[
                        g.render.asset_id for g in plan.graphics if g.render and g.render.asset_id
                    ],
                    payload=plan,
                    warnings=plan.warnings,
                    profile=plan.provenance.profile,
                    graphics=len(plan.graphics),
                    drawn=sum(g.status is ItemStatus.OK for g in plan.graphics),
                )
            case Err(error):
                return _from_error(error)

    def captions(self, job: TaskJob) -> TaskResult:
        """Plan (and render) the captions from the transcript and content analysis of this run,
        after the graphics (a fact a graphic shows is not captioned again)."""
        basis = self._basis(job)
        if isinstance(basis, TaskResult):
            return basis
        asset_id, s = job.id.asset_id, self._settings
        width, height = self._size(basis)
        command = PlanCaptionsCommand(
            timeline=caption_timeline(basis.view, width=width, height=height),
            style=basis.style.ref,
            config=CaptionConfig(profile=s.caption_profile),
            render=s.layer4_render,
            transcripts=_given(
                asset_id, self._upstream(job, TaskKind.AUDIO_ANALYSIS, AudioIntelligenceTimeline)
            ),
            contents=_given(
                asset_id, self._upstream(job, TaskKind.CONTENT_ANALYSIS, ContentAnalysis)
            ),
            graphics=self._upstream(job, TaskKind.GRAPHICS, GraphicsPlan),
        )
        match self._caption_planner.execute(command, job.ctx):
            case Ok(result):
                plan = result.plan
                return self._planned(
                    basis,
                    created=result.created,
                    state=plan.state.value,
                    document=result.asset,
                    document_type=CAPTION_DOCUMENT,
                    plan_version=plan.plan_version,
                    rendered=[c.render.asset_id for c in plan.segments if c.render.asset_id],
                    payload=plan,
                    warnings=plan.warnings,
                    mode=plan.mode.value,
                    mode_reason=plan.mode_reason,
                    captions=len(plan.segments),
                )
            case Err(error):
                return _from_error(error)

    def transitions(self, job: TaskJob) -> TaskResult:
        """Plan the transition (and the audio transition) of every cut of the edit, bookending
        what the graphics plan placed; graphic overlays are rendered through motion graphics."""
        basis = self._basis(job)
        if isinstance(basis, TaskResult):
            return basis
        s = self._settings
        sequence = transition_sequence(
            basis.view, graphics=self._upstream(job, TaskKind.GRAPHICS, GraphicsPlan)
        )
        profile = _pick(s.transition_profile, TRANSITION_PROFILE_OF, basis.style.style.profile)
        command = PlanTransitionsCommand(
            sequence,
            style=basis.style.ref,
            config=TransitionConfig(profile=profile),
            render=s.layer4_render,
        )
        match self._transition_planner.execute(command, job.ctx):
            case Ok(result):
                plan = result.plan
                return self._planned(
                    basis,
                    created=result.created,
                    state=plan.state.value,
                    document=result.asset,
                    document_type=TRANSITION_DOCUMENT,
                    plan_version=plan.plan_version,
                    rendered=[
                        t.overlay.asset_id
                        for t in plan.transitions
                        if t.overlay is not None and t.overlay.asset_id
                    ],
                    payload=plan,
                    warnings=plan.warnings,
                    profile=plan.profile,
                    boundaries=len(plan.transitions),
                    events=len(plan.events),
                )
            case Err(error):
                return _from_error(error)

    def vfx(self, job: TaskJob) -> TaskResult:
        """Plan (and render) shot effects with restraint, from the video analysis of this run
        (handed in memory) and the speech each clip carries (never retimed)."""
        basis = self._basis(job)
        if isinstance(basis, TaskResult):
            return basis
        asset_id, s = job.id.asset_id, self._settings
        width, height = self._size(basis)
        shots = vfx_shots(
            basis.view,
            width=width,
            height=height,
            transcript=self._transcripts(job),
        )
        command = PlanVfxCommand(
            shots,
            style=basis.style.ref,
            config=VfxConfig(
                profile=_pick(s.vfx_profile, VFX_PROFILE_OF, basis.style.style.profile),
                overrides={k: list(v) if isinstance(v, tuple) else v for k, v in s.vfx_overrides},
            ),
            render=s.layer4_render,
            video_analyses=_given(
                asset_id, self._upstream(job, TaskKind.VIDEO_ANALYSIS, VideoAnalysis)
            ),
        )
        match self._vfx_planner.execute(command, job.ctx):
            case Ok(result):
                plan = result.plan
                return self._planned(
                    basis,
                    created=result.created,
                    state=plan.state.value,
                    document=result.asset,
                    document_type=VFX_DOCUMENT,
                    plan_version=plan.plan_version,
                    rendered=[t.output.asset_id for t in plan.treatments if t.output is not None],
                    payload=plan,
                    warnings=plan.warnings,
                    profile=plan.provenance.profile,
                    treatments=len(plan.treatments),
                )
            case Err(error):
                return _from_error(error)

    def sound_design(self, job: TaskJob) -> TaskResult:
        """Plan music, effects and mix intent from the owner's sound library, synced to the
        graphics, transition and caption events of this run, then render the stem."""
        basis = self._basis(job)
        if isinstance(basis, TaskResult):
            return basis
        asset_id, s = job.id.asset_id, self._settings
        graphics = self._upstream(job, TaskKind.GRAPHICS, GraphicsPlan)
        events = sync_events(
            basis.view,
            graphics=graphics,
            transitions=self._upstream(job, TaskKind.TRANSITIONS, TransitionPlan),
            captions=self._upstream(job, TaskKind.CAPTIONS, CaptionPlan),
            extra=direction_sounds(
                basis.view,
                self._transcripts(job),
                self._opportunities if s.opportunities else None,
                s.opportunity_script,
                sponsored=s.sponsored,
            )
            + emotion_sounds(basis.view, s.cover_emotions)
            + (opening_sounds(basis.view) if s.story_format == "short" else ())
            + screen_click_events(basis.view, s.screen_clicks)
            + (stage_events(stage) if (stage := self._stage(job)) is not None else ()),
        )
        style_profile = basis.style.style.profile
        # Music profiles share the channel's format names; ``None`` = by the story format.
        profile = s.sound_profile or (style_profile if style_profile in SOUND_PROFILES else None)
        command = PlanSoundDesignCommand(
            soundtrack_timeline(
                basis.view, events, graphics.timeline_end_with_bookends if graphics else None
            ),
            config=SoundDesignConfig(
                profile=profile,
                overrides=dict(s.sound_overrides),
                # a vertical delivery is a Short: an effect on every moment, the bed closer
                short_form=_portrait(s.output_format or s.reframing_target),
            ),
            audio_timelines=_given(
                asset_id, self._upstream(job, TaskKind.AUDIO_ANALYSIS, AudioIntelligenceTimeline)
            ),
            story_plan=self._upstream(job, TaskKind.STORY, StoryPlan),
            pacing=self._upstream(job, TaskKind.PACING, PacingAnalysis),
        )
        planned = self._sound_planner.execute(command, job.ctx)
        if isinstance(planned, Err):
            return _from_error(planned.error)
        result = planned.value
        plan = result.plan
        created, state, warnings = result.created, plan.state.value, plan.warnings
        rendered: list[str] = []
        if s.layer4_render and plan.used_asset_ids():
            match self._stem_renderer.execute(RenderSoundStemCommand(result.asset.id), job.ctx):
                case Ok(stem):
                    created = created or stem.created
                    rendered.append(stem.asset.id)
                case Err(error):
                    state = "partial"
                    warnings = (f"stem not rendered: {getattr(error, 'user_message', error)}",)
        return self._planned(
            basis,
            created=created,
            state=state,
            document=result.asset,
            document_type=SOUND_DESIGN_PLAN,
            plan_version=plan.plan_version,
            rendered=rendered,
            payload=plan,
            warnings=warnings,
            profile=plan.profile,
            music_cues=len(plan.music),
            sound_effects=len(plan.sfx),
            missing_assets=len(plan.missing_assets),
            sync_events=len(events),
            credits=plan.credit_lines,
        )

    # --- Layer 5: the timeline specification ------------------------------------------------
    def thumbnail_design(self, job: TaskJob) -> TaskResult:
        """The video's A/B/C thumbnails from the owner's headline, a reaction picture (given,
        tagged in the library, or the best moment of the recordings) and the product pictures."""
        if self._thumbnail_designer is None:
            return TaskResult(TaskStatus.SKIPPED_UNAVAILABLE, "thumbnail design is not installed")
        style = self._upstream(job, TaskKind.VISUAL_STYLE, ResolveStyleResult)
        if style is None:
            return TaskResult(TaskStatus.SKIPPED_DEPENDENCY, "no resolved visual style")
        s = self._settings
        if not s.thumbnail_headline:
            return TaskResult(
                TaskStatus.SKIPPED_UNAVAILABLE,
                "no thumbnail headline: the words are the owner's (thumbnail_headline)",
            )
        reaction = s.thumbnail_reaction or self._reaction_picture(job)
        if reaction is None:
            return TaskResult(
                TaskStatus.SKIPPED_UNAVAILABLE,
                "no reaction picture: give one, tag a picture 'reaction' or analyse the footage",
            )
        try:
            brief = self._thumbnail_brief(reaction)
        except InvariantViolation as exc:
            return TaskResult(TaskStatus.FAILED, exc.user_message)
        command = DesignThumbnailsCommand(
            brief=brief, anchor_asset_id=job.id.asset_id, style=style.style
        )
        match self._thumbnail_designer.execute(command, job.ctx):
            case Ok(result):
                made = [v for v in result.variants if v.asset is not None]
                warnings = (
                    tuple(f"{v.name}: {i.message}" for v in result.variants for i in v.issues)
                    + result.warnings
                )
                if not made:
                    status = TaskStatus.FAILED
                elif any(v.created for v in made):
                    status = TaskStatus.SUCCEEDED
                else:
                    status = TaskStatus.REUSED
                return TaskResult(
                    status,
                    "" if made else "every variant failed its checks",
                    warnings=warnings[:6],
                    facts={
                        "rendered": [v.asset.id for v in made if v.asset is not None],
                        "variants": [v.name for v in made],
                        "reaction": reaction,
                    },
                    payload=result,
                )
            case Err(error):
                return _from_error(error)

    def _thumbnail_brief(self, reaction: str) -> ThumbnailBrief:
        """The brief from the run settings; raises ``InvariantViolation`` for an invalid one."""
        s = self._settings
        products = dict(s.product_images)
        device = None
        if s.thumbnail_device_product is not None:
            device = DeviceCard(
                product_asset_id=products.get(s.thumbnail_device_product, ""),
                product_name=s.thumbnail_device_product,
                price=s.thumbnail_device_price or "",
                button=s.thumbnail_device_button or "In den Warenkorb",
                screen_asset_id=s.thumbnail_device_screen,
            )
        names = (
            s.thumbnail_products
            or tuple(n for n, _ in s.product_images if n != s.thumbnail_device_product)[:2]
        )
        return ThumbnailBrief(
            headline=Headline(s.thumbnail_headline),
            alternate_headline=(
                Headline(s.thumbnail_alt_headline) if s.thumbnail_alt_headline else None
            ),
            reaction_asset_id=reaction,
            flip_reaction=s.thumbnail_flip_reaction,
            products=tuple(products[n] for n in names if n in products),
            logo_asset_id=s.thumbnail_logo,
            device=device,
            badge=StoryBadge(s.thumbnail_badge) if s.thumbnail_badge else None,
            plate_asset_id=s.thumbnail_plate,
        )

    def _reaction_picture(self, job: TaskJob) -> str | None:
        """The owner's newest tagged reaction, else the best moment of this video's footage."""
        if self._reactions is not None:
            tagged = self._reactions.list()
            if tagged:
                return tagged[0].id
        if self._reaction_suggester is None:
            return None
        recordings = self._settings.project_assets or (job.id.asset_id,)
        found = self._reaction_suggester.execute(recordings, job.ctx, 1)
        if isinstance(found, Ok) and found.value:
            return found.value[0].picture.id
        return None

    def brochure_stage(self, job: TaskJob) -> TaskResult:
        """Render the brochure show over the edit's talking clips (a library asset the
        timeline places on the cover track)."""
        s = self._settings
        if not s.brochures:
            return TaskResult(TaskStatus.SKIPPED_UNAVAILABLE, "no brochure PDF given (--brochure)")
        if self._brochure_show is None:
            return TaskResult(TaskStatus.SKIPPED_UNAVAILABLE, "the brochure show is not installed")
        basis = self._basis(job)
        if isinstance(basis, TaskResult):
            return basis
        bold = regular = None
        if self._fonts is not None:
            for role, face in (("headline", "bold"), ("body", "regular")):
                try:
                    found = self._fonts.locate(basis.style.style.type_style(role).face)
                except KeyError:
                    continue
                if isinstance(found, Ok):
                    if face == "bold":
                        bold = found.value.path
                    else:
                        regular = found.value.path
        out = Path(s.brochure_out) if s.brochure_out else self._library_folder() / "brochure_show"
        settings = BrochureSettings(
            files=tuple(
                BrochureFile(Path(p), tag, title, cues) for p, tag, title, cues in s.brochures
            ),
            plate=Path(s.brochure_plate) if s.brochure_plate else None,
            logo=Path(s.brochure_logo) if s.brochure_logo else None,
            font_bold=bold,
            font_regular=regular or bold,
            out_dir=out,
            known_names=s.brochure_known_names,
            aliases=dict(s.brochure_aliases),
            preview_seconds=s.brochure_preview,
            era=s.brochure_era,
            portrait=_portrait(s.output_format or s.reframing_target),
            # a Short is short: fewer workers leave memory to the graphics rendered alongside
            workers=3 if _portrait(s.output_format or s.reframing_target) else 6,
        )
        faces = (
            PipelineFaces(self._process_runner, self._face_finder)
            if self._process_runner is not None and self._face_finder is not None
            else None
        )
        match run_stage(
            view=basis.view,
            transcripts=self._transcripts(job),
            library=self._library,
            maker=self._brochure_show,
            settings=settings,
            faces=faces,
            vault=self._vault,
            cutter=(
                LibraryCutter(self._library, self._image_adjuster, job.ctx)
                if self._image_adjuster is not None
                else None
            ),
            glower=(
                LibraryGlow(self._library, self._image_adjuster, job.ctx, Look().glow_rgb)
                if self._image_adjuster is not None
                else None
            ),
        ):
            case Err(error):
                return TaskResult(TaskStatus.FAILED, error)
            case Ok(stage):
                pass
        r = stage.result
        return TaskResult(
            TaskStatus.REUSED if r.reused else TaskStatus.SUCCEEDED,
            "",
            facts={
                "plan_asset_id": stage.asset_id,
                "video": str(r.video),
                "report": str(r.report),
                "mentions": len(r.mentions),
                "shots": len(r.plan.shots),
                "focuses": len(r.plan.focuses),
                "products": sum(len(b.items) for b in r.brochures),
                "art": len(r.art),
            },
            payload=stage,
        )

    def _stage(self, job: TaskJob) -> StageOutcome | None:
        return self._upstream(job, TaskKind.BROCHURE_STAGE, StageOutcome)

    def _library_folder(self) -> Path:
        """A folder beside the library's files for renders of this home."""
        probe = self._library.search()
        for asset in probe.items:
            found = self._library.local_path(asset.id)
            if isinstance(found, Ok):
                return found.value.parent.parent
        return Path.home() / "mh-brochure-show"

    def timeline(self, job: TaskJob) -> TaskResult:
        """Compile the edit and every Layer 4 plan of this run (the stored ones for the plans
        the run did not make) into the validated timeline specification. A Layer 4 plan that
        was part of the run and did not deliver blocks it: it is never compiled as a success."""
        basis = self._basis(job)
        if isinstance(basis, TaskResult):
            return basis
        s = self._settings
        short = _portrait(s.output_format or s.reframing_target)
        stage = self._upstream(job, TaskKind.BROCHURE_STAGE, StageOutcome)
        try:
            config = CompilerConfig(
                derivative_policy=DerivativePolicy(s.timeline_derivatives or "original"),
                # every video keeps its picture moving unless the settings say otherwise: a long
                # video a slow camera path and a small framing cut; a Short a framing cut every
                # other clip and a turn of the camera path every 2.6 s
                jump_cut_zoom=s.jump_cut_zoom if s.jump_cut_zoom is not None else _LONG_ZOOM,
                cut_punch=(
                    s.cut_punch
                    if s.cut_punch is not None
                    else (_SHORT_PUNCH if short else _LONG_PUNCH)
                ),
                camera_beat=(
                    s.camera_beat if s.camera_beat is not None else (_SHORT_BEAT if short else None)
                ),
                screen_windows=s.screen_windows,
                # a Short shows a page cropped whole and full width (no browser bar, no taskbar)
                screen_style="fill" if short and s.screen_style == "crop" else s.screen_style,
                focus_blur=s.focus_blur,
                card_blur=_SHORT_CARD_BLUR if short else 0.0,
                background_footage=s.background_footage,
                stage_plate=stage.asset_id if stage is not None else None,
                stage_spans=stage.spans if stage is not None else (),
            )
        except ValueError:
            return TaskResult(
                TaskStatus.FAILED,
                f"unknown timeline_derivatives {s.timeline_derivatives!r} (original or "
                "prefer_improved)",
            )
        command = CompileTimelineCommand(
            source=timeline_source(basis.view, self._upstream(job, TaskKind.EDIT_PLAN, EditPlan)),
            style=basis.style.style,
            style_ref=basis.style.ref,
            config=config,
            graphics=self._upstream(job, TaskKind.GRAPHICS, GraphicsPlan),
            captions=self._upstream(job, TaskKind.CAPTIONS, CaptionPlan),
            transitions=self._upstream(job, TaskKind.TRANSITIONS, TransitionPlan),
            vfx=self._upstream(job, TaskKind.VFX, VfxPlan),
            sound=self._upstream(job, TaskKind.SOUND_DESIGN, SoundDesignPlan),
            undelivered=self._undelivered(job),
        )
        match self._timeline_compiler.execute(command, job.ctx):
            case Ok(result):
                spec = result.spec
                return self._planned(
                    basis,
                    created=result.created,
                    state=spec.state.value,
                    document=result.asset,
                    document_type=TIMELINE_DOCUMENT,
                    plan_version=spec.compilation.compilation_version,
                    rendered=[],
                    payload=spec,
                    warnings=tuple(i.message for i in (*spec.conflicts(), *spec.warnings())),
                    timeline_id=spec.timeline_id,
                    spec_hash=spec.compilation.spec_hash,
                    video_items=len(spec.video),
                    audio_items=len(spec.audio),
                    overlays=len(spec.overlays),
                    transitions=len(spec.transitions),
                    warning_items=len(spec.warnings()),
                    conflicts=len(spec.conflicts()),
                    auto_resolved=len(spec.auto_resolved()),
                    units=spec.compilation.units_total,
                    units_reused=spec.compilation.units_reused,
                )
            case Err(error):
                return _from_error(error)

    def timeline_build(self, job: TaskJob) -> TaskResult:
        """Construct the timeline from the specification the ``timeline`` task just delivered
        (in memory, with the library document it was stored as). A person's earlier changes to the
        stored build are carried through the conflict policy, never overwritten."""
        spec = self._upstream(job, TaskKind.TIMELINE, TimelineSpecification)
        compiled = job.upstream.get(TaskId(job.id.asset_id, TaskKind.TIMELINE))
        if spec is None or compiled is None:
            return TaskResult(
                TaskStatus.FAILED, "the timeline task delivered no specification to build from"
            )
        s = self._settings
        try:
            config = BuilderConfig(
                conflict_policy=ConflictPolicy(s.timeline_conflict_policy or "review"),
                # a Short fills its frame; only a long video may show a whole 16:9 picture inside
                fit_mode=FitMode(
                    s.timeline_fit
                    or ("cover" if _portrait(s.output_format or s.reframing_target) else "contain")
                ),
            )
        except ValueError:
            return TaskResult(
                TaskStatus.FAILED,
                f"unknown timeline conflict policy {s.timeline_conflict_policy!r} "
                f"(preserve, replace or review) or fit {s.timeline_fit!r} "
                "(contain, cover, stretch or none)",
            )
        document = compiled.facts.get("plan_asset_id")
        command = BuildTimelineCommand(
            spec=spec,
            spec_asset_id=document if isinstance(document, str) else None,
            config=config,
            full_rebuild=s.timeline_full_rebuild,
        )
        match self._timeline_builder.execute(command, job.ctx):
            case Ok(result):
                built = result.timeline
                issues = built.issues
                partial = built.status is BuildStatus.PARTIAL
                status = TaskStatus.SUCCEEDED if result.created else TaskStatus.REUSED
                return TaskResult(
                    TaskStatus.PARTIAL if partial else status,
                    "unresolved, unsupported or open items remain" if partial else "",
                    warnings=tuple(i.message for i in issues if i.severity is not Severity.INFO)[
                        :5
                    ],
                    facts={
                        "plan_asset_id": result.asset.id,
                        "document_type": BUILT_DOCUMENT,
                        "plan_version": built.build.build_version,
                        "state": built.status.value,
                        "timeline_id": built.timeline_id,
                        "build_hash": built.build.build_hash,
                        "mode": built.build.mode.value,
                        "spec_asset_id": built.build.spec_asset_id,
                        "video_tracks": built.counts.video_tracks,
                        "audio_tracks": built.counts.audio_tracks,
                        "video_clips": built.counts.video_clips,
                        "audio_clips": built.counts.audio_clips,
                        "transitions": built.counts.transitions,
                        "markers": built.counts.markers,
                        "unresolved": len(built.unresolved()),
                        "unsupported": len(built.by_severity(Severity.UNSUPPORTED)),
                        "reviews": len(built.by_severity(Severity.REVIEW)),
                        "warning_items": len(built.by_severity(Severity.WARNING)),
                        "elements_total": built.build.elements_total,
                        "elements_reused": built.build.elements_reused,
                    },
                    payload=built,
                )
            case Err(error):
                return _from_error(error)

    def deliver(self, job: TaskJob) -> TaskResult:
        """The rendered picture with the final mix as its sound: the file a person reviews.

        The editing application's render carries the raw sound of the clips; the mix engine's final
        mix spans the same timeline. Nothing is approved or exported here (a review copy)."""
        asset = job.id.asset_id
        render = job.upstream.get(TaskId(asset, TaskKind.RESOLVE_EXECUTE))
        mix = job.upstream.get(TaskId(asset, TaskKind.AUDIO_MIX))
        picture_id = render.facts.get("render_asset_id") if render else None
        mix_id = mix.facts.get("mix_asset_id") if mix else None
        if not isinstance(picture_id, str):
            return TaskResult(
                TaskStatus.SKIPPED_UNAVAILABLE,
                "no rendered picture to attach the mix to (ask for a render: --resolve-render)",
            )
        if not isinstance(mix_id, str):
            return TaskResult(TaskStatus.SKIPPED_UNAVAILABLE, "the mix task delivered no mix")
        match self._mix_attacher.execute(AttachMixCommand(picture_id, mix_id), job.ctx):
            case Err(error):
                return _from_error(error)
            case Ok(done):
                m = done.measurement
                pruned = self._prune(asset, picture_id, done.asset.id)
                facts: dict[str, JsonValue] = {
                    "pruned": pruned,
                    "delivery_asset_id": done.asset.id,
                    "picture_asset_id": picture_id,
                    "mix_asset_id": mix_id,
                    "integrated_lufs": m.integrated_lufs,
                    "true_peak_dbtp": m.true_peak_dbtp,
                    "loudness_range_lu": m.loudness_range_lu,
                }
                verdict = self._short_gate(job, done.asset.id)
                findings = [
                    f"{f.code} {f.measured} (limit {f.limit})"
                    for f in (verdict.findings if verdict else ())
                ]
                if verdict is not None:
                    facts["gate_passed"] = verdict.passed
                    facts["gate_measured"] = dict(verdict.measured)
                    facts["gate_findings"] = list(findings)
                    facts["gate_remedies"] = [r.value for r in verdict.remedies]
                return TaskResult(
                    TaskStatus.SUCCEEDED if done.created else TaskStatus.REUSED,
                    "",
                    warnings=tuple(f"quality gate: {f}" for f in findings),
                    facts=facts,
                )

    def _short_gate(self, job: TaskJob, delivery_id: str) -> ShortVerdict | None:
        """Measure a delivered portrait video against the Short quality gate (``None``: not a
        Short, the gate is off, or what it reads is missing)."""
        built = self._upstream(job, TaskKind.TIMELINE_BUILD, BuiltTimeline)
        mixed = self._upstream(job, TaskKind.AUDIO_MIX, MixRenderResult)
        if (
            not self._settings.short_gate
            or self._media_analyzer is None
            or built is None
            or mixed is None
            or built.settings.height <= built.settings.width
        ):
            return None
        video = self._library.local_path(delivery_id)
        if isinstance(video, Err):
            return None
        stems = {s.bus_id: self._library.local_path(s.asset_id) for s in mixed.result.stems}

        def stem(bus: str) -> Path | None:
            found = stems.get(bus)
            return found.value if isinstance(found, Ok) else None

        def spans(role: str) -> tuple[TimeSpan, ...]:
            return tuple(
                TimeSpan(fraction(c.timeline_start), fraction(c.timeline_end))
                for t in built.tracks
                if t.role.value == role
                for c in t.audio
                if c.enabled
            )

        speech = spans("dialogue")
        captions = self._upstream(job, TaskKind.CAPTIONS, CaptionPlan)
        graphics = self._upstream(job, TaskKind.GRAPHICS, GraphicsPlan)
        cards = full_screen(graphics) if graphics is not None else []
        talk = seconds_outside(speech, cards)
        shown = seconds_outside(
            tuple(
                TimeSpan(fraction(g.timeline_start), fraction(g.timeline_end))
                for g in (captions.segments if captions is not None else ())
            ),
            cards,
        )
        edit = job.upstream.get(TaskId(job.id.asset_id, TaskKind.EDIT_PLAN))
        parts = edit.facts if edit is not None else {}
        required = parts.get("short_parts_required")
        present = parts.get("short_parts_present")
        counts = PlanCounts(
            speech_s=talk,
            captioned_s=min(shown, talk),
            emoji=sum(len(g.emojis) for g in captions.segments) if captions is not None else 0,
            required_parts=tuple(str(p) for p in required) if isinstance(required, list) else (),
            present_parts=tuple(str(p) for p in present) if isinstance(present, list) else (),
        )
        sources = ShortSources(
            video.value, stem("dialogue"), stem("music"), stem("sfx"), speech, spans("sfx")
        )
        # shortcut: one decoder call per sampled frame (~2 min for a 50 s Short); a single
        # decode pass would be faster when the gate runs often.
        with tempfile.TemporaryDirectory(prefix="mh_gate_") as evidence:
            measured = measure_short(
                self._media_analyzer,
                sources,
                counts,
                duration=fraction(built.settings.duration),
                evidence=Path(evidence),
                cancellation=job.ctx.cancellation,
                faces=self._face_finder,
            )
        return judge_short(measured)

    def _prune(self, anchor: str, picture_id: str, delivery_id: str) -> int:
        """Earlier attempts are not kept beside the final one: every older render of this video
        in the same format, and what was made from it, is archived (restorable, never deleted)."""
        current = self._library.get(picture_id)
        if isinstance(current, Err):
            return 0
        size = (current.value.width, current.value.height)
        made_by = current.value.derivation.operation if current.value.derivation else None
        older = [
            a
            for a in self._library.list_derived(anchor)
            if a.derivation is not None
            and a.derivation.operation == made_by
            and (a.width, a.height) == size
            and a.id != picture_id
            and a.status is AssetStatus.ACTIVE
        ]
        pruned = 0
        for render in older:
            for made in self._library.list_derived(render.id):
                if made.id != delivery_id and isinstance(self._library.archive(made.id), Ok):
                    pruned += 1
            if isinstance(self._library.archive(render.id), Ok):
                pruned += 1
        return pruned

    def audio_mix(self, job: TaskJob) -> TaskResult:
        """Mix the built timeline's sound: a specification, one stem per bus, the final mix,
        measured against the delivery profile. Independent of any editing application."""
        built = self._upstream(job, TaskKind.TIMELINE_BUILD, BuiltTimeline)
        if built is None:
            return TaskResult(TaskStatus.FAILED, "the build task delivered no built timeline")
        s = self._settings
        recordings = tuple(dict.fromkeys((job.id.asset_id, *s.project_assets)))
        chosen = tuple(
            d
            for a in recordings
            if (d := job.payload_as(TaskId(a, TaskKind.AUDIO_IMPROVEMENT), DialogueSource))
        )
        analyses = {
            a: t
            for a in recordings
            if (t := job.payload_as(TaskId(a, TaskKind.AUDIO_ANALYSIS), AudioIntelligenceTimeline))
        }
        config = MixConfig(
            profile=s.mix_profile,
            delivery=s.mix_delivery,
            overrides=MixOverrides(bus_gain_db=s.mix_bus_gain_db),
            quiet_regions=mix_quiet_regions(built, analyses),
            audio_offsets=self._audio_offsets(built),
        )
        command = RenderMixCommand(timeline=built, config=config, dialogue_sources=chosen)
        match self._audio_mixer.execute(command, job.ctx):
            case Err(NothingToMix() as nothing):
                return TaskResult(TaskStatus.SKIPPED_UNAVAILABLE, nothing.user_message)
            case Err(error):
                return _from_error(error)
            case Ok(done):
                r = done.result
                mix = r.mix
                errors = [
                    i for i in r.issues if i.severity in (MixSeverity.ERROR, MixSeverity.CRITICAL)
                ]
                warnings = [i for i in r.issues if i.severity is MixSeverity.WARNING]
                facts: dict[str, JsonValue] = {
                    "specification_asset_id": done.spec_asset.id,
                    "result_asset_id": done.result_asset.id,
                    "mix_asset_id": mix.asset_id if mix else None,
                    "state": r.state.value,
                    "profile": r.profile,
                    "delivery": r.delivery,
                    "integrated_lufs": mix.measurement.integrated_lufs if mix else None,
                    "true_peak_dbtp": mix.measurement.true_peak_dbtp if mix else None,
                    "master_trim_db": r.master_trim_db,
                    "stems": len(r.stems),
                    "stems_reused": r.reused_stems,
                    "dialogue_sources": [
                        {"original_asset_id": d.original_asset_id, "asset_id": d.asset_id}
                        for d in chosen
                    ],
                    "errors": len(errors),
                    "warnings": len(warnings),
                }
                notes = (*r.errors, *(i.message for i in errors), *(i.message for i in warnings))[
                    :5
                ]
                if r.state in (JobState.FAILED, JobState.CANCELLED):
                    return TaskResult(
                        TaskStatus.FAILED,
                        "; ".join(r.errors) or r.state.value,
                        warnings=notes,
                        facts=facts,
                    )
                if r.state is JobState.PARTIAL:
                    return TaskResult(
                        TaskStatus.PARTIAL,
                        "the mix has errors against its delivery",
                        warnings=notes,
                        facts=facts,
                        payload=done,
                    )
                reused = mix is not None and mix.reused and r.reused_stems == len(r.stems)
                return TaskResult(
                    TaskStatus.REUSED if reused else TaskStatus.SUCCEEDED,
                    warnings=notes,
                    facts=facts,
                    payload=done,  # the clip levels the Resolve timeline plays at
                )

    def _audio_offsets(self, built: BuiltTimeline) -> tuple[tuple[str, float], ...]:
        """Where each sound source's audio stream starts on its container clock, from its stored
        inspection (never probed here; the mix engine probes a source not listed)."""
        found = []
        for source in sorted(built.sources, key=lambda x: x.source_id):
            if source.media_type in {"audio", "video"}:
                start = audio_start(self._inspector.find(source.source_id))
                if start is not None:
                    found.append((source.source_id, start))
        return tuple(found)

    def _preview(self, job: TaskJob, built: BuiltTimeline) -> tuple[str | None, str | None]:
        """The rendered delivery of THIS timeline version (the picture with the final mix, else
        the baked render) and its version, for the checks that need sound and picture; nothing
        when no render of this version exists."""
        asset = job.id.asset_id
        render = job.upstream.get(TaskId(asset, TaskKind.RESOLVE_EXECUTE))
        current = built.build.build_hash
        if render is None or render.facts.get("render_build_hash") != current:
            return None, None
        delivery = job.upstream.get(TaskId(asset, TaskKind.DELIVER))
        for result, key in ((delivery, "delivery_asset_id"), (render, "render_asset_id")):
            found = result.facts.get(key) if result and result.status.delivered else None
            if isinstance(found, str):
                return found, current
        return None, None

    def quality_control(self, job: TaskJob) -> TaskResult:
        """Check the built timeline and report what is wrong, with evidence. It changes nothing
        and approves nothing; a report with export-blocking findings is ``partial`` (the run found
        something a person must look at), never a failure of the run."""
        built = self._upstream(job, TaskKind.TIMELINE_BUILD, BuiltTimeline)
        if built is None:
            return TaskResult(TaskStatus.FAILED, "the build task delivered no built timeline")
        preview, preview_hash = self._preview(job, built)
        command = AnalyzeQualityCommand(
            anchor_asset_id=built.anchor_asset_id,
            timeline_id=built.timeline_id,
            preview_asset_id=preview,
            preview_timeline_hash=preview_hash,
        )
        match self._quality_analyzer.execute(command, job.ctx):
            case Err(error):
                return _from_error(error)
            case Ok(done):
                report = done.report
                summary = report.severity_summary
                facts: dict[str, JsonValue] = {
                    "quality_report_id": report.quality_report_id,
                    "report_asset_id": done.asset.id,
                    "technical_status": report.technical_status.value,
                    "review_status": report.review_status.value,
                    "critical": summary.critical,
                    "high": summary.high,
                    "medium": summary.medium,
                    "low": summary.low,
                    "optional": summary.optional,
                    "export_blocking": len(report.export_blocking_issues),
                }
                notes = tuple(i.description for i in report.detected_issues[:5])
                if report.export_blocking_issues:
                    return TaskResult(
                        TaskStatus.PARTIAL,
                        "the timeline has findings that block an export",
                        warnings=notes,
                        facts=facts,
                    )
                return TaskResult(
                    TaskStatus.SUCCEEDED if done.created else TaskStatus.REUSED,
                    warnings=notes,
                    facts=facts,
                )

    def _own_project(self, built: BuiltTimeline) -> str:
        """The pipeline's own project of one video and format ("MH <recording>" / "... Short"):
        every attempt updates it in place instead of leaving a new project behind, and a project
        the person works in is never chosen by default."""
        found = self._library.get(built.anchor_asset_id)
        name = found.value.display_name if isinstance(found, Ok) else built.anchor_asset_id
        portrait = built.settings.height > built.settings.width
        return f"MH {name}{' Short' if portrait else ''}"

    def resolve_execute(self, job: TaskJob) -> TaskResult:
        """Carry the built timeline out in DaVinci Resolve and verify it; optionally render it.

        Resolve not being installed, running or reachable is ``skipped_unavailable`` (nothing
        failed and nothing was done). Once Resolve was driven, the report's outcome is the task's
        status: a timeline with instructions scripting cannot carry out is ``partial``."""
        built = self._upstream(job, TaskKind.TIMELINE_BUILD, BuiltTimeline)
        if built is None:
            return TaskResult(TaskStatus.FAILED, "the build task delivered no built timeline")
        s = self._settings
        try:
            config = ResolveAdapterConfig(
                # the pipeline's own project gets a fresh timeline that replaces the earlier one;
                # a project the person named keeps conflict review
                policy=ExecutionPolicy(
                    s.resolve_policy
                    or ("require_conflict_review" if s.resolve_project else "regenerate")
                ),
                project_name=s.resolve_project or self._own_project(built),
                adopt_existing_project=s.resolve_adopt_project,
                allow_project_switch=s.resolve_allow_switch,
                caption_strategy=CaptionStrategy(s.resolve_captions or "rendered"),
                auto_grade=s.resolve_auto_grade,
            )
            render = (
                RenderConfig(profile=s.resolve_render_profile) if s.resolve_render_profile else None
            )
        except (ValueError, InvalidAdapterConfig) as exc:
            return TaskResult(
                TaskStatus.FAILED,
                f"unknown Resolve setting ({exc}): policy {s.resolve_policy!r}, captions "
                f"{s.resolve_captions!r}, render profile {s.resolve_render_profile!r}",
            )
        # the mix's level of every sound clip, so the Resolve timeline sounds like the mix
        mixed = self._upstream(job, TaskKind.AUDIO_MIX, MixRenderResult)
        gains = mixed.result.static_gains() if mixed is not None else {}
        match self._resolve_executor.execute(
            ExecuteTimelineCommand(timeline=built, config=config, audio_gains=gains), job.ctx
        ):
            case Err(ResolveUnavailable() as unavailable):
                return TaskResult(TaskStatus.SKIPPED_UNAVAILABLE, unavailable.user_message)
            case Err(error):
                return _from_error(error)
            case Ok(result):
                report = result.report
                facts: dict[str, JsonValue] = {
                    "report_asset_id": result.report_asset.id,
                    "outcome": report.outcome.value,
                    "state": report.state.value,
                    "project": report.project_name,
                    "timeline": report.timeline_name,
                    "resolve_version": report.connection.version,
                    "resolve_edition": report.connection.edition,
                    "executed": report.count(OperationStatus.EXECUTED),
                    "partial": report.count(OperationStatus.PARTIAL),
                    "unsupported": report.count(OperationStatus.UNSUPPORTED),
                    "failed": report.count(OperationStatus.FAILED),
                    "verified": report.verified(),
                    "open_conflicts": sum(
                        1 for c in report.sync.conflicts if c.resolution.value == "open"
                    ),
                    "human_modified": len(report.sync.human_modified),
                }
                warnings = (*report.errors, *report.warnings)[:5]
                if report.outcome in (Outcome.FAILED, Outcome.INTERRUPTED, Outcome.CANCELLED):
                    return TaskResult(
                        TaskStatus.FAILED, "; ".join(report.errors) or report.outcome.value,
                        warnings=warnings, facts=facts,
                    )  # fmt: skip
                # PARTIAL only says Resolve's scripting could not carry out some instructions (they
                # are reported and marked in the timeline); the render step makes its own checks
                # (open conflicts, wrong pool items) and a failed operation still blocks it.
                renderable = report.outcome is not Outcome.PARTIAL or (
                    facts["failed"] == 0 and facts["open_conflicts"] == 0
                )
                if render is not None and renderable:
                    return self._resolve_render(
                        built, config, render, facts, warnings, job,
                        partial=report.outcome is Outcome.PARTIAL,
                    )  # fmt: skip
                status = (
                    TaskStatus.PARTIAL
                    if report.outcome is Outcome.PARTIAL
                    else TaskStatus.SUCCEEDED
                )
                return TaskResult(
                    status,
                    "instructions Resolve's scripting cannot carry out remain"
                    if status is TaskStatus.PARTIAL
                    else "",
                    warnings=warnings,
                    facts=facts,
                )

    def _resolve_render(
        self,
        built: BuiltTimeline,
        config: ResolveAdapterConfig,
        render: RenderConfig,
        facts: dict[str, JsonValue],
        warnings: tuple[str, ...],
        job: TaskJob,
        *,
        partial: bool = False,
    ) -> TaskResult:
        match self._resolve_renderer.execute(
            RenderCommand(anchor_asset_id=built.anchor_asset_id, config=config, render=render),
            job.ctx,
        ):
            case Err(error):
                return _from_error(error)
            case Ok(result):
                record = result.report.render
                facts["render_outcome"] = result.report.outcome.value
                facts["render_asset_id"] = result.output.id if result.output else None
                facts["render_build_hash"] = result.report.build_hash
                facts["render_status"] = record.status if record else ""
                facts["render_reused"] = result.reused
                ok = result.output is not None and result.report.outcome in (
                    Outcome.COMPLETED,
                    Outcome.COMPLETED_WITH_WARNINGS,
                )
                if ok and partial:
                    return TaskResult(
                        TaskStatus.PARTIAL,
                        "rendered; instructions Resolve's scripting cannot carry out remain",
                        warnings=warnings,
                        facts=facts,
                    )
                return TaskResult(
                    TaskStatus.SUCCEEDED if ok else TaskStatus.FAILED,
                    "" if ok else "; ".join(result.report.errors) or "the render did not deliver",
                    warnings=warnings,
                    facts=facts,
                )

    @staticmethod
    def _undelivered(job: TaskJob) -> tuple[tuple[str, str], ...]:
        """Layer 4 tasks that were part of this run and did not deliver (not: did not apply)."""
        found = []
        for kind in (
            TaskKind.GRAPHICS,
            TaskKind.CAPTIONS,
            TaskKind.TRANSITIONS,
            TaskKind.VFX,
            TaskKind.SOUND_DESIGN,
        ):
            result = job.upstream.get(TaskId(job.id.asset_id, kind))
            if result is None or result.status.delivered:
                continue
            if result.status in (TaskStatus.SKIPPED_UNAVAILABLE, TaskStatus.SKIPPED_DISABLED):
                continue
            found.append((kind.value, f"{result.status.value}: {result.detail}".strip(": ")))
        return tuple(found)

    @classmethod
    def _lacks_audio(cls, job: TaskJob) -> bool:
        """True only when a usable inspection PROVES there is no audio stream (never a guess).

        A missing, failed or unusable inspection proves nothing, so the owner decides and a
        broken stream is reported as a failure, not as "no audio"."""
        found = cls._upstream(job, TaskKind.INSPECT, InspectionResult)
        return (
            found is not None
            and found.inspection.status.usable
            and not found.inspection.audio_streams
        )

    @staticmethod
    def _upstream[T](job: TaskJob, kind: TaskKind, expected: type[T]) -> T | None:
        return job.payload_as(TaskId(job.id.asset_id, kind), expected)


def audio_start(found: InspectionResult | None) -> float | None:
    """Where the first audio stream starts on its container's clock (seconds), as inspected."""
    if found is None or not found.inspection.status.usable:
        return None
    stream = found.inspection.audio_stream()
    if stream is None or stream.start_time is None:
        return None
    return stream.start_time - (found.inspection.container.start_time or 0.0)


def mix_quiet_regions(
    built: BuiltTimeline,
    analyses: Mapping[str, AudioIntelligenceTimeline],
) -> tuple[tuple[str, tuple[QuietRegion, ...]], ...] | None:
    """Confirmed-silent regions and their noise floor for room tone under dialogue joins, per
    recording, from the run's analysis (stored, never re-run).

    Only a file the analysis heard qualifies: an improved derivative gets nothing. A recording
    whose dialogue plays its enhanced asset keeps its regions (that asset is sample-aligned with
    it); the mix engine measures the enhanced floor inside them. Analysis times are on the
    recording's container clock (its audio offset already added), the clock of the timeline's
    source ranges, so they are used as they are: the bed is cut from its file exactly like the
    dialogue clips are. ``None``: no facts for any source."""
    found: list[tuple[str, tuple[QuietRegion, ...]]] = []
    for source in sorted(built.sources, key=lambda x: x.source_id):
        timeline = analyses.get(source.source_id)
        if (
            timeline is None
            or source.source_id != source.original_asset_id
            or timeline.metadata.source_asset_id != source.source_id
        ):
            continue
        regions = tuple(
            QuietRegion(r.start, r.end, r.floor_db) for r in confirmed_silences(timeline)
        )
        found.append((source.source_id, regions))
    return tuple(found) or None
