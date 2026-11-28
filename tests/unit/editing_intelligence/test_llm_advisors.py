"""Tests for LLM-backed CoverageAdvisor and ContinuityAdvisor with baseline fallback."""

from dataclasses import dataclass

from media_house.modules.content_intelligence.application.contracts import (
    ExecutionProvenance,
    RouteTier,
    TaskProfile,
    TextGenerationOutcome,
    TextValidationFn,
)
from media_house.modules.editing_intelligence.domain.facts import ShotChoice
from media_house.modules.editing_intelligence.domain.hooks import CoverageQuery, CutQuery
from media_house.modules.editing_intelligence.infrastructure.llm_advisors import (
    LlmContinuityAdvisor,
    LlmCoverageAdvisor,
)
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import ExternalSystemError


@dataclass
class _FakeTaskGen:
    reply: str = "{}"
    enabled: bool = True
    unavail: str | None = None
    error: Exception | None = None

    def identity(self, profile: TaskProfile = TaskProfile.REASONING_EDITORIAL) -> str:
        return "fake/model"

    def unavailable(self, profile: TaskProfile = TaskProfile.REASONING_EDITORIAL) -> str | None:
        return self.unavail

    def is_enabled(self, profile: TaskProfile = TaskProfile.FAST_STRUCTURED) -> bool:
        return self.enabled

    def generate_for_task(
        self,
        profile: TaskProfile,
        system: str,
        user: str,
        cancellation: CancellationToken,
        *,
        validator: TextValidationFn | None = None,
        **kwargs: object,
    ) -> TextGenerationOutcome:
        if self.error is not None:
            raise self.error
        return TextGenerationOutcome(
            text=self.reply,
            provenance=ExecutionProvenance(
                provider="openrouter",
                model="fake/model",
                route_tier=RouteTier.PAID,
                task_profile=profile,
                device="remote",
                prompt_tokens=10,
                completion_tokens=10,
                cost_usd=0.001,
            ),
        )


def test_coverage_advisor_reranks_only_known_shots_and_falls_back() -> None:
    baseline = (
        ShotChoice(asset_id="a1", shot_id="s1", grade="ok", rank=1),
        ShotChoice(asset_id="a1", shot_id="s2", grade="good", rank=2),
    )
    query = CoverageQuery(
        request_id="r1",
        section_id="sec1",
        purpose="illustrate",
        concept="battery cell",
        asset_id="a1",
        start=0.0,
        end=4.0,
        baseline=baseline,
    )
    gen = _FakeTaskGen(reply='{"ordered_shot_ids": ["s2", "invented_shot", "s1"]}')
    advisor = LlmCoverageAdvisor(gen)
    ranked = advisor.rank(query)
    assert ranked is not None
    assert [c.shot_id for c in ranked] == ["s2", "s1"]
    assert [c.rank for c in ranked] == [1, 2]

    disabled = LlmCoverageAdvisor(_FakeTaskGen(enabled=False))
    assert disabled.rank(query) is None

    errored = LlmCoverageAdvisor(_FakeTaskGen(error=ExternalSystemError("down")))
    assert errored.rank(query) is None


def test_continuity_advisor_validates_risk_bounds_and_falls_back() -> None:
    query = CutQuery(asset_id="a1", leaves_at=10.0, resumes_at=15.0)
    gen = _FakeTaskGen(reply='{"risk": 0.72, "reason": "Noticeable framing jump across pause."}')
    verdict = LlmContinuityAdvisor(gen).assess(query)
    assert verdict is not None
    assert verdict.risk == 0.72

    bad = LlmContinuityAdvisor(_FakeTaskGen(reply="not-json"))
    assert bad.assess(query) is None


def test_the_narrative_plan_becomes_a_priority_list() -> None:
    from media_house.modules.editing_intelligence.infrastructure.llm_advisors import _plan_steps

    steps = _plan_steps(
        {
            "hook": "t000",
            "payoff": "t105",
            "cta": None,
            "context": ["t001"],
            "highlights": ["s050-s052", "s020", "s050-s052"],
        }
    )
    assert [s.thought_id for s in steps] == [
        "t000",
        "t105",
        "t001",
        "s050-s052",
        "s020",
        "s050-s052",
    ]
    assert [s.role for s in steps][:3] == ["hook", "payoff", "context"]
