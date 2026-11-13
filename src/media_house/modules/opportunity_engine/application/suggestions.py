"""Hand-off: chosen items as orders the other modules understand.

Graphics for kinds the motion graphics engine already has become ``GraphicSuggestion`` (kind,
variant, slots, the moment the fact is spoken); footage and edit moves become ``FootageSuggestion``
and ``EditSuggestion``. Components that do not exist yet stay in the plan's gaps. Slots only carry
text that was spoken or comes from the ledger; nothing is invented.
"""

from dataclasses import dataclass, field
from decimal import Decimal

from media_house.modules.opportunity_engine.domain.model import (
    Chosen,
    Layer,
    OpportunityPlan,
    Speech,
    SpeechNumber,
)


@dataclass(frozen=True, slots=True)
class GraphicSuggestion:
    kind: str
    variant: str
    at: float
    slots: dict[str, str] = field(default_factory=dict)
    duration: float = 0.0
    request_id: str = ""
    scene_id: str | None = None
    reason: str = ""


@dataclass(frozen=True, slots=True)
class FootageSuggestion:
    component: str
    at: float
    duration: float
    anchor_word_id: str
    tag: str = ""
    scene_id: str | None = None


@dataclass(frozen=True, slots=True)
class EditSuggestion:
    component: str
    at: float
    anchor_word_id: str
    scene_id: str | None = None


@dataclass(frozen=True, slots=True)
class Suggestions:
    graphics: tuple[GraphicSuggestion, ...]
    footage: tuple[FootageSuggestion, ...]
    edits: tuple[EditSuggestion, ...]


def _date(value: Decimal) -> str:
    day = int(value)
    month = round((value - day) * 100)
    return f"{day:02d}.{month:02d}."


def suggest(plan: OpportunityPlan, speech: Speech) -> Suggestions:
    words = {w.id: w for w in speech.words}
    nums = {n.id: n for n in speech.numbers}
    graphics: list[GraphicSuggestion] = []
    footage: list[FootageSuggestion] = []
    edits: list[EditSuggestion] = []
    for c in plan.chosen:
        r = c.realisation
        params = dict(r.params)
        at = c.start
        word = words.get(c.anchor_word_id)
        if r.layer in (Layer.FOOTAGE,):
            tag = "Symbolbild" if r.with_component == "cre_strategic_broll_insertion" else ""
            footage.append(
                FootageSuggestion(
                    r.component, at, c.end - c.start, c.anchor_word_id, tag, c.scene_id
                )
            )
            continue
        if r.layer is Layer.EDIT:
            edits.append(EditSuggestion(r.component, at, c.anchor_word_id, c.scene_id))
            continue
        g = _graphic(c, params, word.text if word else "", nums)
        if g is not None:
            graphics.append(g)
    return Suggestions(tuple(graphics), tuple(footage), tuple(edits))


def _graphic(
    c: Chosen, params: dict[str, str], word: str, nums: dict[str, SpeechNumber]
) -> GraphicSuggestion | None:
    comp = c.realisation.component

    def make(kind: str, variant: str, slots: dict[str, str]) -> GraphicSuggestion:
        return GraphicSuggestion(
            kind=kind,
            variant=variant,
            at=c.start,
            slots=slots,
            duration=round(c.end - c.start, 3),
            request_id=c.opportunity_id,
            scene_id=c.scene_id,
            reason=c.rationale,
        )

    if comp == "tx_cart_checkout" and "running_total" in params:
        return make("chart", "counter", {"title": "Warenkorb", "value": params["running_total"]})
    if comp == "tx_rank_chapter_card" and params.get("block", "").isdigit():
        return make("rank_card", "outline", {"rank": params["block"]})
    if comp in ("cam_url_cta_card", "ui_address_bar_url") and "." in word and "/" in word:
        return make("url_card", "dark", {"url": word.strip(".,;")})
    if comp in ("map_countdown_calendar_flip", "tx_progress_step_counter"):
        n = nums.get(params.get("number_ids", "").split(",")[0])
        if n is not None and n.unit == "date":
            return make("deadline_chip", "accent", {"date": _date(n.value)})
    return None
