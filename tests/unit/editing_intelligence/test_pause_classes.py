"""Per-class pause targets, asymmetric guards and lexical guards (backlog A20, A04, A21).

``creator_ranking`` ("tight + protected") keeps 0.10 s inside a sentence, 0.15 s between
sentences, 0.25 s after a question and 0.35 s before a reveal, with at least 60 ms after a word
and 40 ms before one. Profiles that set no class targets keep their single ``pause_keep``.
"""

from collections.abc import Callable, Sequence
from dataclasses import replace

import pytest

from media_house.modules.editing_intelligence.domain.facts import EventFact, PauseFact, WordFact
from media_house.modules.editing_intelligence.domain.model import EditPlan, Trim
from media_house.modules.editing_intelligence.domain.profile import ConformCut, EditConfig
from media_house.modules.editing_intelligence.domain.values import (
    Action,
    Executability,
    TrimKind,
)
from tests.support.edit_fakes import Recording, S, Sec, decision, edit, story, talk

RANKING = EditConfig(profile="creator_ranking")
TALKING_HEAD = EditConfig(profile="talking_head")


def plan_of(rec: Recording, config: EditConfig = RANKING) -> EditPlan:
    st = story(rec, [Sec("all", tuple(range(len(rec.spans))), "essential")])
    return edit(st, rec, config)


def pause(plan: EditPlan, decision_id: str = "dec:0:u001") -> Trim:
    (trim,) = [t for t in decision(plan, decision_id).trims if t.kind is TrimKind.PAUSE]
    return trim


def kept(trim: Trim, left_end: float, right_start: float) -> tuple[float, float]:
    """Silence kept after the left word and before the right one."""
    return trim.range.start.value - left_end, right_start - trim.range.end.value


def gap_of(rec: Recording, sentence: int = 1) -> tuple[float, float]:
    return rec.spans[sentence - 1][1], rec.spans[sentence][0]


def with_words(rec: Recording, change: Callable[[WordFact], WordFact]) -> Recording:
    audio = replace(rec.audio, words=tuple(change(w) for w in rec.audio.words))
    return Recording(replace(rec.evidence, audio=audio), rec.spans)


def with_audio(rec: Recording, **changes: object) -> Recording:
    audio = replace(rec.audio, **changes)  # type: ignore[arg-type]
    return Recording(replace(rec.evidence, audio=audio), rec.spans)


def breath(start: float, end: float) -> EventFact:
    return EventFact(kind="breath", start=start, end=end, strength=0.6)


# --- A20: each class keeps its own target -----------------------------------------------------
def test_a_pause_inside_a_sentence_keeps_the_tight_target_with_more_after_the_word() -> None:
    rec = talk([S("the screen is bright and sharp", inner=((1, 1.0),))], fps=None)
    left = rec.audio.words[1].end

    trim = pause(plan_of(rec), "dec:0:u000")

    assert kept(trim, left, left + 1.0) == pytest.approx((0.06, 0.04), abs=1e-6)
    assert trim.reason.startswith("inside a sentence")


@pytest.mark.parametrize(
    ("first", "second", "target", "kind", "rule"),
    [
        ("the screen is bright", "the speaker is loud", 0.15, "sentence boundary", "sentence"),
        ("is the screen bright?", "it is very bright", 0.25, "after a question", "question"),
        ("and in first place", "7 days of battery", 0.35, "before a reveal", "reveal"),
    ],
)
def test_each_pause_class_keeps_its_target(
    first: str, second: str, target: float, kind: str, rule: str
) -> None:
    rec = talk([S(first), S(second, gap=1.0)], fps=None)

    trim = pause(plan_of(rec))

    tail, lead = kept(trim, *gap_of(rec))
    assert tail + lead == pytest.approx(target, abs=1e-6)
    assert tail - lead == pytest.approx(0.06 - 0.04, abs=1e-6)  # the spare is split evenly
    assert trim.reason.startswith(kind)
    (cls,) = [e for e in trim.evidence if e.detail == kind]
    assert cls.ref == f"creator_ranking.{rule}_keep" and cls.value == pytest.approx(target)


def test_an_emphasised_reveal_keeps_its_beat_and_a_short_one_stays_whole() -> None:
    rec = talk([S("and the winner is"), S("this little lamp", gap=1.0, emphasis=0.9)], fps=None)
    assert sum(kept(pause(plan_of(rec)), *gap_of(rec))) == pytest.approx(0.35, abs=1e-6)

    short = talk([S("and in first place"), S("7 days of battery", gap=0.5)], fps=None)
    assert not decision(plan_of(short), "dec:0:u001").trims


def test_profiles_without_class_targets_keep_their_single_target_split_evenly() -> None:
    for first, second in (
        ("the screen is bright", "the speaker is loud"),
        ("is the screen bright?", "it is very bright"),
        ("and in first place", "7 days of battery"),  # no reveal beat in a neutral profile
    ):
        rec = talk([S(first), S(second, gap=1.2)], fps=None)

        trim = pause(plan_of(rec, EditConfig()))

        assert kept(trim, *gap_of(rec)) == pytest.approx((0.2, 0.2), abs=1e-6)


# --- A20: asymmetric guards and the breath rule -----------------------------------------------
def test_an_estimated_word_keeps_its_wider_timing_guard_as_the_floor() -> None:
    rec = talk([S("the screen is bright"), S("the speaker is loud", gap=1.0)], fps=None)
    estimated = with_words(rec, lambda w: replace(w, measured=w.index != 3))

    trim = pause(plan_of(estimated))

    tail, lead = kept(trim, *gap_of(rec))
    assert tail == pytest.approx(0.10, abs=1e-6) and lead == pytest.approx(0.065, abs=1e-6)
    assert trim.executability is Executability.NEEDS_REVIEW  # a guessed word end is not safe


def test_a_breath_in_a_sentence_gap_is_cut_and_the_sentence_target_stays() -> None:
    rec = talk([S("the screen is bright"), S("the speaker is loud", gap=1.0)], fps=None)
    left, right = gap_of(rec)

    for start, tail in ((0.3, 0.085), (0.07, 0.07)):
        trim = pause(plan_of(with_audio(rec, events=(breath(left + start, left + start + 0.2),))))

        assert kept(trim, left, right) == pytest.approx((tail, 0.15 - tail), abs=1e-6)
        assert trim.range.start.value <= left + start  # the breath is inside the removal
        assert trim.reason.startswith("sentence boundary with a breath")


def test_a_breath_right_after_the_last_word_stays_with_a_little_room_capped() -> None:
    rec = talk([S("the screen is bright"), S("the speaker is loud", gap=1.0)], fps=None)
    left, right = gap_of(rec)

    short = pause(plan_of(with_audio(rec, events=(breath(left + 0.02, left + 0.2),))))
    long = pause(plan_of(with_audio(rec, events=(breath(left + 0.02, left + 0.9),))))

    assert kept(short, left, right) == pytest.approx((0.24, 0.04), abs=1e-6)
    assert kept(long, left, right)[0] == pytest.approx(0.35, abs=1e-6)
    assert "the breath right after the word stays" in short.reason


def test_a_breath_changes_nothing_for_a_profile_without_class_targets() -> None:
    rec = talk([S("the screen is bright"), S("the speaker is loud", gap=1.2)], fps=None)
    left, right = gap_of(rec)

    trim = pause(plan_of(with_audio(rec, events=(breath(left + 0.02, left + 0.3),)), EditConfig()))

    assert kept(trim, left, right) == pytest.approx((0.2, 0.2), abs=1e-6)


# --- follow-up: per-word timing provenance gates fillers --------------------------------------
def test_a_filler_whose_own_time_was_not_measured_is_only_a_proposal() -> None:
    rec = talk([S("this phone is um really good value", inner=((2, 0.3), (3, 0.3)))])
    guessed = with_words(rec, lambda w: replace(w, measured=w.text != "um"))

    (trim,) = decision(plan_of(guessed, TALKING_HEAD), "dec:0:u000").trims

    assert trim.kind is TrimKind.FILLER and trim.executability is Executability.NEEDS_REVIEW
    assert not trim.applied


# --- A04: lexical guards ----------------------------------------------------------------------
def slip(rec: Recording) -> Trim:
    (trim,) = decision(plan_of(rec, TALKING_HEAD), "dec:0:u000").trims
    return trim


def test_a_doubled_word_slip_is_cut_but_a_doubled_intensifier_needs_review() -> None:
    plain = slip(talk([S("das ist die die beste", inner=((1, 0.2), (2, 0.2)))]))
    assert plain.applied and plain.executability is Executability.EXECUTABLE

    effect = slip(talk([S("this is very very good", inner=((1, 0.2), (2, 0.2)))]))
    assert not effect.applied and effect.executability is Executability.NEEDS_REVIEW
    assert "for effect" in effect.reason


def test_a_repeat_with_emphasis_or_pitch_movement_needs_review() -> None:
    stressed = slip(talk([S("das ist die die beste", inner=((1, 0.2), (2, 0.2)), emphasis=0.6)]))
    rec = talk([S("das ist die die beste", inner=((1, 0.2), (2, 0.2)))])
    pitched = slip(with_words(rec, lambda w: replace(w, expressiveness=0.8)))

    assert stressed.executability is Executability.NEEDS_REVIEW
    assert pitched.executability is Executability.NEEDS_REVIEW


def answer_plan(first: str, reply: str) -> EditPlan:
    rec = talk([S(first), S(reply, gap=0.4), S("the speaker is loud")])
    sections = [
        Sec("a", (0,), "essential"),
        Sec("b", (1,), "optional"),
        Sec("c", (2,), "essential"),
    ]
    return edit(story(rec, sections), rec, TALKING_HEAD)


def test_an_answer_word_is_never_cut_unreviewed() -> None:
    for first, reply in (("is the screen bright?", "yes"), ("the screen is bright", "genau")):
        d = decision(answer_plan(first, reply), "dec:0:u001")

        assert d.executability is Executability.NEEDS_REVIEW
        assert d.action is Action.KEEP and d.proposal is Action.CUT

    filler = decision(answer_plan("is the screen bright?", "so yeah okay"), "dec:0:u001")
    assert filler.action is Action.CUT and filler.executability is Executability.EXECUTABLE


def restated(said: Sequence[str]) -> Trim:
    """ "it costs 694" ... a second run of speech ... "and that is fair"."""
    rec = talk([S("it costs 694"), S("and that is fair", gap=2.0)])
    a, b = gap_of(rec)
    runs = ((a + 0.1, a + 0.5), (a + 1.2, a + 1.8))
    extra = [
        WordFact(index=100 + k, start=a + 1.2 + 0.2 * k, end=a + 1.35 + 0.2 * k, text=t)
        for k, t in enumerate(said)
    ]
    words = sorted((*rec.audio.words, *extra), key=lambda w: w.start)
    gap = PauseFact(start=a, end=b, silence_ratio=0.5, speech=runs)
    pauses = (*(p for p in rec.audio.pauses if p.start != a), gap)
    plan = plan_of(with_audio(rec, words=tuple(words), pauses=pauses), TALKING_HEAD)
    return next(t for t in decision(plan, "dec:0:u000").trims if "said again" in t.reason)


def test_a_restated_figure_is_cut_unreviewed_only_when_the_words_match() -> None:
    assert restated(["694"]).executability is Executability.EXECUTABLE
    for said in ([], ["695"]):
        trim = restated(said)
        assert trim.executability is Executability.NEEDS_REVIEW and "not verified" in trim.reason


# --- A21: retakes the script conform found ----------------------------------------------------
def conform_plan(exact: bool, **config: object) -> tuple[Recording, EditPlan]:
    rec = talk(
        [S("the lamp is bright"), S("the lamp is very bright", requires=(0,)), S("it is cheap")]
    )
    (start, end) = rec.spans[0]
    take = ConformCut(asset_id="a1", start=start, end=end, reason="retake: said again", exact=exact)
    return rec, plan_of(rec, replace(TALKING_HEAD, conform_cuts=(take,), **config))  # type: ignore[arg-type]


def test_an_exact_retake_is_cut_automatically_with_its_provenance() -> None:
    _, plan = conform_plan(exact=True)

    d = decision(plan, "dec:0:u000")
    assert d.action is Action.CUT and d.executability is Executability.EXECUTABLE
    assert d.rationale[0].startswith("script conform retake")  # never restored as context


def test_a_possible_retake_is_a_proposal_until_approved_or_accepted_by_policy() -> None:
    _, plan = conform_plan(exact=False)
    d = decision(plan, "dec:0:u000")
    assert d.action is Action.KEEP and d.proposal is Action.CUT
    assert d.executability is Executability.NEEDS_REVIEW

    _, accepted = conform_plan(exact=False, accept_review_trims=True)
    assert decision(accepted, "dec:0:u000").review == "accepted by run policy"
