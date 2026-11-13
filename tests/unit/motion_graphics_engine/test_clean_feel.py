from media_house.modules.motion_graphics_engine.domain import skins as skin_domain
from media_house.modules.motion_graphics_engine.infrastructure.skin_composer import known_skins


def test_every_clean_twin_exists_as_scene_code() -> None:
    known = set(known_skins())
    assert set(skin_domain._CLEAN.values()) <= known  # noqa: SLF001
    assert set(skin_domain._CLEAN) <= known  # noqa: SLF001
