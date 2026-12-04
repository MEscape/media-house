"""Use case: edit-timeline words (and the script) -> graphic, footage and edit suggestions.

This is what a pipeline calls. It builds the spoken truth, plans the opportunities of the whole
timeline and maps the chosen items to orders. The catalog, profile, rules and inventory are data
the module is built with (``PlanningData``).
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace

from media_house.modules.opportunity_engine.application.beat_planner import (
    BeatRequest,
    SemanticBeatPlanner,
)
from media_house.modules.opportunity_engine.application.plan import (
    Inventory,
    PlanOpportunitiesCommand,
    PlanOpportunitiesUseCase,
    speech_from_truth,
)
from media_house.modules.opportunity_engine.application.suggestions import Suggestions, suggest
from media_house.modules.opportunity_engine.domain.beats import (
    Json,
    Known,
    PartInfo,
    Sentence,
    Word,
    fold,
    numbers_in,
    ranks,
    sentences,
)
from media_house.modules.opportunity_engine.domain.brief_tables import parse_brief_tables
from media_house.modules.opportunity_engine.domain.compliance import ComplianceRules
from media_house.modules.opportunity_engine.domain.model import (
    AssetInventory,
    Catalog,
    FactIn,
    OpportunityPlan,
    Profile,
    Speech,
)
from media_house.modules.opportunity_engine.domain.scenes import (
    ComposeInput,
    SceneComposer,
    SceneCue,
)
from media_house.modules.opportunity_engine.domain.stills import StillIn, still_cues
from media_house.modules.spoken_truth.application.contracts import (
    BuildSpokenTruthCommand,
    Fact,
    SpokenTruthBuilder,
    WordIn,
    parse_facts,
)
from media_house.shared.concurrency import CancellationToken
from media_house.shared.logging import get_logger

_log = get_logger(__name__)


@dataclass(frozen=True, slots=True)
class TimedWord:
    text: str
    start: float
    end: float


@dataclass(frozen=True, slots=True)
class PlanningData:
    catalog: Catalog
    profile: Profile
    rules: ComplianceRules
    inventory: AssetInventory
    #: Further profiles by name (``SuggestCommand.profile``), e.g. ``shorts_dense``.
    profiles: Mapping[str, Profile] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class SuggestCommand:
    """The words in timeline time, the owner's whole script (facts table and scenes), the brief."""

    source_id: str
    words: Sequence[TimedWord]
    script_text: str | None = None
    sponsored: bool = True
    fps: float = 25.0
    #: Products with a supplied picture (their names as the brief writes them).
    pictures: tuple[str, ...] = ()
    #: Timeline windows where the edit shows footage over the speaker (start, end).
    footage: tuple[tuple[float, float], ...] = ()
    #: Let the semantic beat planner fill what the composer leaves (a model call per chunk).
    beats: bool = False
    #: Supplied stills with their printed text (shown when talked about, zoomed on the subject).
    stills: tuple[StillIn, ...] = ()
    #: Planning profile by name ("" = the default); a portrait Short asks for ``shorts_dense``.
    profile: str = ""


@dataclass(frozen=True, slots=True)
class SuggestResult:
    plan: OpportunityPlan
    suggestions: Suggestions
    #: The plan realised as data-filled scene parts on the timeline (``scenes``).
    scenes: tuple[SceneCue, ...] = ()
    #: Sounds the script's stage directions ask for: (timeline seconds, library category).
    sounds: tuple[tuple[float, str], ...] = ()
    #: Optional AI advisory notes (empty when disabled/offline).
    ai_notes: tuple[str, ...] = ()


class SuggestFromWords:
    def __init__(
        self,
        builder: SpokenTruthBuilder,
        data: PlanningData,
        beats: SemanticBeatPlanner | None = None,
        parts: Mapping[str, PartInfo] | None = None,
    ) -> None:
        self._builder = builder
        self._data = data
        self._beats = beats
        self._parts = parts or {}

    def suggest(self, cmd: SuggestCommand) -> SuggestResult:
        truth = self._builder.build(
            BuildSpokenTruthCommand(
                cmd.source_id,
                tuple(WordIn(w.text, w.start, w.end) for w in cmd.words),
                script_text=cmd.script_text,
            )
        )
        plan = PlanOpportunitiesUseCase().plan(
            PlanOpportunitiesCommand(
                truth=truth,
                catalog=self._data.catalog,
                profile=self._data.profiles.get(cmd.profile, self._data.profile),
                rules=self._data.rules,
                inventory=Inventory(self._data.inventory),
                script_text=cmd.script_text,
                fps=cmd.fps,
                sponsored=cmd.sponsored,
            )
        )
        speech = speech_from_truth(truth, fps=cmd.fps)
        scenes, sounds = compose_scenes(plan, speech, cmd)
        scale = self._data.profiles.get(cmd.profile, self._data.profile).hold_scale
        if scale != 1.0:  # a Short plays its parts shorter (not the closing vote: it ends the take)
            scenes = tuple(
                c
                if c.component == "cta_vote"
                else replace(c, duration=round(c.duration * scale, 3))
                for c in scenes
            )
        if cmd.beats and cmd.script_text is not None:
            profile = self._data.profiles.get(cmd.profile, self._data.profile)
            scenes = (*scenes, *self._semantic(cmd, scenes, profile))
        shaped = self._data.profiles.get(cmd.profile, self._data.profile)
        scenes = tuple(
            c
            for c in scenes
            if c.component not in shaped.scene_blocked
            and (not shaped.scene_allowed or c.component in shaped.scene_allowed)
        )
        return SuggestResult(plan, suggest(plan, speech), scenes, sounds)

    def _semantic(
        self, cmd: SuggestCommand, scenes: Sequence[SceneCue], profile: Profile
    ) -> list[SceneCue]:
        """Rank cues the composer missed, then the beat planner's grounded parts, both only where
        the composer left room."""
        said = sentences([Word(w.text, w.start, w.end) for w in cmd.words])
        facts = parse_facts(cmd.script_text or "")
        entities = tuple(dict.fromkeys([*cmd.pictures, *(f.entity for f in facts if f.entity)]))
        tables = parse_brief_tables(cmd.script_text or "", set(entities))
        known = Known(
            names=entities,
            texts=tuple(t for _, t in tables.titles),
            numbers=frozenset(numbers_in(" ".join(str(f.value) for f in facts))),
        )
        found: list[SceneCue] = []
        for sc in still_cues(said, cmd.stills, entities, script=cmd.script_text or ""):
            spec: dict[str, Json] = {
                "regions": [
                    {"x": r.x, "y": r.y, "w": r.w, "h": r.h, "label": r.label} for r in sc.regions
                ],
                "credit": sc.credit,
                "beats": list(sc.beats),
                "chip": sc.chip,
            }
            hold = profile.still_full_s if sc.full else profile.still_side_s
            found.append(SceneCue("photo_focus", sc.at + 0.1, hold, spec, 0.78, sc.reason,
                                  products=(sc.key,), side="left",
                                  stage_hint="full" if sc.full else "side"))  # fmt: skip
        found += _comparisons(said, cmd.pictures, facts)
        mentions = ranks(said, entities)
        total = max((m.rank for m in mentions), default=0)
        for m in mentions:
            found.append(SceneCue("rank", m.word.start + 0.1, 2.6,
                                  {"index": m.rank, "total": total, "name": m.entity},
                                  0.8, "rank stated in speech (either word order)",
                                  products=(), side="right"))  # fmt: skip
        if self._beats is not None and self._parts:
            request = BeatRequest(
                said, self._parts, known, source_id=cmd.source_id, dense=profile.dense_beats
            )
            for b in self._beats.plan(request, CancellationToken()):
                found.append(SceneCue(b.part, b.at, b.duration, dict(b.spec), 0.66,
                                      f"semantic: {b.reason}", products=b.products,
                                      side="right", stage_hint=b.stage))  # fmt: skip
        return _room(
            scenes, found, profile.scene_clear_s, profile.scene_full_apart_s,
            profile.scene_overlap_ok_s,
        )


def _blocker(
    c: SceneCue,
    taken: Sequence[SceneCue],
    clear: float,
    full_apart: float,
    overlap_ok: float,
) -> SceneCue | None:
    """The kept cue that leaves no room for ``c`` (``None``: it fits)."""
    found = next(
        (
            t
            for t in taken
            if abs(c.at - t.at) < clear
            or (
                min(c.end, t.end) - max(c.at, t.at) > overlap_ok
                and (t.lane == c.lane or "full" in (t.lane, c.lane))
            )
        ),
        None,
    )
    if found is None and c.stage == "full":
        found = next(
            (t for t in taken if t.stage == "full" and abs(t.at - c.at) < full_apart), None
        )
    return found


#: A full-screen cue that only just collides with an earlier one waits for it, at most (s).
_MAX_WAIT = 1.6


def _after(c: SceneCue, blocker: SceneCue) -> SceneCue:
    """``c`` moved to start when ``blocker`` ends (its marker beats move with it)."""
    delta = blocker.end - c.at + 0.05
    spec = dict(c.spec)
    beats = spec.get("beats")
    if isinstance(beats, list):
        spec["beats"] = [max(0.4, float(b) - delta) for b in beats if isinstance(b, int | float)]
    return replace(c, at=round(c.at + delta, 3), spec=spec)


def _room(
    scenes: Sequence[SceneCue],
    extra: Sequence[SceneCue],
    clear: float,
    full_apart: float,
    overlap_ok: float = 0.0,
) -> list[SceneCue]:
    """The extra cues that fit: each keeps ``clear`` s from any kept cue, a full-screen one
    ``full_apart`` s from the previous full-screen scene. A full-screen cue that only just
    collides with an earlier cue waits for it instead of being dropped."""
    kept: list[SceneCue] = []
    taken = list(scenes)
    for c in sorted(extra, key=lambda c: c.at):
        crowded = _blocker(c, taken, clear, full_apart, overlap_ok)
        if crowded is not None and c.stage == "full" and 0 < crowded.end - c.at <= _MAX_WAIT:
            later = _after(c, crowded)
            if _blocker(later, taken, clear, full_apart, overlap_ok) is None:
                c, crowded = later, None
        if crowded is not None:
            _log.info(
                "Scene left out",
                part=c.component,
                at=round(c.at, 2),
                lane=c.lane,
                blocked_by=f"{crowded.component}@{crowded.at:.1f}/{crowded.lane}",
            )
            continue
        kept.append(c)
        taken.append(c)
    return kept


#: Words that put two things side by side.
_VERSUS_CUES = (
    "gegen", "vs", "versus", "statt", "vergleich", "daneben", "gleiche", "gleichen", "aehnlich",
    "wortgleich", "umbenannt", "lief als", "vorbild", "vorgaenger",
)  # fmt: skip


def _comparisons(
    said: Sequence[Sentence], pictures: Sequence[str], facts: Sequence[Fact]
) -> list[SceneCue]:
    """Two pictured products named together with a comparison cue: a full-screen versus with
    both pictures and the facts both have (verified numbers from the script's table only)."""
    out: list[SceneCue] = []
    used: set[frozenset[str]] = set()
    names = [n for n in pictures if len(fold(n)) > 3]
    by: dict[str, dict[str, Fact]] = {}
    for f in facts:
        if f.entity:
            by.setdefault(f.entity, {})[f.attribute] = f
    for i, s in enumerate(said):
        window = " ".join(x.text for x in said[i : i + 2])
        text = f" {fold(window)} "
        if not any(f" {c} " in text for c in _VERSUS_CUES):
            continue
        here = [n for n in names if f" {fold(n)} " in text]
        if len(here) < 2:
            continue
        a, b = here[0], here[1]
        if frozenset((a, b)) in used:
            continue
        used.add(frozenset((a, b)))
        shared = [k for k in by.get(a, {}) if k in by.get(b, {})][:4]
        rows: list[Json] = [
            {"label": k, "left": _fmt(by[a][k]), "right": _fmt(by[b][k])} for k in shared
        ]
        first = next(w for w in s.words if fold(w.text) in fold(a) or fold(w.text) in fold(b))
        out.append(SceneCue("versus", first.start + 0.1, 5.0,
                            {"left": {"name": a}, "right": {"name": b}, "rows": rows},
                            0.85, f"{a} and {b} compared in speech", products=(a, b),
                            stage_hint="full"))  # fmt: skip
    return out


def _fmt(f: Fact) -> str:
    v = format(f.value.normalize(), "f").replace(".", ",")
    unit = {"shots": "Schuss", "EUR": "€"}.get(f.unit, f.unit)
    return f"{v} {unit}".strip()


def compose_scenes(
    plan: OpportunityPlan, speech: Speech, cmd: SuggestCommand
) -> tuple[tuple[SceneCue, ...], tuple[tuple[float, str], ...]]:
    """The chosen opportunities as scene parts, filled from the verified facts of the script."""
    if not cmd.script_text:
        return (), ()
    facts = tuple(
        FactIn(f.label, f.value, f.unit, f.entity, f.attribute)
        for f in parse_facts(cmd.script_text)
    )
    tables = parse_brief_tables(cmd.script_text, {f.entity for f in facts if f.entity})
    composer = SceneComposer(
        ComposeInput(
            speech=speech,
            facts=facts,
            chosen=plan.chosen,
            pictures=frozenset(cmd.pictures),
            labels=tables.labels,
            winners=tables.winners,
            titles=tables.titles,
            urls=tables.urls,
            amounts=tables.amounts,
            footage=cmd.footage,
            codes=tables.codes,
        )
    )
    cues = composer.compose()
    for note in composer.notes:
        _log.info("Scene composer note", note=note)
    for c in cues:
        _log.info(
            "Scene composed",
            part=c.component,
            at=round(c.at, 2),
            duration=round(c.duration, 2),
            scene=c.scene_id or "",
            lane=c.lane,
            reason=c.reason,
        )
    return cues, composer.sound_cues()
