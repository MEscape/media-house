"""Thumbnail Studio: video idea -> three concepts -> refine -> variations -> the final picture.

Pipeline (owner brief, 2026-11-15): understand the video (format detection + optional AI words)
-> creative direction (three distinct concepts, ``domain.concepts``) -> asset selection (the
reaction library, the owner's product/logo pictures) -> composition (``domain.composer``) ->
compositing + typography (the ``StudioRenderer``) -> quality score (``domain.scoring``) ->
variations and one-change refinements.

Every rendered picture is a derived library picture of the video (or of the first input picture
without one); its fingerprint is the design + style + font + renderer, so the identical design is
never rendered twice and every picture carries its design (re-openable) and score.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from enum import StrEnum
from pathlib import Path
from typing import Final

from media_house.core.application.ports import Clock
from media_house.modules.media_library.application.contracts import (
    JsonValue,
    MediaAssetDto,
    MediaLibrary,
)
from media_house.modules.thumbnail_design.application.advisor import ThumbnailAdvisorSlot
from media_house.modules.thumbnail_design.application.inputs import (
    PRODUCT_CANVAS,
    REACTION_CANVAS,
    ChannelLook,
    InputError,
    PictureFiles,
    channel_look,
    channel_style,
)
from media_house.modules.thumbnail_design.application.ports import StudioRenderer, StudioScene
from media_house.modules.thumbnail_design.application.reaction_library import ReactionLibrary
from media_house.modules.thumbnail_design.domain.composer import compose
from media_house.modules.thumbnail_design.domain.concepts import (
    CaptionAdvice,
    Concept,
    Refinement,
    VideoIdea,
    propose_concepts,
    refine,
    variations,
)
from media_house.modules.thumbnail_design.domain.design import (
    Accent,
    Side,
    TextPosition,
    ThumbnailDesign,
)
from media_house.modules.thumbnail_design.domain.errors import ThumbnailFailed
from media_house.modules.thumbnail_design.domain.formats import (
    FormatGuess,
    ThumbnailFormat,
    detect_format,
)
from media_house.modules.thumbnail_design.domain.reaction_library import ReactionInfo
from media_house.modules.thumbnail_design.domain.scoring import ScoreCard, score
from media_house.modules.visual_asset_generation.application.contracts import (
    FrameGrabber,
    ImageAdjuster,
)
from media_house.modules.visual_style_engine.application.contracts import (
    FontFiles,
    VisualStyleCatalog,
)
from media_house.shared.concurrency import JobContext
from media_house.shared.errors import Err, InvariantViolation, Ok, Result
from media_house.shared.filesystem import AppPaths

OPERATION: Final = "thumbnail_studio"
VERSION: Final = 1
PREVIEW_WIDTH: Final = 480

type StudioError = InputError


class NothingToShow(ThumbnailFailed):
    code = "thumbnail_design.nothing_to_show"

    def __init__(self, reason: str) -> None:
        super().__init__(reason, user_message=reason)


@dataclass(frozen=True, slots=True, kw_only=True)
class RenderedDesign:
    label: str
    design: ThumbnailDesign
    asset: MediaAssetDto
    path: Path | None
    score: ScoreCard | None
    created: bool
    notes: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True, slots=True)
class ConceptResult:
    concept: Concept
    rendered: RenderedDesign


@dataclass(frozen=True, slots=True)
class Proposal:
    guess: FormatGuess
    concepts: tuple[ConceptResult, ...]
    #: Where the words came from: "ai" or "title".
    words_from: str


class ReferenceInfluence(StrEnum):
    LOW = "low"  # colours only
    MEDIUM = "medium"  # colours + where the words go
    HIGH = "high"  # colours, words and layout (face side, emphasis)


@dataclass(frozen=True, slots=True, kw_only=True)
class ReferenceReading:
    """What a strong reference thumbnail does (palette measured; layout from the vision model)."""

    palette: tuple[str, ...]
    accent: Accent
    face_side: Side | None = None
    text_position: TextPosition | None = None
    notes: tuple[str, ...] = ()


class ThumbnailStudioService:
    def __init__(
        self,
        *,
        library: MediaLibrary,
        paths: AppPaths,
        clock: Clock,
        adjuster: ImageAdjuster,
        frames: FrameGrabber,
        styles: VisualStyleCatalog,
        fonts: FontFiles,
        renderer: StudioRenderer,
        reactions: ReactionLibrary,
        advisors: ThumbnailAdvisorSlot,
    ) -> None:
        self._library = library
        self._paths = paths
        self._clock = clock
        self._styles = styles
        self._fonts = fonts
        self._renderer = renderer
        self._reactions = reactions
        self._advisors = advisors
        self._files = PictureFiles(library, adjuster, frames)

    # --- understanding -------------------------------------------------------------------------

    def detect(self, title: str, description: str = "") -> FormatGuess:
        return detect_format(title, description)

    def _advice(self, idea: VideoIdea, fmt: ThumbnailFormat) -> tuple[CaptionAdvice, ...]:
        advisor = self._advisors.creative
        if advisor is None or idea.caption is not None:
            return ()
        try:
            raw = advisor.concepts(
                {
                    "title": idea.title,
                    "description": idea.description[:1500],
                    "format": fmt.value,
                    "price": idea.price,
                    "rules": (
                        "German, ALL CAPS fine, 1-2 lines, at most 3 words and 14 characters per "
                        "line, only claims the title supports, accent = the one word to colour"
                    ),
                    "concepts": [
                        "A: reaction + product + words on a brush band",
                        "B: one huge object, ONE word",
                        "C: the format's twist (ranking: TOP N; mystery: hidden object; "
                        "comparison: VS; test: warning)",
                    ],
                }
            )
        except Exception:  # noqa: BLE001 - advice is optional, a failing model never blocks
            return ()
        items = raw.get("concepts") if isinstance(raw, dict) else None
        out: list[CaptionAdvice] = []
        for item in items if isinstance(items, list) else []:
            if not isinstance(item, dict) or not isinstance(item.get("lines"), list):
                continue
            lines = tuple(str(x) for x in item["lines"][:2])
            out.append(CaptionAdvice(lines, str(item.get("accent", "")), str(item.get("hook", ""))))
        return tuple(out[:3])

    # --- concepts ------------------------------------------------------------------------------

    def propose(
        self, idea: VideoIdea, ctx: JobContext, *, anchor_id: str | None = None
    ) -> Result[Proposal, StudioError]:
        infos = self._reactions.infos()
        fmt = idea.format or detect_format(idea.title, idea.description).format
        ctx.progress.report(0, 4, "Thinking about the video")
        advice = self._advice(idea, fmt)
        try:
            guess, concepts = propose_concepts(idea, infos, advice)
        except InvariantViolation as exc:
            return Err(NothingToShow(exc.user_message))
        results: list[ConceptResult] = []
        for done, concept in enumerate(concepts, start=1):
            ctx.raise_if_cancelled()
            ctx.progress.report(done, 4, f"Rendering concept {concept.name}")
            rendered = self.render(
                concept.design, ctx, anchor_id=anchor_id, label=concept.name, infos=infos
            )
            if isinstance(rendered, Err):
                return rendered
            results.append(ConceptResult(concept, rendered.value))
        ctx.progress.report(4, 4, "Concepts ready")
        return Ok(Proposal(guess, tuple(results), "ai" if advice else "title"))

    # --- render --------------------------------------------------------------------------------

    def render(
        self,
        design: ThumbnailDesign,
        ctx: JobContext,
        *,
        anchor_id: str | None = None,
        label: str = "",
        infos: Sequence[ReactionInfo] | None = None,
    ) -> Result[RenderedDesign, StudioError]:
        source_id = anchor_id or next(iter(design.picture_ids()), None)
        if source_id is None:
            return Err(NothingToShow("Choose a video, a reaction or a product picture first."))
        source = self._library.get(source_id)
        if isinstance(source, Err):
            return source
        style = channel_style(self._styles, self._clock, source.value.id)
        if isinstance(style, Err):
            return style
        try:
            look = channel_look(style.value, self._fonts)
        except ThumbnailFailed as exc:
            return Err(exc)
        config: dict[str, JsonValue] = {
            "design": design.to_config(),
            "style": look.style_fingerprint,
            "font": look.font_sha,
            "renderer": dict(self._renderer.identity()),
        }
        fingerprint = self._library.fingerprint(source.value.id, OPERATION, config, VERSION)
        if isinstance(fingerprint, Err):
            return fingerprint
        existing = self._library.find_derived_asset(source.value.id, fingerprint.value)
        if existing is not None:
            return Ok(self._stored(existing, design, label))
        files = self._files_for(design, ctx)
        if isinstance(files, Err):
            return files
        return self._draw(design, look, files.value, source.value, config, label, infos, ctx)

    def _files_for(
        self, design: ThumbnailDesign, ctx: JobContext
    ) -> Result[dict[str, Path], StudioError]:
        files: dict[str, Path] = {}
        cut = [(design.reaction_id, "reaction", REACTION_CANVAS)] + [
            (p, f"product:{p}", PRODUCT_CANVAS) for p in design.products
        ]
        for asset_id, role, canvas in cut:
            if asset_id is None:
                continue
            ctx.raise_if_cancelled()
            path = self._files.cutout(role, asset_id, canvas, ctx)
            if isinstance(path, Err):
                return path
            files[asset_id] = path.value
        for asset_id, role in ((design.logo_id, "logo"), (design.plate_id, "plate")):
            if asset_id is None:
                continue
            plain = self._files.picture(role, asset_id, ctx)
            if isinstance(plain, Err):
                return plain
            files[asset_id] = plain.value
        return Ok(files)

    def _draw(
        self,
        design: ThumbnailDesign,
        look: ChannelLook,
        files: dict[str, Path],
        source: MediaAssetDto,
        config: dict[str, JsonValue],
        label: str,
        infos: Sequence[ReactionInfo] | None,
        ctx: JobContext,
    ) -> Result[RenderedDesign, StudioError]:
        composition = compose(design)
        reaction = None
        if design.reaction_id is not None:
            pool = infos if infos is not None else self._reactions.infos()
            reaction = next((r for r in pool if r.asset_id == design.reaction_id), None)
        with self._paths.temporary_directory(prefix=f"{OPERATION}-") as tmp:
            output = tmp / "thumbnail.png"
            try:
                report = self._renderer.render(
                    StudioScene(
                        composition=composition, font=look.font, colours=look.colours, files=files
                    ),
                    output,
                    ctx.cancellation,
                )
            except ThumbnailFailed as exc:
                return Err(exc)
            card = score(
                design,
                composition,
                measures=report.measures,
                boxes=report.boxes,
                text_px=report.text_px,
                reaction=reaction,
            )
            ctx.raise_if_cancelled()
            name = label or (design.caption.caps[0] if design.caption else design.format.value)
            registered = self._library.register_derived(
                source.id,
                output,
                operation=OPERATION,
                config=config,
                version=VERSION,
                display_name=f"Thumbnail · {name} · {source.display_name}"[:255],
                metadata={
                    "processing_type": OPERATION,
                    "source_asset_id": source.id,
                    "label": label,
                    "design": design.to_config(),
                    "score": card.to_json(),
                    "notes": list(composition.notes),
                    "measures": {k: round(v, 4) for k, v in report.measures.items()},
                },
            )
        if isinstance(registered, Err):
            return registered
        asset = registered.value.asset
        local = self._library.local_path(asset.id)
        return Ok(
            RenderedDesign(
                label=label,
                design=design,
                asset=asset,
                path=local.value if isinstance(local, Ok) else None,
                score=card,
                created=registered.value.created,
                notes=composition.notes,
            )
        )

    def _stored(self, asset: MediaAssetDto, design: ThumbnailDesign, label: str) -> RenderedDesign:
        raw = asset.metadata.get("score")
        card = ScoreCard.from_json(raw) if isinstance(raw, dict) else None
        notes = asset.metadata.get("notes")
        local = self._library.local_path(asset.id)
        return RenderedDesign(
            label=label,
            design=design,
            asset=asset,
            path=local.value if isinstance(local, Ok) else None,
            score=card,
            created=False,
            notes=tuple(str(n) for n in notes) if isinstance(notes, list) else (),
        )

    # --- refinement and variations -------------------------------------------------------------

    def refine(self, design: ThumbnailDesign, action: Refinement) -> tuple[ThumbnailDesign, str]:
        return refine(design, action, self._reactions.infos())

    def variations(
        self, design: ThumbnailDesign, ctx: JobContext, *, anchor_id: str | None = None
    ) -> Result[tuple[RenderedDesign, ...], StudioError]:
        infos = self._reactions.infos()
        options = variations(design, infos)
        out: list[RenderedDesign] = []
        for done, (label, changed, note) in enumerate(options):
            ctx.raise_if_cancelled()
            ctx.progress.report(done, len(options), f"Variation {label}")
            rendered = self.render(changed, ctx, anchor_id=anchor_id, label=label, infos=infos)
            if isinstance(rendered, Err):
                return rendered
            out.append(replace(rendered.value, notes=(note, *rendered.value.notes)))
        ctx.progress.report(len(options), len(options), "Variations ready")
        return Ok(tuple(out))

    def critique(self, rendered: RenderedDesign) -> tuple[str, ...]:
        """Optional AI notes on the finished picture (what is weak or confusing)."""
        advisor = self._advisors.creative
        if advisor is None or rendered.path is None:
            return ()
        try:
            return tuple(
                advisor.critique(
                    rendered.path,
                    {
                        "format": rendered.design.format.value,
                        "words": list(rendered.design.caption.caps)
                        if rendered.design.caption
                        else [],
                        "score": rendered.score.total if rendered.score else None,
                    },
                )
            )[:4]
        except Exception:  # noqa: BLE001 - advice is optional
            return ()

    def reopen(self, asset_id: str) -> ThumbnailDesign | None:
        """The design a stored studio thumbnail was made from (to refine it further)."""
        asset = self._library.get(asset_id)
        if isinstance(asset, Err):
            return None
        raw = asset.value.metadata.get("design")
        if not isinstance(raw, dict):
            return None
        try:
            return ThumbnailDesign.from_config(raw)
        except (InvariantViolation, ValueError, KeyError):
            return None

    # --- reference thumbnails ------------------------------------------------------------------

    def read_reference(
        self, asset_id: str, ctx: JobContext
    ) -> Result[ReferenceReading, StudioError]:
        path = self._files.picture("reference", asset_id, ctx)
        if isinstance(path, Err):
            return path
        palette = self._renderer.palette(path.value)
        accent = _nearest_accent(palette)
        reading = ReferenceReading(palette=palette, accent=accent)
        advisor = self._advisors.creative
        if advisor is None:
            return Ok(reading)
        try:
            advice = advisor.describe_reference(path.value) or {}
        except Exception:  # noqa: BLE001 - advice is optional
            advice = {}
        side = str(advice.get("face_side", ""))
        text = str(advice.get("text_position", ""))
        notes = advice.get("notes")
        return Ok(
            replace(
                reading,
                face_side=Side(side) if side in ("left", "right") else None,
                text_position=TextPosition(text) if text in ("top", "bottom") else None,
                notes=tuple(str(n) for n in notes)[:4] if isinstance(notes, list) else (),
            )
        )


def apply_reference(
    design: ThumbnailDesign, reading: ReferenceReading, influence: ReferenceInfluence
) -> tuple[ThumbnailDesign, str]:
    """Take what the reference does well into the design, as much as the influence allows."""
    out = replace(design, accent=reading.accent)
    taken = [f"accent {reading.accent.value}"]
    if influence is not ReferenceInfluence.LOW and reading.text_position is not None:
        out = replace(
            out,
            text_position=reading.text_position,
            text_band=reading.text_position is TextPosition.BOTTOM,
        )
        taken.append(f"words at the {reading.text_position.value}")
    if influence is ReferenceInfluence.HIGH and reading.face_side is not None:
        out = replace(out, face_side=reading.face_side)
        taken.append(f"face on the {reading.face_side.value}")
    return out, "From the reference: " + ", ".join(taken) + "."


_ACCENTS: Final = {
    Accent.YELLOW: (0.96, 0.87, 0.10),
    Accent.RED: (0.86, 0.14, 0.18),
    Accent.GREEN: (0.17, 0.85, 0.29),
    Accent.BLUE: (0.25, 0.60, 0.89),
}


def _nearest_accent(palette: Sequence[str]) -> Accent:
    """The channel accent closest to the reference's most saturated colour."""
    if not palette:
        return Accent.YELLOW
    v = palette[0].lstrip("#")
    rgb = (int(v[0:2], 16) / 255, int(v[2:4], 16) / 255, int(v[4:6], 16) / 255)
    return min(
        _ACCENTS, key=lambda a: sum((x - y) ** 2 for x, y in zip(_ACCENTS[a], rgb, strict=True))
    )
