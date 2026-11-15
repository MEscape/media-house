"""Use case: edit-timeline words (and the script) -> graphic, footage and edit suggestions.

This is what a pipeline calls. It builds the spoken truth, plans the opportunities of the whole
timeline and maps the chosen items to orders. The catalog, profile, rules and inventory are data
the module is built with (``PlanningData``).
"""

from collections.abc import Sequence
from dataclasses import dataclass

from media_house.modules.opportunity_engine.application.plan import (
    Inventory,
    PlanOpportunitiesCommand,
    PlanOpportunitiesUseCase,
    speech_from_truth,
)
from media_house.modules.opportunity_engine.application.suggestions import Suggestions, suggest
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
from media_house.modules.spoken_truth.application.contracts import (
    BuildSpokenTruthCommand,
    SpokenTruthBuilder,
    WordIn,
    parse_facts,
)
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
    def __init__(self, builder: SpokenTruthBuilder, data: PlanningData) -> None:
        self._builder = builder
        self._data = data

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
                profile=self._data.profile,
                rules=self._data.rules,
                inventory=Inventory(self._data.inventory),
                script_text=cmd.script_text,
                fps=cmd.fps,
                sponsored=cmd.sponsored,
            )
        )
        speech = speech_from_truth(truth, fps=cmd.fps)
        scenes, sounds = compose_scenes(plan, speech, cmd)
        return SuggestResult(plan, suggest(plan, speech), scenes, sounds)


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
