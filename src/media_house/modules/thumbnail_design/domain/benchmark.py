"""The quality benchmark: what the owner's reference thumbnail measures (design, not likeness).

The default is the owner's FEUERWERK x Lidl reference (``thumbnail-c81f166a``, 2026-11-17):
its picture statistics were measured with the same code that measures every rendered
thumbnail (``StudioRenderer.inspect``); its layout facts (head, product, logo, words) were
read from the picture by hand once and are recorded here. Another reference the owner marks
as the benchmark replaces the statistics (measured) and, when a vision model read it, the
layout facts; anything not read keeps the default.

What makes the reference work (the review team's checklist, translated from looking at it):
* one huge hero (~18 % of the frame) lit from behind, the brightest thing in the picture;
* a big face (head ~43 % of the frame height) looking at the camera, a hand pointing at the
  hero: face and object interact;
* the shop logo big and whole (~7 %), upright, glowing, near the top edge but not cut;
* three colourful firework bursts (gold, magenta) around logo and hero: the upper right is
  full of MEANINGFUL light, not decoration;
* one word (9 letters) spanning two thirds of the width, cap height ~16 % of the frame, white
  plus one yellow part, black stroke, on a yellow brush band, over the chest and the hero's
  foot (layering: words in front, hero, face, set);
* a lit set with depth instead of black: only ~7 % of the frame is near-black, cool blue
  ambient against warm gold highlights.
"""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import Final

from media_house.modules.thumbnail_design.domain.brief import JsonValue
from media_house.modules.thumbnail_design.domain.review import GRID_COLS, GRID_ROWS


@dataclass(frozen=True, slots=True, kw_only=True)
class Benchmark:
    name: str
    # -- measured picture statistics (the same keys as a render's measures)
    luma_mean: float
    colourfulness: float
    dark_share: float
    detail_mean: float
    #: Detail (edge energy) per 4x3 cell, row by row.
    cell_detail: tuple[float, ...]
    cell_colour: tuple[float, ...]
    # -- layout facts
    head_area: float  # head box share of the frame
    head_height: float  # head height share of the frame height
    hero_share: float
    logo_share: float
    text_cap: float  # cap height share of the frame height
    text_width: float  # words' width share of the frame width
    supporting: int  # meaningful secondary elements (logo, bursts, badges ...)
    interaction: bool  # the face points at / looks at the object
    source: str = "default"

    def stat(self, key: str) -> float:
        return float(getattr(self, key))

    def to_json(self) -> dict[str, JsonValue]:
        return {
            "name": self.name,
            "luma_mean": self.luma_mean,
            "colourfulness": self.colourfulness,
            "dark_share": self.dark_share,
            "detail_mean": self.detail_mean,
            "cell_detail": list(self.cell_detail),
            "cell_colour": list(self.cell_colour),
            "head_area": self.head_area,
            "head_height": self.head_height,
            "hero_share": self.hero_share,
            "logo_share": self.logo_share,
            "text_cap": self.text_cap,
            "text_width": self.text_width,
            "supporting": self.supporting,
            "interaction": self.interaction,
            "source": self.source,
        }

    @classmethod
    def from_json(cls, data: Mapping[str, JsonValue]) -> "Benchmark":
        base = OWNER_REFERENCE

        def num(key: str) -> float:
            v = data.get(key)
            return float(v) if isinstance(v, (int, float)) else base.stat(key)

        def cells(key: str, default: tuple[float, ...]) -> tuple[float, ...]:
            v = data.get(key)
            if isinstance(v, list) and len(v) == GRID_COLS * GRID_ROWS:
                return tuple(float(x) if isinstance(x, (int, float)) else 0.0 for x in v)
            return default

        sup = data.get("supporting")
        return cls(
            name=str(data.get("name") or base.name),
            luma_mean=num("luma_mean"),
            colourfulness=num("colourfulness"),
            dark_share=num("dark_share"),
            detail_mean=num("detail_mean"),
            cell_detail=cells("cell_detail", base.cell_detail),
            cell_colour=cells("cell_colour", base.cell_colour),
            head_area=num("head_area"),
            head_height=num("head_height"),
            hero_share=num("hero_share"),
            logo_share=num("logo_share"),
            text_cap=num("text_cap"),
            text_width=num("text_width"),
            supporting=int(sup) if isinstance(sup, int) else base.supporting,
            interaction=bool(data.get("interaction", base.interaction)),
            source=str(data.get("source") or "stored"),
        )

    def with_picture_stats(self, measures: Mapping[str, float], name: str) -> "Benchmark":
        """The measured statistics of another reference picture over these layout facts."""
        n = GRID_COLS * GRID_ROWS

        def cell(kind: str, default: tuple[float, ...]) -> tuple[float, ...]:
            keys = [f"cell:{r}{c}:{kind}" for r in range(GRID_ROWS) for c in range(GRID_COLS)]
            if all(k in measures for k in keys):
                return tuple(measures[k] for k in keys)
            return default if len(default) == n else (0.0,) * n

        return replace(
            self,
            name=name,
            luma_mean=measures.get("luma_mean", self.luma_mean),
            colourfulness=measures.get("colourfulness", self.colourfulness),
            dark_share=measures.get("dark_share", self.dark_share),
            detail_mean=measures.get("detail_mean", self.detail_mean),
            cell_detail=cell("detail", self.cell_detail),
            cell_colour=cell("colour", self.cell_colour),
            source="measured",
        )


#: The owner's reference (measured 2026-11-17 with ``StudioRenderer.inspect``; layout facts
#: read from the 1280x720 picture: head 250x310 px, product 573x285 px, logo 255x253 px,
#: caps 115 px over 860 px).
OWNER_REFERENCE: Final = Benchmark(
    name="FEUERWERK x Lidl (owner reference)",
    luma_mean=0.50,
    colourfulness=0.425,
    dark_share=0.07,
    detail_mean=0.428,
    cell_detail=(0.24, 0.22, 0.35, 0.54, 0.21, 0.25, 0.80, 0.62, 0.41, 0.50, 0.55, 0.45),
    cell_colour=(0.25, 0.24, 0.68, 0.48, 0.23, 0.25, 0.43, 0.36, 0.32, 0.30, 0.54, 0.46),
    head_area=0.084,
    head_height=0.43,
    hero_share=0.17,
    logo_share=0.07,
    text_cap=0.16,
    text_width=0.67,
    supporting=4,
    interaction=True,
    source="owner reference 2026-11-17",
)

#: The channel's own look keeps a black grid set (owner, 2026-11-15/17): darker than the
#: reference's lit room is intended, so brightness is compared with this allowance.
GRID_LOOK_DARK_ALLOWANCE: Final = 0.06
GRID_LOOK_LUMA_ALLOWANCE: Final = 0.12
