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
    MediaQuery,
    MediaType,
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
from media_house.modules.thumbnail_design.application.studio_plates import StudioPlates
from media_house.modules.thumbnail_design.domain.composer import (
    COMPOSER_VERSION,
    LayerKind,
    compose,
)
from media_house.modules.thumbnail_design.domain.concepts import (
    CaptionAdvice,
    Concept,
    Refinement,
    VideoIdea,
    propose_concepts,
    refine,
    unsupported_words,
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
from media_house.modules.thumbnail_design.domain.qc import Box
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
#: A rendered thumbnail saved as a look to reuse (its ``preset_name`` metadata names it).
PRESET_TAG: Final = "thumbnail_preset"
#: The owner's own element pictures (stickers, emojis, arrows) for the studio.
ELEMENT_TAG: Final = "thumbnail_element"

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
    #: Where each layer landed (master pixels, by layer name, plus ``text``): the canvas handles.
    boxes: dict[str, Box] = field(default_factory=dict)
    #: Measured facts of the finished picture (the review team reads these).
    measures: dict[str, float] = field(default_factory=dict)
    #: Cap height of the words in master pixels.
    text_px: int = 0


@dataclass(frozen=True, slots=True)
class Preset:
    """A saved look: a rendered studio thumbnail the owner named (its design is the look)."""

    asset_id: str
    name: str
    path: Path | None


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
        plates: StudioPlates | None = None,
    ) -> None:
        self._plates = plates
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
                        "German, ALL CAPS fine, prefer ONE line of 1-2 words, never more than "
                        "3 words "
                        "in total, at most 14 characters per "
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
        if idea.plate_id is None and self._plates is not None:
            ctx.progress.report(0, 4, "Background plate")
            idea = replace(idea, plate_id=self._plates.plate_for(fmt, ctx))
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
            done_design = rendered.value
            caption = concept.design.caption
            if idea.caption is None and caption is not None:  # the owner's own words pass
                claims = unsupported_words(caption, f"{idea.title} {idea.description}")
                if claims:
                    check = "Check the words: " + ", ".join(f"“{w}”" for w in claims)
                    check += " not in the title. Only keep them if the video shows it."
                    done_design = replace(done_design, notes=(check, *done_design.notes))
            results.append(ConceptResult(concept, done_design))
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
            "composer": COMPOSER_VERSION,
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
        plain = [(design.logo_id, "logo"), (design.plate_id, "plate"), (design.page_id, "page")]
        plain += [(s, "sticker") for s in design.stickers]
        for asset_id, role in plain:
            if asset_id is None:
                continue
            picture = self._files.picture(role, asset_id, ctx)
            if isinstance(picture, Err):
                return picture
            files[asset_id] = picture.value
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
                    "boxes": {k: list(v) for k, v in report.boxes.items()},
                    "text_px": report.text_px,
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
                boxes=dict(report.boxes),
                measures={k: round(v, 4) for k, v in report.measures.items()},
                text_px=report.text_px,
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
            boxes=_stored_boxes(asset.metadata.get("boxes"), design),
            measures=_stored_measures(asset.metadata.get("measures")),
            text_px=int(px) if isinstance(px := asset.metadata.get("text_px"), int) else 0,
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

    # --- presets (saved looks) and the owner's own elements: library tags, no own storage ------

    def presets(self) -> tuple[Preset, ...]:
        found = self._library.search(
            MediaQuery(tags=frozenset({PRESET_TAG}), page_size=MediaQuery.MAX_PAGE_SIZE)
        ).items
        out = []
        for a in found:
            local = self._library.local_path(a.id)
            name = a.metadata.get("preset_name")
            out.append(
                Preset(
                    a.id,
                    str(name) if isinstance(name, str) and name else a.display_name,
                    local.value if isinstance(local, Ok) else None,
                )
            )
        return tuple(sorted(out, key=lambda p: p.name.casefold()))

    def save_preset(self, asset_id: str, name: str) -> Result[Preset, StudioError]:
        """Keep a rendered thumbnail's look under a name (the picture carries the design)."""
        name = " ".join(name.split())[:60]
        if not name:
            return Err(NothingToShow("Give the preset a name."))
        if self.reopen(asset_id) is None:
            return Err(NothingToShow("Only a Thumbnail Studio picture can become a preset."))
        tagged = self._library.add_tags(asset_id, (PRESET_TAG,))
        if isinstance(tagged, Err):
            return tagged
        named = self._library.update_metadata(asset_id, {"preset_name": name})
        if isinstance(named, Err):
            return named
        local = self._library.local_path(asset_id)
        return Ok(Preset(asset_id, name, local.value if isinstance(local, Ok) else None))

    def delete_preset(self, asset_id: str) -> Result[None, StudioError]:
        """Forget the preset; the picture itself stays in the library."""
        removed = self._library.remove_tags(asset_id, (PRESET_TAG,))
        return removed if isinstance(removed, Err) else Ok(None)

    def apply_preset(
        self, design: ThumbnailDesign, preset_id: str
    ) -> Result[tuple[ThumbnailDesign, str], StudioError]:
        preset = self.reopen(preset_id)
        if preset is None:
            return Err(NothingToShow("That preset's picture no longer carries a design."))
        return Ok((design.take_look(preset), "Look taken from the preset."))

    def elements(self) -> tuple[MediaAssetDto, ...]:
        """The owner's own element pictures, newest first."""
        return tuple(
            self._library.search(
                MediaQuery(
                    media_types=frozenset({MediaType.IMAGE}),
                    tags=frozenset({ELEMENT_TAG}),
                    page_size=MediaQuery.MAX_PAGE_SIZE,
                )
            ).items
        )

    def add_element(self, path: Path) -> Result[MediaAssetDto, StudioError]:
        """Import a picture (PNG with transparency works best) into the element collection."""
        imported = self._library.import_file(path)
        if isinstance(imported, Err):
            return imported
        return self._library.add_tags(imported.value.asset.id, (ELEMENT_TAG,))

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


def _stored_measures(raw: JsonValue) -> dict[str, float]:
    if not isinstance(raw, dict):
        return {}
    return {k: float(v) for k, v in raw.items() if isinstance(v, (int, float))}


def _stored_boxes(raw: JsonValue, design: ThumbnailDesign) -> dict[str, Box]:
    """The drawn boxes kept with the picture; older pictures fall back to the layout's boxes."""
    if isinstance(raw, dict):
        out: dict[str, Box] = {}
        for name, v in raw.items():
            n = [x for x in v if isinstance(x, int)] if isinstance(v, list) else []
            if len(n) == 4:
                out[name] = (n[0], n[1], n[2], n[3])
        return out
    comp = compose(design)
    out = {
        layer.name: layer.box.box() for layer in comp.layers if layer.kind is not LayerKind.SPARKS
    }
    if comp.text_box is not None:
        out["text"] = comp.text_box.box()
    return out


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
