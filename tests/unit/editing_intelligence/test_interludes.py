"""An interlude (a montage, a screen capture, a recap) plays whole, right after the sentence that
says its phrase, and removes nothing from the talk around it."""

import pytest

from media_house.core.domain import Rational
from media_house.modules.editing_intelligence.domain.model import EditPlan, Placement
from media_house.modules.editing_intelligence.domain.profile import EditConfig
from media_house.modules.editing_intelligence.domain.values import TrackKind
from tests.support.edit_fakes import S, Sec, edit, story, talk


def plan_with(phrase: str, sentences: list[S]) -> tuple[EditPlan, float]:
    rec = talk(sentences, fps=None)
    clip = talk([S("clip")], asset_id="clip", fps=None)
    st = story(rec, [Sec("all", tuple(range(len(rec.spans))), "essential")])
    config = EditConfig(profile="talking_head", interludes=(("clip", phrase),))
    plan = edit(st, {"a1": rec, "clip": clip}, config)
    return plan, float(clip.evidence.source.duration or 0.0)


def secs(r: Rational) -> float:
    return r.numerator / r.denominator


def video(plan: EditPlan) -> list[Placement]:
    """The picture placements, in timeline order."""
    return [p for p in plan.placements if p.track is TrackKind.VIDEO]


def order(plan: EditPlan) -> list[str]:
    return [p.source.asset_id for p in video(plan)]


def test_the_clip_plays_whole_after_the_sentence_that_says_its_phrase() -> None:
    plan, length = plan_with(
        "ist hier verlinkt", [S("das video ist hier verlinkt"), S("jetzt packen wir aus")]
    )

    assert order(plan) == ["a1", "clip", "a1"]
    clip = next(p for p in video(plan) if p.source.asset_id == "clip")
    assert secs(clip.timeline_duration) == pytest.approx(length, abs=0.04)  # whole, untouched


def test_the_talk_loses_nothing_to_the_split() -> None:
    plain = edit(
        story(
            talk([S("das video ist hier verlinkt"), S("jetzt packen wir aus")], fps=None),
            [Sec("all", (0, 1), "essential")],
        ),
        talk([S("das video ist hier verlinkt"), S("jetzt packen wir aus")], fps=None),
        EditConfig(profile="talking_head"),
    )
    plan, length = plan_with(
        "ist hier verlinkt", [S("das video ist hier verlinkt"), S("jetzt packen wir aus")]
    )

    talked = sum(secs(p.timeline_duration) for p in video(plan) if p.source.asset_id == "a1")
    base = sum(secs(p.timeline_duration) for p in video(plain))
    assert talked == pytest.approx(base, abs=0.05)


def test_a_phrase_never_said_leaves_the_clip_out() -> None:
    plan, _ = plan_with("nie gesagt", [S("das video ist hier verlinkt"), S("jetzt packen wir aus")])

    assert "clip" not in order(plan)


def test_a_clip_with_speech_of_its_own_plays_once_as_the_interlude_not_as_content() -> None:
    rec = talk([S("das bekommt ihr"), S("jetzt packen wir aus")], fps=None)
    clip = talk([S("Medusa"), S("Orchid")], asset_id="clip", fps=None)
    st = story(
        {"a1": rec, "clip": clip},
        [
            Sec("main", (0, 1), "essential"),
            Sec("clip", (0, 1), "essential", asset="clip"),
        ],
    )
    config = EditConfig(profile="talking_head", interludes=(("clip", "das bekommt ihr"),))
    plan = edit(st, {"a1": rec, "clip": clip}, config)

    assert order(plan).count("clip") == 1
