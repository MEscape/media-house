"""Dramaturgy from the fact table, and structured retries through a task router."""

import json
from dataclasses import dataclass

from media_house.modules.content_intelligence.application.contracts import TaskProfile
from media_house.modules.production_project.application.structured import generate_structured
from media_house.modules.production_project.domain.brief import Fact
from media_house.modules.production_project.domain.dramaturgy import (
    plan_dramaturgy,
    render_dramaturgy,
)
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import Err, ExternalSystemError, Ok


def _fact(key: str, value: str, subject: str, kind: str = "spec") -> Fact:
    return Fact(key, key, value, "", None, kind=kind, subject=subject)


FACTS = (
    _fact("product_a", "Alpha", "a", "product"),
    _fact("shots_a", "100 Schuss", "a"),
    _fact("kaliber_a", "15 mm", "a"),
    _fact("assessment_a", 'Neu laut Forum; Karton druckt "80m" statt Sekunden.', "a"),
    _fact("product_b", "Beta", "b", "product"),
    _fact("shots_b", "80 Schuss", "b"),
    _fact("duration_b", "40 s", "b"),
    _fact("assessment_b", "Sehr wahrscheinlich die Prisma von 2015, Daten identisch.", "b"),
    _fact("product_c", "Gamma", "c", "product"),
    _fact("assessment_c", "Wieder im Sortiment.", "c"),
    _fact("product_d", "Delta", "d", "product"),
)


def test_tension_picks_the_contradicting_products_and_splits_scenes() -> None:
    plan = plan_dramaturgy(FACTS)
    # Alpha and Beta both carry two contradiction signals; a tie keeps the brief's order.
    assert [t.product for t in plan.tensions] == ["Alpha", "Beta"]
    assert all(t.strength >= 2 for t in plan.tensions)
    assert plan.full_scenes == ("Alpha", "Beta")
    assert plan.fast_forward == ("Gamma", "Delta")
    assert plan.gaps == ("Gamma", "Delta")


def test_rendered_plan_quotes_the_brief_and_invents_nothing() -> None:
    text = render_dramaturgy(plan_dramaturgy(FACTS))
    assert "AUFHÄNGER" in text and "statt Sekunden" in text
    assert "AUFLÖSUNG" in text and "Prisma von 2015" in text
    assert "SCHNELLDURCHLAUF" in text and "Gamma, Delta" in text


def test_no_material_gives_no_block() -> None:
    assert render_dramaturgy(plan_dramaturgy(())) == ""


@dataclass
class _Reply:
    text: str


class _Router:
    """Like the real router: every answer must pass the validator, else it raises."""

    def __init__(self, answers: list[str]) -> None:
        self._answers = answers
        self.prompts: list[str] = []
        self.profiles: list[TaskProfile] = []

    def identity(self) -> str:
        return "router"

    def unavailable(self) -> str | None:
        return None

    def generate(self, system: str, user: str, cancellation: CancellationToken) -> str:
        raise AssertionError("the task path must be used for every attempt")

    def generate_for_task(
        self,
        profile: TaskProfile,
        system: str,
        user: str,
        cancellation: CancellationToken,
        *,
        validator: object = None,
    ) -> _Reply:
        self.prompts.append(user)
        self.profiles.append(profile)
        text = self._answers.pop(0)
        problem = validator(text) if callable(validator) else None
        if problem is not None:
            raise ExternalSystemError("all routes failed", user_message="Keine Route lieferte.")
        return _Reply(text)


@dataclass(frozen=True, slots=True)
class _Schema:
    word: str


def test_router_retry_tells_the_model_the_exact_problem_and_keeps_the_profile() -> None:
    router = _Router([json.dumps({"word": "falsch"}), json.dumps({"word": "richtig"})])

    def check(value: _Schema) -> str:
        return "" if value.word == "richtig" else "Das Wort muss richtig heißen."

    result = generate_structured(
        router,
        "system",
        "user",
        _Schema,
        CancellationToken(),
        validate=check,
        profile=TaskProfile.CREATIVE_LONGFORM,
    )
    assert isinstance(result, Ok) and result.value.word == "richtig"
    assert len(router.prompts) == 2
    assert "Das Wort muss richtig heißen." in router.prompts[1]
    assert router.profiles == [TaskProfile.CREATIVE_LONGFORM] * 2


def test_router_gives_up_with_the_last_problem_after_the_attempts() -> None:
    router = _Router([json.dumps({"word": "x"})] * 3)
    result = generate_structured(
        router,
        "s",
        "u",
        _Schema,
        CancellationToken(),
        validate=lambda v: "nie gut",
    )
    assert isinstance(result, Err) and "nie gut" in result.error.reason
