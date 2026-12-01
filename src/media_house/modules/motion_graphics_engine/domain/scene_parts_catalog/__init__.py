"""Catalog scene parts, one module per family (``catalog/motion_catalog.json`` groups).

Each module exports ``PARTS: tuple[ScenePart, ...]``; every part has a skin
``infrastructure/skins/sc_<name>.js`` built on ``scene_kit.js`` (one design system), a ``use``
line and ``fields`` so planners know when and how to fill it. Add a family by adding a module
and listing it here.
"""

from media_house.modules.motion_graphics_engine.domain.scene_part_model import ScenePart
from media_house.modules.motion_graphics_engine.domain.scene_parts_catalog import (
    charts,
    creator,
    fx,
    interface,
    paper,
    process,
    shorts,
    typography,
)

CATALOG_PARTS: tuple[ScenePart, ...] = (
    *charts.PARTS,
    *typography.PARTS,
    *interface.PARTS,
    *paper.PARTS,
    *process.PARTS,
    *creator.PARTS,
    *fx.PARTS,
    *shorts.PARTS,
)
