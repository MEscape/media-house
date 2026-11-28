"""The thumbnail review team: issues, agent verdicts, the orchestrator and the quality score.

Seven specialists look at the RENDERED picture independently (``domain.critics`` from
measurements of the pixels; optionally a vision model per specialist on top). Nobody sees
another's verdict. The orchestrator then merges what they found, separates measured defects
from single opinions, settles conflicts (more richness vs less clutter), never lets a fix remove
what the owner asked for, and picks the few fixes for the next round.

The score is a design assessment out of 100 (owner brief, 2026-11-17), never a click
prediction: concept 15, composition 15, richness 15, face 10, object 10, typography 10,
light & depth 10, colour 5, mobile 5, relevance 5. A CRITICAL defect caps it below 65.
"""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Final

from media_house.modules.thumbnail_design.domain.brief import JsonValue


class Severity(StrEnum):
    CRITICAL = "critical"  # fundamentally weak or visually broken
    HIGH = "high"  # a major issue that clearly weakens the picture
    MEDIUM = "medium"  # a noticeable improvement opportunity
    LOW = "low"  # minor refinement

    @property
    def rank(self) -> int:
        return _RANK[self]


_RANK: Final = {Severity.CRITICAL: 4, Severity.HIGH: 3, Severity.MEDIUM: 2, Severity.LOW: 1}


class Reviewer(StrEnum):
    CREATIVE_DIRECTOR = "creative_director"
    COMPOSITION = "composition"
    DENSITY = "density"
    TYPOGRAPHY = "typography"
    LIGHTING = "lighting"
    MOBILE = "mobile"
    PACKAGING = "packaging"

    @property
    def label(self) -> str:
        return REVIEWER_LABELS[self]


REVIEWER_LABELS: Final[dict[Reviewer, str]] = {
    Reviewer.CREATIVE_DIRECTOR: "Creative director",
    Reviewer.COMPOSITION: "Composition & space",
    Reviewer.DENSITY: "Visual density & richness",
    Reviewer.TYPOGRAPHY: "Typography & graphic design",
    Reviewer.LIGHTING: "Light, colour & integration",
    Reviewer.MOBILE: "Mobile readability",
    Reviewer.PACKAGING: "YouTube packaging",
}


class Dimension(StrEnum):
    CONCEPT = "concept"
    COMPOSITION = "composition"
    RICHNESS = "richness"
    FACE = "face"
    OBJECT = "object"
    TYPOGRAPHY = "typography"
    LIGHTING = "lighting"
    COLOUR = "colour"
    MOBILE = "mobile"
    RELEVANCE = "relevance"


#: Points per dimension (sum 100), owner brief 2026-11-17.
WEIGHTS: Final[dict[Dimension, int]] = {
    Dimension.CONCEPT: 15,
    Dimension.COMPOSITION: 15,
    Dimension.RICHNESS: 15,
    Dimension.FACE: 10,
    Dimension.OBJECT: 10,
    Dimension.TYPOGRAPHY: 10,
    Dimension.LIGHTING: 10,
    Dimension.COLOUR: 5,
    Dimension.MOBILE: 5,
    Dimension.RELEVANCE: 5,
}

DIMENSION_LABELS: Final[dict[Dimension, str]] = {
    Dimension.CONCEPT: "Concept & visual hook",
    Dimension.COMPOSITION: "Composition & hierarchy",
    Dimension.RICHNESS: "Visual richness & density",
    Dimension.FACE: "Face & reaction",
    Dimension.OBJECT: "Object presentation",
    Dimension.TYPOGRAPHY: "Typography & graphics",
    Dimension.LIGHTING: "Light, depth & realism",
    Dimension.COLOUR: "Colour & cohesion",
    Dimension.MOBILE: "Mobile readability",
    Dimension.RELEVANCE: "Channel & video relevance",
}


#: The dimension a specialist's free-form (vision) issue counts against.
OWNED_DEFAULT_DIMENSION: Final[dict["Reviewer", Dimension]] = {
    Reviewer.CREATIVE_DIRECTOR: Dimension.CONCEPT,
    Reviewer.COMPOSITION: Dimension.COMPOSITION,
    Reviewer.DENSITY: Dimension.RICHNESS,
    Reviewer.TYPOGRAPHY: Dimension.TYPOGRAPHY,
    Reviewer.LIGHTING: Dimension.LIGHTING,
    Reviewer.MOBILE: Dimension.MOBILE,
    Reviewer.PACKAGING: Dimension.CONCEPT,
}


class Fix(StrEnum):
    """A correction the studio can make WITHOUT generating a new picture (re-composited)."""

    ENLARGE_FACE = "enlarge_face"
    ENLARGE_HERO = "enlarge_hero"
    ENLARGE_WORDS = "enlarge_words"
    SHRINK_WORDS = "shrink_words"
    SHRINK_LOGO = "shrink_logo"
    BRING_INSIDE = "bring_inside"  # a layer cut by the frame or glued to its edge
    CLEAR_BAR = "clear_bar"  # a layer the silver corner bar runs across
    UNCOVER = "uncover"  # a layer hidden behind another one
    MOVE_WORDS = "move_words"  # words top <-> bottom
    TEXT_BAND = "text_band"  # the brush band behind the words (contrast)
    ADD_BURSTS = "add_bursts"  # firework bursts around the hero (the channel's richness)
    FILL_EMPTY = "fill_empty"  # an unintentionally empty region
    MORE_PUNCH = "more_punch"  # separation, contrast, light behind the hero
    CALMER = "calmer"
    SIMPLIFY = "simplify"
    STRONGER_REACTION = "stronger_reaction"
    OTHER_REACTION = "other_reaction"
    FACE_INTO_PICTURE = "face_into_picture"
    ADD_ARROW = "add_arrow"  # face -> object interaction
    ADD_SIGNATURE = "add_signature"  # the format's element (rank badge, ?, VS, warning)
    MORE_MYSTERY = "more_mystery"


#: Fixes that add or enlarge (richness) and the one that removes (clarity): they can conflict.
ENRICHING: Final = frozenset({Fix.ADD_BURSTS, Fix.FILL_EMPTY, Fix.ADD_ARROW})
SIMPLIFYING: Final = frozenset({Fix.SIMPLIFY})

FIX_LABELS: Final[dict[Fix, str]] = {
    Fix.ENLARGE_FACE: "Enlarge the face",
    Fix.ENLARGE_HERO: "Enlarge the main object",
    Fix.ENLARGE_WORDS: "Bigger words",
    Fix.SHRINK_WORDS: "Words back inside the frame",
    Fix.SHRINK_LOGO: "Smaller logo",
    Fix.BRING_INSIDE: "Bring it inside the frame",
    Fix.CLEAR_BAR: "Move it off the corner bar",
    Fix.UNCOVER: "Uncover it",
    Fix.MOVE_WORDS: "Words to the other edge",
    Fix.TEXT_BAND: "Brush band behind the words",
    Fix.ADD_BURSTS: "Firework bursts around the object",
    Fix.FILL_EMPTY: "Fill the empty area",
    Fix.MORE_PUNCH: "More separation and light",
    Fix.CALMER: "Calmer look",
    Fix.SIMPLIFY: "Simplify",
    Fix.STRONGER_REACTION: "Stronger reaction",
    Fix.OTHER_REACTION: "Other reaction",
    Fix.FACE_INTO_PICTURE: "Face looks into the picture",
    Fix.ADD_ARROW: "Arrow from you to the object",
    Fix.ADD_SIGNATURE: "Add the format's signature element",
    Fix.MORE_MYSTERY: "More mystery",
}


class Evidence(StrEnum):
    MEASURED = "measured"  # computed from the pixels: objective
    VISION = "vision"  # a vision model's opinion: subjective unless confirmed


#: The 4 x 3 review grid (owner brief: judge density per region).
GRID_COLS: Final = 4
GRID_ROWS: Final = 3
_ROW_NAMES: Final = ("top", "middle", "bottom")
_COL_NAMES: Final = ("far left", "centre left", "centre right", "far right")


def region_name(row: int, col: int) -> str:
    return f"{_ROW_NAMES[row]} {_COL_NAMES[col]}"


def region_cell(name: str) -> tuple[int, int] | None:
    for r, rn in enumerate(_ROW_NAMES):
        for c, cn in enumerate(_COL_NAMES):
            if name == f"{rn} {cn}":
                return r, c
    return None


@dataclass(frozen=True, slots=True, kw_only=True)
class Issue:
    """One concrete visual defect, with where it is, why it matters and what to do."""

    reviewer: Reviewer
    category: str
    severity: Severity
    dimension: Dimension
    observation: str
    problem: str
    recommendation: str
    expected: str = ""
    location: str = ""
    #: The layer it is about (``reaction``, ``product:<id>``, ``logo``, ``text``, ...).
    layer: str = ""
    #: Master-pixel box to highlight (left, top, right, bottom), when known.
    box: tuple[int, int, int, int] | None = None
    fix: Fix | None = None
    evidence: Evidence = Evidence.MEASURED
    #: How much bigger the measurement says it should get (linear factor; 0 = one step).
    amount: float = 0.0

    @property
    def key(self) -> str:
        """Same defect, whoever found it: what is fixed where (or the category)."""
        target = self.layer or self.location
        return f"{self.fix.value}:{target}" if self.fix else f"{self.category}:{target}"

    def to_json(self) -> dict[str, JsonValue]:
        return {
            "reviewer": self.reviewer.value,
            "category": self.category,
            "severity": self.severity.value,
            "dimension": self.dimension.value,
            "observation": self.observation,
            "problem": self.problem,
            "recommendation": self.recommendation,
            "expected": self.expected,
            "location": self.location,
            "layer": self.layer,
            "box": list(self.box) if self.box else None,
            "fix": self.fix.value if self.fix else None,
            "evidence": self.evidence.value,
            "amount": round(self.amount, 3),
        }

    @classmethod
    def from_json(cls, data: Mapping[str, JsonValue]) -> "Issue | None":
        try:
            raw_box = data.get("box")
            box = None
            if isinstance(raw_box, list) and len(raw_box) == 4:
                box = (int(raw_box[0]), int(raw_box[1]), int(raw_box[2]), int(raw_box[3]))  # type: ignore[arg-type]
            fix = data.get("fix")
            return cls(
                reviewer=Reviewer(str(data["reviewer"])),
                category=str(data.get("category", "")),
                severity=Severity(str(data["severity"])),
                dimension=Dimension(str(data["dimension"])),
                observation=str(data.get("observation", "")),
                problem=str(data.get("problem", "")),
                recommendation=str(data.get("recommendation", "")),
                expected=str(data.get("expected", "")),
                location=str(data.get("location", "")),
                layer=str(data.get("layer", "")),
                box=box,
                fix=Fix(str(fix)) if isinstance(fix, str) and fix else None,
                evidence=Evidence(str(data.get("evidence", "measured"))),
                amount=float(a) if isinstance(a := data.get("amount"), (int, float)) else 0.0,
            )
        except (KeyError, ValueError, TypeError):
            return None


@dataclass(frozen=True, slots=True, kw_only=True)
class AgentReview:
    """One specialist's independent verdict on one picture."""

    reviewer: Reviewer
    #: 0..1 per dimension this specialist judges.
    scores: Mapping[Dimension, float]
    issues: tuple[Issue, ...]
    summary: str
    #: What looked at the picture: ``measured`` or ``measured + <model>``.
    source: str = "measured"

    def to_json(self) -> dict[str, JsonValue]:
        return {
            "reviewer": self.reviewer.value,
            "scores": {d.value: round(v, 3) for d, v in self.scores.items()},
            "issues": [i.to_json() for i in self.issues],
            "summary": self.summary,
            "source": self.source,
        }

    @classmethod
    def from_json(cls, data: Mapping[str, JsonValue]) -> "AgentReview | None":
        try:
            reviewer = Reviewer(str(data["reviewer"]))
        except (KeyError, ValueError):
            return None
        raw_scores = data.get("scores")
        scores: dict[Dimension, float] = {}
        if isinstance(raw_scores, dict):
            for k, v in raw_scores.items():
                if isinstance(v, (int, float)) and k in Dimension._value2member_map_:
                    scores[Dimension(k)] = float(v)
        raw_issues = data.get("issues")
        issues = tuple(
            i
            for i in (
                Issue.from_json(x)
                for x in (raw_issues if isinstance(raw_issues, list) else [])
                if isinstance(x, dict)
            )
            if i is not None
        )
        return cls(
            reviewer=reviewer,
            scores=scores,
            issues=issues,
            summary=str(data.get("summary", "")),
            source=str(data.get("source", "measured")),
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class MergedIssue:
    """An issue after the orchestrator merged what several specialists said about it."""

    issue: Issue
    reviewers: tuple[Reviewer, ...]
    #: Measured, or confirmed by at least two specialists (not one model's taste).
    objective: bool

    @property
    def priority(self) -> int:
        return (
            self.issue.severity.rank * 10 + len(self.reviewers) * 3 + (5 if self.objective else 0)
        )

    def to_json(self) -> dict[str, JsonValue]:
        return {
            **self.issue.to_json(),
            "reviewers": [r.value for r in self.reviewers],
            "objective": self.objective,
        }


@dataclass(frozen=True, slots=True)
class PlannedFix:
    fix: Fix
    layer: str = ""
    location: str = ""
    reason: str = ""
    #: Linear growth the measurement asks for (0 = the fix's own step).
    amount: float = 0.0

    def to_json(self) -> dict[str, JsonValue]:
        return {
            "fix": self.fix.value,
            "layer": self.layer,
            "location": self.location,
            "reason": self.reason,
        }


@dataclass(frozen=True, slots=True, kw_only=True)
class RefinementPlan:
    """What to change next, what to leave alone, and which disagreements were settled how."""

    fixes: tuple[PlannedFix, ...]
    keep: tuple[str, ...]
    conflicts: tuple[str, ...]
    #: Opinions the orchestrator did not act on (single subjective notes, no automatic fix).
    advice: tuple[str, ...]

    def to_json(self) -> dict[str, JsonValue]:
        return {
            "fixes": [f.to_json() for f in self.fixes],
            "keep": list(self.keep),
            "conflicts": list(self.conflicts),
            "advice": list(self.advice),
        }


class Band(StrEnum):
    MAJOR = "major"  # < 65
    NOTICEABLE = "noticeable"  # 65-79
    STRONG = "strong"  # 80-89
    PROFESSIONAL = "professional"  # 90-94
    EXCEPTIONAL = "exceptional"  # 95-100


BAND_LABELS: Final[dict[Band, str]] = {
    Band.MAJOR: "Major refinement required",
    Band.NOTICEABLE: "Noticeable improvements required",
    Band.STRONG: "Strong result, minor improvements may remain",
    Band.PROFESSIONAL: "Professional-quality candidate",
    Band.EXCEPTIONAL: "Exceptional result",
}


def band_of(total: int) -> Band:
    if total >= 95:
        return Band.EXCEPTIONAL
    if total >= 90:
        return Band.PROFESSIONAL
    if total >= 80:
        return Band.STRONG
    if total >= 65:
        return Band.NOTICEABLE
    return Band.MAJOR


@dataclass(frozen=True, slots=True)
class DimensionScore:
    dimension: Dimension
    points: float
    maximum: int
    #: The measured part alone (0..1) and the vision part (None without vision).
    measured: float
    vision: float | None

    def to_json(self) -> dict[str, JsonValue]:
        return {
            "dimension": self.dimension.value,
            "points": round(self.points, 2),
            "maximum": self.maximum,
            "measured": round(self.measured, 3),
            "vision": None if self.vision is None else round(self.vision, 3),
        }


@dataclass(frozen=True, slots=True, kw_only=True)
class ComparisonRow:
    """One aspect of the picture against the owner's reference (design quality, not likeness)."""

    aspect: str
    reference: float
    picture: float
    #: picture / reference, 1.0 = on par.
    ratio: float
    verdict: str
    gap: str

    def to_json(self) -> dict[str, JsonValue]:
        return {
            "aspect": self.aspect,
            "reference": round(self.reference, 4),
            "picture": round(self.picture, 4),
            "ratio": round(self.ratio, 3),
            "verdict": self.verdict,
            "gap": self.gap,
        }


@dataclass(frozen=True, slots=True, kw_only=True)
class QualityReview:
    """Everything the review team found on one rendered picture."""

    asset_id: str
    total: int
    band: Band
    dimensions: tuple[DimensionScore, ...]
    agents: tuple[AgentReview, ...]
    issues: tuple[MergedIssue, ...]
    plan: RefinementPlan
    comparison: tuple[ComparisonRow, ...]
    #: Richness, clarity, cohesion (0..1) - all three must be high.
    richness: float
    clarity: float
    cohesion: float
    passed: bool
    capped: bool
    #: The total before the critical cap (the loop compares rounds by it).
    raw_total: int = 0
    vision: bool

    @property
    def critical(self) -> tuple[MergedIssue, ...]:
        return tuple(i for i in self.issues if i.issue.severity is Severity.CRITICAL)

    def to_json(self) -> dict[str, JsonValue]:
        return {
            "asset_id": self.asset_id,
            "total": self.total,
            "band": self.band.value,
            "dimensions": [d.to_json() for d in self.dimensions],
            "agents": [a.to_json() for a in self.agents],
            "issues": [i.to_json() for i in self.issues],
            "plan": self.plan.to_json(),
            "comparison": [c.to_json() for c in self.comparison],
            "richness": round(self.richness, 3),
            "clarity": round(self.clarity, 3),
            "cohesion": round(self.cohesion, 3),
            "passed": self.passed,
            "capped": self.capped,
            "vision": self.vision,
        }


#: A score above this needs every vision specialist to agree (no "95" from measurements alone).
_UNVERIFIED_CEILING: Final = 94
#: How far a vision opinion may lift a dimension above what was measured (evidence first).
_VISION_LIFT: Final = 0.15
CRITICAL_CAP: Final = 64
_MEASURED_CEILING: Final = {Dimension.CONCEPT: 0.75, Dimension.RELEVANCE: 0.75}


def dimension_scores(agents: Sequence[AgentReview]) -> tuple[DimensionScore, ...]:
    """Per dimension: the mean of the measured specialists, blended 50/50 with the vision
    specialists' mean when there is one, never more than ``_VISION_LIFT`` above the measured."""
    out = []
    for dim, weight in WEIGHTS.items():
        measured = [a.scores[dim] for a in agents if dim in a.scores and a.source == "measured"]
        seen = [a.scores[dim] for a in agents if dim in a.scores and a.source != "measured"]
        m = sum(measured) / len(measured) if measured else 0.6
        v = sum(seen) / len(seen) if seen else None
        # measurements can find defects but cannot verify taste: without a vision opinion a
        # dimension stays below "exceptional", the concept and relevance below "strong"
        value = (
            min(m, _MEASURED_CEILING.get(dim, 0.95))
            if v is None
            else min(m + _VISION_LIFT, (m + v) / 2)
        )
        value = max(0.0, min(1.0, value))
        out.append(DimensionScore(dim, value * weight, weight, m, v))
    return tuple(out)


def total_of(
    dims: Sequence[DimensionScore], issues: Sequence[MergedIssue], *, vision: bool
) -> tuple[int, bool]:
    """(total, capped): a CRITICAL defect caps the total below 65 whatever the rest scored."""
    total = round(sum(d.points for d in dims))
    capped = False
    if any(i.issue.severity is Severity.CRITICAL for i in issues) and total > CRITICAL_CAP:
        total, capped = CRITICAL_CAP, True
    if not vision and total > _UNVERIFIED_CEILING:
        total = _UNVERIFIED_CEILING
    return total, capped


# --- the orchestrator ---------------------------------------------------------------------------


def merge(agents: Sequence[AgentReview]) -> tuple[MergedIssue, ...]:
    """Same defect from several specialists -> one issue (worst severity, measured wording
    first); objective = measured, or reported by two or more specialists."""
    groups: dict[str, list[Issue]] = {}
    for agent in agents:
        for issue in agent.issues:
            groups.setdefault(issue.key, []).append(issue)
    out = []
    for items in groups.values():
        items.sort(key=lambda i: (i.evidence is not Evidence.MEASURED, -i.severity.rank))
        lead = items[0]
        worst = max(items, key=lambda i: i.severity.rank).severity
        reviewers = tuple(dict.fromkeys(i.reviewer for i in items))
        measured = any(i.evidence is Evidence.MEASURED for i in items)
        if not measured and worst is Severity.CRITICAL and len(reviewers) < 2:
            worst = Severity.HIGH  # one model's opinion alone never blocks the picture
        out.append(
            MergedIssue(
                issue=replace(lead, severity=worst),
                reviewers=reviewers,
                objective=measured or len(reviewers) >= 2,
            )
        )
    out.sort(key=lambda m: (-m.priority, m.issue.key))
    return tuple(out)


#: At most this many fixes per round, so every round's effect can be judged on its own.
MAX_FIXES_PER_ROUND: Final = 3


def plan(
    issues: Sequence[MergedIssue],
    dims: Sequence[DimensionScore],
    *,
    richness: float,
    clarity: float,
    tried: Iterable[PlannedFix] = (),
    focus: frozenset[Fix] | None = None,
) -> RefinementPlan:
    """The next round: the most important fixable issues, conflicts settled, the strong parts
    kept. ``tried`` fixes (made earlier without helping) are not repeated; ``focus`` limits
    the plan to some fixes (the owner's "Improve typography" etc.)."""
    done = {(t.fix, t.layer, t.location) for t in tried}
    conflicts: list[str] = []
    candidates = [m for m in issues if m.issue.fix is not None]
    if focus is not None:
        candidates = [m for m in candidates if m.issue.fix in focus]
    fixes = {m.issue.fix for m in candidates}

    # richness vs clarity: decide from what was measured, not from who shouted louder
    if fixes & ENRICHING and fixes & SIMPLIFYING:
        if clarity < richness:
            candidates = [m for m in candidates if m.issue.fix not in ENRICHING]
            conflicts.append(
                f"More richness vs less clutter: clarity ({clarity:.0%}) is the weaker side, "
                "so the picture is simplified first."
            )
        else:
            candidates = [m for m in candidates if m.issue.fix not in SIMPLIFYING]
            conflicts.append(
                f"More richness vs less clutter: richness ({richness:.0%}) is the weaker side, "
                "so meaningful detail is added first."
            )
    if Fix.MORE_PUNCH in fixes and Fix.CALMER in fixes:
        loud = next(m for m in candidates if m.issue.fix in (Fix.MORE_PUNCH, Fix.CALMER))
        kept = Fix.MORE_PUNCH if loud.issue.fix is Fix.MORE_PUNCH else Fix.CALMER
        drop = Fix.CALMER if kept is Fix.MORE_PUNCH else Fix.MORE_PUNCH
        candidates = [m for m in candidates if m.issue.fix is not drop]
        conflicts.append(f"More punch vs calmer: kept '{FIX_LABELS[kept]}' (more severe).")
    if Fix.ENLARGE_FACE in fixes and Fix.ENLARGE_HERO in fixes:
        face = next(m for m in candidates if m.issue.fix is Fix.ENLARGE_FACE)
        hero = next(m for m in candidates if m.issue.fix is Fix.ENLARGE_HERO)
        if face.issue.severity.rank != hero.issue.severity.rank:
            drop = Fix.ENLARGE_HERO if face.priority > hero.priority else Fix.ENLARGE_FACE
            candidates = [m for m in candidates if m.issue.fix is not drop]
            conflicts.append(
                "Face and object both want more room: the more severe one goes first, "
                "so one element leads."
            )

    chosen: list[PlannedFix] = []
    seen: set[tuple[Fix, str, str]] = set()
    # all critical fixes, then the rest by priority, up to the round's limit
    ordered = sorted(
        candidates, key=lambda m: (m.issue.severity is not Severity.CRITICAL, -m.priority)
    )
    for m in ordered:
        fix = m.issue.fix
        if fix is None:
            continue
        sig = (fix, m.issue.layer, m.issue.location if fix is Fix.FILL_EMPTY else "")
        if sig in seen or sig in done:
            continue
        if len(chosen) >= MAX_FIXES_PER_ROUND and m.issue.severity is not Severity.CRITICAL:
            break
        if m.issue.severity is Severity.LOW and chosen:
            continue  # low notes only when nothing bigger is left
        seen.add(sig)
        if fix is Fix.FILL_EMPTY and any(c.fix is Fix.FILL_EMPTY for c in chosen):
            continue  # one region per round: two would pull the same layer two ways
        chosen.append(PlannedFix(fix, sig[1], sig[2], m.issue.observation, m.issue.amount))

    keep = tuple(
        DIMENSION_LABELS[d.dimension] for d in dims if d.maximum and d.points / d.maximum >= 0.85
    )
    advice = tuple(
        f"{m.issue.reviewer.label}: {m.issue.recommendation}"
        for m in issues
        if (m.issue.fix is None or not m.objective) and m.issue.recommendation
    )[:8]
    return RefinementPlan(fixes=tuple(chosen), keep=keep, conflicts=tuple(conflicts), advice=advice)


@dataclass(frozen=True, slots=True, kw_only=True)
class GateRule:
    """When a picture counts as finished (or the loop stops)."""

    target: int = 85
    #: Iterations of review -> fix -> re-render (the owner brief's default is three).
    iterations: int = 3

    def passed(self, total: int, issues: Sequence[MergedIssue]) -> bool:
        blocking = any(
            i.issue.severity is Severity.CRITICAL
            or (i.issue.severity is Severity.HIGH and i.objective)
            for i in issues
        )
        return total >= self.target and not blocking
