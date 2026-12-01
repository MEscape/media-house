"""Cut list and word timeline of a graphics-first Short.

A Short is a list of speech segments of the source (start, end in source seconds). The cut keeps only
those, back to back (jump cuts); every word of the transcript lands at its new time.
"""

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Cut:
    src_start: float
    src_end: float
    start: float  # position in the Short

    @property
    def end(self) -> float:
        return self.start + (self.src_end - self.src_start)


@dataclass(frozen=True)
class Word:
    text: str
    start: float  # new time
    end: float
    cut: int


def build(words_json: Path, segments: list[tuple[float, float]],
          fixes: dict[int, tuple[float, float]] | None = None) -> tuple[list[Cut], list[Word]]:
    raw = json.loads(words_json.read_text(encoding="utf-8"))
    for i, (s, e) in (fixes or {}).items():
        raw[i]["s"], raw[i]["e"] = s, e
    cuts, t = [], 0.0
    for a, b in segments:
        cuts.append(Cut(a, b, t))
        t += b - a
    out: list[Word] = []
    for w in raw:
        mid = (w["s"] + w["e"]) / 2
        for i, c in enumerate(cuts):
            if c.src_start - 0.05 <= mid <= c.src_end + 0.05:
                s = max(c.start, c.start + w["s"] - c.src_start)
                e = min(c.end, c.start + w["e"] - c.src_start)
                out.append(Word(w["w"], round(s, 3), round(max(e, s + 0.05), 3), i))
                break
    return cuts, out


def at(words: list[Word], text: str, nth: int = 0, end: bool = False) -> float:
    """New time of the nth word whose text contains ``text`` (case-insensitive)."""
    key = text.lower()
    hits = [w for w in words if w.text.lower().strip(".,?!;:-") == key]
    hits = hits or [w for w in words if key in w.text.lower()]
    w = hits[nth]
    return w.end if end else w.start
