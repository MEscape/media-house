"""The owner's patch changes only the graphics he names."""

from fractions import Fraction

from media_house.modules.media_pipeline.application.edit_view import fr, rat
from media_house.modules.media_pipeline.application.graphic_patch import apply_patch
from media_house.modules.motion_graphics_engine.application.contracts import (
    GraphicKind,
    GraphicOrder,
)


def scene(at: float, component: str) -> GraphicOrder:
    return GraphicOrder(
        kind=GraphicKind.SCENE,
        at=rat(Fraction(str(at))),
        slots={"component": component, "spec": "{}"},
        variant="band",
        request_id=f"{component}:{at}",
    )


ORDERS = [scene(10.0, "keyword_slam"), scene(30.1, "keyword_slam"), scene(30.4, "doc_cross"),
          scene(30.0, "wipe_slab"), scene(50.0, "facts_board")]  # fmt: skip


def test_drop_removes_what_starts_near_the_second_but_never_a_wipe() -> None:
    left = apply_patch(ORDERS, [{"at": 30.0, "drop": True}])
    assert [o.slots["component"] for o in left] == ["keyword_slam", "wipe_slab", "facts_board"]


def test_drop_can_name_the_part() -> None:
    left = apply_patch(ORDERS, [{"at": 30.0, "window": 1.0, "drop": "keyword_slam"}])
    assert [o.slots["component"] for o in left].count("keyword_slam") == 1
    assert any(o.slots["component"] == "doc_cross" for o in left)


def test_replace_is_a_drop_and_an_add() -> None:
    entry = {"at": 30.0, "drop": True,
             "add": {"component": "stamp_slam", "spec": {"text": "AB 18"}, "duration": 2.4}}  # fmt: skip
    left = apply_patch(ORDERS, [entry])
    new = left[-1]
    assert new.slots["component"] == "stamp_slam" and fr(new.at) == 30
    assert new.variant == "band" and new.priority == 0.99


def test_an_unknown_part_is_ignored() -> None:
    assert apply_patch(ORDERS, [{"at": 5, "add": {"component": "nope"}}]) == tuple(ORDERS)
