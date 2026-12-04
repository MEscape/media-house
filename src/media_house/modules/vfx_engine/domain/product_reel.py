"""Products said in a take, found again in the recordings that show them.

A list read aloud ("Funke Honey Badger 5 Euro. Argento Shell Rockets 38mm. 15,08 Euro.") names a
product and then its price. Each product is looked up by its name in the words of the long
recordings (where it is unboxed and held up when it is named), so a Short can show the real
product for every product it says. Pure: words in, times out. The recogniser spells names
differently every time, so the match is by similar tokens, not by equal text.
"""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from difflib import SequenceMatcher
from itertools import pairwise

#: A word the recogniser times: (text, start, end).
Word = tuple[str, float, float]

_PRICE = re.compile(r"^\d+([.,]\d+)?[.,]?$")
#: Words that count in a name; the rest (counts, fillers, units) is dropped.
_SKIP = frozenset(
    [
        *[
            "jeweils",
            "zweimal",
            "dreimal",
            "viermal",
            "einmal",
            "noch",
            "dann",
            "und",
            "der",
            "die",
            "das",
            "den",
            "dem",
            "von",
            "mit",
        ],
        *["für", "insgesamt", "packung", "packungen", "schachtel", "euro", "cent", "ca", "circa"],
    ]
)
_MIN_TOKEN = 3
_SAME = 0.82


@dataclass(frozen=True, slots=True)
class ProductLine:
    """A product named in a take and the time its sentence runs."""

    name: str
    start: float
    end: float
    #: When the name's own words are said (the price and the lead-in lie outside).
    name_start: float = 0.0
    name_end: float = 0.0
    name_words: tuple[Word, ...] = ()


@dataclass(frozen=True, slots=True)
class Hit:
    """Where a product is shown: the recording's key and the second its name is said there."""

    take: str
    at: float
    score: float


def tokens(text: str) -> list[str]:
    """The telling words of ``text``: lower case, letters and digits only, no filler."""
    out = []
    for raw in re.split(r"\s+", text.lower()):
        word = re.sub(r"[^\w]", "", raw)
        if len(word) >= _MIN_TOKEN and word not in _SKIP and not _PRICE.match(word):
            out.append(word)
    return out


def _is_price(sentence: Sequence[Word], j: int) -> bool:
    """A price: a figure with a decimal comma or a euro sign, or one followed by "Euro" ("5 Euro").
    A bare count ("2 Tiger Bomb", "38mm") is not one."""
    text = sentence[j][0].strip().strip(".!?")
    if not _PRICE.match(text.strip(",€")) and not text.endswith("€"):
        return False
    if "," in text or "€" in text or "�" in text:
        return True
    nxt = sentence[j + 1][0].lower() if j + 1 < len(sentence) else ""
    return nxt.startswith(("euro", "€"))


def product_lines(words: Sequence[Word]) -> list[ProductLine]:
    """The sentences that name a product and give its price: the words from the end of the
    sentence before up to the price figure, e.g. "Agento Nobile Batterie 5,84€" -> a line. The
    recogniser often puts the price in a sentence of its own ("Shell Rockets 38mm. 15,08 Euro."):
    then the sentence before is the name. A line starts with the first of the unpriced sentences
    just before it ("Alle vier Siebenschüsser von Albert. Asuka, Aion. Jeweils 3,78 Euro."), so
    leaving the line out leaves no stray half of it."""
    lines: list[ProductLine] = []
    begin = 0
    unpriced: list[Sequence[Word]] = []
    for i, (text, _start, end) in enumerate(words):
        if not text.strip().endswith((".", "!", "?")):
            continue
        sentence = words[begin : i + 1]
        begin = i + 1
        figures = [j for j in range(len(sentence)) if _is_price(sentence, j)]
        if not figures:
            unpriced.append(sentence)
            continue
        name_words = list(sentence[: figures[0]])
        first = sentence[0][1] if not unpriced else unpriced[0][0][1]
        if not tokens(" ".join(t for t, _s, _e in name_words)) and unpriced:
            name_words = list(unpriced[-1])  # the price stands alone
        unpriced = []
        name = " ".join(t for t, _s, _e in name_words)
        if tokens(name):
            lines.append(
                ProductLine(
                    name.strip(" ,."),
                    first,
                    end,
                    name_words[0][1],
                    name_words[-1][2],
                    tuple(name_words),
                )
            )
    return lines


#: Words that carry no product at the edges of a name (counts, links, a price's lead-in).
_EDGE = frozenset(
    [
        *[
            "jeweils",
            "zweimal",
            "dreimal",
            "viermal",
            "einmal",
            "noch",
            "dann",
            "und",
            "der",
            "die",
            "das",
            "den",
            "dem",
            "von",
            "mit",
            "für",
        ],
        *[
            "ebenfalls",
            "auch",
            "wir",
            "haben",
            "ist",
            "dabei",
            "ein",
            "einen",
            "eine",
            "ca",
            "circa",
            "insgesamt",
        ],
    ]
)


def frequent(lines: Sequence[ProductLine], at: int = 2) -> frozenset[str]:
    """Telling words in ``at`` or more names: a make ("Argento", "Funke"), not a product."""
    count: dict[str, int] = {}
    for line in lines:
        for token in set(tokens(line.name)):
            count[token] = count.get(token, 0) + 1
    return frozenset(t for t, n in count.items() if n >= at)


def _plain(text: str) -> str:
    return re.sub(r"[^\w]", "", text.lower())


def distinct_words(line: ProductLine, makes: frozenset[str], longest: float = 1.4) -> list[Word]:
    """The words of the name that name the product: the make, counts and links at its edges
    are dropped, and a long name is cut to ``longest`` seconds (its head)."""
    words = list(line.name_words)

    def junk(w: Word) -> bool:
        plain = _plain(w[0])
        return not plain or plain in _EDGE or plain in makes or plain.isdigit()

    while len(words) > 1 and junk(words[0]):
        words.pop(0)
    while len(words) > 1 and junk(words[-1]):
        words.pop()
    out: list[Word] = []
    for w in words:
        if out and w[2] - out[0][1] > longest:
            break
        out.append(w)
    return out


def find_phrase(words: Sequence[Word], phrase: str) -> tuple[float, float] | None:
    """The time the first run of ``words`` that reads as ``phrase`` (letters and digits only, any
    case) runs, or ``None``."""
    wanted = [w for w in (re.sub(r"[^\w]", "", t.lower()) for t in phrase.split()) if w]
    spoken = [re.sub(r"[^\w]", "", t.lower()) for t, _s, _e in words]
    for i in range(len(spoken) - len(wanted) + 1):
        if spoken[i : i + len(wanted)] == wanted:
            return words[i][1], words[i + len(wanted) - 1][2]
    return None


def _close(a: str, b: str) -> float:
    return 1.0 if a == b else SequenceMatcher(None, a, b).ratio()


def _alike(token: str, word: str) -> float:
    """How alike a wanted token and a spoken word are ("bomb" lies in "tigerbomb")."""
    if len(token) >= 4 and len(word) >= 4 and (token in word or word in token):
        return max(0.9, _close(token, word))
    return _close(token, word)


def find_product(
    name: str, takes: Mapping[str, Sequence[Word]], *, minimum: float = 0.6
) -> Hit | None:
    """The best place any recording says ``name``: a window of its words whose tokens are
    similar to the name's (every telling token of the name must have a similar one). The score
    is the share of tokens found, weighted by how alike they are; ``None`` below ``minimum``."""
    wanted = tokens(name)
    if not wanted:
        return None
    best: Hit | None = None
    for key, words in takes.items():
        spoken = [(re.sub(r"[^\w]", "", t.lower()), s) for t, s, _e in words]
        span = len(wanted) + 2
        for i in range(len(spoken)):
            window = [w for w, _s in spoken[i : i + span] if w]
            # "Tape Match" is said for "Tapematch": two words also count as one
            window += [a + b for a, b in pairwise(window)]
            score = 0.0
            for token in wanted:
                like = max((_alike(token, w) for w in window), default=0.0)
                score += like if like >= _SAME else 0.0
            score /= len(wanted)
            if score >= minimum and (best is None or score > best.score + 1e-9):
                best = Hit(key, spoken[i][1], round(score, 3))
    return best


def find_products(
    name: str, takes: Mapping[str, Sequence[Word]], *, top: int = 4, minimum: float = 0.6
) -> list[Hit]:
    """The ``top`` best places any recording says ``name``, best first, none within 6 seconds of
    a better one of the same recording (the same breath is one place, not two)."""
    wanted = tokens(name)
    if not wanted:
        return []
    found: list[Hit] = []
    for key, words in takes.items():
        spoken = [(re.sub(r"[^\w]", "", t.lower()), s) for t, s, _e in words]
        span = len(wanted) + 2
        for i in range(len(spoken)):
            window = [w for w, _s in spoken[i : i + span] if w]
            window += [a + b for a, b in pairwise(window)]
            score = sum(
                like if (like := max((_alike(t, w) for w in window), default=0.0)) >= _SAME else 0.0
                for t in wanted
            ) / len(wanted)
            if score >= minimum:
                found.append(Hit(key, spoken[i][1], round(score, 3)))
    found.sort(key=lambda h: -h.score)
    out: list[Hit] = []
    for hit in found:
        if all(h.take != hit.take or abs(h.at - hit.at) >= 6.0 for h in out):
            out.append(hit)
        if len(out) == top:
            break
    return out


def body_layout(lengths: Sequence[float], overlap: float) -> list[float]:
    """Where each name starts when it begins ``overlap`` seconds before the one before ends (at
    most half of that name: a short name is never buried)."""
    starts: list[float] = []
    cursor = 0.0
    for length in lengths:
        starts.append(cursor)
        cursor += length - min(overlap, length / 2)
    return starts


def spread(hits: Sequence[Hit]) -> list[Hit]:
    """The hits in the order of the lines, none twice on the same second of one recording."""
    out: list[Hit] = []
    for hit in hits:
        if any(h.take == hit.take and abs(h.at - hit.at) < 1.0 for h in out):
            continue
        out.append(hit)
    return out


def apart(starts: Sequence[float]) -> bool:
    """True when the starts are in order (a reel that jumps back is a bug of the matching)."""
    return all(a <= b for a, b in pairwise(starts))
