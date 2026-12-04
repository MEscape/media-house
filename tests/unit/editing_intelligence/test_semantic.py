"""Validate synthetic editorial proposals, not the accuracy of a remote language model."""

from dataclasses import replace
from math import inf, nan

import pytest

from media_house.modules.editing_intelligence.domain.engine import plan_edit
from media_house.modules.editing_intelligence.domain.facts import WordFact
from media_house.modules.editing_intelligence.domain.model import EditPlan
from media_house.modules.editing_intelligence.domain.profile import EditConfig, EditingProfile
from media_house.modules.editing_intelligence.domain.semantic import (
    ACOUSTIC_ONLY_CLASSIFICATIONS,
    SpeechClassification,
    SpeechEdit,
    reliable_words,
    speech_windows,
    validate_speech_edits,
)
from media_house.modules.editing_intelligence.domain.values import Action, TrackKind
from tests.support.edit_fakes import Recording, S, Sec, meta, story, talk


def words(text: str, *, speaker: str | None = "presenter") -> tuple[WordFact, ...]:
    return tuple(
        WordFact(
            index=i,
            start=round(i * 0.3, 6),
            end=round(i * 0.3 + 0.2, 6),
            text=token,
            raw=token,
            confidence=0.98,
            timing="aligned",
            speaker=speaker,
        )
        for i, token in enumerate(text.split())
    )


def proposal(**changes: object) -> SpeechEdit:
    base = SpeechEdit(
        first_word_id="0",
        last_word_id="1",
        classification=SpeechClassification.INCORRECT_STATEMENT,
        confidence=0.98,
        reason="The speaker explicitly rejects the earlier take and supplies a replacement.",
        replacement_word_ids=("3", "4"),
        explicit_rejection=True,
    )
    return replace(base, **changes)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("failed", "retained", "classification"),
    [
        (
            "Ja, im Aldi gibt's für 3,99 kubische Kanonenschläge. Falsch, falsch, falsch.",
            "Ja, im Aldi gibt's Kubis für 1,99 Euro.",
            SpeechClassification.INCORRECT_STATEMENT,
        ),
        (
            "Ich glaube, dass wir morgen nach Berlin fahren können ... Nein, das stimmt gar nicht.",
            "Wir fahren erst am Freitag.",
            SpeechClassification.ABANDONED_SENTENCE,
        ),
        (
            "Das ist eine sehr, sehr, sehr gute ... äh ... eine",
            "wirklich hervorragende Lösung.",
            SpeechClassification.VERBAL_STUMBLE,
        ),
        (
            "Willkommen zurück auf meinem Kanal. Heute schauen wir uns ... Nein, nochmal.",
            "Hey Leute, willkommen zurück auf meinem Kanal. Heute schauen wir uns ...",
            SpeechClassification.FAILED_TAKE,
        ),
        (
            "Das kostet 49 Euro. Moment, nein,",
            "39 Euro.",
            SpeechClassification.INCORRECT_STATEMENT,
        ),
    ],
    ids=["product-and-price", "abandoned-sentence", "stumble", "failed-introduction", "number"],
)
def test_user_examples_accept_only_the_provided_validated_proposal(
    failed: str, retained: str, classification: SpeechClassification
) -> None:
    transcript = words(f"{failed} {retained}")
    # The stumble keeps the grammatical prefix; the fake advisor chooses the smallest bad span.
    first = 3 if classification is SpeechClassification.VERBAL_STUMBLE else 0
    stop = len(failed.split())
    edit = proposal(
        first_word_id=str(first),
        last_word_id=str(stop - 1),
        replacement_word_ids=tuple(str(w.index) for w in transcript[stop:]),
        classification=classification,
    )

    [validated] = validate_speech_edits(transcript, [edit], 0.9)

    assert validated.executable and validated.validation == "PASSED"
    result = " ".join(w.text for i, w in enumerate(transcript) if not first <= i < stop)
    expected = f"Das ist eine {retained}" if first else retained
    assert result == expected


@pytest.mark.parametrize("classification", list(SpeechClassification))
def test_only_supported_semantic_categories_can_authorize_a_cut(
    classification: SpeechClassification,
) -> None:
    [validated] = validate_speech_edits(
        words("old take correction new intended words"),
        [proposal(classification=classification)],
        0.9,
    )

    if classification in ACOUSTIC_ONLY_CLASSIFICATIONS:
        assert not validated.executable
        assert validated.validation == "classification requires acoustic evidence"
    else:
        assert validated.executable


def test_different_information_without_an_explicit_rejection_stays() -> None:
    [validated] = validate_speech_edits(
        words("earlier opinion contrast later opinion"), [proposal(explicit_rejection=False)], 0.9
    )

    assert not validated.executable
    assert validated.validation == "no explicit rejection of the earlier take"


@pytest.mark.parametrize("confidence", [None, 0.2, nan, inf, -inf])
def test_unreliable_recognition_never_authorizes_removal(confidence: float | None) -> None:
    transcript = words("old take correction new intended words")
    transcript = (replace(transcript[0], confidence=confidence), *transcript[1:])

    [validated] = validate_speech_edits(transcript, [proposal()], 0.9)

    assert not validated.executable
    assert validated.validation == "missing, estimated or low-confidence word timing"


@pytest.mark.parametrize("timing", ["estimated", "interpolated", "segment", "missing"])
def test_estimated_word_alignment_never_authorizes_removal(timing: str) -> None:
    transcript = words("old take correction new intended words")
    transcript = (replace(transcript[0], timing=timing), *transcript[1:])

    [validated] = validate_speech_edits(transcript, [proposal()], 0.9)

    assert not validated.executable


@pytest.mark.parametrize(
    ("start", "end"), [(nan, 0.2), (0.0, nan), (inf, inf), (-1.0, 0.2), (0.0, 0.0), (0.2, 0.1)]
)
def test_missing_or_invalid_timestamps_keep_the_original(start: float, end: float) -> None:
    transcript = words("old take correction new intended words")
    transcript = (replace(transcript[0], start=start, end=end), *transcript[1:])

    [validated] = validate_speech_edits(transcript, [proposal()], 0.9)

    assert not validated.executable
    assert not reliable_words(transcript)


@pytest.mark.parametrize("confidence", [0.5, nan, inf, -inf, 1.1, True])
def test_invalid_semantic_confidence_cannot_authorize_removal(confidence: float) -> None:
    [validated] = validate_speech_edits(
        words("old take correction new intended words"), [proposal(confidence=confidence)], 0.9
    )

    assert not validated.executable
    assert validated.validation == "insufficient semantic confidence or explanation"


def test_explanation_is_required() -> None:
    [validated] = validate_speech_edits(
        words("old take correction new intended words"), [proposal(reason=" \n ")], 0.9
    )

    assert not validated.executable


def test_a_second_speaker_cannot_reject_the_first_speakers_statement() -> None:
    transcript = words("old take correction new intended words")
    transcript = (*transcript[:3], *(replace(w, speaker="interviewer") for w in transcript[3:]))

    [validated] = validate_speech_edits(transcript, [proposal()], 0.9)

    assert not validated.executable
    assert validated.validation == "speaker changes across the proposed repair"


def test_overlapping_word_timestamps_prevent_a_cut() -> None:
    transcript = words("old take correction new intended words")
    transcript = (replace(transcript[0], end=0.4), *transcript[1:])

    [validated] = validate_speech_edits(transcript, [proposal()], 0.9)

    assert not validated.executable
    assert validated.validation == "overlapping word timestamps"


@pytest.mark.parametrize("replacement", [(), ("unknown",), ("0",), ("1",)])
def test_replacement_must_exist_after_removed_words(replacement: tuple[str, ...]) -> None:
    [validated] = validate_speech_edits(
        words("old take correction new intended words"),
        [proposal(replacement_word_ids=replacement)],
        0.9,
    )

    assert not validated.executable


def test_filler_does_not_require_a_replacement_or_explicit_rejection() -> None:
    [validated] = validate_speech_edits(
        words("well uh useful information"),
        [
            proposal(
                first_word_id="1",
                last_word_id="1",
                classification=SpeechClassification.FILLER_WORD,
                replacement_word_ids=(),
                explicit_rejection=False,
            )
        ],
        0.9,
    )

    assert validated.executable


def test_overlapping_removal_proposals_fail_closed() -> None:
    edits = [proposal(), proposal(first_word_id="1", last_word_id="2")]

    validated = validate_speech_edits(words("old take correction new intended words"), edits, 0.9)

    assert len(validated) == 2
    assert all(not v.executable for v in validated)
    assert all("conflicting cuts" in v.validation for v in validated)


def test_a_promised_replacement_cannot_be_removed_by_another_proposal() -> None:
    edits = [proposal(), proposal(first_word_id="3", last_word_id="3", replacement_word_ids=("5",))]

    [earlier, _later] = validate_speech_edits(
        words("old take correction new intended words"), edits, 0.9
    )

    assert not earlier.executable
    assert "replacement removed" in earlier.validation


@pytest.mark.parametrize(
    "classification", [SpeechClassification.VALID_SPEECH, SpeechClassification.INTENTIONAL_PAUSE]
)
def test_explicitly_protected_material_stays(classification: SpeechClassification) -> None:
    edits = [proposal(), proposal(classification=classification, reason="Intentional speech.")]

    [removal, protection] = validate_speech_edits(
        words("old take correction new intended words"), edits, 0.9
    )

    assert not removal.executable and removal.validation == "the interval is explicitly protected"
    assert protection.executable


def test_duplicate_proposals_are_applied_once() -> None:
    edit = proposal()

    validated = validate_speech_edits(
        words("old take correction new intended words"), [edit, edit], 0.9
    )

    assert len(validated) == 1 and validated[0].executable


def test_stale_references_and_reversed_ranges_are_ignored() -> None:
    edits = [proposal(first_word_id="missing"), proposal(first_word_id="4", last_word_id="1")]

    assert validate_speech_edits(words("old take correction new intended words"), edits, 0.9) == ()


def test_duplicate_word_ids_invalidate_the_transcript() -> None:
    transcript = words("old take correction new intended words")
    transcript = (replace(transcript[0], index=1), *transcript[1:])

    assert validate_speech_edits(transcript, [proposal()], 0.9) == ()


def test_long_recording_windows_have_lookahead_and_unique_core_ownership() -> None:
    transcript = words(" ".join(f"word{i}" for i in range(1000)))
    transcript = tuple(replace(w, speaker=f"speaker{w.index // 100}") for w in transcript)

    windows = speech_windows("recording", transcript, core=160, context=80)

    assert len(windows) == 7
    assert all(len(window.words) <= 320 and window.asset_id == "recording" for window in windows)
    central = [word_id for window in windows for word_id in window.central_word_ids]
    assert len(central) == len(set(central)) == len(transcript)
    assert {"159", "160"} <= {str(w.index) for w in windows[0].words}
    assert "159" in windows[0].central_word_ids
    assert "160" in windows[1].central_word_ids
    assert windows[1].words[0].index == 80


@pytest.mark.parametrize(("core", "context"), [(0, 80), (-1, 0), (160, -1)])
def test_invalid_window_sizes_are_rejected(core: int, context: int) -> None:
    with pytest.raises(ValueError, match="core must be positive"):
        speech_windows("recording", words("one two"), core=core, context=context)


def test_no_semantic_request_for_empty_or_single_word_transcript() -> None:
    assert speech_windows("recording", ()) == ()
    assert speech_windows("recording", words("one")) == ()


def _engine_plan(recording: Recording, edits: tuple[SpeechEdit, ...] = ()) -> EditPlan:
    return plan_edit(
        story(recording, [Sec("speech", tuple(range(len(recording.spans))))]),
        {recording.evidence.source.asset_id: recording.evidence},
        EditConfig(
            profile=EditingProfile(name="semantic-fixture", cut_fillers=False, cut_redundant=False)
        ),
        meta(),
        speech_edits={recording.evidence.source.asset_id: edits},
    )


def _assert_word_coverage(recording: Recording, plan: EditPlan, retained: set[int]) -> None:
    for word in recording.audio.words:
        overlaps = [
            clip
            for clip in plan.track(TrackKind.AUDIO)
            if clip.source.start.value < word.end - 1e-8
            and clip.source.end.value > word.start + 1e-8
        ]
        if word.index not in retained:
            assert not overlaps, f"rejected word {word.index} leaks into the output"
        else:
            assert len(overlaps) == 1, f"word {word.index} must survive exactly once"
            [clip] = overlaps
            assert clip.source.start.value <= word.start + 1e-8
            assert clip.source.end.value >= word.end - 1e-8
    for picture in plan.track(TrackKind.VIDEO):
        sound = plan.placement(picture.linked or "")
        assert sound is not None
        assert (sound.source, sound.timeline_start, sound.timeline_duration) == (
            picture.source,
            picture.timeline_start,
            picture.timeline_duration,
        )


@pytest.mark.parametrize(
    ("failed", "correct", "classification"),
    [
        (
            ["Das kostet 49 Euro.", "Moment, nein."],
            "Das kostet 39 Euro.",
            SpeechClassification.INCORRECT_STATEMENT,
        ),
        (
            ["Ja, im Aldi gibt's für 3,99 kubische Kanonenschläge.", "Falsch, falsch, falsch."],
            "Ja, im Aldi gibt's Kubis für 1,99 Euro.",
            SpeechClassification.INCORRECT_STATEMENT,
        ),
        (
            [
                "Ich glaube, dass wir morgen nach Berlin fahren können ...",
                "Nein, das stimmt gar nicht.",
            ],
            "Wir fahren erst am Freitag.",
            SpeechClassification.ABANDONED_SENTENCE,
        ),
        (
            ["Willkommen zurück auf meinem Kanal. Heute schauen wir uns ...", "Nein, nochmal."],
            "Hey Leute, willkommen zurück auf meinem Kanal. Heute schauen wir uns ...",
            SpeechClassification.FAILED_TAKE,
        ),
        (
            [
                "Willkommen zur ersten Aufnahme.",
                "Nicht gut.",
                "Hallo zur zweiten Aufnahme.",
                "Wieder daneben.",
            ],
            "Guten Tag zur endgültigen Aufnahme.",
            SpeechClassification.FAILED_TAKE,
        ),
    ],
    ids=["number", "reworded-product", "abandoned", "intro", "multiple-retakes"],
)
def test_engine_removes_only_rejected_words_and_preserves_the_final_take(
    failed: list[str], correct: str, classification: SpeechClassification
) -> None:
    recording = talk([S(text, gap=0.4) for text in [*failed, correct]])
    first_correct = sum(len(text.split()) for text in failed)
    retained = set(range(first_correct, len(recording.audio.words)))
    edit = proposal(
        last_word_id=str(first_correct - 1),
        classification=classification,
        replacement_word_ids=tuple(str(index) for index in sorted(retained)),
    )

    plan = _engine_plan(recording, (edit,))

    _assert_word_coverage(recording, plan, retained)
    applied = [
        trim
        for decision in plan.decisions
        for trim in decision.trims
        if trim.classification == classification.value
    ]
    assert applied and all(trim.validation == "PASSED" for trim in applied)


def test_engine_keeps_deliberate_repetition_without_a_semantic_removal() -> None:
    recording = talk([S("Das ist sehr sehr sehr wichtig.", gap=0.4)])
    keep = proposal(
        first_word_id="2",
        last_word_id="4",
        classification=SpeechClassification.VALID_SPEECH,
        reason="The speaker repeats the intensifier deliberately for emphasis.",
        replacement_word_ids=(),
        explicit_rejection=False,
    )

    plan = _engine_plan(recording, (keep,))

    _assert_word_coverage(recording, plan, set(range(len(recording.audio.words))))


def test_engine_removes_only_the_stumble_and_keeps_both_good_sentence_parts() -> None:
    text = "Das ist eine sehr, sehr, sehr gute ... äh ... eine wirklich hervorragende Lösung."
    recording = talk(
        [S(text, gap=0.4, inner=tuple((i, 0.12) for i in range(len(text.split()) - 1)))]
    )
    final_phrase = len(text.split()) - 3
    edit = proposal(
        first_word_id="3",
        last_word_id=str(final_phrase - 1),
        classification=SpeechClassification.VERBAL_STUMBLE,
        replacement_word_ids=tuple(str(i) for i in range(final_phrase, len(text.split()))),
        explicit_rejection=False,
        reason="Synthetic advisor retains the grammatical prefix and the fluent final description.",
    )

    plan = _engine_plan(recording, (edit,))

    retained = {0, 1, 2} | set(range(final_phrase, len(text.split())))
    _assert_word_coverage(recording, plan, retained)
    assert " ".join(w.text for w in recording.audio.words if w.index in retained) == (
        "das ist eine wirklich hervorragende lösung"
    )


def test_engine_keeps_a_repair_when_semantic_confidence_is_too_low() -> None:
    recording = talk([S("Das kostet 49 Euro.", gap=0.4), S("Nein 39 Euro.", gap=0.4)])

    plan = _engine_plan(recording, (proposal(confidence=0.6, replacement_word_ids=("5", "6")),))

    _assert_word_coverage(recording, plan, set(range(len(recording.audio.words))))
    suggestions = [
        trim
        for decision in plan.decisions
        for trim in decision.trims
        if trim.classification == SpeechClassification.INCORRECT_STATEMENT.value
    ]
    assert suggestions and all(trim.validation != "PASSED" for trim in suggestions)


def test_corrected_statement_is_protected_from_the_baseline_redundancy_judge() -> None:
    recording = talk(
        [
            S("Das kostet 49 Euro.", gap=0.4),
            S("Moment nein.", gap=0.4),
            S("Das kostet 39 Euro.", gap=0.4, removal=1.0, importance=0.0, repeats="nothing_new"),
        ]
    )
    edit = proposal(last_word_id="5", replacement_word_ids=("6", "7", "8", "9"))
    plan = plan_edit(
        story(recording, [Sec("speech", (0, 1, 2))]),
        {recording.evidence.source.asset_id: recording.evidence},
        EditConfig(profile=EditingProfile(name="semantic-fixture", cut_fillers=False)),
        meta(),
        speech_edits={recording.evidence.source.asset_id: (edit,)},
    )

    _assert_word_coverage(recording, plan, {6, 7, 8, 9})


def test_every_measured_pause_has_an_explained_classification_and_action() -> None:
    recording = talk(
        [S("Erster Satz", gap=0.4), S("Zweiter Satz", gap=0.3), S("Letzter Satz", gap=3.2)]
    )

    plan = _engine_plan(recording)

    assert len(plan.pause_assessments) == len(recording.audio.pauses)
    for assessment, pause in zip(plan.pause_assessments, recording.audio.pauses, strict=True):
        assert assessment.range.start.value == pytest.approx(pause.start)
        assert assessment.range.end.value == pytest.approx(pause.end)
        assert assessment.reason and 0 <= assessment.confidence <= 1
        assert assessment.action in {Action.KEEP, Action.SHORTEN}
    assert (
        plan.pause_assessments[-1].classification == SpeechClassification.UNNECESSARY_SILENCE.value
    )
    assert plan.pause_assessments[-1].action is Action.SHORTEN
    assert plan.pause_assessments[1].classification == SpeechClassification.NATURAL_PAUSE.value
    assert plan.pause_assessments[1].action is Action.KEEP


def test_semantic_intentional_pause_is_classified_and_preserved_in_full() -> None:
    recording = talk([S("Und der Gewinner ist", gap=0.4), S("Anna", gap=3.2)])
    keep = proposal(
        first_word_id="3",
        last_word_id="4",
        classification=SpeechClassification.INTENTIONAL_PAUSE,
        reason="The long pause is the intentional suspense before the announcement.",
        replacement_word_ids=(),
        explicit_rejection=False,
    )

    plan = _engine_plan(recording, (keep,))

    [assessment] = [
        p
        for p in plan.pause_assessments
        if p.classification == SpeechClassification.INTENTIONAL_PAUSE.value
    ]
    assert assessment.action is Action.KEEP and assessment.confidence == keep.confidence
    assert any(
        clip.source.start.value <= recording.audio.pauses[-1].start
        and clip.source.end.value >= recording.audio.pauses[-1].end
        for clip in plan.track(TrackKind.AUDIO)
    )
    _assert_word_coverage(recording, plan, set(range(len(recording.audio.words))))


def test_semantic_repair_takes_precedence_over_overlapping_heuristic_marker_cut() -> None:
    recording = talk(
        [
            S("Ja im Aldi gibt es 3,99 Kanonenschläge.", gap=0.4),
            S("Falsch,", gap=0.4),
            S("Ja im Aldi gibt es 1,99 Kubis.", gap=0.4),
        ]
    )
    # 0..6 = wrong sentence, 7 = "Falsch,", 8..14 = corrected sentence.
    edit = proposal(
        first_word_id="0",
        last_word_id="7",
        classification=SpeechClassification.INCORRECT_STATEMENT,
        confidence=0.95,
        replacement_word_ids=("8", "9", "10", "11", "12", "13", "14"),
        explicit_rejection=True,
    )
    plan = plan_edit(
        story(recording, [Sec("speech", (0, 1, 2))]),
        {recording.evidence.source.asset_id: recording.evidence},
        EditConfig(
            profile=EditingProfile(
                name="semantic-priority",
                cut_fillers=True,
                cut_redundant=False,
                detect_self_corrections=True,
            )
        ),
        meta(),
        speech_edits={recording.evidence.source.asset_id: (edit,)},
    )
    _assert_word_coverage(recording, plan, {8, 9, 10, 11, 12, 13, 14})
    semantic_trims = [
        trim
        for decision in plan.decisions
        for trim in decision.trims
        if trim.classification == SpeechClassification.INCORRECT_STATEMENT.value
    ]
    assert semantic_trims and all(trim.validation == "PASSED" for trim in semantic_trims)


def test_one_verb_serves_both_halves_so_the_first_of_two_equal_verbs_goes() -> None:
    from media_house.modules.editing_intelligence.domain.facts import WordFact
    from media_house.modules.editing_intelligence.domain.semantic import (
        coordinated_ellipsis,
        validate_speech_edits,
    )

    said = "ab 18 Jahren verkauft werden. und gezündet werden.".split()
    words = tuple(
        WordFact(index=i, start=i * 0.5, end=i * 0.5 + 0.3, text=t, confidence=0.95)
        for i, t in enumerate(said)
    )
    (edit,) = coordinated_ellipsis(words)
    assert (edit.first_word_id, edit.replacement_word_ids) == ("4", ("7",))
    (checked,) = validate_speech_edits(words, [edit], 0.7)
    assert checked.executable
    other = tuple(replace_text(w, t) for w, t in zip(words, "Das wird gut. Und das wird so".split()))
    assert coordinated_ellipsis(other) == ()  # a sentence ends between the two


def replace_text(word: object, text: str) -> object:
    from dataclasses import replace

    return replace(word, text=text)  # type: ignore[type-var]
