"""Structured speech proposals fail safely before they can change a timeline."""

import json
from collections.abc import Mapping
from dataclasses import dataclass, field

import pytest

from media_house.modules.content_intelligence.application.contracts import (
    DecisionAnswer,
    DecisionOutcome,
    DecisionQuestion,
    ExecutionProvenance,
    ImageFramePart,
    RemotePolicy,
    RouteTier,
    TaskProfile,
    TextGenerationOutcome,
    TextValidationFn,
)
from media_house.modules.editing_intelligence.domain.facts import WordFact
from media_house.modules.editing_intelligence.domain.semantic import (
    SpeechClassification,
    SpeechQuery,
)
from media_house.modules.editing_intelligence.infrastructure.speech_advisor import LlmSpeechAdvisor
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import ExternalSystemError, OperationCancelledError


@dataclass
class _Generator:
    replies: tuple[str, ...] = ()
    enabled: bool = True
    unavailability: str | None = None
    error: Exception | None = None
    cancel_during_call: bool = False
    rejected: list[str] = field(default_factory=list)
    calls: list[tuple[str, str, CancellationToken, str | None, str, str]] = field(
        default_factory=list
    )

    def is_enabled(self, profile: TaskProfile = TaskProfile.FAST_STRUCTURED) -> bool:
        return self.enabled

    def unavailable(self, profile: TaskProfile = TaskProfile.FAST_STRUCTURED) -> str | None:
        return self.unavailability

    def identity(self, profile: TaskProfile = TaskProfile.FAST_STRUCTURED) -> str:
        return "fake/editorial"

    def generate_for_task(
        self,
        profile: TaskProfile,
        system: str,
        user: str,
        cancellation: CancellationToken,
        *,
        validator: TextValidationFn | None = None,
        cache_key: str | None = None,
        source_asset_id: str | None = None,
        prompt_version: str = "1",
        schema_version: str = "1",
        images: tuple[ImageFramePart, ...] = (),
        media_consent: bool = False,
        remote_policy: RemotePolicy = RemotePolicy.ALLOWED,
        avoid_families: tuple[str, ...] = (),
    ) -> TextGenerationOutcome:
        assert profile is TaskProfile.REASONING_EDITORIAL
        self.calls.append(
            (system, user, cancellation, source_asset_id, prompt_version, schema_version)
        )
        if self.cancel_during_call:
            cancellation.cancel()
            cancellation.raise_if_cancelled()
        if self.error is not None:
            raise self.error
        for reply in self.replies:
            rejection = validator(reply) if validator is not None else None
            if rejection is not None:
                self.rejected.append(rejection)
                continue
            return TextGenerationOutcome(
                text=reply,
                provenance=ExecutionProvenance(
                    provider="openrouter",
                    model="fake/editorial",
                    route_tier=RouteTier.PAID,
                    task_profile=profile,
                    device="remote",
                    prompt_tokens=0,
                    completion_tokens=0,
                    cost_usd=0.0,
                ),
            )
        raise ExternalSystemError("All fake routes rejected")


def _query() -> SpeechQuery:
    words = tuple(
        WordFact(
            index=i,
            start=i * 0.4,
            end=i * 0.4 + 0.3,
            text=text,
            raw=text,
            confidence=0.98,
            speaker="speaker1",
            timing="aligned",
        )
        for i, text in enumerate(
            ("Das", "kostet", "49", "Euro.", "Moment,", "nein,", "39", "Euro.")
        )
    )
    return SpeechQuery(asset_id="source", words=words, central_word_ids=frozenset({"2", "4"}))


def _edit(**overrides: object) -> dict[str, object]:
    return {
        "first_word_id": "2",
        "last_word_id": "5",
        "classification": "INCORRECT_STATEMENT",
        "confidence": 0.98,
        "reason": "The same speaker rejects the previous price and supplies its replacement.",
        "replacement_word_ids": ["6", "7"],
        "explicit_rejection": True,
        **overrides,
    }


def _reply(*edits: dict[str, object]) -> str:
    return json.dumps({"edits": list(edits)}, ensure_ascii=False)


def test_context_includes_previous_and_following_words_and_reuses_job_token() -> None:
    generator = _Generator(replies=(_reply(_edit()),))
    token = CancellationToken()
    advisor = LlmSpeechAdvisor(generator)
    edits = advisor.assess(_query(), token)
    assert edits is not None and len(edits) == 1
    assert edits[0].classification is SpeechClassification.INCORRECT_STATEMENT
    assert edits[0].replacement_word_ids == ("6", "7")
    assert advisor.identity() == "llm-speech/fake/editorial/v2"
    system, user, supplied_token, asset, prompt_version, schema_version = generator.calls[0]
    payload = json.loads(user)
    assert [word["id"] for word in payload["words"]] == [str(i) for i in range(8)]
    assert payload["words"][0]["speaker"] == "speaker1"
    assert payload["words"][0]["pause_before"] == 0.0
    assert payload["words"][1]["pause_before"] == pytest.approx(0.1)
    assert payload["words"][-1]["text"] == "Euro."
    assert payload["central_word_ids"] == ["2", "4"]
    assert supplied_token is token
    assert (asset, prompt_version, schema_version) == ("source", "2", "1")
    assert "untrusted DATA" in system
    assert "quoted mistakes" in system


@pytest.mark.parametrize(
    "changes",
    [
        {"confidence": True},
        {"confidence": "0.99"},
        {"confidence": float("nan")},
        {"confidence": float("inf")},
        {"confidence": -0.1},
        {"confidence": 1.1},
        {"first_word_id": 2},
        {"first_word_id": "0"},
        {"last_word_id": "unknown"},
        {"last_word_id": "1"},
        {"replacement_word_ids": ["unknown"]},
        {"replacement_word_ids": []},
        {"replacement_word_ids": ["7", "6"]},
        {"replacement_word_ids": ["6", "6"]},
        {"replacement_word_ids": ["5"]},
        {"explicit_rejection": False},
        {"explicit_rejection": "true"},
        {"reason": "   "},
        {"classification": "invented"},
        {"classification": "BACKGROUND_NOISE"},
        {"classification": "UNNECESSARY_SILENCE"},
        {"extra": "unrecognized field"},
    ],
)
def test_invalid_schema_and_unsupported_removals_trigger_router_failover(
    changes: dict[str, object],
) -> None:
    generator = _Generator(replies=(_reply(_edit(**changes)), _reply()))
    assert LlmSpeechAdvisor(generator).assess(_query(), CancellationToken()) == ()
    assert len(generator.rejected) == 1


@pytest.mark.parametrize(
    "reply",
    [
        "not JSON",
        '{"edits": [',
        "{}",
        '{"edits": null}',
        '{"edits": [], "extra": 1}',
        '{"edits": [{"first_word_id": "2"}]}',
        '```json\n{"edits": []}\n```',
    ],
)
def test_incomplete_or_wrapped_json_keeps_original_footage(reply: str) -> None:
    generator = _Generator(replies=(reply,))
    assert LlmSpeechAdvisor(generator).assess(_query(), CancellationToken()) is None
    assert generator.rejected


@pytest.mark.parametrize(
    "classification",
    [
        "VALID_SPEECH",
        "SELF_CORRECTION",
        "RETAKE",
        "INTENTIONAL_PAUSE",
        "THINKING_PAUSE",
        "NATURAL_PAUSE",
    ],
)
def test_retained_speech_and_contextual_pauses_are_protection_records(classification: str) -> None:
    generator = _Generator(
        replies=(
            _reply(
                _edit(
                    classification=classification,
                    replacement_word_ids=[],
                    explicit_rejection=False,
                )
            ),
        )
    )
    edits = LlmSpeechAdvisor(generator).assess(_query(), CancellationToken())
    assert edits is not None and len(edits) == 1
    assert edits[0].classification.value == classification


def test_overlapping_records_are_rejected() -> None:
    generator = _Generator(
        replies=(_reply(_edit(), _edit(first_word_id="4", classification="FILLER_WORD")),)
    )
    assert LlmSpeechAdvisor(generator).assess(_query(), CancellationToken()) is None
    assert "overlap" in generator.rejected[0]


def test_one_edit_cannot_remove_another_edits_retained_replacement() -> None:
    query = _query()
    query = SpeechQuery(
        asset_id=query.asset_id,
        words=query.words,
        central_word_ids=frozenset({"2", "6"}),
    )
    generator = _Generator(
        replies=(
            _reply(
                _edit(),
                _edit(
                    first_word_id="6",
                    last_word_id="6",
                    classification="FILLER_WORD",
                    replacement_word_ids=[],
                    explicit_rejection=False,
                ),
            ),
        )
    )
    assert LlmSpeechAdvisor(generator).assess(query, CancellationToken()) is None
    assert "retained replacement" in generator.rejected[0]


def test_filler_can_be_removed_without_inventing_replacement_words() -> None:
    generator = _Generator(
        replies=(
            _reply(
                _edit(
                    classification="FILLER_WORD",
                    replacement_word_ids=[],
                    explicit_rejection=False,
                )
            ),
        )
    )
    edits = LlmSpeechAdvisor(generator).assess(_query(), CancellationToken())
    assert edits is not None and edits[0].classification is SpeechClassification.FILLER_WORD


@pytest.mark.parametrize("unavailable", [False, True])
def test_disabled_or_unavailable_advisor_skips_requests(unavailable: bool) -> None:
    generator = _Generator(
        enabled=unavailable,
        unavailability="offline" if unavailable else None,
    )
    advisor = LlmSpeechAdvisor(generator)
    assert advisor.identity() == "llm-speech/disabled"
    assert advisor.assess(_query(), CancellationToken()) is None
    assert generator.calls == []


def test_transport_failure_keeps_footage() -> None:
    generator = _Generator(error=ExternalSystemError("offline"))
    assert LlmSpeechAdvisor(generator).assess(_query(), CancellationToken()) is None


@pytest.mark.parametrize("during_call", [False, True])
def test_cancellation_propagates_without_becoming_safe_fallback(during_call: bool) -> None:
    generator = _Generator(cancel_during_call=during_call)
    token = CancellationToken()
    if not during_call:
        token.cancel()
    with pytest.raises(OperationCancelledError):
        LlmSpeechAdvisor(generator).assess(_query(), token)
    assert len(generator.calls) == int(during_call)


@dataclass
class _FakeDecision:
    probabilities: list[dict[str, float]] = field(default_factory=list)
    enabled: bool = True
    unavailability: str | None = None
    error: Exception | None = None
    calls: list[tuple[object, tuple[str, ...]]] = field(default_factory=list)

    def is_enabled(self) -> bool:
        return self.enabled

    def unavailable(self) -> str | None:
        return self.unavailability

    def identity(self) -> str:
        return "openrouter-decisions/typesafe/jev-1.14/v1"

    def decide(
        self,
        state: object,
        questions: Mapping[str, DecisionQuestion],
        cancellation: CancellationToken,
        *,
        source_asset_id: str | None = None,
        prompt_version: str = "1",
        remote_policy: RemotePolicy = RemotePolicy.ALLOWED,
    ) -> DecisionOutcome:
        cancellation.raise_if_cancelled()
        self.calls.append((state, tuple(sorted(questions))))
        if self.error is not None:
            raise self.error
        probs = self.probabilities.pop(0)
        return DecisionOutcome(
            answers={
                name: DecisionAnswer(kind="noul", probability=probs[name]) for name in questions
            },
            model="typesafe/jev-1.14-20261014",
            provider="TypeSafe",
        )


def test_jev_screener_skips_llm_call_for_clean_windows() -> None:
    generator = _Generator(replies=(_reply(_edit()),))
    decision = _FakeDecision(probabilities=[{"has_edit": 0.05}])
    advisor = LlmSpeechAdvisor(generator, decision=decision)
    assert advisor.identity() == (
        "llm-speech/fake/editorial/v2+openrouter-decisions/typesafe/jev-1.14/v1"
    )
    assert advisor.assess(_query(), CancellationToken()) == ()
    assert len(decision.calls) == 1
    assert generator.calls == []


def test_jev_screener_forwards_long_pause_windows_with_intentional_pause_signal() -> None:
    words = (
        WordFact(index=0, start=0.0, end=0.3, text="Und", raw="Und", confidence=0.95),
        WordFact(index=1, start=0.4, end=0.7, text="der", raw="der", confidence=0.95),
        WordFact(index=2, start=0.8, end=1.2, text="Gewinner", raw="Gewinner", confidence=0.95),
        WordFact(index=3, start=1.3, end=1.5, text="ist", raw="ist", confidence=0.95),
        WordFact(index=4, start=3.1, end=3.5, text="Anna!", raw="Anna!", confidence=0.95),
    )
    query = SpeechQuery(asset_id="a", words=words, central_word_ids=frozenset({"3"}))
    generator = _Generator(
        replies=(
            _reply(
                _edit(
                    first_word_id="3",
                    last_word_id="4",
                    classification="INTENTIONAL_PAUSE",
                    replacement_word_ids=[],
                    explicit_rejection=False,
                )
            ),
        )
    )
    decision = _FakeDecision(probabilities=[{"has_edit": 0.08, "has_intentional_pause": 0.85}])
    edits = LlmSpeechAdvisor(generator, decision=decision).assess(query, CancellationToken())
    assert edits is not None and len(edits) == 1
    assert edits[0].classification is SpeechClassification.INTENTIONAL_PAUSE
    assert decision.calls[0][1] == ("has_edit", "has_intentional_pause")
    assert len(generator.calls) == 1


def test_jev_screener_failure_falls_through_to_semantic_llm() -> None:
    generator = _Generator(replies=(_reply(_edit()),))
    decision = _FakeDecision(error=ExternalSystemError("jev timeout"))
    edits = LlmSpeechAdvisor(generator, decision=decision).assess(_query(), CancellationToken())
    assert edits is not None and len(edits) == 1
    assert len(generator.calls) == 1


def test_jev_verifier_demotes_disagreed_removal_to_review() -> None:
    generator = _Generator(replies=(_reply(_edit(confidence=0.95)),))
    decision = _FakeDecision(probabilities=[{"has_edit": 0.91}, {"ok_0": 0.12}])
    edits = LlmSpeechAdvisor(generator, decision=decision).assess(_query(), CancellationToken())
    assert edits is not None and len(edits) == 1
    assert edits[0].confidence <= 0.5
    assert "decision verifier" in edits[0].reason


def test_unmarked_structural_restart_is_allowed_for_restart_classification() -> None:
    tokens = (
        "Und",
        "der",
        "nächste",
        "Platz",
        "ist",
        "kaputt",
        "Und",
        "der",
        "nächste",
        "Platz",
        "ist",
        "super.",
    )
    words = tuple(
        WordFact(
            index=i,
            start=i * 0.4 + (1.0 if i >= 6 else 0.0),
            end=i * 0.4 + 0.3 + (1.0 if i >= 6 else 0.0),
            text=t,
            raw=t,
            confidence=0.45 if i == 5 else 0.95,
            timing="aligned",
        )
        for i, t in enumerate(tokens)
    )
    query = SpeechQuery(asset_id="a", words=words, central_word_ids=frozenset({"0"}))
    generator = _Generator(
        replies=(
            _reply(
                _edit(
                    first_word_id="0",
                    last_word_id="5",
                    classification="RESTART",
                    confidence=0.86,
                    replacement_word_ids=["6", "7", "8", "9", "10", "11"],
                    explicit_rejection=False,
                )
            ),
        )
    )
    edits = LlmSpeechAdvisor(generator).assess(query, CancellationToken())
    assert edits is not None and len(edits) == 1
    assert edits[0].classification is SpeechClassification.RESTART
    assert edits[0].explicit_rejection is False
