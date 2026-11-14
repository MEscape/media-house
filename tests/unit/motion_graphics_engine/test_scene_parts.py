"""Scene parts (kind ``scene``): orders are validated against the part registry, the layout only
reserves the room (zone, lower band or the whole frame) and the skin receives the parsed spec."""

import json

from media_house.core.domain import Rational
from media_house.modules.motion_graphics_engine.domain.engine import build
from media_house.modules.motion_graphics_engine.domain.model import GraphicContent
from media_house.modules.motion_graphics_engine.domain.presets import GraphicOrder, validate_order
from media_house.modules.motion_graphics_engine.domain.scene_parts import (
    SCENE_PARTS,
    scene_problems,
    skin_of,
)
from media_house.modules.motion_graphics_engine.domain.skins import plan_skin, skin_name
from media_house.modules.motion_graphics_engine.domain.values import GraphicKind
from media_house.modules.motion_graphics_engine.infrastructure.skin_composer import (
    SKIN_DIR,
    known_skins,
)
from tests.unit.motion_graphics_engine.helpers import facts, metrics, request, settings

K = GraphicKind


def _order(component: str, spec: object, **kw: object) -> GraphicOrder:
    slots = {"component": component, "spec": json.dumps(spec)}
    slots.update(kw)  # type: ignore[arg-type]
    return GraphicOrder(kind=K.SCENE, at=Rational(5, 1), slots=slots)  # type: ignore[arg-type]


def test_a_valid_scene_order_has_no_problems() -> None:
    assert validate_order(_order("stat", {"label": "Schuss", "value": 187})) == []


def test_unknown_part_bad_json_missing_key_and_picture_count_are_all_reported() -> None:
    assert "unknown" in scene_problems("sparkle", "{}", 0)[0]
    assert "not JSON" in scene_problems("stat", "{label", 0)[0]
    assert scene_problems("stat", json.dumps({"label": "Schuss"}), 0) == [
        "scene stat: spec key 'value' is required"
    ]
    assert scene_problems("packshot", json.dumps({"name": "Pure Impact"}), 0) == [
        "scene packshot: needs 1-1 pictures, got 0"
    ]


def _scene(component: str, variant: str, spec: dict) -> GraphicContent:  # type: ignore[type-arg]
    return GraphicContent(headline=component, variant=variant, scene=json.dumps(spec))


def test_side_band_and_full_scenes_reserve_their_room() -> None:
    side = build(request(K.SCENE, _scene("stat", "side", {})), facts(), metrics(), {}, settings())
    band = build(
        request(K.SCENE, _scene("keyword", "band", {})), facts(), metrics(), {}, settings()
    )
    full = build(request(K.SCENE, _scene("matrix", "full", {})), facts(), metrics(), {}, settings())
    assert side.composition is not None and side.composition.zone == "callout_right"
    assert band.composition is not None and band.composition.zone == "lower_third_band"
    assert full.composition is not None and full.composition.full_frame


def test_the_skin_gets_the_parsed_spec_and_a_room_beside_the_speaker() -> None:
    spec = {"label": "Schuss", "value": 187, "beats": [1.5]}
    b = build(request(K.SCENE, _scene("stat", "side", spec)), facts(), metrics(), {}, settings())
    composition, animation, frames = b.parts()
    plan = plan_skin(b.request, composition, animation, frames, facts(), feel="clean")
    assert plan is not None and plan.skin == "sc_stat"
    content = plan.params["content"]
    assert isinstance(content, dict) and content["scene"] == spec
    zone = plan.params["zone"]
    assert isinstance(zone, dict) and plan.params["side"] == "right"
    assert zone["left"] + zone["width"] <= composition.width  # type: ignore[operator]


def test_unknown_parts_get_no_skin() -> None:
    assert skin_name(request(K.SCENE, _scene("sparkle", "side", {}))) is None


def test_every_registered_part_has_scene_code() -> None:
    missing = [p for p in SCENE_PARTS if skin_of(p) not in known_skins()]
    assert missing == [], f"parts without sc_*.js in {SKIN_DIR}: {missing}"
