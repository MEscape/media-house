"""Count the comic vocabulary in a skin's scene code (``skins/*.js``)."""

import re
from pathlib import Path

from media_house.modules.style_gate.domain.model import StyleFacts

_BACK = re.compile(r"back\.(?:out|in|inOut)\(\s*([\d.]+)")
_STROKE = re.compile(r"webkitTextStroke:\s*[\"'](\d+(?:\.\d+)?)px")
_BORDER = re.compile(r"border:\s*[\"'](\d+(?:\.\d+)?)px solid")
_EDGE = re.compile(r"0 0 0 \d+px #fff", re.IGNORECASE)
_EMOJI = re.compile("[\U0001f300-\U0001faff☀-➿]")


_COMMENTS = re.compile(r"/\*.*?\*/|(?<!:)//[^\n]*", re.DOTALL)


def scan_source(name: str, source: str, *, brand_moment: bool = False) -> StyleFacts:
    source = _COMMENTS.sub(" ", source)  # a comment that says "no burst" is not a burst
    low = source.lower()
    backs = [float(x) for x in _BACK.findall(source)]
    strokes = [float(x) for x in _STROKE.findall(source) + _BORDER.findall(source)]
    return StyleFacts(
        name=name,
        brand_moment=brand_moment,
        boil_or_wobble=len(re.findall(r"boil|wobble", low)),
        halftone=low.count("halftone"),
        squash_stretch=low.count("squash"),
        comic_burst=len(re.findall(r"burst", low)),
        elastic_or_bounce=len(re.findall(r"elastic|bounce", low)),
        shake=source.count("K.shake"),
        sparks=source.count("K.sparks"),
        back_overshoot=max(backs, default=0.0),
        outline_px=max(strokes, default=0.0),
        sticker_edge=len(_EDGE.findall(source)),
        display_face=len(re.findall(r"""font\(\s*["']display["']\s*\)""", source)),
        emoji=len(_EMOJI.findall(source)),
    )


def scan_dir(skin_dir: Path, *, brand: frozenset[str] = frozenset()) -> list[StyleFacts]:
    out: list[StyleFacts] = []
    for p in sorted(skin_dir.glob("*.js")):
        if p.name == "kit.js":
            continue
        out.append(scan_source(p.stem, p.read_text(encoding="utf-8"), brand_moment=p.stem in brand))
    return out
