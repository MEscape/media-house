"""A stored graphics plan whose render failed is not a final answer."""

from types import SimpleNamespace
from typing import Any, cast

from media_house.modules.motion_graphics_engine.application.plan_graphics import _render_failed
from media_house.modules.motion_graphics_engine.domain.model import GraphicsPlan
from media_house.modules.motion_graphics_engine.domain.values import ItemStatus


def _plan(*items: tuple[ItemStatus, tuple[str, ...]]) -> GraphicsPlan:
    graphics = [
        SimpleNamespace(status=status, checks=[SimpleNamespace(code=c) for c in codes])
        for status, codes in items
    ]
    return cast(Any, SimpleNamespace(graphics=graphics))


def test_a_probe_timeout_or_crash_is_retried() -> None:
    assert _render_failed(_plan((ItemStatus.FALLBACK, ("render.probe_failed",))))
    assert _render_failed(_plan((ItemStatus.OK, ()), (ItemStatus.FALLBACK, ("render.failed",))))


def test_a_graphic_that_is_wrong_or_missing_is_not_retried() -> None:
    assert not _render_failed(_plan((ItemStatus.OK, ())))
    assert not _render_failed(_plan((ItemStatus.FALLBACK, ("layout.overflow",))))
    assert not _render_failed(_plan((ItemStatus.NOT_AVAILABLE, ("render.failed",))))
