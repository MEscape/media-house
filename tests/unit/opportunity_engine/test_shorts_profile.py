"""A portrait Short plans with its own, denser profile; the default stays as it was."""

from media_house.modules.opportunity_engine.module import _suggester
from media_house.modules.spoken_truth.application.build_spoken_truth import BuildSpokenTruth


def test_the_shorts_profile_asks_for_more_and_closer_scenes_than_the_default() -> None:
    data = _suggester(BuildSpokenTruth())._data
    shorts, normal = data.profiles["shorts_dense"], data.profile
    assert shorts.max_idle_s < normal.max_idle_s
    assert shorts.scene_clear_s < normal.scene_clear_s
    assert shorts.dense_beats and not normal.dense_beats
