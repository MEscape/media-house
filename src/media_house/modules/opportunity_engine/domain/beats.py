"""Semantic beats: graphics a model proposes for what is SAID, accepted only when grounded.

A language model reads the speech sentence by sentence (with the catalog of scene parts, the
products and brands of the video and the brief's own texts) and proposes, per sentence, the part
that would make it visual: a checklist for a list, a calendar for a date, a versus split for a
comparison, a photo focus when the speaker talks about a picture ... The model only proposes;
this module decides. A proposal is accepted only when

* the part exists and its required keys are filled,
* its anchor phrase is really spoken in that sentence (that is where the part appears),
* every text it would show is said in the sentence or its neighbours, or is a known name or a
  brief text (recogniser spellings are tolerated), and
* every number it would show is spoken there or stands in the brief's facts.

So a model can never put invented words or figures on screen. The rank grammar below finds
"Platz 3 ist Goldfinger", "Goldfinger ist auf Platz 3", "auf Rang drei landet Goldfinger" or
"die Nummer 3: Goldfinger" without any model. Pure.
"""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from difflib import SequenceMatcher

type Json = str | int | float | bool | list["Json"] | dict[str, "Json"] | None

#: Spec keys whose values are vocabulary of the part (an icon name, a style), not shown words.
#: Parts whose ``value`` is drawn as a counting figure.
_NUMBER_PARTS = frozenset({"stat"})
_VOCABULARY_KEYS = frozenset(
    {"icon", "icons", "style", "variant", "tone", "shape", "kind", "mode", "side", "align",
     "unit", "color", "colour", "accent", "direction", "layout", "image", "images", "beats",
     "region", "regions", "x", "y", "w", "h", "box", "emoji", "state", "checked", "done", "type"}
)  # fmt: skip
_NUMBER_WORDS = {
    "eins": 1, "ein": 1, "eine": 1, "erste": 1, "ersten": 1, "zwei": 2, "zweite": 2, "drei": 3,
    "dritte": 3, "vier": 4, "vierte": 4, "fünf": 5, "fuenf": 5, "fünfte": 5, "sechs": 6,
    "sechste": 6, "sieben": 7, "siebte": 7, "acht": 8, "achte": 8, "neun": 9, "neunte": 9,
    "zehn": 10, "zehnte": 10, "elf": 11, "zwölf": 12,
}  # fmt: skip
_RANK_WORDS = ("platz", "rang", "nummer", "nr", "position", "neuheit", "top")
_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


@dataclass(frozen=True, slots=True)
class Word:
    text: str
    start: float
    end: float


@dataclass(frozen=True, slots=True)
class Sentence:
    index: int
    words: tuple[Word, ...]

    @property
    def start(self) -> float:
        return self.words[0].start

    @property
    def end(self) -> float:
        return self.words[-1].end

    @property
    def text(self) -> str:
        return " ".join(w.text for w in self.words)


@dataclass(frozen=True, slots=True)
class PartInfo:
    name: str
    stage: str
    required: tuple[str, ...]
    use: str = ""
    fields: tuple[tuple[str, str], ...] = ()
    images: tuple[int, int] = (0, 0)


@dataclass(frozen=True, slots=True)
class Beat:
    part: str
    stage: str
    at: float
    duration: float
    spec: dict[str, Json]
    sentence: int
    reason: str
    products: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Known:
    """What may be shown without being said in the sentence: names and the brief's texts."""

    names: tuple[str, ...] = ()
    texts: tuple[str, ...] = ()
    numbers: frozenset[str] = field(default_factory=frozenset)


def fold(text: str) -> str:
    t = text.casefold().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    return " ".join(re.sub(r"[^a-z0-9,.%€]+", " ", t).split())


def _num(text: str) -> str:
    """A number in one form ("19,99" -> "19.99", "1.648" -> "1648")."""
    t = text.replace(" ", "")
    if re.fullmatch(r"\d{1,3}(\.\d{3})+", t):
        t = t.replace(".", "")
    return t.replace(",", ".").rstrip(".").lstrip("0") or "0"


def numbers_in(text: str) -> set[str]:
    out = {_num(m.group(0)) for m in _NUMBER.finditer(text)}
    for w in fold(text).split():
        if w in _NUMBER_WORDS:
            out.add(str(_NUMBER_WORDS[w]))
    return out


def sentences(words: Sequence[Word], *, pause: float = 0.8) -> list[Sentence]:
    """Sentences from timed words: a full stop/question/exclamation mark, or a long pause."""
    out: list[Sentence] = []
    cur: list[Word] = []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        if nxt is None or w.text.rstrip().endswith((".", "!", "?")) or nxt.start - w.end > pause:
            out.append(Sentence(len(out), tuple(cur)))
            cur = []
    return out


def _similar(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


def find_phrase(sentence: Sentence, phrase: str) -> int | None:
    """Index of the word where ``phrase`` starts in the sentence (each word fuzzy >= 0.8)."""
    want = fold(phrase).split()
    said = [fold(w.text) for w in sentence.words]
    if not want:
        return None
    for i in range(len(said) - len(want) + 1):
        if all(_similar(a, b) >= 0.8 for a, b in zip(said[i : i + len(want)], want, strict=True)):
            return i
    return None


def _leaves(spec: Json, key: str = "") -> list[tuple[str, Json]]:
    if isinstance(spec, dict):
        return [x for k, v in spec.items() for x in _leaves(v, k)]
    if isinstance(spec, list):
        return [x for v in spec for x in _leaves(v, key)]
    return [(key, spec)]


def _grounded_text(text: str, window: str, known: Known) -> bool:
    t = fold(text)
    if not t or t in window:
        return True
    pool = [fold(x) for x in (*known.names, *known.texts)]
    if any(t == p or t in p for p in pool):
        return True
    # every content word said nearby or in a known text (recogniser spellings tolerated)
    vocab = set(window.split()) | {w for p in pool for w in p.split()}
    words = [
        w for w in t.split() if len(w) > 3 and not w.replace(",", "").replace(".", "").isdigit()
    ]
    return all(w in vocab or any(_similar(w, v) >= 0.85 for v in vocab) for w in words)


def ground(
    raw: Mapping[str, Json],
    said: Sequence[Sentence],
    parts: Mapping[str, PartInfo],
    known: Known,
    *,
    forbidden: frozenset[str] = frozenset(),
) -> Beat | str:
    """The accepted beat, or why the proposal is refused."""
    name = raw.get("part")
    if not isinstance(name, str) or name not in parts:
        return f"unknown part {name!r}"
    if name in forbidden:
        return f"part {name} is forbidden by the brief"
    info = parts[name]
    index = raw.get("sentence")
    if not isinstance(index, int) or not 0 <= index < len(said):
        return f"no sentence {index!r}"
    spec = raw.get("spec")
    if not isinstance(spec, dict):
        return "spec must be an object"
    missing = [k for k in info.required if spec.get(k) in (None, "", [], {})]
    if missing:
        return f"{name}: required {missing} empty"
    # a figure part draws a number: "fast ein Drittel" would count up to 0 on screen
    if name in _NUMBER_PARTS and not re.search(r"\d", str(spec.get("value", "1"))):
        return f"{name}: value {spec.get('value')!r} has no figure"
    sentence = said[index]
    anchor = raw.get("anchor")
    at = find_phrase(sentence, anchor) if isinstance(anchor, str) else None
    if at is None:
        return f"anchor {anchor!r} is not said in sentence {index}"
    lo, hi = max(0, index - 1), min(len(said), index + 2)
    window_text = " ".join(s.text for s in said[lo:hi])
    window = fold(window_text)
    spoken_numbers = numbers_in(window_text) | set(known.numbers)
    for key, value in _leaves(spec):
        if key in _VOCABULARY_KEYS or isinstance(value, bool) or value is None:
            continue
        if isinstance(value, int | float):
            if _num(str(value)) not in spoken_numbers and key not in {"total", "index"}:
                return f"{name}: number {value} ({key}) is not said"
            continue
        text = str(value)
        for n in numbers_in(text):
            if n not in spoken_numbers:
                return f"{name}: figure {n} in {text!r} is not said"
        if not _grounded_text(text, window, known):
            return f"{name}: {text!r} is not said"
    products = tuple(
        n for n in known.names if fold(n) in fold(" ".join(str(v) for _, v in _leaves(spec)))
    )
    stage_len = {"full": 4.5, "band": 3.2}.get(info.stage, 3.6)
    want = raw.get("duration")
    duration = min(7.0, max(2.0, float(want))) if isinstance(want, int | float) else stage_len
    return Beat(
        part=name,
        stage=info.stage,
        at=round(sentence.words[at].start + 0.1, 3),
        duration=round(duration, 2),
        spec=dict(spec),
        sentence=index,
        reason=str(raw.get("why") or "semantic beat"),
        products=products,
    )


# --- ranks without a model ----------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class RankMention:
    entity: str
    rank: int
    word: Word


def _rank_number(token: str) -> int | None:
    t = fold(token).strip(".:")
    if t.isdigit():
        return int(t)
    return _NUMBER_WORDS.get(t)


def ranks(said: Sequence[Sentence], entities: Sequence[str]) -> list[RankMention]:
    """Every "rank N <-> entity" stated in one sentence, in either order:
    "Platz 3 ist Goldfinger", "Goldfinger ist auf Platz 3", "auf Rang drei landet die Goldfinger",
    "Nummer 3: Goldfinger", "Neuheit drei, Power Circus". The entity nearest the rank wins."""
    out: list[RankMention] = []
    for s in said:
        folded = [fold(w.text) for w in s.words]
        rank_at = [
            (i, n)
            for i, w in enumerate(folded)
            if w.strip(".:") in _RANK_WORDS
            and i + 1 < len(folded)
            and (n := _rank_number(folded[i + 1])) is not None
        ]
        if not rank_at:
            continue
        names = []
        for e in entities:
            parts = fold(e).split()
            for i in range(len(folded) - len(parts) + 1):
                window = " ".join(folded[i : i + len(parts)])
                if window == " ".join(parts) or (
                    len(window) > 4 and _similar(window, " ".join(parts)) >= 0.86
                ):
                    names.append((i, e))
        for i, n in rank_at:
            if not names:
                continue
            j, e = min(names, key=lambda x: abs(x[0] - i))
            if abs(j - i) <= 8:
                out.append(RankMention(e, n, s.words[min(i, j)]))
    return out
