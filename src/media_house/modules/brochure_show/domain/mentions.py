"""Which brochure product the speaker is talking about, and when.

Speech is matched against the brochure itself, not against a keyword list:

* NAMES: a run of 1-5 spoken words is compared with every product name, squashed ("Thunder
  King zwölf" ~ "thunderking12", "Wolkenkratzer" ~ "wolken kratzer"). A shortened name counts
  when the spoken part is a distinctive piece of it ("Greater Lion" for "Greater Lion Display
  Box", "Thunder Kong" for "Thunder Kong Extreme"); a piece that is an everyday word
  ("Sturm", "Wunderbar") must be the whole name and needs the product's page context or price.
* PRICES: "19,99" / "neunzehn neunundneunzig" / "19 Euro 99" spoken near a candidate confirms it;
  a price alone names the product only when exactly one product of the current page has it.
* PAGES: "Seite 13" moves to that page.
* CONTEXT: a name printed in two brochures (the same battery under two names, or the same
  name twice) is resolved to the brochure and page already on screen.

Every mention carries its score and the evidence it rests on, so a wrong match can be traced.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from difflib import SequenceMatcher

from media_house.modules.brochure_show.domain.model import Box, Brochure, BrochureItem
from media_house.modules.brochure_show.domain.names import fold, number_word, squash


@dataclass(frozen=True, slots=True)
class Word:
    text: str
    start: float
    end: float


@dataclass(frozen=True, slots=True)
class Mention:
    """``item_id`` is ``None`` for a page reference (``page`` then says which)."""

    brochure_id: str
    page: int
    item_id: str | None
    start: float
    end: float
    score: float
    evidence: str
    #: For a page-text mention: the printed words' box on the page (shares of the page).
    region: Box | None = None


@dataclass(frozen=True, slots=True)
class _Entry:
    brochure_id: str
    order: int
    item: BrochureItem
    squashed: str
    tokens: tuple[str, ...]
    aliases: tuple[str, ...]


#: Everyday German words a product may be named after: alone they are no evidence.
COMMON_WORDS = frozenset(
    fold(w)
    for w in (
        "sturm", "wunderbar", "orc", "orcs", "tiroler", "games", "toxic", "outburst", "flash",
        "plasma", "capri", "matrix", "neon", "gold", "king", "kong", "power", "box", "pyro",
        "game", "over", "space", "warrior", "lion", "zone", "red", "code", "mystery", "rockets",
        "raketen", "fontaenen", "vulkan", "batterie", "single", "shots", "shot", "teile",
        "extreme", "display", "show", "total", "mega", "super", "gigant", "glitzer", "bunt",
        "silber", "gewitter", "kobold", "party", "neu", "acryl", "akira", "bombenrohre",
        "bombenrohr", "boeller", "crackling", "highlight", "verbund", "kiste",
    )
)  # fmt: skip
#: Below this a name match is not taken.
MIN_SCORE = 0.78
_MAX_WINDOW = 5
_PRICE_WINDOW = 6.0
#: Candidates below this are not considered at all.
_FLOOR = 0.6
#: Without the spoken price, a name in ANOTHER brochure than the one on screen, or on a page
#: far from it, must match at least this well.
_OTHER_BROCHURE = 0.92
_FAR_PAGE = 0.86
#: Words before a name that make it a comparison, not the subject.
_COMPARE = ("wie bei", "wie beim", "wie der", "wie die", "wie das", "als der", "als die", "als bei")
_PAGE = re.compile(r"^seite$")


def catalogue(
    brochures: Sequence[Brochure], aliases: dict[str, tuple[str, ...]] | None = None
) -> list[_Entry]:
    """Every product of the brochures (``aliases``: extra spellings by item id or folded name)."""
    aliases = {fold(k) if " " in k or k != k.lower() else k: v for k, v in (aliases or {}).items()}
    out: list[_Entry] = []
    for order, b in enumerate(brochures):
        for item in b.items:
            extra = aliases.get(item.item_id, ()) + aliases.get(fold(item.name), ())
            out.append(
                _Entry(
                    b.brochure_id,
                    order,
                    item,
                    squash(item.name),
                    tuple(fold(item.name).split()),
                    extra,
                )
            )
    return out


def _spoken(words: Sequence[Word], i: int, n: int) -> str:
    """Words i..i+n squashed, numbers as digits ("zwölf" -> "12")."""
    parts: list[str] = []
    for w in words[i : i + n]:
        f = fold(w.text)
        value = number_word(f) if f and not f.isdigit() else None
        parts.append(str(value) if value is not None and len(f) > 2 else f.replace(" ", ""))
    return "".join(parts)


def _name_score(spoken: str, entry: _Entry) -> tuple[float, str]:
    """How well a spoken run names the entry, and why (full name, alias or distinctive part)."""
    best, why = 0.0, ""
    for name in (entry.squashed, *(squash(a) for a in entry.aliases)):
        if not name or not spoken:
            continue
        ratio = SequenceMatcher(None, spoken, name).ratio()
        if ratio > best:
            best, why = ratio, "name" if name == entry.squashed else "alias"
    # a distinctive leading part of a long name ("greaterlion" of "greaterliondisplaybox")
    tokens = entry.tokens
    for k in range(2, len(tokens)):
        head = "".join(tokens[:k])
        if len(head) >= 8 and not all(t in COMMON_WORDS for t in tokens[:k]):
            ratio = SequenceMatcher(None, spoken, head).ratio() * 0.97
            if ratio > best:
                best, why = ratio, "short name"
    return best, why


def _price_near(words: Sequence[Word], at: float) -> set[int]:
    """Prices (cents) spoken within a few seconds around ``at``."""
    found: set[int] = set()
    near = [w for w in words if abs(w.start - at) <= _PRICE_WINDOW]
    for k, w in enumerate(near):
        text = w.text.strip(".:;!?")
        m = re.match(r"^(\d{1,4}),(\d{2})$", text)
        if m:
            found.add(int(m.group(1)) * 100 + int(m.group(2)))
            continue
        euros = number_word(text)
        if euros is None:
            continue
        rest = [fold(x.text) for x in near[k + 1 : k + 3]]
        if rest and rest[0] == "euro":
            cents = number_word(rest[1]) if len(rest) > 1 else None
            found.add(euros * 100 + (cents if cents is not None and cents < 100 else 0))
        elif rest:
            cents = number_word(rest[0])
            if cents is not None and 0 < cents < 100 and euros < 1000:
                found.add(euros * 100 + cents)
    return found


def find_mentions(
    words: Sequence[Word],
    brochures: Sequence[Brochure],
    aliases: dict[str, tuple[str, ...]] | None = None,
    cues: dict[str, tuple[str, ...]] | None = None,
) -> list[Mention]:
    """Every product and page the words refer to, in time order, one per spoken reference.

    ``cues``: words that name a brochure (its region or market towns, "Sachsen", "Hartha"):
    saying one moves the context to that brochure (page numbers and names then resolve in it).
    """
    entries = catalogue(brochures, aliases)
    cues_by_word = {fold(w): bid for bid, ws in (cues or {}).items() for w in ws if fold(w)}
    first_page = {b.brochure_id: next((p.index for p in b.pages if p.items), 0) for b in brochures}
    by_label: dict[tuple[str, str], int] = {
        (b.brochure_id, p.label): p.index for b in brochures for p in b.pages if p.label
    }
    index = _trigram_index(entries)
    vocab = page_vocabulary(brochures, entries)
    found: list[Mention] = []
    current: tuple[str, int] | None = None
    i = 0
    while i < len(words):
        page_ref = _page_reference(words, i)
        if page_ref is not None:
            label, used = page_ref
            target = _page_by_label(label, current, by_label, brochures)
            if target is not None:
                current = target
                found.append(
                    Mention(
                        target[0],
                        target[1],
                        None,
                        words[i].start,
                        words[i + used - 1].end,
                        1.0,
                        f"Seite {label}",
                    )
                )
            i += used
            continue
        cue = cues_by_word.get(fold(words[i].text))
        if cue is not None and (current is None or current[0] != cue):
            # "eins für Sachsen" / "jetzt Sachsen": the context moves to that brochure, and
            # its cover may be shown (the planner decides)
            current = (cue, first_page.get(cue, 0))
            found.append(Mention(cue, 0, None, words[i].start, words[i].end, 0.9, "brochure named"))
        best: tuple[float, int, _Entry, str] | None = None
        for n in range(_MAX_WINDOW, 0, -1):
            if i + n > len(words):
                continue
            spoken = _spoken(words, i, n)
            if len(spoken) < 3:
                continue
            for e in _candidates(spoken, index, entries):
                score, why = _name_score(spoken, e)
                if score < _FLOOR:
                    continue
                score += _context_bonus(e, current)
                if best is None or score > best[0] + 1e-9:
                    best = (score, n, e, why)
        if best is not None and best[1] > 1 and _leads_in(words, i, best, index, entries, current):
            i += 1  # the run starts with a word that is not part of the name ("bei Powder King")
            continue
        if best is not None:
            score, n, entry, why = best
            entry = _resolve_twin(entry, entries, current)
            entry = _priced_variant(entry, entries, _price_near(words, words[i].start))
            accepted, score, why = _decide(words, i, n, entry, score, why, current)
            if accepted:
                if score >= MIN_SCORE:
                    current = (entry.brochure_id, entry.item.page)
                found.append(
                    Mention(
                        entry.brochure_id,
                        entry.item.page,
                        entry.item.item_id,
                        words[i].start,
                        words[i + n - 1].end,
                        round(min(score, 1.2), 3),
                        why,
                    )
                )
                i += n
                continue
        hit = _page_text_hit(words[i], vocab, current, found)
        if hit is not None:
            found.append(hit)
            current = (hit.brochure_id, hit.page)
        i += 1
    return _price_only(words, found, entries)


def _grams(text: str) -> set[str]:
    return {text[k : k + 3] for k in range(len(text) - 2)} if len(text) >= 3 else {text}


def _trigram_index(entries: Sequence[_Entry]) -> dict[str, set[int]]:
    index: dict[str, set[int]] = {}
    for k, e in enumerate(entries):
        for name in (e.squashed, *(squash(a) for a in e.aliases)):
            for g in _grams(name):
                index.setdefault(g, set()).add(k)
    return index


def _candidates(spoken: str, index: dict[str, set[int]], entries: Sequence[_Entry]) -> list[_Entry]:
    """Entries sharing enough letter triples with the spoken run to possibly match it."""
    grams = _grams(spoken)
    hits: dict[int, int] = {}
    for g in grams:
        for k in index.get(g, ()):
            hits[k] = hits.get(k, 0) + 1
    need = max(1, int(len(grams) * 0.3))
    return [entries[k] for k, c in hits.items() if c >= need]


#: A printed word that names a page region: long, not a product name, on at most this many
#: pages of its brochure ("Bestellformular", "VIP-Pass", "Restposten").
_REGION_WORD_MIN = 6
_REGION_WORD_PAGES = 2
#: A page-text hit moves the stage only this long after the last mention.
_REGION_QUIET = 8.0
#: Words every retail page prints: never a region of its own.
_GENERIC = frozenset(
    fold(w)
    for w in (
        "Artikel", "Märkte", "Markt", "Märkten", "Effekt", "Effekte", "Effekten", "Preise",
        "Preis", "Angebote", "Angebot", "Feuerwerk", "Silvester", "Sonderpreis", "Baumarkt",
        "Verkauf", "Schuss", "Batterie", "Batterien", "Weiter", "Einfach", "Jetzt", "Unser",
        "Highlight", "Stück", "Brenndauer", "Effekthöhe", "Deutschland", "Personen", "Jahren",
    )
)  # fmt: skip
#: Text set at least this tall (share of the page) is a headline or callout.
_REGION_MIN_H = 0.0125


def page_vocabulary(
    brochures: Sequence[Brochure], entries: Sequence[_Entry]
) -> dict[tuple[str, str], tuple[int, Box]]:
    """(brochure, folded word) -> (page, box of the run it is printed in), for words that are
    distinctive for a page and not part of a product name."""
    names = {t for e in entries for t in e.tokens}
    out: dict[tuple[str, str], tuple[int, Box]] = {}
    for b in brochures:
        seen: dict[str, set[int]] = {}
        first: dict[str, tuple[int, Box]] = {}
        for p in b.pages:
            for r in p.runs:
                if r.box.h < _REGION_MIN_H:
                    continue  # only headlines and callouts name a region; body text is noise
                # nouns and names only (German capitalises them), never generic retail words
                printed = [t for t in re.split(r"[^\w-]+", r.text) if t[:1].isupper()]
                for w in {x for t in printed for x in fold(t).split()}:
                    if len(w) < _REGION_WORD_MIN or w in names or w in COMMON_WORDS:
                        continue
                    if w in _GENERIC or w.isdigit():
                        continue
                    seen.setdefault(w, set()).add(p.index)
                    # the largest setting of the word on its page names the region best
                    if w not in first or r.box.h > first[w][1].h:
                        first[w] = (p.index, r.box)
        for w, pages in seen.items():
            if len(pages) <= _REGION_WORD_PAGES:
                out[(b.brochure_id, w)] = first[w]
    return out


def _page_text_hit(
    word: Word,
    vocab: dict[tuple[str, str], tuple[int, Box]],
    current: tuple[str, int] | None,
    found: Sequence[Mention],
) -> Mention | None:
    """A spoken word printed on a page of the brochure on screen ("Bestellformular") frames
    that region, when nothing else was named for a while."""
    if current is None:
        return None
    hit = vocab.get((current[0], fold(word.text)))
    if hit is None:
        return None
    if found and word.start - found[-1].start < _REGION_QUIET:
        return None
    page, box = hit
    return Mention(
        current[0], page, None, word.start, word.end, 0.85, f"page text: {word.text}", box
    )


def _priced_variant(entry: _Entry, entries: Sequence[_Entry], prices: set[int]) -> _Entry:
    """Of several variants of one name on a page ("China-Böller A/C/D"), the one whose price
    is nearest the spoken one ("ab 1,86")."""
    if not prices or entry.item.price is None or entry.item.price.cents in prices:
        return entry
    head = entry.tokens[0] if entry.tokens else ""
    variants = [
        e
        for e in entries
        if e.brochure_id == entry.brochure_id
        and e.item.page == entry.item.page
        and e.item.price is not None
        and e.tokens[:1] == (head,)
        and SequenceMatcher(None, e.squashed, entry.squashed).ratio() >= 0.75
    ]
    spoken = min(prices)

    def gap(e: _Entry) -> float:
        assert e.item.price is not None  # noqa: S101 - filtered above
        return abs(e.item.price.cents - spoken) / max(spoken, 1)

    best = min(variants, key=gap, default=entry)
    return best if gap(best) < 0.15 else entry


def _leads_in(
    words: Sequence[Word],
    i: int,
    best: tuple[float, int, _Entry, str],
    index: dict[str, set[int]],
    entries: Sequence[_Entry],
    current: tuple[str, int] | None,
) -> bool:
    """Whether the same name matches as well without the run's first word."""
    score, n, entry, _ = best
    shorter = _spoken(words, i + 1, n - 1)
    if len(shorter) < 3 or entry not in _candidates(shorter, index, entries):
        return False
    again, _why = _name_score(shorter, entry)
    return again + _context_bonus(entry, current) >= score - 0.02


def _decide(
    words: Sequence[Word],
    i: int,
    n: int,
    entry: _Entry,
    score: float,
    why: str,
    current: tuple[str, int] | None,
) -> tuple[bool, float, str]:
    """Whether a candidate name counts, its final score and evidence.

    A jump the context does not expect (another brochure, a far page) needs a clearer match or
    the spoken price; a short name ("Orc" heard as "Org") counts only with its price on the
    sheet on screen; a comparison ("wie bei Powder King") is kept but does not move the stage."""
    spoken_name = fold(" ".join(w.text for w in words[i : i + n]))
    everyday = all(t in COMMON_WORDS for t in spoken_name.split())
    prices = _price_near(words, words[i].start)
    priced = entry.item.price is not None and entry.item.price.cents in prices
    if priced:
        score += 0.1
        why += " + price"
    near = (
        current is not None
        and current[0] == entry.brochure_id
        and abs(current[1] - entry.item.page) <= 1
    )
    on_page = current is not None and current == (entry.brochure_id, entry.item.page)
    if everyday and not (priced or on_page):
        return False, 0.0, why  # "wunderbar" alone is praise, not a product
    short = len(entry.squashed) <= 4
    if score < MIN_SCORE:
        if short and priced and near and score >= _FLOOR + 0.1:
            return True, MIN_SCORE, why + " (short name on its sheet)"
        return False, score, why
    if current is not None and not priced:
        other = current[0] != entry.brochure_id
        if other and (score < _OTHER_BROCHURE or len(entry.tokens) == 1):
            return False, score, why  # one word in another brochure: a category, not a jump
        far = current[0] == entry.brochure_id and abs(current[1] - entry.item.page) > 2
        if far and score < _FAR_PAGE:
            return False, score, why
    before = " ".join(fold(w.text) for w in words[max(i - 2, 0) : i])
    if not priced and any(before.endswith(c) for c in _COMPARE):
        return True, score * 0.6, why + " (comparison)"
    return True, score, why


def _context_bonus(entry: _Entry, current: tuple[str, int] | None) -> float:
    if current is None:
        return 0.0
    if current == (entry.brochure_id, entry.item.page):
        return 0.05
    if current[0] == entry.brochure_id and abs(current[1] - entry.item.page) <= 1:
        return 0.03
    return 0.0


def _resolve_twin(
    entry: _Entry, entries: Sequence[_Entry], current: tuple[str, int] | None
) -> _Entry:
    """The same name printed in several brochures: the one on screen, else the nearest page of
    the brochure on screen, else the first brochure."""
    twins = [e for e in entries if e.squashed == entry.squashed]
    if len(twins) < 2:
        return entry
    # a product's own setting (picture, price tag) beats its line on an order form
    shown = (
        [e for e in twins if e.item.picture is not None and e.item.price is not None]
        or [e for e in twins if e.item.picture is not None]
        or twins
    )
    if current is not None:
        same = [e for e in shown if e.brochure_id == current[0]]
        if same:
            return min(same, key=lambda e: abs(e.item.page - current[1]))
    return min(shown, key=lambda e: (e.order, e.item.page))


def _page_reference(words: Sequence[Word], i: int) -> tuple[str, int] | None:
    if not _PAGE.match(fold(words[i].text)) or i + 1 >= len(words):
        return None
    value = number_word(words[i + 1].text.strip(".,:;!?"))
    return (str(value), 2) if value is not None and 0 < value < 200 else None


def _page_by_label(
    label: str,
    current: tuple[str, int] | None,
    by_label: dict[tuple[str, str], int],
    brochures: Sequence[Brochure],
) -> tuple[str, int] | None:
    if current is not None and (current[0], label) in by_label:
        return current[0], by_label[(current[0], label)]
    for b in brochures:
        if (b.brochure_id, label) in by_label:
            return b.brochure_id, by_label[(b.brochure_id, label)]
    return None


def _price_only(
    words: Sequence[Word], found: list[Mention], entries: Sequence[_Entry]
) -> list[Mention]:
    """A price spoken after a page reference names the one product of that page at that price
    (the speaker reads the tag without the name)."""
    out = list(found)
    page_refs = [m for m in found if m.item_id is None]
    for ref in page_refs:
        end = next((m.start for m in found if m.start > ref.end), ref.end + 20.0)
        window = [w for w in words if ref.end <= w.start < end]
        if not window:
            continue
        prices = _price_near(window, window[0].start)
        on_page = [
            e for e in entries if (e.brochure_id, e.item.page) == (ref.brochure_id, ref.page)
        ]
        for cents in prices:
            match = [e for e in on_page if e.item.price is not None and e.item.price.cents == cents]
            if len(match) == 1:
                out.append(
                    Mention(
                        ref.brochure_id,
                        ref.page,
                        match[0].item.item_id,
                        window[0].start,
                        window[0].end,
                        0.8,
                        "price on page",
                    )
                )
    return sorted(out, key=lambda m: (m.start, m.item_id or ""))
