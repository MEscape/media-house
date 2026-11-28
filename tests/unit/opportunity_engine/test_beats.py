"""Semantic beats: rank grammar, grounding, and the planner with a scripted model."""

import json
from typing import Any

from media_house.modules.content_intelligence.application.contracts import TaskProfile
from media_house.modules.opportunity_engine.application.beat_planner import (
    BeatRequest,
    SemanticBeatPlanner,
)
from media_house.modules.opportunity_engine.domain.beats import (
    Beat,
    Known,
    PartInfo,
    Word,
    ground,
    ranks,
    sentences,
)
from media_house.shared.concurrency import CancellationToken


def _said(text: str) -> list[Any]:
    return sentences([Word(w, i * 0.4, i * 0.4 + 0.3) for i, w in enumerate(text.split())])


def test_ranks_in_either_word_order() -> None:
    said = _said(
        "Platz 3 ist die Goldfinger. Die Golden Phoenix ist auf Platz zwei. "
        "Auf Rang eins landet Power Circus."
    )
    got = {
        (r.entity, r.rank) for r in ranks(said, ["Goldfinger", "Golden Phoenix", "Power Circus"])
    }
    assert got == {("Goldfinger", 3), ("Golden Phoenix", 2), ("Power Circus", 1)}


_PARTS = {"checklist": PartInfo("checklist", "side", ("items",))}


def test_a_grounded_proposal_is_placed_at_its_spoken_anchor() -> None:
    said = _said("Es gibt drei Dinge: Preis, Höhe und Brenndauer. Das ist wichtig.")
    beat = ground(
        {"part": "checklist", "sentence": 0, "anchor": "drei Dinge",
         "spec": {"items": ["Preis", "Höhe", "Brenndauer"]}},
        said, _PARTS, Known(),
    )  # fmt: skip
    assert isinstance(beat, Beat) and abs(beat.at - 0.9) < 1e-6


def test_invented_words_and_figures_are_refused() -> None:
    said = _said("Es gibt drei Dinge: Preis, Höhe und Brenndauer.")
    for spec in ({"items": ["Preis", "Gewicht"]}, {"items": ["Preis 19,99 €"]}):
        refused = ground(
            {"part": "checklist", "sentence": 0, "anchor": "drei Dinge", "spec": spec},
            said, _PARTS, Known(),
        )  # fmt: skip
        assert isinstance(refused, str)
    assert isinstance(
        ground({"part": "checklist", "sentence": 0, "anchor": "nie gesagt",
                "spec": {"items": ["Preis"]}}, said, _PARTS, Known()),
        str,
    )  # fmt: skip


class _Model:
    def __init__(self, answer: dict[str, Any]) -> None:
        self.answer = answer

    def unavailable(self, profile: TaskProfile = TaskProfile.FAST_STRUCTURED) -> str | None:
        return None

    def generate_for_task(self, *args: Any, **kwargs: Any) -> Any:
        text = json.dumps(self.answer)
        assert kwargs["validator"](text) is None

        class _Out:
            pass

        out = _Out()
        out.text = text  # type: ignore[attr-defined]
        return out


def test_the_planner_keeps_only_grounded_beats() -> None:
    said = _said("Es gibt drei Dinge: Preis, Höhe und Brenndauer.")
    model = _Model({"beats": [
        {"sentence": 0, "part": "checklist", "anchor": "drei Dinge",
         "spec": {"items": ["Preis", "Höhe", "Brenndauer"]}},
        {"sentence": 0, "part": "checklist", "anchor": "Preis", "spec": {"items": ["Rabatt"]}},
    ]})  # fmt: skip
    beats = SemanticBeatPlanner(model).plan(  # type: ignore[arg-type]
        BeatRequest(said, _PARTS, Known()), CancellationToken()
    )
    assert [b.spec["items"] for b in beats] == [["Preis", "Höhe", "Brenndauer"]]


def test_a_stat_without_a_figure_is_refused() -> None:
    said = _said("Die zwei zusammen sind fast ein Drittel des Budgets.")
    parts = {"stat": PartInfo("stat", "side", ("label", "value"))}
    refused = ground(
        {"part": "stat", "sentence": 0, "anchor": "fast ein Drittel",
         "spec": {"label": "Budget", "value": "fast ein Drittel"}},
        said, parts, Known(),
    )  # fmt: skip
    assert isinstance(refused, str) and "no figure" in refused


def test_a_stored_answer_is_reused_without_asking_the_model(tmp_path: Any) -> None:
    from media_house.modules.opportunity_engine.infrastructure.beat_cache import FileBeatCache

    said = _said("Es gibt drei Dinge: Preis, Höhe und Brenndauer.")
    answer = {"beats": [{"sentence": 0, "part": "checklist", "anchor": "drei Dinge",
                         "spec": {"items": ["Preis", "Höhe"]}}]}  # fmt: skip
    cache = FileBeatCache(tmp_path)
    first = SemanticBeatPlanner(_Model(answer), cache).plan(  # type: ignore[arg-type]
        BeatRequest(said, _PARTS, Known()), CancellationToken()
    )

    class _Broken(_Model):
        def generate_for_task(self, *args: Any, **kwargs: Any) -> Any:
            raise AssertionError("the model must not be asked again")

    second = SemanticBeatPlanner(_Broken(answer), cache).plan(  # type: ignore[arg-type]
        BeatRequest(said, _PARTS, Known()), CancellationToken()
    )
    assert [b.spec for b in first] == [b.spec for b in second] != []
