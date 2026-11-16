"""The compiler's input carries only the removals that run (backlog A02).

A proposal the plan keeps for review is played by the placements and only counted; a removal the
placements would execute although nobody settled it (a plan made before review existed) is never
compiled.
"""

from dataclasses import replace

import pytest

from media_house.modules.edit_plan_compiler.application.contracts import InvalidCompileSource
from media_house.modules.editing_intelligence.application.contracts import (
    EditConfig,
    EditPlan,
    TrackKind,
)
from media_house.modules.media_pipeline.application.compile_source import timeline_source
from media_house.modules.media_pipeline.application.edit_view import view_of
from tests.support.edit_fakes import S, Sec, edit, story, talk


def unconfirmed(config: EditConfig | None = None) -> EditPlan:
    """A 2.5 s pause whose silence is not confirmed: its trim needs a person's review."""
    rec = talk(
        [S("the screen is bright and sharp"), S("it also gets very hot", gap=2.5)], silence=0.4
    )
    st = story(rec, [Sec("all", (0, 1), "essential")], fmt="talking_head")
    return edit(st, rec, config or EditConfig(profile="talking_head"))


def test_a_pending_trim_is_counted_and_its_material_is_compiled_as_played() -> None:
    plan = unconfirmed()

    source = timeline_source(view_of(plan, None), plan)
    source.check()

    assert source.pending_proposals == 1 and source.unapproved_edits == ()
    sound = [c for c in source.clips if not c.picture]
    assert len(sound) == 1  # one clip: the pause is still in it
    assert [c.clip_id for c in source.clips] == [p.placement_id for p in plan.placements]


def test_a_trim_the_run_policy_accepted_is_compiled() -> None:
    plan = unconfirmed(EditConfig(profile="talking_head", accept_review_trims=True))

    source = timeline_source(view_of(plan, None), plan)
    source.check()

    assert source.pending_proposals == 0
    assert len(plan.track(TrackKind.AUDIO)) == 2


def test_an_unsettled_removal_from_an_older_plan_is_never_compiled() -> None:
    accepted = unconfirmed(EditConfig(profile="talking_head", accept_review_trims=True))
    # the same plan as a version without review would have stored it: the trim runs unsettled
    legacy = replace(
        accepted,
        decisions=tuple(
            replace(d, trims=tuple(replace(t, review="") for t in d.trims))
            for d in accepted.decisions
        ),
    )

    source = timeline_source(view_of(legacy, None), legacy)

    assert source.unapproved_edits and "was not approved" in source.unapproved_edits[0]
    with pytest.raises(InvalidCompileSource):
        source.check()
