"""A review verdict makes a new edit plan version (backlog A09): the plans made for the older
version (captions, sound design, transitions ...) are never reused for the new one. Their owners
key them by the edit version, so they are planned again; a stored one of an older version is not
an input of the new timeline, and a supplied one blocks it."""

from dataclasses import replace
from types import SimpleNamespace
from typing import Any

from media_house.modules.caption_engine.domain.engine import cache_key as caption_key
from media_house.modules.edit_plan_compiler.application.compile_timeline import CompileTimeline
from media_house.modules.edit_plan_compiler.domain.values import InputHow
from media_house.modules.music_and_sound_design.domain.planner import PlanInputs
from media_house.modules.music_and_sound_design.domain.planner import cache_key as sound_key
from media_house.modules.music_and_sound_design.domain.profile import SoundDesignConfig
from media_house.shared.errors import Ok
from tests.support import caption_fakes, sound_fakes
from tests.support.asset_dto import make_asset
from tests.unit.edit_plan_compiler import fixtures as f
from tests.unit.edit_plan_compiler.test_engine import codes, compiled
from tests.unit.music_and_sound_design.test_planner import library

STYLE: Any = SimpleNamespace(fingerprint=f.STYLE_FP)
#: The edit after a verdict, told apart by its version alone (its id changes too in practice).
REVIEWED = replace(f.EDIT, plan_version=2)


def test_captions_and_sound_design_are_planned_again_for_a_new_edit_version() -> None:
    old = caption_fakes.inputs()
    edit = replace(caption_fakes.EDIT, plan_version=2)
    new = replace(old, timeline=replace(old.timeline, edit=edit))
    config = SoundDesignConfig()
    sound = PlanInputs(timeline=sound_fakes.timeline(), index=library())
    redone = replace(sound_fakes.EDIT, plan_version=2)
    resound = replace(sound, timeline=replace(sound.timeline, edit=redone))

    assert caption_key(old, {}, (), render=False, renderer="") != caption_key(
        new, {}, (), render=False, renderer=""
    )
    assert sound_key(sound, config, config.resolve()) != sound_key(
        resound, config, config.resolve()
    )


def test_a_stored_plan_of_the_older_edit_version_is_not_an_input_of_the_new_timeline() -> None:
    compiler = CompileTimeline.__new__(CompileTimeline)  # ``_plan`` reads only its arguments
    source = replace(f.source(), edit=REVIEWED)
    for kind in ("captions", "sound_design"):
        stale = SimpleNamespace(edit=f.EDIT, style=SimpleNamespace(fingerprint=f.STYLE_FP))
        stored = make_asset(f"{kind}-v1")
        records: list[Any] = []

        found = Ok((stale, stored))
        used = compiler._plan(None, True, records, kind, source, lambda: found, STYLE)  # noqa: B023

        assert used is None
        (record,) = records
        assert record.how is InputHow.NOT_AVAILABLE and record.plan_id == stored.id
        assert "another edit" in record.detail


def test_a_supplied_plan_of_the_older_edit_version_blocks_the_timeline() -> None:
    reviewed = replace(f.source(), edit=REVIEWED)

    result = compiled(source=reviewed)

    assert "plan_for_another_edit" in codes(result)
    assert result.critical
