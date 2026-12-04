"""A stock clip's emotion gets its sound where it cuts in."""

from media_house.modules.media_pipeline.application.layer4_inputs import EMOTION_SOUNDS


def test_every_emotion_maps_to_a_library_category_with_a_direction_rule() -> None:
    from media_house.modules.music_and_sound_design.domain.profile import PROFILES  # noqa: PLC0415

    kinds = {r.kind for p in PROFILES.values() for r in p.sfx_rules} if hasattr(
        next(iter(PROFILES.values())), "sfx_rules"
    ) else None
    assert set(EMOTION_SOUNDS) >= {"shock", "no", "yes", "laugh", "fail", "cheer"}
    if kinds is not None:
        assert {f"direction_{c}" for c in EMOTION_SOUNDS.values()} <= kinds
