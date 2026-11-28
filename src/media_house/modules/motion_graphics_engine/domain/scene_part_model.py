"""The shape of a scene part (see ``scene_parts.py`` for the registry). Pure."""

from dataclasses import dataclass
from enum import StrEnum


class Stage(StrEnum):
    SIDE = "side"
    BAND = "band"
    FULL = "full"
    #: a transparent full-frame VFX layer over the footage (does not hide the speaker)
    OVERLAY = "overlay"


@dataclass(frozen=True, slots=True, kw_only=True)
class ScenePart:
    name: str
    stage: Stage
    #: Keys the spec must carry (non-empty).
    required: tuple[str, ...]
    #: Pictures the part draws (``images`` of the order): (min, max).
    images: tuple[int, int] = (0, 0)
    note: str = ""
    #: When a planner should pick it (a sentence a model reads: what is SAID that it shows).
    use: str = ""
    #: Every spec key with a one-line description (required ones included), for planners.
    fields: tuple[tuple[str, str], ...] = ()
    #: Motion catalog entries (``catalog/motion_catalog.json`` ids) this part realises.
    catalog: tuple[str, ...] = ()


def part(
    name: str,
    stage: Stage,
    required: tuple[str, ...],
    note: str,
    images: tuple[int, int] = (0, 0),
    *,
    use: str = "",
    fields: tuple[tuple[str, str], ...] = (),
    catalog: tuple[str, ...] = (),
) -> ScenePart:
    return ScenePart(
        name=name, stage=stage, required=required, images=images, note=note, use=use,
        fields=fields, catalog=catalog,
    )  # fmt: skip
