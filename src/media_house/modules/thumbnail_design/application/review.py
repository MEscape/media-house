"""The AI Quality Review: seven independent specialists, an orchestrator, and the
render -> review -> plan -> targeted fix -> re-render -> re-review loop.

Owner brief 2026-11-17 ("never confuse successful image generation with successful thumbnail
design"). How it maps onto this studio, which COMPOSITES its thumbnails from separate layers
(owner's photos, approved reaction poses, product photos, a generated plate, drawn elements and
typography) instead of generating one flat picture:

* the specialists look at the FINAL rendered PNG: measured from its pixels (always, free) and,
  when allowed, through a vision model each with its own instructions, in parallel, none seeing
  another's verdict (``review_prompts``);
* the orchestrator (``domain.review``) merges, separates measured defects from single opinions,
  settles conflicts, protects the owner's requirements and picks <= 3 fixes per round;
* corrections are design edits (``domain.fixes``) - re-composited, never regenerated, so the
  approved parts stay pixel-identical and nothing is paid per round except the reviews;
* every round's picture is a library picture (re-openable, revertible) carrying its review; the
  best round is kept - a round that scored lower is not continued from.
"""

from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from media_house.modules.media_library.application.contracts import (
    JsonValue,
    MediaLibrary,
    MediaQuery,
)
from media_house.modules.thumbnail_design.application.advisor import ThumbnailAdvisorSlot
from media_house.modules.thumbnail_design.application.ports import StudioRenderer
from media_house.modules.thumbnail_design.application.reaction_library import ReactionLibrary
from media_house.modules.thumbnail_design.application.review_prompts import (
    OWNED,
    PROMPT_VERSION,
    actions,
    dimension_names,
    system_prompt,
)
from media_house.modules.thumbnail_design.application.studio import (
    NothingToShow,
    RenderedDesign,
    StudioError,
    ThumbnailStudioService,
)
from media_house.modules.thumbnail_design.domain.benchmark import OWNER_REFERENCE, Benchmark
from media_house.modules.thumbnail_design.domain.composer import compose
from media_house.modules.thumbnail_design.domain.critics import (
    Inspection,
    compare,
    describe_layers,
    measured_reviews,
    protected_of,
    quality,
)
from media_house.modules.thumbnail_design.domain.design import ThumbnailDesign
from media_house.modules.thumbnail_design.domain.errors import ThumbnailFailed
from media_house.modules.thumbnail_design.domain.fixes import apply_fix
from media_house.modules.thumbnail_design.domain.review import (
    GRID_COLS,
    GRID_ROWS,
    OWNED_DEFAULT_DIMENSION,
    AgentReview,
    Dimension,
    Evidence,
    Fix,
    GateRule,
    Issue,
    MergedIssue,
    PlannedFix,
    QualityReview,
    Reviewer,
    Severity,
    band_of,
    dimension_scores,
    merge,
    plan,
    region_cell,
    region_name,
    total_of,
)
from media_house.shared.concurrency import JobContext
from media_house.shared.errors import Err, Ok, Result
from media_house.shared.logging import get_logger

_log = get_logger(__name__)

REVIEW_VERSION: Final = "1"
#: The picture the owner marked as the quality benchmark (its metadata holds the measurements).
BENCHMARK_TAG: Final = "thumbnail_benchmark"
#: Vision calls in flight at once (free tiers allow a few requests per minute and second).
_PARALLEL: Final = 3


class Focus:
    """The owner's targeted buttons: which fixes a round may use."""

    DENSITY: Final = frozenset({Fix.ADD_BURSTS, Fix.FILL_EMPTY, Fix.MORE_PUNCH, Fix.SIMPLIFY})
    COMPOSITION: Final = frozenset(
        {
            Fix.ENLARGE_FACE,
            Fix.ENLARGE_HERO,
            Fix.SHRINK_LOGO,
            Fix.BRING_INSIDE,
            Fix.UNCOVER,
            Fix.MOVE_WORDS,
        }
    )
    FACE: Final = frozenset(
        {
            Fix.ENLARGE_FACE,
            Fix.STRONGER_REACTION,
            Fix.OTHER_REACTION,
            Fix.FACE_INTO_PICTURE,
            Fix.ADD_ARROW,
        }
    )
    TYPOGRAPHY: Final = frozenset(
        {Fix.ENLARGE_WORDS, Fix.SHRINK_WORDS, Fix.TEXT_BAND, Fix.MOVE_WORDS}
    )


#: Reference-comparison aspects -> the fixes that close that gap.
_GAP_FIXES: Final = {
    "Colour richness": (Fix.ADD_BURSTS, Fix.MORE_PUNCH),
    "Detail density": (Fix.FILL_EMPTY, Fix.ADD_BURSTS),
    "Lit set (1 - near-black)": (Fix.ADD_BURSTS, Fix.MORE_PUNCH),
    "Object prominence": (Fix.ENLARGE_HERO,),
    "Face prominence": (Fix.ENLARGE_FACE,),
    "Typography size": (Fix.ENLARGE_WORDS,),
    "Supporting elements": (Fix.ADD_BURSTS, Fix.ADD_SIGNATURE),
    "Object separation": (Fix.MORE_PUNCH,),
}


@dataclass(frozen=True, slots=True, kw_only=True)
class ReviewContext:
    """What the video is about (the packaging reviewer judges the picture against it)."""

    title: str = ""
    description: str = ""
    concept: str = ""
    #: The words are the owner's own (never flagged as unsupported claims).
    own_words: bool = False


@dataclass(frozen=True, slots=True, kw_only=True)
class ReviewOptions:
    #: Let the vision specialists look (needs ``ai.allow_thumbnail_upload``).
    vision: bool = True
    iterations: int = 3
    target: int = 85

    @property
    def gate(self) -> GateRule:
        return GateRule(target=self.target, iterations=self.iterations)


@dataclass(frozen=True, slots=True, kw_only=True)
class Iteration:
    index: int
    rendered: RenderedDesign
    review: QualityReview
    #: What was changed to get from the kept picture to this one.
    applied: tuple[str, ...] = ()
    fixes: tuple[PlannedFix, ...] = ()
    #: Issues of the previous kept picture that are gone / still there; new ones.
    resolved: tuple[str, ...] = ()
    persisting: tuple[str, ...] = ()
    introduced: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True, kw_only=True)
class RefinementRun:
    iterations: tuple[Iteration, ...]
    best: int
    stopped: str

    @property
    def final(self) -> Iteration:
        return self.iterations[self.best]


def _issue_label(m: MergedIssue) -> str:
    where = m.issue.layer or m.issue.location
    return f"{m.issue.category}" + (f" ({where})" if where else "")


class ThumbnailReviewService:
    def __init__(
        self,
        *,
        studio: ThumbnailStudioService,
        reactions: ReactionLibrary,
        library: MediaLibrary,
        renderer: StudioRenderer,
        advisors: ThumbnailAdvisorSlot,
    ) -> None:
        self._studio = studio
        self._reactions = reactions
        self._library = library
        self._renderer = renderer
        self._advisors = advisors

    # --- the benchmark -----------------------------------------------------------------------

    def benchmark(self) -> tuple[Benchmark, Path | None]:
        """The owner's chosen benchmark picture (newest), else the recorded owner reference."""
        found = self._library.search(
            MediaQuery(tags=frozenset({BENCHMARK_TAG}), page_size=MediaQuery.MAX_PAGE_SIZE)
        ).items
        for asset in found:
            raw = asset.metadata.get("benchmark")
            if isinstance(raw, dict):
                local = self._library.local_path(asset.id)
                return Benchmark.from_json(raw), local.value if isinstance(local, Ok) else None
        return OWNER_REFERENCE, None

    def set_benchmark(self, asset_id: str) -> Result[Benchmark, StudioError]:
        """Make a library picture the quality benchmark: its statistics are measured exactly
        like every render; the layout facts stay the recorded reference's (sizes are judged
        relative to the concept anyway). The previous benchmark keeps its picture."""
        local = self._library.local_path(asset_id)
        if isinstance(local, Err):
            return local
        try:
            stats = self._renderer.inspect(local.value)
        except ThumbnailFailed as exc:
            return Err(exc)
        asset = self._library.get(asset_id)
        if isinstance(asset, Err):
            return asset
        bench = OWNER_REFERENCE.with_picture_stats(stats, asset.value.display_name)
        for old in self._library.search(
            MediaQuery(tags=frozenset({BENCHMARK_TAG}), page_size=MediaQuery.MAX_PAGE_SIZE)
        ).items:
            if old.id != asset_id:
                self._library.remove_tags(old.id, (BENCHMARK_TAG,))
        stored = self._library.update_metadata(asset_id, {"benchmark": bench.to_json()})
        if isinstance(stored, Err):
            return stored
        tagged = self._library.add_tags(asset_id, (BENCHMARK_TAG,))
        return tagged if isinstance(tagged, Err) else Ok(bench)

    # --- one review --------------------------------------------------------------------------

    def vision_available(self) -> bool:
        return self._advisors.creative is not None

    def review(
        self,
        rendered: RenderedDesign,
        ctx: JobContext,
        *,
        context: ReviewContext | None = None,
        options: ReviewOptions | None = None,
        protected: frozenset[str] | None = None,
        tried: Sequence[PlannedFix] = (),
        focus: frozenset[Fix] | None = None,
        only_critical: bool = False,
    ) -> Result[QualityReview, StudioError]:
        context = context or ReviewContext()
        options = options or ReviewOptions()
        if rendered.path is None or not rendered.measures:
            return Err(NothingToShow("Render the thumbnail again before the review."))
        bench, bench_path = self.benchmark()
        x = self._inspection(rendered, context, bench, protected)
        ctx.progress.report(0, 8, "Measured review")
        agents: tuple[AgentReview, ...] = measured_reviews(x)
        seen: tuple[AgentReview, ...] = ()
        if options.vision and self._advisors.creative is not None:
            key = f"{REVIEW_VERSION}:{PROMPT_VERSION}:{bench.name}:{context.title}"
            seen = self._cached_vision(rendered, key) or self._vision(
                rendered, x, context, bench_path, ctx
            )
            if seen:
                self._library.update_metadata(
                    rendered.asset.id,
                    {"review_vision": {"key": key, "agents": [a.to_json() for a in seen]}},
                )
        review = assemble(
            rendered.asset.id,
            (*agents, *seen),
            x,
            options.gate,
            vision=bool(seen),
            tried=tried,
            focus=focus,
            only_critical=only_critical,
        )
        self._library.update_metadata(
            rendered.asset.id,
            {
                "review": {
                    "total": review.total,
                    "band": review.band.value,
                    "passed": review.passed,
                    "issues": len(review.issues),
                    "critical": len(review.critical),
                    "vision": review.vision,
                }
            },
        )
        ctx.progress.report(8, 8, f"Review: {review.total}/100")
        return Ok(review)

    def quick(
        self, rendered: RenderedDesign, context: ReviewContext | None = None
    ) -> QualityReview | None:
        """The measured specialists only (free, instant, nothing stored): the score every
        concept card and every canvas change shows. ``None`` for a picture without measures."""
        if not rendered.measures:
            return None
        x = self._inspection(rendered, context or ReviewContext(), self.benchmark()[0], None)
        return assemble(rendered.asset.id, measured_reviews(x), x, GateRule(), vision=False)

    def _inspection(
        self,
        rendered: RenderedDesign,
        context: ReviewContext,
        bench: Benchmark,
        protected: frozenset[str] | None,
    ) -> Inspection:
        reaction = None
        if rendered.design.reaction_id is not None:
            reaction = next(
                (r for r in self._reactions.infos() if r.asset_id == rendered.design.reaction_id),
                None,
            )
        return Inspection(
            design=rendered.design,
            composition=compose(rendered.design),
            measures=rendered.measures,
            boxes=rendered.boxes,
            text_px=rendered.text_px,
            reaction=reaction,
            benchmark=bench,
            title=context.title,
            description=context.description,
            protected=protected if protected is not None else protected_of(rendered.design),
            own_words=context.own_words,
        )

    def _cached_vision(self, rendered: RenderedDesign, key: str) -> tuple[AgentReview, ...]:
        fresh = self._library.get(rendered.asset.id)  # the DTO may predate the stored review
        if isinstance(fresh, Err):
            return ()
        raw = fresh.value.metadata.get("review_vision")
        if not isinstance(raw, dict) or raw.get("key") != key:
            return ()
        items = raw.get("agents")
        parsed = [
            AgentReview.from_json(a)
            for a in (items if isinstance(items, list) else [])
            if isinstance(a, dict)
        ]
        return tuple(a for a in parsed if a is not None)

    def _vision(
        self,
        rendered: RenderedDesign,
        x: Inspection,
        context: ReviewContext,
        bench_path: Path | None,
        ctx: JobContext,
    ) -> tuple[AgentReview, ...]:
        advisor = self._advisors.creative
        path = rendered.path
        if advisor is None or path is None:
            return ()
        requirements = sorted(_requirement(n) for n in x.protected)
        layers = describe_layers(x)
        base: dict[str, object] = {
            "video": {
                "title": context.title,
                "description": context.description[:600],
                "format": rendered.design.format.value,
                "concept": context.concept,
                "words": list(rendered.design.caption.caps) if rendered.design.caption else [],
            },
            "requirements": requirements,
            "layers": layers,
            "regions": [region_name(r, c) for r in range(GRID_ROWS) for c in range(GRID_COLS)],
            "actions": actions(),
        }

        def one(reviewer: Reviewer) -> AgentReview | None:
            if ctx.cancellation.is_cancelled:
                return None
            pictures: list[tuple[Path, int]] = [(path, 1280)]
            payload = dict(base, dimensions=dimension_names(reviewer))
            if reviewer is Reviewer.MOBILE:
                pictures = [(path, 1280), (path, 320), (path, 160)]
                payload["sizes"] = ["large", "320 px", "160 px"]
            elif reviewer in (Reviewer.CREATIVE_DIRECTOR, Reviewer.DENSITY) and bench_path:
                pictures.append((bench_path, 768))
                payload["benchmark"] = "the second image (quality level, not a template)"
            try:
                raw = advisor.look(system_prompt(reviewer), payload, pictures)
            except Exception as exc:  # noqa: BLE001 - one failing reviewer never blocks the rest
                _log.info("Vision reviewer failed", reviewer=reviewer.value, error=str(exc))
                return None
            return None if raw is None else parse_vision(reviewer, raw, rendered.boxes)

        out: list[AgentReview] = []
        with ThreadPoolExecutor(max_workers=_PARALLEL) as pool:
            for done, result in enumerate(pool.map(one, tuple(Reviewer)), start=1):
                ctx.progress.report(done, 8, "Vision review")
                if result is not None:
                    out.append(result)
        ctx.raise_if_cancelled()
        return tuple(out)

    # --- corrections -------------------------------------------------------------------------

    def apply(
        self,
        rendered: RenderedDesign,
        fixes: Sequence[PlannedFix],
        *,
        protected: frozenset[str] | None = None,
    ) -> tuple[ThumbnailDesign, tuple[str, ...]]:
        """The planned (or the owner's selected) fixes on the reviewed picture's design."""
        design = rendered.design
        keep = protected if protected is not None else protected_of(design)
        infos = self._reactions.infos()
        notes: list[str] = []
        for planned in fixes:
            changed, note = apply_fix(
                design, planned, boxes=rendered.boxes, reactions=infos, protected=keep
            )
            notes.append(note if changed != design else f"(no change) {note}")
            design = changed
        return design, tuple(notes)

    def refine_automatically(
        self,
        design: ThumbnailDesign,
        ctx: JobContext,
        *,
        context: ReviewContext | None = None,
        options: ReviewOptions | None = None,
        anchor_id: str | None = None,
        focus: frozenset[Fix] | None = None,
        only_critical: bool = False,
        on_iteration: Callable[[Iteration], None] | None = None,
    ) -> Result[RefinementRun, StudioError]:
        """Review -> fix -> re-render -> re-review until the gate passes, nothing fixable is
        left, or the iteration limit; the best picture wins (not necessarily the last)."""
        options = options or ReviewOptions()
        protected = protected_of(design)
        first = self._studio.render(design, ctx, anchor_id=anchor_id, label="Review 0")
        if isinstance(first, Err):
            return first
        reviewed = self.review(
            first.value,
            ctx,
            context=context,
            options=options,
            protected=protected,
            focus=focus,
            only_critical=only_critical,
        )
        if isinstance(reviewed, Err):
            return reviewed
        iterations = [Iteration(index=0, rendered=first.value, review=reviewed.value)]
        if on_iteration:
            on_iteration(iterations[0])
        best = 0
        tried: list[PlannedFix] = []
        stopped = "iteration limit reached"
        for index in range(1, options.iterations + 1):
            ctx.raise_if_cancelled()
            kept = iterations[best]
            if kept.review.passed:
                stopped = "quality gate passed"
                break
            changed, notes, fixes = self._next_change(kept, tried, focus, protected)
            if not fixes:
                stopped = "nothing left that can be fixed automatically"
                break
            ctx.progress.report(index, options.iterations + 1, f"Round {index}: re-render")
            rendered = self._studio.render(
                changed, ctx, anchor_id=anchor_id, label=f"Review {index}"
            )
            if isinstance(rendered, Err):
                return rendered
            result = self.review(
                rendered.value,
                ctx,
                context=context,
                options=options,
                protected=protected,
                focus=focus,
                only_critical=only_critical,
            )
            if isinstance(result, Err):
                return result
            before = {_issue_label(m) for m in kept.review.issues}
            after = {_issue_label(m) for m in result.value.issues}
            step = Iteration(
                index=index,
                rendered=rendered.value,
                review=result.value,
                applied=notes,
                fixes=fixes,
                resolved=tuple(sorted(before - after)),
                persisting=tuple(sorted(before & after)),
                introduced=tuple(sorted(after - before)),
            )
            iterations.append(step)
            if on_iteration:
                on_iteration(step)
            if _better(result.value, kept.review):
                best = len(iterations) - 1
                tried = []  # a new base: earlier attempts may work on it
        if iterations[best].review.passed:
            stopped = "quality gate passed"
        return Ok(RefinementRun(iterations=tuple(iterations), best=best, stopped=stopped))

    def _next_change(
        self,
        kept: Iteration,
        tried: list[PlannedFix],
        focus: frozenset[Fix] | None,
        protected: frozenset[str],
    ) -> tuple[ThumbnailDesign, tuple[str, ...], tuple[PlannedFix, ...]]:
        """The next fixes for the kept picture that actually change something (fixes that
        changed nothing, or were tried on this base without helping, are skipped)."""
        r = kept.review
        notes: list[str] = []
        for _ in range(4):
            the_plan = plan(
                r.issues,
                r.dimensions,
                richness=r.richness,
                clarity=r.clarity,
                tried=tried,
                focus=focus,
            )
            if not the_plan.fixes:
                return kept.rendered.design, tuple(notes), ()
            changed, applied = self.apply(kept.rendered, the_plan.fixes, protected=protected)
            tried.extend(the_plan.fixes)
            notes.extend(applied)
            if changed != kept.rendered.design:
                return changed, tuple(notes), the_plan.fixes
        return kept.rendered.design, tuple(notes), ()


def _better(new: QualityReview, old: QualityReview) -> bool:
    """Higher score wins; at equal score fewer blocking issues; critical defects always lose."""

    def weight(r: QualityReview) -> tuple[int, int, int]:
        blocking = sum(1 for i in r.issues if i.issue.severity.rank >= Severity.HIGH.rank)
        return (-len(r.critical), r.raw_total, -blocking)

    return weight(new) > weight(old)


def _requirement(name: str) -> str:
    if name.startswith("element:"):
        return name.removeprefix("element:").replace("_", " ")
    if name.startswith("product:"):
        return "product picture " + name.removeprefix("product:")[:8]
    if name.startswith("sticker:"):
        return "own element " + name.removeprefix("sticker:")[:8]
    return {
        "reaction": "your reaction (face)",
        "caption": "the words",
        "logo": "the shop logo",
    }.get(name, name)


def assemble(
    asset_id: str,
    agents: Sequence[AgentReview],
    x: Inspection,
    gate: GateRule,
    *,
    vision: bool,
    tried: Sequence[PlannedFix] = (),
    focus: frozenset[Fix] | None = None,
    only_critical: bool = False,
) -> QualityReview:
    """The orchestrator's verdict over all specialists' independent reviews."""
    issues = merge(agents)
    dims = dimension_scores(agents)
    total, capped = total_of(dims, issues, vision=vision)
    raw_total = round(sum(d.points for d in dims))
    richness, clarity, cohesion = quality(x)
    comparison = compare(x)
    if focus is None and only_critical:
        focus = frozenset(
            m.issue.fix
            for m in issues
            if m.issue.fix is not None and m.issue.severity is Severity.CRITICAL
        )
    the_plan = plan(issues, dims, richness=richness, clarity=clarity, tried=tried, focus=focus)
    return QualityReview(
        asset_id=asset_id,
        total=total,
        band=band_of(total),
        dimensions=dims,
        agents=tuple(agents),
        issues=issues,
        plan=the_plan,
        comparison=comparison,
        richness=richness,
        clarity=clarity,
        cohesion=cohesion,
        passed=gate.passed(total, issues),
        capped=capped,
        vision=vision,
        raw_total=raw_total,
    )


def reference_focus(review: QualityReview) -> frozenset[Fix]:
    """ "Match reference quality": the fixes that close the gaps where the picture is weaker."""
    out: set[Fix] = set()
    for row in review.comparison:
        if row.verdict == "weaker":
            out.update(_GAP_FIXES.get(row.aspect, ()))
    return frozenset(out)


# --- reading a vision reviewer's reply ------------------------------------------------------------


def _clip_score(v: object) -> float | None:
    if isinstance(v, (int, float)):
        return max(0.0, min(1.0, float(v) / 10.0))
    return None


def parse_vision(
    reviewer: Reviewer, raw: Mapping[str, object], boxes: Mapping[str, tuple[int, int, int, int]]
) -> AgentReview | None:
    """Validate one vision reply against the schema; anything unknown is dropped, never
    guessed (an unknown action becomes advice without an automatic fix)."""
    owned = OWNED[reviewer]
    scores: dict[Dimension, float] = {}
    raw_scores = raw.get("scores")
    if isinstance(raw_scores, dict):
        for key, value in raw_scores.items():
            score = _clip_score(value)
            if score is not None and key in Dimension._value2member_map_:
                dim = Dimension(key)
                if dim in owned:
                    scores[dim] = score
    if not scores:
        return None
    issues: list[Issue] = []
    raw_issues = raw.get("issues")
    for item in (raw_issues if isinstance(raw_issues, list) else [])[:6]:
        if not isinstance(item, dict):
            continue
        try:
            severity = Severity(str(item.get("severity", "")).lower())
        except ValueError:
            continue
        observation = str(item.get("observation", "")).strip()
        if not observation:
            continue
        action = str(item.get("action", "")).strip().lower()
        fix = Fix(action) if action in Fix._value2member_map_ else None
        layer = str(item.get("layer", "")).strip()
        if layer not in boxes:
            layer = ""
        location = str(item.get("location", "")).strip().lower()
        cell = region_cell(location)
        box = boxes.get(layer) if layer else None
        if box is None and cell is not None:
            w, h = 1920 // GRID_COLS, 1080 // GRID_ROWS
            box = (cell[1] * w, cell[0] * h, (cell[1] + 1) * w, (cell[0] + 1) * h)
        if fix is Fix.FILL_EMPTY and cell is None:
            fix = None
        if fix in (Fix.BRING_INSIDE, Fix.UNCOVER) and not layer:
            fix = None
        issues.append(
            Issue(
                reviewer=reviewer,
                category=str(item.get("category", "note"))[:40] or "note",
                severity=severity,
                dimension=OWNED_DEFAULT_DIMENSION.get(reviewer, owned[0]),
                observation=observation[:300],
                problem=str(item.get("problem", ""))[:300],
                recommendation=str(item.get("recommendation", ""))[:300],
                expected=str(item.get("expected", ""))[:200],
                location=location if cell is not None else "",
                layer=layer,
                box=box,
                fix=fix,
                evidence=Evidence.VISION,
            )
        )
    model = str(raw.get("_model", "vision"))
    return AgentReview(
        reviewer=reviewer,
        scores=scores,
        issues=tuple(issues),
        summary=str(raw.get("summary", ""))[:300],
        source=f"vision:{model}",
    )


def review_json(review: QualityReview) -> dict[str, JsonValue]:
    return review.to_json()
