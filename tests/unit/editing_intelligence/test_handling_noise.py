"""Unboxing: packaging and handling noise between sentences is cut like silence, a voice and a
demonstration are not, and the fast style keeps only short beats.

Measured on the real takes (Pyroteam Unboxing Part 2): 22 gaps over 3 s held loud activity with
0-8 % voicing; they made up 266 s of 20 min, and the old rule kept them as "speech the transcript
missed".
"""

from dataclasses import replace

import pytest

from media_house.modules.editing_intelligence.domain.facts import EventFact, PauseFact, WordFact
from media_house.modules.editing_intelligence.domain.model import EditPlan, Trim
from media_house.modules.editing_intelligence.domain.profile import PROFILES, EditConfig
from media_house.modules.editing_intelligence.domain.values import TrimKind
from tests.support.edit_fakes import Recording, S, Sec, decision, edit, story, talk

UNBOXING = EditConfig(profile="unboxing")
TALKING_HEAD = EditConfig(profile="talking_head")


def plan_of(rec: Recording, config: EditConfig) -> EditPlan:
    st = story(rec, [Sec("all", tuple(range(len(rec.spans))), "essential")])
    return edit(st, rec, config)


def with_gap(rec: Recording, **changes: object) -> Recording:
    """The gap before the second sentence, as a measured pause with the given facts."""
    a, b = rec.spans[0][1], rec.spans[1][0]
    gap = PauseFact(start=a, end=b, **changes)  # type: ignore[arg-type]
    pauses = (*(p for p in rec.audio.pauses if p.start != a), gap)
    audio = replace(rec.audio, pauses=pauses)
    return Recording(replace(rec.evidence, audio=audio), rec.spans)


def pause_trim(plan: EditPlan) -> Trim | None:
    trims = [t for t in decision(plan, "dec:0:u001").trims if t.kind is TrimKind.PAUSE]
    return trims[0] if trims else None


def removed(plan: EditPlan) -> float:
    t = pause_trim(plan)
    return 0.0 if t is None else t.range.end.value - t.range.start.value


def box(gap: float = 6.0) -> Recording:
    return talk([S("the box is open"), S("and this is the speaker", gap=gap)], fps=None)


def noisy(rec: Recording, *, voiced: float = 0.0, speech: bool = False) -> Recording:
    a, b = rec.spans[0][1], rec.spans[1][0]
    runs = ((a + 1.0, a + 4.0),)
    return with_gap(
        rec,
        silence_ratio=0.5,
        speech=runs if speech else (),
        handling=() if speech else runs,
        voiced_share=voiced,
    )


def test_the_unboxing_profile_is_the_fast_creator_style() -> None:
    p = PROFILES["unboxing"]
    assert p.pause_max <= 0.3 and p.sentence_keep <= 0.15 and p.cut_handling_noise
    assert p.reveal_keep is not None and p.reveal_keep >= 0.4  # a reveal keeps its beat


def test_packaging_noise_between_sentences_is_cut_to_a_glimpse() -> None:
    plan = plan_of(noisy(box()), UNBOXING)

    trim = pause_trim(plan)

    assert trim is not None and trim.classification == "OBJECT_HANDLING"
    assert "noise" in trim.reason
    assert 6.0 - removed(plan) == pytest.approx(PROFILES["unboxing"].action_keep, abs=0.05)


def test_an_old_profile_still_keeps_loud_noise_as_missed_speech() -> None:
    # the conservative reading is the default of every other profile
    assert pause_trim(plan_of(noisy(box()), TALKING_HEAD)) is None


def test_a_voice_in_the_gap_is_never_cut() -> None:
    assert pause_trim(plan_of(noisy(box(), speech=True), UNBOXING)) is None


def test_a_gap_with_voiced_frames_is_not_taken_for_noise() -> None:
    # not confirmed silence and not clearly voiceless: when in doubt the footage stays
    plan = plan_of(noisy(box(), voiced=0.1), UNBOXING)
    trim = pause_trim(plan)
    assert trim is None or trim.executability.name == "NEEDS_REVIEW"


def test_a_pointed_at_bang_is_the_products_sound_and_stays() -> None:
    rec = talk([S("hört ihr den knall"), S("und das ist die rakete", gap=6.0)], fps=None)
    a = rec.spans[0][1]
    bang = EventFact(kind="impulse", start=a + 1.0, end=a + 1.2, strength=0.9)
    rec = noisy(
        Recording(replace(rec.evidence, audio=replace(rec.audio, events=(bang,))), rec.spans)
    )

    assert pause_trim(plan_of(rec, UNBOXING)) is None


def test_the_same_bang_without_a_pointer_is_handling() -> None:
    rec = box()
    a = rec.spans[0][1]
    bang = EventFact(kind="impulse", start=a + 1.0, end=a + 1.2, strength=0.9)
    rec = noisy(
        Recording(replace(rec.evidence, audio=replace(rec.audio, events=(bang,))), rec.spans)
    )

    trim = pause_trim(plan_of(rec, UNBOXING))

    assert trim is not None and trim.classification == "OBJECT_HANDLING"


def test_a_micro_pause_is_shortened_to_the_tight_target() -> None:
    rec = talk([S("the box is open"), S("and this is the speaker", gap=0.6)], fps=None)

    plan = plan_of(rec, UNBOXING)

    kept = 0.6 - removed(plan)
    assert 0.12 <= kept <= 0.20


def test_a_pause_before_a_figure_keeps_a_longer_beat() -> None:
    rec = talk([S("the box is open"), S("84 euro for the box", gap=1.5)], fps=None)

    kept = 1.5 - removed(plan_of(rec, UNBOXING))

    assert kept == pytest.approx(PROFILES["unboxing"].reveal_keep, abs=0.06)


def test_a_missed_word_in_the_gap_keeps_the_gap() -> None:
    rec = talk([S("the box is open"), S("and this is the speaker", gap=3.0)], fps=None)
    a = rec.spans[0][1]
    word = WordFact(index=100, start=a + 1.0, end=a + 1.3, text="wow")
    audio = replace(rec.audio, words=tuple(sorted((*rec.audio.words, word), key=lambda w: w.start)))
    rec = with_gap(
        Recording(replace(rec.evidence, audio=audio), rec.spans),
        silence_ratio=0.5,
        speech=((a + 1.0, a + 1.3),),
        voiced_share=0.5,
    )

    assert pause_trim(plan_of(rec, UNBOXING)) is None
