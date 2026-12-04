

def test_a_rejected_interface_sound_is_never_a_candidate() -> None:
    from types import SimpleNamespace

    from media_house.modules.music_and_sound_design.domain.sfx import _avoided

    pluck = SimpleNamespace(title="interface-sounds / pluck_001", tags=("pop",))
    drop = SimpleNamespace(title="interface-sounds / drop_002", tags=())
    cash = SimpleNamespace(title="Hzandbits - Money / Money,Coins,Drop In", tags=())
    assert _avoided(pluck, ()) and _avoided(drop, ()) and not _avoided(cash, ())  # type: ignore[arg-type]
