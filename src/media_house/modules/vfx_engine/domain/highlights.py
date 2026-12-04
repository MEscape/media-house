"""Which moments of an earlier video are worth a recap: the lines that carry the story.

A "previously" recap has a few seconds and must show what mattered, not what came first. Each
caption line of the earlier part is scored from its words: money and numbers, the shop and the
budget, superlatives, questions, short punchy sentences. The best ones that are far enough
apart become moments (the planner then cuts them fast). Pure: lines in, moments out.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass

from media_house.modules.vfx_engine.domain.montage import Moment


@dataclass(frozen=True, slots=True)
class Line:
    """One spoken sentence of the earlier video: its span in seconds and its words."""

    start: float
    end: float
    text: str


_MONEY = re.compile(r"\d|euro|€|budget|preis|rabatt|spar|kost|günstig|teuer", re.IGNORECASE)
_HYPE = re.compile(
    r"krass|geil|mega|wahnsinn|extrem|unglaublich|beste|größte|heftig|hammer|gewaltig|brutal",
    re.IGNORECASE,
)
_STORY = re.compile(
    r"warenkorb|finale|candy|pyro|bestell|prognose|geheimtipp|ergebnis|fazit|auspack|paket|"
    r"karton|silvester|feuerwerk|artikel",
    re.IGNORECASE,
)
#: A sentence this long is not a punchy line (words).
_PUNCHY_WORDS = 12


def score_line(text: str) -> float:
    """0..~6: how much a sentence carries of the story."""
    words = text.split()
    if len(words) < 3:
        return 0.0
    score = 0.0
    score += 2.0 if _MONEY.search(text) else 0.0
    score += 1.5 if _HYPE.search(text) else 0.0
    score += 1.5 if _STORY.search(text) else 0.0
    score += 1.0 if text.rstrip().endswith("?") else 0.0
    score += 0.5 if len(words) <= _PUNCHY_WORDS else -0.5 * (len(words) - _PUNCHY_WORDS) / 6
    return max(0.0, score)


def pick_highlights(
    lines: Sequence[Line], *, count: int, length: float = 1.5, min_apart: float = 20.0,
    skip_head: float = 0.0,
) -> list[Moment]:  # fmt: skip
    """The ``count`` best lines at least ``min_apart`` s from each other (the opening line is
    the hook of the earlier video and counts like any other), as moments of ``length`` s from the
    line's first word, in the order they were said."""
    ranked = sorted(
        (ln for ln in lines if ln.start >= skip_head),
        key=lambda ln: (-score_line(ln.text), ln.start),
    )
    chosen: list[Line] = []
    for ln in ranked:
        if score_line(ln.text) <= 0 or any(abs(ln.start - c.start) < min_apart for c in chosen):
            continue
        chosen.append(ln)
        if len(chosen) == count:
            break
    top = max((score_line(c.text) for c in chosen), default=1.0) or 1.0
    return [
        Moment(start=c.start, length=length, score=round(score_line(c.text) / top, 4))
        for c in sorted(chosen, key=lambda c: c.start)
    ]
