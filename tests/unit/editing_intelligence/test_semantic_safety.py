"""Weak semantic suggestions cannot veto independently validated editing evidence."""

from dataclasses import replace
from math import inf, nan

import pytest

from media_house.modules.editing_intelligence.domain.cutpoints import CutContext
from media_house.modules.editing_intelligence.domain.engine import plan_edit
from media_house.modules.editing_intelligence.domain.facts import WordFact
from media_house.modules.editing_intelligence.domain.model import EditPlan, ManualOverride
from media_house.modules.editing_intelligence.domain.profile import EditConfig, EditingProfile
from media_house.modules.editing_intelligence.domain.semantic import (
    SpeechClassification,
    SpeechEdit,
    validate_speech_edits,
)
from media_house.modules.editing_intelligence.domain.serialization import (
    plan_from_json,
    plan_to_json,
)
from media_house.modules.editing_intelligence.domain.speech import AudioIndex
from media_house.modules.editing_intelligence.domain.values import Action, Executability, TrackKind
from tests.support.edit_fakes import Recording, S, Sec, meta, story, talk


def _words() -> tuple[WordFact, ...]:
    return tuple(
        WordFact(index=i, start=i * 0.5, end=i * 0.5 + 0.3, text=str(i), confidence=0.95)
        for i in range(8)
    )


def _removal() -> SpeechEdit:
    return SpeechEdit(
        first_word_id="0",
        last_word_id="1",
        classification=SpeechClassification.INCORRECT_STATEMENT,
        confidence=0.99,
        reason="The speaker rejects the earlier statement and supplies a corrected take.",
        replacement_word_ids=("4", "5"),
        explicit_rejection=True,
    )


@pytest.mark.parametrize(
    "weak",
    [
        replace(_removal(), first_word_id="1", last_word_id="2", confidence=0.2),
        replace(_removal(), first_word_id="1", last_word_id="2", reason=""),
        replace(_removal(), first_word_id="1", last_word_id="2", explicit_rejection=False),
        replace(_removal(), classification=SpeechClassification.VALID_SPEECH, confidence=0.2),
        replace(_removal(), classification=SpeechClassification.VALID_SPEECH, reason=""),
        replace(_removal(), first_word_id="4", last_word_id="5", confidence=0.2),
    ],
)
def test_ineligible_suggestions_cannot_suppress_a_valid_removal(weak: SpeechEdit) -> None:
    valid, suggestion = validate_speech_edits(_words(), [_removal(), weak], 0.9)

    assert valid.executable and valid.validation == "PASSED"
    assert not suggestion.executable


def test_independently_valid_overlapping_removals_still_fail_closed() -> None:
    overlapping = replace(_removal(), first_word_id="1", last_word_id="2")

    checked = validate_speech_edits(_words(), [_removal(), overlapping], 0.9)

    assert all(not edit.executable for edit in checked)


def test_valid_keep_proposal_protects_the_interval_from_removal() -> None:
    keep = replace(_removal(), classification=SpeechClassification.VALID_SPEECH)

    removal, protected = validate_speech_edits(_words(), [_removal(), keep], 0.9)

    assert not removal.executable
    assert protected.executable


@pytest.mark.parametrize(
    ("confidence", "reason"),
    [(0.2, "intentional pause"), (nan, "pause"), (inf, "pause"), (True, "pause"), (0.99, "  ")],
)
def test_cut_context_does_not_protect_invalid_keep_proposals(
    confidence: float, reason: str
) -> None:
    recording = talk([S("First sentence Second sentence")], asset_id="a")
    audio = recording.evidence.audio
    assert audio is not None
    keep = SpeechEdit(
        first_word_id="0",
        last_word_id="3",
        classification=SpeechClassification.INTENTIONAL_PAUSE,
        confidence=confidence,
        reason=reason,
    )

    context = CutContext(
        recording.evidence.source,
        AudioIndex(audio),
        None,
        EditingProfile(name="test"),
        speech_edits=(keep,),
    )

    assert context.kept_speech == ()
    assert not context.keep_pause(audio.words[0].start, audio.words[-1].end)


def test_cut_context_protects_valid_intentional_pause_once() -> None:
    recording = talk([S("First sentence Second sentence")], asset_id="a")
    audio = recording.evidence.audio
    assert audio is not None
    keep = SpeechEdit(
        first_word_id="0",
        last_word_id="3",
        classification=SpeechClassification.INTENTIONAL_PAUSE,
        confidence=0.99,
        reason="The pause deliberately builds anticipation.",
    )

    context = CutContext(
        recording.evidence.source,
        AudioIndex(audio),
        None,
        EditingProfile(name="test"),
        speech_edits=(keep, keep),
    )

    assert context.kept_speech == (keep,)
    assert context.keep_pause(audio.words[0].start, audio.words[-1].end)


def _plan(
    recording: Recording,
    proposals: tuple[SpeechEdit, ...] = (),
    overrides: tuple[ManualOverride, ...] = (),
) -> EditPlan:
    return plan_edit(
        story(recording, [Sec("speech", tuple(range(len(recording.spans))))]),
        {recording.evidence.source.asset_id: recording.evidence},
        EditConfig(profile=EditingProfile(name="safety", cut_redundant=False)),
        replace(meta(), overrides=overrides),
        speech_edits={recording.evidence.source.asset_id: proposals},
    )


def _all_words_kept(recording: Recording, plan: EditPlan) -> None:
    for word in recording.audio.words:
        assert any(
            p.source.start.value <= word.start and p.source.end.value >= word.end
            for p in plan.track(TrackKind.AUDIO)
        ), f"word {word.index} was truncated or removed"


def test_manual_keep_prevents_a_local_interior_filler_removal() -> None:
    recording = talk([S("Useful äh explanation.", gap=0.4, inner=((0, 0.3), (1, 0.3)))])
    automatic = _plan(recording)
    decision = next(d for d in automatic.decisions if d.unit_ids == ("u000",))
    assert any(t.executability is Executability.EXECUTABLE for t in decision.trims)

    manual = _plan(
        recording, overrides=(ManualOverride(decision_id=decision.decision_id, action=Action.KEEP),)
    )

    _all_words_kept(recording, manual)


def test_semantically_protected_edge_filler_stays_in_the_output() -> None:
    recording = talk([S("äh meaningful explanation", gap=0.4)])
    keep = SpeechEdit(
        first_word_id="0",
        last_word_id="0",
        classification=SpeechClassification.VALID_SPEECH,
        confidence=0.99,
        reason="The sound is quoted as a meaningful demonstration.",
    )

    _all_words_kept(recording, _plan(recording, (keep,)))


@pytest.mark.parametrize("confidence", [nan, inf, True, 2.0])
def test_invalid_semantic_scores_preserve_speech_and_remain_serializable(confidence: float) -> None:
    recording = talk([S("Old wording", gap=0.4), S("Intended wording", gap=0.4)])
    edit = replace(_removal(), confidence=confidence, replacement_word_ids=("2", "3"))

    plan = _plan(recording, (edit,))

    _all_words_kept(recording, plan)
    assert plan_from_json(plan_to_json(plan)) == plan


def test_unknown_word_confidence_cannot_authorize_long_pause_removal() -> None:
    recording = talk([S("Quiet words", gap=0.4, confidence=None), S("More words", gap=3.2)])

    plan = _plan(recording)

    assert any(
        p.source.start.value < recording.audio.pauses[-1].start
        and p.source.end.value > recording.audio.pauses[-1].end
        for p in plan.track(TrackKind.AUDIO)
    )
