"""The named reframing profiles."""

from media_house.modules.reframing_intelligence.domain.profile import PROFILES


def test_the_shorts_talking_head_profile_holds_the_face_in_the_middle() -> None:
    p = PROFILES["shorts_talking_head"]
    assert p.problems() == []
    assert p.motion.dead_zone <= 0.05  # a face lands within a few percent of the middle
    assert not p.emphasis.push_in  # the edit punches in, the crop does not
    assert p.quality.upscale_max >= 2.0  # a 1080p wide shot cut to 9:16 is enlarged 1.78x
