"""Which stretch of a shop screen recording shows the article the speaker names.

A shop recording visits one page per article. The recording's own capture knows when each page is
on screen. A cover shot of a passage that names an article must be that article's page: a loose
text match once showed the Agathia page while the speaker said "Mephisto". Pure: names in, windows
out.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from difflib import SequenceMatcher

#: Makers and product words that every article of a kind shares: no help in telling articles apart.
_GENERIC = frozenset(
    {
        "albert", "argento", "lesli", "pyroland", "blackboxx", "funke", "weco", "schuss",
        "feuerwerk", "batterie", "feuerwerkverbund", "schachtel", "beutel", "groß", "gross",
        "raketensortiment", "teiliges", "caliber", "kaliber", "der", "die", "das", "und",
    }
)  # fmt: skip
_WORD = re.compile(r"[a-zäöüß]+")
#: A spoken word is the article's name when it is this close to one of its distinctive words.
_SIMILAR = 0.8
_MIN_LENGTH = 4


@dataclass(frozen=True, slots=True)
class ProductPage:
    """An article and the stretch (seconds of the recording) its page is on screen."""

    asset_id: str
    name: str
    start: float
    end: float


def distinctive_words(name: str) -> tuple[str, ...]:
    """The words of an article's name that tell it from the others ("Argento Agathia 10-Schuss-
    Feuerwerk-Batterie": agathia)."""
    return tuple(
        w for w in _WORD.findall(name.casefold()) if len(w) >= _MIN_LENGTH and w not in _GENERIC
    )


def named_pages(passage: str, pages: Sequence[ProductPage]) -> list[ProductPage]:
    """The pages of the articles the passage names (a spoken word close to a distinctive word of
    the name: "Ahsoka" is Asoka, "Eidos" is Aidos), in the order of the recording."""
    spoken = _WORD.findall(passage.casefold())
    found: list[ProductPage] = []
    for page in pages:
        words = distinctive_words(page.name)
        if words and any(
            SequenceMatcher(None, w, s).ratio() >= _SIMILAR for w in words for s in spoken
        ):
            found.append(page)
    return sorted(found, key=lambda p: p.start)
