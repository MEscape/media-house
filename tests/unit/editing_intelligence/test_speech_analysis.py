"""Context windows, profile choices and unavailable services preserve original speech."""

from dataclasses import dataclass, field

import pytest

from media_house.modules.editing_intelligence.application.speech_analysis import analyze_speech
from media_house.modules.editing_intelligence.domain.profile import EditingProfile
from media_house.modules.editing_intelligence.domain.semantic import (
    SpeechClassification,
    SpeechEdit,
    SpeechQuery,
)
from media_house.modules.editing_intelligence.domain.values import StageState
from media_house.shared.concurrency import CancellationToken, JobContext
from media_house.shared.errors import ExternalSystemError, OperationCancelledError
from tests.support.edit_fakes import S, talk


@dataclass
class _Advisor:
    answers: tuple[tuple[SpeechEdit, ...] | None, ...] = ((),)
    calls: list[tuple[SpeechQuery, CancellationToken]] = field(default_factory=list)
    error: Exception | None = None
    cancel: bool = False

    def identity(self) -> str:
        return "fake/speech"

    def assess(
        self, query: SpeechQuery, cancellation: CancellationToken
    ) -> tuple[SpeechEdit, ...] | None:
        self.calls.append((query, cancellation))
        if self.cancel:
            cancellation.cancel()
        if self.error is not None:
            raise self.error
        return self.answers[min(len(self.calls) - 1, len(self.answers) - 1)]


def _proposal(category: SpeechClassification) -> SpeechEdit:
    return SpeechEdit(
        first_word_id="0",
        last_word_id="0",
        classification=category,
        confidence=0.99,
        reason="A contextual proposal for independent domain validation.",
        replacement_word_ids=("1",),
        explicit_rejection=True,
    )


def test_full_transcript_windows_include_lookahead_and_use_job_cancellation() -> None:
    recording = talk([S(" ".join(f"word{i}" for i in range(400)))])
    advisor = _Advisor()
    ctx = JobContext.detached()
    proposals, reports = analyze_speech(
        {"a1": recording.evidence}, advisor, EditingProfile(name="test"), ctx
    )
    assert proposals == {"a1": ()}
    assert len(advisor.calls) == 3
    first, middle, last = [query for query, _ in advisor.calls]
    assert first.words[-1].index == 239
    assert middle.words[0].index == 80
    assert middle.words[-1].index == 399
    assert last.words[0].index == 240
    central = [int(word_id) for query, _ in advisor.calls for word_id in query.central_word_ids]
    assert sorted(central) == list(range(400))
    assert all(token is ctx.cancellation for _, token in advisor.calls)
    assert reports[0].state is StageState.OK
    assert "3 contextual window(s)" in reports[0].detail


@pytest.mark.parametrize(
    ("option", "category"),
    [
        ("cut_fillers", SpeechClassification.FILLER_WORD),
        ("remove_repetitions", SpeechClassification.UNINTENTIONAL_REPETITION),
        ("remove_repetitions", SpeechClassification.VERBAL_STUMBLE),
        ("detect_self_corrections", SpeechClassification.INCORRECT_STATEMENT),
        ("detect_self_corrections", SpeechClassification.ABANDONED_SENTENCE),
        ("detect_failed_takes", SpeechClassification.FAILED_TAKE),
        ("detect_failed_takes", SpeechClassification.RESTART),
        ("detect_failed_takes", SpeechClassification.UNINTENDED_SPEECH),
    ],
)
def test_profile_disables_selected_removals_but_keeps_pause_protection(
    option: str, category: SpeechClassification
) -> None:
    recording = talk([S("This is the whole sentence.")])
    protected = _proposal(SpeechClassification.INTENTIONAL_PAUSE)
    advisor = _Advisor(answers=((_proposal(category), protected),))
    overrides = {
        "cut_fillers": EditingProfile(name="test", cut_fillers=False),
        "remove_repetitions": EditingProfile(name="test", remove_repetitions=False),
        "detect_self_corrections": EditingProfile(name="test", detect_self_corrections=False),
        "detect_failed_takes": EditingProfile(name="test", detect_failed_takes=False),
    }
    profile = overrides[option]
    proposals, _ = analyze_speech(
        {"a1": recording.evidence}, advisor, profile, JobContext.detached()
    )
    assert proposals == {"a1": (protected,)}


def test_a_later_unavailable_window_discards_earlier_proposals_for_that_asset() -> None:
    recording = talk([S(" ".join(f"word{i}" for i in range(350)))])
    advisor = _Advisor(answers=((_proposal(SpeechClassification.FILLER_WORD),), None))
    proposals, reports = analyze_speech(
        {"a1": recording.evidence}, advisor, EditingProfile(name="test"), JobContext.detached()
    )
    assert proposals == {}
    assert len(advisor.calls) == 2
    assert reports[0].state is StageState.NOT_AVAILABLE
    assert "incomplete proposals discarded" in reports[0].detail


def test_unavailable_asset_does_not_discard_another_assets_complete_result() -> None:
    first = talk([S("The first recording.")], asset_id="a1")
    second = talk([S("The second recording.")], asset_id="a2")
    proposal = _proposal(SpeechClassification.FILLER_WORD)
    advisor = _Advisor(answers=((proposal,), None))
    proposals, reports = analyze_speech(
        {"a1": first.evidence, "a2": second.evidence},
        advisor,
        EditingProfile(name="test"),
        JobContext.detached(),
    )
    assert proposals == {"a1": (proposal,)}
    assert reports[0].state is StageState.NOT_AVAILABLE


@pytest.mark.parametrize("forced", [False, True])
def test_unaligned_or_single_word_audio_does_not_trigger_semantic_requests(forced: bool) -> None:
    recording = talk([S("Hi" if forced else "This timing is estimated.")], forced=forced)
    advisor = _Advisor()
    proposals, reports = analyze_speech(
        {"a1": recording.evidence}, advisor, EditingProfile(name="test"), JobContext.detached()
    )
    assert proposals == {}
    assert advisor.calls == []
    assert reports[0].state is StageState.SKIPPED


def test_profile_can_disable_semantics_without_calling_advisor() -> None:
    recording = talk([S("The original words.")])
    advisor = _Advisor()
    proposals, reports = analyze_speech(
        {"a1": recording.evidence},
        advisor,
        EditingProfile(name="test", semantic_analysis=False),
        JobContext.detached(),
    )
    assert proposals == {}
    assert advisor.calls == []
    assert reports[0].state is StageState.SKIPPED


def test_missing_or_failed_advisor_is_reported_as_unavailable() -> None:
    recording = talk([S("The original words.")])
    for advisor in (None, _Advisor(error=ExternalSystemError("offline"))):
        proposals, reports = analyze_speech(
            {"a1": recording.evidence},
            advisor,
            EditingProfile(name="test"),
            JobContext.detached(),
        )
        assert proposals == {}
        assert reports[0].state is StageState.NOT_AVAILABLE
        assert "unavailable" in reports[0].detail


def test_cancellation_is_never_converted_to_unavailable() -> None:
    recording = talk([S("The original words.")])
    with pytest.raises(OperationCancelledError):
        analyze_speech(
            {"a1": recording.evidence},
            _Advisor(cancel=True),
            EditingProfile(name="test"),
            JobContext.detached(),
        )


def test_long_recording_runs_batched_windows_deterministically_and_discards_incomplete() -> None:
    recording = talk([S(" ".join(f"word{i}" for i in range(900)))])  # 6 windows (>= 4 -> batched)

    class _IndexAdvisor:
        def identity(self) -> str:
            return "idx/advisor"

        def assess(
            self, query: SpeechQuery, cancellation: CancellationToken
        ) -> tuple[SpeechEdit, ...] | None:
            cancellation.raise_if_cancelled()
            first = str(min(int(w) for w in query.central_word_ids))
            return (
                SpeechEdit(
                    first_word_id=first,
                    last_word_id=first,
                    classification=SpeechClassification.FILLER_WORD,
                    confidence=0.95,
                    reason=f"filler at {first}",
                ),
            )

    proposals, reports = analyze_speech(
        {"a1": recording.evidence},
        _IndexAdvisor(),
        EditingProfile(name="test"),
        JobContext.detached(),
    )
    assert [p.first_word_id for p in proposals["a1"]] == ["0", "160", "320", "480", "640", "800"]
    assert reports[0].state is StageState.OK
    assert "6 contextual window(s)" in reports[0].detail
