"""Craft skins: which kinds get one, the params are plain deterministic JSON, the composer is
deterministic and every skin file exists, registers a timeline and uses only the kit."""

import json
import re

from media_house.core.domain import Rational
from media_house.modules.motion_graphics_engine.application.ports import FontAsset, SkinScene
from media_house.modules.motion_graphics_engine.domain.engine import build
from media_house.modules.motion_graphics_engine.domain.model import (
    DataPoint,
    GraphicContent,
    SpecLine,
)
from media_house.modules.motion_graphics_engine.domain.skins import (
    face_roles,
    plan_skin,
    room_for_skin,
    skin_name,
)
from media_house.modules.motion_graphics_engine.domain.values import (
    ChartKind,
    EventKind,
    GraphicKind,
)
from media_house.modules.motion_graphics_engine.infrastructure.skin_composer import (
    SKIN_DIR,
    compose_skin,
    compose_skin_document,
    known_skins,
)
from tests.unit.motion_graphics_engine.helpers import facts, metrics, request, settings

K = GraphicKind


def _built(kind: GraphicKind, content: GraphicContent, **kw: object):  # type: ignore[no-untyped-def]
    return build(request(kind, content, **kw), facts(), metrics(), {}, settings())


def test_every_skin_the_planner_names_has_scene_code() -> None:
    names = {
        skin_name(request(k, GraphicContent(variant=v, chart=c)))
        for k, v, c in [
            (K.RANK_CARD, "", None),
            (K.SPEC_CARD, "showcase", None),
            (K.SPEC_CARD, "", None),
            (K.PRICE_TAG, "", None),
            (K.STRIKE_VALUE, "", None),
            (K.CALLOUT, "", None),
            (K.CHART, "", ChartKind.COUNTER),
            (K.TIMELINE, "", None),
            (K.COMPARISON_MATRIX, "", None),
            (K.URL_CARD, "", None),
            (K.PRODUCT_STICKER, "", None),
            (K.SILHOUETTE_TEASER, "", None),
        ]
    }
    assert None not in names
    assert names <= set(known_skins())


def test_kinds_without_a_skin_keep_the_flat_template() -> None:
    for kind in (K.CAPTION, K.END_SCREEN, K.SPONSOR_LABEL, K.TRANSITION_OVERLAY, K.LOGO_STING):
        assert skin_name(request(kind)) is None
    assert skin_name(request(K.RANK_CARD, GraphicContent(variant="intro"))) == "product_showcase"


def test_params_are_json_deterministic_and_keep_the_planners_zone_and_timing() -> None:
    b = _built(
        K.SPEC_CARD,
        GraphicContent(
            headline="Pure Impact",
            price_text="79,99 €",
            specs=(SpecLine(label="Schuss", value="187"), SpecLine(label="Höhe", value="40 m")),
        ),
    )
    comp, anim, span = b.parts()
    a = plan_skin(b.request, comp, anim, span, facts())
    again = plan_skin(b.request, comp, anim, span, facts())
    assert a is not None and again is not None
    assert a.digest() == again.digest()
    assert a.params["zone"] == {
        "left": comp.rect.left,
        "top": comp.rect.top,
        "width": comp.rect.width,
        "height": comp.rect.height,
    }
    assert a.params["duration"] == float(span.duration.numerator) / span.duration.denominator
    assert a.params["content"]["specs"] == [["Schuss", "187"], ["Höhe", "40 m"]]  # type: ignore[index]
    json.dumps(a.params)  # plain JSON only


def test_impact_follows_the_planned_enter_peak_so_the_sound_stays_locked() -> None:
    b = _built(K.PRICE_TAG, GraphicContent(price_cents=7999, price_text="79,99 €"))
    comp, anim, span = b.parts()
    plan = plan_skin(b.request, comp, anim, span, facts())
    assert plan is not None
    peaks = [e for e in anim.events if e.kind is EventKind.ENTER_PEAK]
    expected = float(peaks[0].local_at.numerator) / peaks[0].local_at.denominator
    assert (
        abs(
            float(plan.params["impact"])
            - min(max(expected, 0.12), float(plan.params["duration"]) * 0.5)
        )
        < 1e-6
    )  # type: ignore[arg-type]


def test_counter_carries_the_supplied_figure_unaltered() -> None:
    b = _built(
        K.CHART,
        GraphicContent(
            chart=ChartKind.COUNTER,
            data=(DataPoint(label="Brenndauer", value=Rational(140, 1), unit="Sekunden"),),
        ),
    )
    comp, anim, span = b.parts()
    plan = plan_skin(b.request, comp, anim, span, facts())
    assert plan is not None and plan.skin == "counter"
    assert plan.params["content"]["data"] == [["Brenndauer", 140.0, "Sekunden"]]  # type: ignore[index]


def test_face_roles_resolve_to_faces_the_style_ships() -> None:
    keys = {f.key for f in facts().faces}
    roles = face_roles(facts())
    assert set(roles) == {"display", "heavy", "body", "text", "regular"}
    assert set(roles.values()) <= keys


def _scene(skin: str, params: dict) -> SkinScene:  # type: ignore[type-arg]
    return SkinScene(
        skin=skin, params=params, fps=Rational(30, 1), frames=90, width=1920, height=1080
    )


def test_composer_is_deterministic_and_registers_the_timeline() -> None:
    params = {"w": 1920, "h": 1080, "duration": 3.0, "impact": 0.3, "seed": 5}
    fonts: tuple[FontAsset, ...] = ()
    for skin in known_skins():
        one = compose_skin_document(_scene(skin, params), fonts)
        two = compose_skin_document(_scene(skin, dict(params)), fonts)
        assert one == two
        assert 'window.__timelines["mg"] = tl' in one
        assert "tl.progress(1).progress(0)" in one  # random-access seeks stay exact
        assert f'SKINS["{skin}"](P, K, tl)' in one
    assert (
        compose_skin(_scene("sticker", params), fonts).digest
        == compose_skin(_scene("sticker", params), fonts).digest
    )


def test_skin_code_is_deterministic_by_construction() -> None:
    """No clock, no unseeded randomness, no network in any skin."""
    for path in SKIN_DIR.glob("*.js"):
        code = path.read_text(encoding="utf-8")
        assert "Math.random" not in code, path.name
        assert "Date.now" not in code and "new Date" not in code, path.name
        assert not re.search(r"https?://(?!www\.w3\.org/)", code), (
            path.name
        )  # only the SVG namespace
        assert "fetch(" not in code, path.name


def test_a_small_landscape_zone_grows_into_its_own_side_band_never_across_the_middle() -> None:
    b = _built(K.PRICE_TAG, GraphicContent(price_cents=7999, price_text="79,99 €"))
    comp, _, _ = b.parts()
    zone = room_for_skin(comp)
    assert zone["width"] >= comp.rect.width and zone["height"] >= comp.rect.height  # type: ignore[operator]
    left_side = comp.rect.left + comp.rect.width / 2 < comp.width / 2
    if left_side:
        assert zone["left"] + zone["width"] <= 0.4 * comp.width  # type: ignore[operator]
    else:
        assert zone["left"] >= 0.6 * comp.width  # type: ignore[operator]
