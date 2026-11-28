"""The Thumbnail Studio page's facade: plain rows; every rule stays in thumbnail design.

Expected failures come back as ``Err(user message)``. A design travels through the page as an
opaque value (``DesignRow.design``) and comes back unchanged for refinements, so the page never
needs to know what a design contains.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from media_house.modules.control_center.application.thumbnail_studio import AssetRow
from media_house.modules.media_library.application.contracts import (
    AssetRole,
    MediaAssetDto,
    MediaLibrary,
    MediaQuery,
    MediaType,
)
from media_house.modules.thumbnail_design.application.contracts import (
    BAND_LABELS,
    DIMENSION_LABELS,
    DISCLAIMER,
    FIX_LABELS,
    POSES,
    REFINEMENT_LABELS,
    STRATEGIES,
    Accent,
    Caption,
    ConceptResult,
    Element,
    ElementKind,
    Expression,
    Fix,
    Focus,
    Gaze,
    PlannedFix,
    QualityReview,
    ReactionEntry,
    ReactionInfo,
    ReactionLibrary,
    ReactionStatus,
    ReferenceInfluence,
    ReferenceReading,
    Refinement,
    RenderedDesign,
    ReviewContext,
    ReviewOptions,
    ThumbnailDesign,
    ThumbnailExporter,
    ThumbnailFormat,
    ThumbnailReviewService,
    ThumbnailStudioService,
    VideoIdea,
    apply_reference,
    reference_focus,
    studio_plate_tag,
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
COST_PER_POSE_USD = 0.05  # measured 0.045-0.048 (Nano Banana 2.1, 2026-11-15)
#: The review panel's targeted improvements (value, button text).
FOCUS_CHOICES: tuple[tuple[str, str], ...] = (
    ("critical", "Fix all critical issues"),
    ("density", "Improve visual density"),
    ("composition", "Improve composition"),
    ("face", "Improve face integration"),
    ("typography", "Improve typography"),
    ("reference", "Match reference quality"),
)
_FOCUS: dict[str, frozenset[Fix] | None] = {
    "all": None,
    "critical": None,
    "density": Focus.DENSITY,
    "composition": Focus.COMPOSITION,
    "face": Focus.FACE,
    "typography": Focus.TYPOGRAPHY,
}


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


def creation_blocker(
    form: IdeaForm, reactions: Sequence["ReactionRow"], *, automatic_background: bool = False
) -> str:
    """Explain required source input before submitting a studio job."""
    if not form.title.strip():
        return "Add a video title to get started."
    has_picture = bool(form.product_ids or form.logo_id or form.plate_id)
    has_face = form.use_face and any(row.usable for row in reactions)
    if not (form.video_id or has_picture or has_face or automatic_background):
        return "Add a picture, choose a recording, or approve a reaction in My reactions."
    return ""


@dataclass(frozen=True, slots=True)
class LayerRow:
    """One movable layer of the picture on the canvas."""

    name: str
    label: str
    #: Where it was drawn (left, top, right, bottom) in 1920x1080 pixels; ``None`` when hidden.
    box: tuple[int, int, int, int] | None
    hidden: bool = False


_ELEMENT_LABELS: dict[str, str] = dict(ELEMENT_CHOICES)


def _layer_rows(
    design: ThumbnailDesign, boxes: dict[str, tuple[int, int, int, int]]
) -> tuple[LayerRow, ...]:
    def label(name: str) -> str:
        kind, _, ref = name.partition(":")
        if kind == "product" and ref in design.products:
            return (
                "Hero product"
                if ref == design.hero
                else f"Product {design.products.index(ref) + 1}"
            )
        if kind == "sticker" and ref in design.stickers:
            return f"My element {design.stickers.index(ref) + 1}"
        return {"reaction": "Face", "logo": "Logo", "text": "Words"}.get(
            name, _ELEMENT_LABELS.get(name, name.replace("_", " ").capitalize())
        )

    rows = [LayerRow(n, label(n), b) for n, b in boxes.items()]
    rows += [LayerRow(n, f"{label(n)} (hidden)", None, True) for n, e in design.edits if e.hidden]
    return tuple(rows)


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
    #: The canvas: every layer the owner can move, resize, turn or hide.
    layers: tuple[LayerRow, ...] = ()


@dataclass(frozen=True, slots=True, kw_only=True)
class IssueRow:
    """One defect the review team found (plain text for the page)."""

    index: int
    severity: str
    title: str
    reviewers: str
    location: str
    observation: str
    problem: str
    recommendation: str
    expected: str
    fix: str
    fixable: bool
    objective: bool
    box: tuple[int, int, int, int] | None


@dataclass(frozen=True, slots=True, kw_only=True)
class ReviewRow:
    asset_id: str
    total: int
    band: str
    passed: bool
    vision: bool
    capped: bool
    quality: str
    dimensions: tuple[str, ...]
    agents: tuple[str, ...]
    issues: tuple[IssueRow, ...]
    plan: tuple[str, ...]
    conflicts: tuple[str, ...]
    advice: tuple[str, ...]
    keep: tuple[str, ...]
    comparison: tuple[str, ...]
    #: The review itself (opaque to the page; handed back for "Fix selected").
    review: object


@dataclass(frozen=True, slots=True, kw_only=True)
class RoundRow:
    """One round of the critique -> correction loop (every round is a library picture)."""

    index: int
    row: DesignRow
    review: ReviewRow
    applied: tuple[str, ...]
    resolved: tuple[str, ...]
    introduced: tuple[str, ...]
    best: bool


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


def _row(
    r: RenderedDesign, concept: ConceptResult | None = None, quick: QualityReview | None = None
) -> DesignRow:
    card = r.score
    lines = tuple(f"{c.label}: {c.points}/{c.maximum}" for c in card.categories) if card else ()
    good, weak = (card.good, card.weak) if card else ((), ())
    total = card.total if card else None
    if quick is not None:  # the review team's measured score replaces the old design check
        total = quick.total
        lines = tuple(
            f"{DIMENSION_LABELS[d.dimension]}: {d.points:.0f}/{d.maximum}" for d in quick.dimensions
        )
        weak = tuple(f"[{m.issue.severity.value}] {m.issue.observation}" for m in quick.issues[:6])
        good = tuple(f"{k} is strong." for k in quick.plan.keep)
    c = concept.concept if concept else None
    return DesignRow(
        label=r.label,
        asset_id=r.asset.id,
        path=str(r.path) if r.path else None,
        design=r.design,
        score=total,
        score_lines=lines,
        good=good,
        weak=weak,
        readable_small=card.readable_small if card else True,
        notes=r.notes,
        direction=c.direction if c else "",
        hook=c.hook if c else "",
        why=c.why if c else "",
        reused=not r.created,
        layers=_layer_rows(r.design, r.boxes),
    )


def _humanise(category: str) -> str:
    return category.replace("_", " ").capitalize()


def _seen_by(source: str) -> str:
    return "measured" if source == "measured" else "vision · " + source.split(":", 1)[-1]


def review_row(rv: QualityReview) -> ReviewRow:
    issues = tuple(
        IssueRow(
            index=i,
            severity=m.issue.severity.value,
            title=_humanise(m.issue.category),
            reviewers=", ".join(r.label for r in m.reviewers),
            location=m.issue.location or m.issue.layer.split(":")[0],
            observation=m.issue.observation,
            problem=m.issue.problem,
            recommendation=m.issue.recommendation,
            expected=m.issue.expected,
            fix=FIX_LABELS[m.issue.fix] if m.issue.fix else "",
            fixable=m.issue.fix is not None,
            objective=m.objective,
            box=m.issue.box,
        )
        for i, m in enumerate(rv.issues)
    )
    agents = tuple(f"{a.reviewer.label} ({_seen_by(a.source)}): {a.summary}" for a in rv.agents)
    return ReviewRow(
        asset_id=rv.asset_id,
        total=rv.total,
        band=BAND_LABELS[rv.band],
        passed=rv.passed,
        vision=rv.vision,
        capped=rv.capped,
        quality=(
            f"Richness {rv.richness:.0%} · Clarity {rv.clarity:.0%} · Cohesion {rv.cohesion:.0%}"
        ),
        dimensions=tuple(
            f"{DIMENSION_LABELS[d.dimension]}: {d.points:.1f}/{d.maximum}" for d in rv.dimensions
        ),
        agents=agents,
        issues=issues,
        plan=tuple(
            f"{FIX_LABELS[f.fix]}"
            + (f" ({f.layer or f.location})" if f.layer or f.location else "")
            for f in rv.plan.fixes
        ),
        conflicts=rv.plan.conflicts,
        advice=rv.plan.advice,
        keep=rv.plan.keep,
        comparison=tuple(
            f"{c.aspect}: {c.verdict} ({c.ratio:.0%} of the reference)"
            + (f" — {c.gap}" if c.gap else "")
            for c in rv.comparison
        ),
        review=rv,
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
        spend: Callable[[], tuple[float, float, float, float] | None] = lambda: None,
        reviewer: ThumbnailReviewService | None = None,
        automatic_background: bool = False,
    ) -> None:
        """``spend``: (spent today, daily budget, spent this session, session budget) in USD."""
        self._spend = spend
        self._reviewer = reviewer
        self._automatic_background = automatic_background
        self._library = library
        self._studio = studio
        self._reactions = reactions
        self._exporter = exporter

    # --- catalogue -----------------------------------------------------------------------------

    def background_formats(self) -> frozenset[str]:
        """Formats supported by configured generation or their exact cached studio plate."""
        if self._automatic_background:
            return frozenset(fmt.value for fmt in ThumbnailFormat)
        required = {studio_plate_tag(fmt) for fmt in ThumbnailFormat}
        cached = {
            tag
            for tag in required
            if self._library.search(
                MediaQuery(
                    media_types=frozenset({MediaType.IMAGE}),
                    tags=frozenset({tag}),
                    page_size=1,
                )
            ).items
        }
        return frozenset(fmt.value for fmt in ThumbnailFormat if studio_plate_tag(fmt) in cached)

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
        if blocker := creation_blocker(
            form,
            self.reactions(),
            automatic_background=(form.format or self.detect(form.title)[0])
            in self.background_formats(),
        ):
            return Err(blocker)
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
        return Ok((head, tuple(self._rowed(c.rendered, c) for c in p.concepts)))

    def render(
        self, design: object, video_id: str, ctx: JobContext, label: str = ""
    ) -> Result[DesignRow, str]:
        done = self._studio.render(_design(design), ctx, anchor_id=video_id or None, label=label)
        if isinstance(done, Err):
            return Err(done.error.user_message)
        return Ok(self._rowed(done.value))

    def refine(self, design: object, action: str) -> tuple[object, str]:
        return self._studio.refine(_design(design), Refinement(action))

    def variations(
        self, design: object, video_id: str, ctx: JobContext
    ) -> Result[tuple[DesignRow, ...], str]:
        done = self._studio.variations(_design(design), ctx, anchor_id=video_id or None)
        if isinstance(done, Err):
            return Err(done.error.user_message)
        return Ok(tuple(self._rowed(r) for r in done.value))

    def _rowed(self, r: RenderedDesign, concept: ConceptResult | None = None) -> DesignRow:
        quick = self._reviewer.quick(r) if self._reviewer is not None else None
        return _row(r, concept, quick)

    # --- the AI quality review ------------------------------------------------------------------

    def review_available(self) -> bool:
        return self._reviewer is not None

    def benchmark_name(self) -> str:
        return self._reviewer.benchmark()[0].name if self._reviewer else ""

    def set_benchmark(self, asset_id: str) -> Result[str, str]:
        if self._reviewer is None or not asset_id:
            return Err("Choose a reference picture first.")
        done = self._reviewer.set_benchmark(asset_id)
        return Err(done.error.user_message) if isinstance(done, Err) else Ok(done.value.name)

    def _rendered(
        self, row: DesignRow, video_id: str, ctx: JobContext
    ) -> Result[RenderedDesign, str]:
        done = self._studio.render(
            _design(row.design), ctx, anchor_id=video_id or None, label=row.label
        )
        return Err(done.error.user_message) if isinstance(done, Err) else Ok(done.value)

    def review(
        self, row: DesignRow, video_id: str, ctx: JobContext, *, title: str, vision: bool
    ) -> Result[ReviewRow, str]:
        if self._reviewer is None:
            return Err("The review team is not available.")
        rendered = self._rendered(row, video_id, ctx)
        if isinstance(rendered, Err):
            return rendered
        done = self._reviewer.review(
            rendered.value,
            ctx,
            context=ReviewContext(title=title),
            options=ReviewOptions(vision=vision),
        )
        return Err(done.error.user_message) if isinstance(done, Err) else Ok(review_row(done.value))

    def fix_selected(
        self,
        row: DesignRow,
        review: ReviewRow,
        indexes: Sequence[int],
        video_id: str,
        ctx: JobContext,
        *,
        title: str,
        vision: bool,
    ) -> Result[tuple[RoundRow, ...], str]:
        """The chosen issues' fixes on this picture, re-rendered and reviewed again."""
        if self._reviewer is None or not isinstance(review.review, QualityReview):
            return Err("Run the review first.")
        rv = review.review
        fixes = tuple(
            PlannedFix(
                m.issue.fix, m.issue.layer, m.issue.location, m.issue.observation, m.issue.amount
            )
            for i, m in enumerate(rv.issues)
            if i in set(indexes) and m.issue.fix is not None
        )
        if not fixes:
            return Err("None of the selected issues can be fixed automatically.")
        rendered = self._rendered(row, video_id, ctx)
        if isinstance(rendered, Err):
            return rendered
        design, notes = self._reviewer.apply(rendered.value, fixes)
        if design == rendered.value.design:
            return Err("The selected fixes changed nothing: " + " ".join(notes))
        done = self._studio.render(design, ctx, anchor_id=video_id or None, label=row.label)
        if isinstance(done, Err):
            return Err(done.error.user_message)
        after = self._reviewer.review(
            done.value,
            ctx,
            context=ReviewContext(title=title),
            options=ReviewOptions(vision=vision),
        )
        if isinstance(after, Err):
            return Err(after.error.user_message)
        before = {m.issue.category for m in rv.issues}
        now = {m.issue.category for m in after.value.issues}
        return Ok(
            (
                RoundRow(
                    index=0,
                    row=row,
                    review=review,
                    applied=(),
                    resolved=(),
                    introduced=(),
                    best=False,
                ),
                RoundRow(
                    index=1,
                    row=self._rowed(done.value),
                    review=review_row(after.value),
                    applied=notes,
                    resolved=tuple(sorted(before - now)),
                    introduced=tuple(sorted(now - before)),
                    best=True,
                ),
            )
        )

    def improve(
        self,
        row: DesignRow,
        focus: str,
        video_id: str,
        ctx: JobContext,
        *,
        title: str,
        vision: bool,
        rounds: int,
    ) -> Result[tuple[RoundRow, ...], str]:
        """Critique -> correction rounds with a focus; the best round is marked."""
        if self._reviewer is None:
            return Err("The review team is not available.")
        chosen = _FOCUS.get(focus)
        if focus == "reference":
            rendered = self._rendered(row, video_id, ctx)
            if isinstance(rendered, Err):
                return rendered
            quick = self._reviewer.quick(rendered.value, ReviewContext(title=title))
            chosen = reference_focus(quick) if quick else None
            if not chosen:
                return Err("Already on par with the reference in every measured aspect.")
        run = self._reviewer.refine_automatically(
            _design(row.design),
            ctx,
            context=ReviewContext(title=title),
            options=ReviewOptions(vision=vision, iterations=max(1, rounds)),
            anchor_id=video_id or None,
            focus=chosen,
            only_critical=focus == "critical",
        )
        if isinstance(run, Err):
            return Err(run.error.user_message)
        return Ok(
            tuple(
                RoundRow(
                    index=it.index,
                    row=self._rowed(it.rendered),
                    review=review_row(it.review),
                    applied=it.applied,
                    resolved=it.resolved,
                    introduced=it.introduced,
                    best=it.index == run.value.final.index,
                )
                for it in run.value.iterations
            )
        )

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

    # --- canvas: hand placement of single layers ----------------------------------------------

    @staticmethod
    def place(
        design: object,
        layer: str,
        *,
        dx: float = 0,
        dy: float = 0,
        scale: float = 1,
        turn: float = 0,
    ) -> object:
        """One canvas gesture (shift in 1920x1080 pixels as shown, size factor, degrees)."""
        return _design(design).placed(layer, dx=dx, dy=dy, scale=scale, turn=turn)

    @staticmethod
    def hide(design: object, layer: str) -> object:
        return _design(design).hidden(layer)

    @staticmethod
    def reset(design: object, layer: str = "") -> object:
        """Back to the automatic layout: one layer (shown again if hidden), or all of them."""
        return _design(design).reset(layer or None)

    @staticmethod
    def add_element(design: object, asset_id: str) -> Result[object, str]:
        try:
            return Ok(_design(design).with_sticker(asset_id))
        except InvariantViolation as exc:
            return Err(exc.user_message)

    def elements(self) -> tuple[AssetRow, ...]:
        return tuple(self._asset_row(a) for a in self._studio.elements())

    def import_element(self, path: Path) -> Result[AssetRow, str]:
        added = self._studio.add_element(path)
        if isinstance(added, Err):
            return Err(added.error.user_message)
        return Ok(self._asset_row(added.value))

    def _asset_row(self, a: MediaAssetDto) -> AssetRow:
        local = self._library.local_path(a.id)
        return AssetRow(a.id, a.display_name, str(local.value) if isinstance(local, Ok) else None)

    # --- presets (saved looks) -----------------------------------------------------------------

    def presets(self) -> tuple[AssetRow, ...]:
        return tuple(
            AssetRow(p.asset_id, p.name, str(p.path) if p.path else None)
            for p in self._studio.presets()
        )

    def save_preset(self, asset_id: str, name: str) -> Result[AssetRow, str]:
        saved = self._studio.save_preset(asset_id, name)
        if isinstance(saved, Err):
            return Err(saved.error.user_message)
        p = saved.value
        return Ok(AssetRow(p.asset_id, p.name, str(p.path) if p.path else None))

    def delete_preset(self, asset_id: str) -> Result[None, str]:
        done = self._studio.delete_preset(asset_id)
        return Err(done.error.user_message) if isinstance(done, Err) else Ok(None)

    def apply_preset(self, design: object, preset_id: str) -> Result[tuple[object, str], str]:
        done = self._studio.apply_preset(_design(design), preset_id)
        if isinstance(done, Err):
            return Err(done.error.user_message)
        return Ok(done.value)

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

    def budget(self) -> tuple[str, int]:
        """A line on the AI spend limits and how many poses still fit in them."""
        spend = self._spend()
        if spend is None:
            return "AI spend limits unknown (AI router not available).", 0
        today, daily, run, per_run = spend
        room = max(0.0, min(daily - today, per_run - run))
        text = (
            f"AI spend today {today:.2f} of {daily:.2f} USD, this session {run:.2f} of "
            f"{per_run:.2f} USD (limits: Settings → AI budget). Room for about "
            f"{int(room // COST_PER_POSE_USD)} pose(s)."
        )
        return text, int(room // COST_PER_POSE_USD)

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
