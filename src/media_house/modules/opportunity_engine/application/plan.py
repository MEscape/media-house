"""Use case: spoken truth (+ catalog, profile, rules, inventory) -> ``OpportunityPlan``."""

from dataclasses import dataclass
from decimal import Decimal

from media_house.modules.opportunity_engine.domain.compliance import ComplianceRules
from media_house.modules.opportunity_engine.domain.model import (
    AssetInventory,
    Catalog,
    FactIn,
    OpportunityPlan,
    Profile,
    Speech,
    SpeechDirection,
    SpeechNumber,
    SpeechScene,
    SpeechWord,
)
from media_house.modules.opportunity_engine.domain.plan import plan_opportunities
from media_house.modules.spoken_truth.application.contracts import SpokenTruth, parse_facts


@dataclass(frozen=True, slots=True)
class Inventory:
    assets: AssetInventory


@dataclass(frozen=True, slots=True)
class PlanOpportunitiesCommand:
    truth: SpokenTruth
    catalog: Catalog
    profile: Profile
    rules: ComplianceRules
    inventory: Inventory
    #: The script (it carries the fact table); ``None`` = no facts.
    script_text: str | None = None
    facts: tuple[FactIn, ...] = ()
    #: Acoustic emphasis per word id (0..1) from audio analysis, when available.
    emphasis: tuple[tuple[str, float], ...] = ()
    fps: float = 25.0
    sponsored: bool = True


def speech_from_truth(
    truth: SpokenTruth,
    emphasis: dict[str, float] | None = None,
    fps: float = 25.0,
) -> Speech:
    emph = emphasis or {}
    return Speech(
        words=tuple(
            SpeechWord(w.id, w.text, w.start, w.end, emph.get(w.id, 0.0)) for w in truth.words
        ),
        scenes=tuple(
            SpeechScene(s.scene_id, s.title, s.start, s.end, s.optional) for s in truth.scenes
        ),
        numbers=tuple(
            SpeechNumber(
                id=n.id,
                text=n.text,
                value=Decimal(n.value),
                unit=n.unit,
                word_ids=n.word_ids,
                start=n.start or 0.0,
                end=n.end or 0.0,
                status=n.status.value,
                fact=n.fact,
                scene_id=n.scene_id,
            )
            for n in truth.numbers
        ),
        directions=tuple(
            SpeechDirection(d.scene_id, d.text, d.after_word_id, d.time) for d in truth.directions
        ),
        fps=fps,
    )


class PlanOpportunitiesUseCase:
    def plan(self, cmd: PlanOpportunitiesCommand) -> OpportunityPlan:
        facts = list(cmd.facts)
        if cmd.script_text:
            facts += [
                FactIn(f.label, f.value, f.unit, f.entity, f.attribute)
                for f in parse_facts(cmd.script_text)
            ]
        speech = speech_from_truth(cmd.truth, dict(cmd.emphasis), cmd.fps)
        return plan_opportunities(
            speech,
            facts,
            cmd.catalog,
            cmd.profile,
            cmd.rules,
            cmd.inventory.assets,
            sponsored=cmd.sponsored,
        )
