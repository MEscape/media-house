"""The Thumbnail Studio page's facade: plain rows; every rule stays in thumbnail design.

Expected failures come back as ``Err(user message)``. A design travels through the page as an
opaque value (``DesignRow.design``) and comes back unchanged for refinements, so the page never
needs to know what a design contains.
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from media_house.modules.control_center.application.thumbnail_studio import AssetRow
from media_house.modules.media_library.application.contracts import (
    AssetRole,
    MediaLibrary,
    MediaQuery,
    MediaType,
)
from media_house.modules.thumbnail_design.application.contracts import (
    DISCLAIMER,
    POSES,
    REFINEMENT_LABELS,
    STRATEGIES,
    Accent,
    Caption,
    ConceptResult,
    Element,
    ElementKind,
    Expression,
    Gaze,
    ReactionEntry,
    ReactionInfo,
    ReactionLibrary,
    ReactionStatus,
    ReferenceInfluence,
    ReferenceReading,
    Refinement,
    RenderedDesign,
    ThumbnailDesign,
    ThumbnailExporter,
    ThumbnailFormat,
    ThumbnailStudioService,
    VideoIdea,
    apply_reference,
)
from media_house.shared.concurrency import JobContext
from media_house.shared.errors import Err, InvariantViolation, Ok, Result

#: (value, label) choices for the page, in display order.
FORMAT_CHOICES: tuple[tuple[str, str], ...] = tuple(
    (f.value, s.label) for f, s in STRATEGIES.items()
)
REFINEMENTS: tuple[tuple[str, str], ...] = tuple(
    (r.value, REFINEMENT_LABELS[r]) for r in Refinement
)
POSE_CHOICES: tuple[tuple[str, str], ...] = tuple((p.pose_id, p.label) for p in POSES)
EXPRESSIONS: tuple[str, ...] = tuple(e.value for e in Expression)
GAZES: tuple[str, ...] = tuple(g.value for g in Gaze)
ACCENTS: tuple[str, ...] = tuple(a.value for a in Accent)
#: Elements the owner can switch on and off in "Fine-tune" (the label shown).
ELEMENT_CHOICES: tuple[tuple[str, str], ...] = (
    (ElementKind.ARROW.value, "Arrow"),
    (ElementKind.PRICE_TAG.value, "Price tag"),
    (ElementKind.SPARKS.value, "Firework sparks"),
    (ElementKind.QUESTION.value, "Question mark"),
    (ElementKind.MYSTERY_BOX.value, "Secret box"),
    (ElementKind.VERSUS.value, "VS"),
    (ElementKind.WARNING.value, "Warning sign"),
    (ElementKind.RANK_BADGE.value, "Rank badge"),
)
COST_PER_POSE_USD = 0.05


@dataclass(frozen=True, slots=True, kw_only=True)
class IdeaForm:
    title: str
    video_id: str = ""
    format: str = ""  # empty = detect
    line1: str = ""
    line2: str = ""
    accent: str = ""
    product_ids: tuple[str, ...] = ()
    logo_id: str = ""
    plate_id: str = ""
    price: str = ""
    use_face: bool = True


@dataclass(frozen=True, slots=True, kw_only=True)
class DesignRow:
    label: str
    asset_id: str
    path: str | None
    design: object
    score: int | None
    score_lines: tuple[str, ...] = ()
    good: tuple[str, ...] = ()
    weak: tuple[str, ...] = ()
    readable_small: bool = True
    notes: tuple[str, ...] = ()
    direction: str = ""
    hook: str = ""
    why: str = ""
    reused: bool = False


@dataclass(frozen=True, slots=True, kw_only=True)
class DesignState:
    """The fine-tune values of a design, for the page's controls."""

    line1: str
    line2: str
    accent_word: str
    accent: str
    reaction_id: str
    face_side: str
    text_top: bool
    glow: float
    intensity: float
    elements: frozenset[str]
    price: str
    has_face: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class ReactionRow:
    asset_id: str
    name: str
    path: str | None
    expression: str
    gaze: str
    status: str
    kind: str
    favorite: bool
    usable: bool
    pose_id: str
    info: object


def _row(r: RenderedDesign, concept: ConceptResult | None = None) -> DesignRow:
    card = r.score
    lines = tuple(f"{c.label}: {c.points}/{c.maximum}" for c in card.categories) if card else ()
    c = concept.concept if concept else None
    return DesignRow(
        label=r.label,
        asset_id=r.asset.id,
        path=str(r.path) if r.path else None,
        design=r.design,
        score=card.total if card else None,
        score_lines=lines,
        good=card.good if card else (),
        weak=card.weak if card else (),
        readable_small=card.readable_small if card else True,
        notes=r.notes,
        direction=c.direction if c else "",
        hook=c.hook if c else "",
        why=c.why if c else "",
        reused=not r.created,
    )


def _design(value: object) -> ThumbnailDesign:
    if not isinstance(value, ThumbnailDesign):
        raise TypeError("not a thumbnail design")
    return value


def reaction_row(e: ReactionEntry) -> ReactionRow:
    i = e.info
    return ReactionRow(
        asset_id=i.asset_id,
        name=i.name,
        path=e.path,
        expression=i.expression.value,
        gaze=i.gaze.value,
        status=i.status.value,
        kind=i.kind.value,
        favorite=i.favorite,
        usable=i.usable,
        pose_id=i.pose_id,
        info=i,
    )


class CreativeStudio:
    def __init__(
        self,
        *,
        library: MediaLibrary,
        studio: ThumbnailStudioService,
        reactions: ReactionLibrary,
        exporter: ThumbnailExporter,
    ) -> None:
        self._library = library
        self._studio = studio
        self._reactions = reactions
        self._exporter = exporter

    # --- catalogue -----------------------------------------------------------------------------

    def videos(self) -> tuple[AssetRow, ...]:
        items = self._library.search(
            MediaQuery(
                media_types=frozenset({MediaType.VIDEO}),
                roles=frozenset({AssetRole.ORIGINAL}),
                page_size=MediaQuery.MAX_PAGE_SIZE,
            )
        ).items
        return tuple(AssetRow(v.id, v.display_name) for v in items)

    def pictures(self) -> tuple[AssetRow, ...]:
        items = self._library.search(
            MediaQuery(media_types=frozenset({MediaType.IMAGE}), page_size=MediaQuery.MAX_PAGE_SIZE)
        ).items
        rows = []
        for a in items:
            if a.role is not AssetRole.ORIGINAL or "reaction" in a.tags:
                continue
            local = self._library.local_path(a.id)
            rows.append(
                AssetRow(a.id, a.display_name, str(local.value) if isinstance(local, Ok) else None)
            )
        return tuple(rows)

    def import_picture(self, path: Path) -> Result[AssetRow, str]:
        imported = self._library.import_file(path)
        if isinstance(imported, Err):
            return Err(imported.error.user_message)
        a = imported.value.asset
        local = self._library.local_path(a.id)
        return Ok(
            AssetRow(a.id, a.display_name, str(local.value) if isinstance(local, Ok) else None)
        )

    def detect(self, title: str) -> tuple[str, str, float]:
        guess = self._studio.detect(title)
        return guess.format.value, STRATEGIES[guess.format].label, guess.confidence

    # --- concepts, rendering, refinement -------------------------------------------------------

    def propose(
        self, form: IdeaForm, ctx: JobContext
    ) -> Result[tuple[str, tuple[DesignRow, ...]], str]:
        try:
            lines = tuple(x for x in (form.line1, form.line2) if x.strip())
            caption = Caption(lines, form.accent) if lines else None
            idea = VideoIdea(
                title=form.title,
                format=ThumbnailFormat(form.format) if form.format else None,
                caption=caption,
                products=form.product_ids,
                logo_id=form.logo_id or None,
                plate_id=form.plate_id or None,
                price=form.price.strip(),
                use_face=form.use_face,
            )
        except InvariantViolation as exc:
            return Err(exc.user_message)
        proposal = self._studio.propose(idea, ctx, anchor_id=form.video_id or None)
        if isinstance(proposal, Err):
            return Err(proposal.error.user_message)
        p = proposal.value
        source = "AI words" if p.words_from == "ai" else "words from the title"
        head = f"{STRATEGIES[p.guess.format].label} · {source}"
        return Ok((head, tuple(_row(c.rendered, c) for c in p.concepts)))

    def render(
        self, design: object, video_id: str, ctx: JobContext, label: str = ""
    ) -> Result[DesignRow, str]:
        done = self._studio.render(_design(design), ctx, anchor_id=video_id or None, label=label)
        if isinstance(done, Err):
            return Err(done.error.user_message)
        return Ok(_row(done.value))

    def refine(self, design: object, action: str) -> tuple[object, str]:
        return self._studio.refine(_design(design), Refinement(action))

    def variations(
        self, design: object, video_id: str, ctx: JobContext
    ) -> Result[tuple[DesignRow, ...], str]:
        done = self._studio.variations(_design(design), ctx, anchor_id=video_id or None)
        if isinstance(done, Err):
            return Err(done.error.user_message)
        return Ok(tuple(_row(r) for r in done.value))

    def critique(self, row: DesignRow) -> tuple[str, ...]:
        asset = self._library.get(row.asset_id)
        if isinstance(asset, Err):
            return ()
        rendered = RenderedDesign(
            label=row.label,
            design=_design(row.design),
            asset=asset.value,
            path=Path(row.path) if row.path else None,
            score=None,
            created=False,
        )
        return self._studio.critique(rendered)

    @staticmethod
    def state(design: object) -> DesignState:
        d = _design(design)
        price = d.element(ElementKind.PRICE_TAG)
        lines = d.caption.lines if d.caption else ()
        return DesignState(
            line1=lines[0] if lines else "",
            line2=lines[1] if len(lines) > 1 else "",
            accent_word=d.caption.accent if d.caption else "",
            accent=d.accent.value,
            reaction_id=d.reaction_id or "",
            face_side=d.face_side.value,
            text_top=d.text_position.value == "top",
            glow=d.glow,
            intensity=d.intensity,
            elements=frozenset(e.kind.value for e in d.elements),
            price=price.text if price else "",
            has_face=d.reaction_id is not None,
        )

    @staticmethod
    def edit(design: object, state: DesignState) -> Result[object, str]:
        """The design with the fine-tune values; a value that breaks a rule comes back as Err."""
        from media_house.modules.thumbnail_design.application.contracts import (
            Side,
            TextPosition,
        )

        d = _design(design)
        try:
            lines = tuple(x for x in (state.line1, state.line2) if x.strip())
            caption = Caption(lines, state.accent_word) if lines else None
            elements: list[Element] = []
            for kind, _ in ELEMENT_CHOICES:
                if kind not in state.elements:
                    continue
                text = state.price if kind == ElementKind.PRICE_TAG.value else ""
                if kind == ElementKind.RANK_BADGE.value:
                    text = "1"
                elements.append(Element(ElementKind(kind), text))
            top = TextPosition.TOP if state.text_top else TextPosition.BOTTOM
            out = replace(
                d,
                caption=caption,
                accent=Accent(state.accent),
                reaction_id=(state.reaction_id or None) if state.has_face else None,
                face_side=Side(state.face_side),
                text_position=top,
                text_band=top is TextPosition.BOTTOM,
                glow=round(state.glow, 2),
                intensity=round(state.intensity, 2),
                elements=tuple(elements),
            )
        except InvariantViolation as exc:
            return Err(exc.user_message)
        if out.reaction_id != d.reaction_id:
            out = replace(out, mirror_reaction=False)
        return Ok(out)

    def read_reference(self, asset_id: str, ctx: JobContext) -> Result[object, str]:
        done = self._studio.read_reference(asset_id, ctx)
        if isinstance(done, Err):
            return Err(done.error.user_message)
        return Ok(done.value)

    @staticmethod
    def apply_reference(design: object, reading: object, influence: str) -> tuple[object, str]:
        if not isinstance(reading, ReferenceReading):
            raise TypeError("not a reference reading")
        return apply_reference(_design(design), reading, ReferenceInfluence(influence))

    @staticmethod
    def describe_reference(reading: object) -> str:
        if not isinstance(reading, ReferenceReading):
            return ""
        bits = [
            f"colours {', '.join(reading.palette[:3]) or '-'}",
            f"accent {reading.accent.value}",
        ]
        if reading.text_position:
            bits.append(f"words {reading.text_position.value}")
        if reading.face_side:
            bits.append(f"face {reading.face_side.value}")
        return " · ".join(bits) + ("\n" + "\n".join(reading.notes) if reading.notes else "")

    def export(self, asset_id: str, destination: Path) -> Result[Path, str]:
        written = self._exporter.execute(asset_id, destination)
        if isinstance(written, Err):
            return Err(written.error.user_message)
        return written

    @staticmethod
    def disclaimer() -> str:
        return DISCLAIMER

    # --- reactions -----------------------------------------------------------------------------

    def reactions(self) -> tuple[ReactionRow, ...]:
        return tuple(reaction_row(e) for e in self._reactions.entries())

    def add_photos(self, paths: Sequence[Path], ctx: JobContext) -> Result[int, str]:
        done = self._reactions.import_photos(paths, ctx)
        if isinstance(done, Err):
            return Err(done.error.user_message)
        return Ok(len(done.value))

    def generate(
        self, pose_ids: Sequence[str], ctx: JobContext
    ) -> Result[tuple[int, tuple[str, ...]], str]:
        done = self._reactions.generate(pose_ids, ctx)
        if isinstance(done, Err):
            return Err(done.error.user_message)
        failed = tuple(f"{label}: {why}" for label, why in done.value.failed)
        return Ok((len(done.value.made), failed))

    def update_reaction(
        self,
        row: ReactionRow,
        *,
        name: str | None = None,
        expression: str | None = None,
        gaze: str | None = None,
        status: str | None = None,
        favorite: bool | None = None,
    ) -> Result[ReactionRow, str]:
        info = row.info
        if not isinstance(info, ReactionInfo):
            return Err("Unknown reaction.")
        changed = replace(
            info,
            name=name if name is not None else info.name,
            expression=Expression(expression) if expression else info.expression,
            gaze=Gaze(gaze) if gaze else info.gaze,
            status=ReactionStatus(status) if status else info.status,
            favorite=info.favorite if favorite is None else favorite,
        )
        done = self._reactions.update(changed)
        if isinstance(done, Err):
            return Err(done.error.user_message)
        return Ok(reaction_row(done.value))

    def remove_reaction(self, asset_id: str) -> Result[None, str]:
        done = self._reactions.remove(asset_id)
        if isinstance(done, Err):
            return Err(done.error.user_message)
        return Ok(None)
