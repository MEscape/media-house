"""Scene composer: the plan's chosen opportunities -> concrete, data-filled scene parts on time.

The planner decides WHAT kind of visual helps WHERE (catalog ids on word anchors). This stage is
the realisation and the second curation (prompt v3 4.4-4.6, 15, 16):

* every candidate is checked against the VERIFIED facts (the brief's table): a number is shown
  only when the speech says it in the block of its own product and its value and unit match the
  table; derived values (sums) are computed from the table, never taken from a guess;
* the data that makes a part rich comes from the table: the other products of a comparison, the
  running basket total, the product's type, the category winners;
* every part is anchored on the word that triggers it (fully in two frames before the word) and
  its inner steps (``beats_at``, seconds after that moment) follow later words;
* parts are scheduled per stage (side / band / full) without overlap: a full-screen scene owns
  the picture, one side part and one band accent at a time, a short gap between them.

Nothing here knows the Lidl brief: product names, attributes, labels and rules come from the
facts, the words and the scene directions. Pure: no I/O.
"""

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from decimal import Decimal
from itertools import pairwise

from media_house.modules.opportunity_engine.domain.model import (
    Chosen,
    FactIn,
    Feasibility,
    Layer,
    Realisation,
    Speech,
    SpeechNumber,
    SpeechScene,
    SpeechWord,
)
from media_house.modules.opportunity_engine.domain.written import (
    UNIT_WORDS as _SPOKEN_UNITS,
)

type Json = str | int | float | bool | None | list["Json"] | dict[str, "Json"]

#: Fully in this long before the trigger word starts (seconds; ~2 frames at 25 fps).
LEAD = 0.08
#: Gap between two parts of one stage.
GAP = 0.15
#: Default holds by part (seconds from "fully in" to the end of the exit).
HOLD: dict[str, float] = {
    "rank": 2.6, "packshot": 2.8, "cart": 2.9, "stat": 3.6, "bars": 3.6, "equation": 4.2,
    "stopwatch": 3.2, "barcode": 3.8, "spectrum": 3.8, "redaction": 2.8, "clock": 2.8,
    "stamp": 2.6, "date_chip": 2.6, "toast": 2.2, "silhouette": 2.4, "price_ladder": 3.4,
    "spec_card": 4.0, "keyword": 2.6, "url_bar": 3.4, "source_tag": 3.0, "coupon": 4.2,
    "search": 5.5, "two_lane": 9.0, "matrix": 7.0, "scatter": 6.5, "waterfall": 6.0,
    "leaderboard": 6.5, "lineup": 4.2, "title": 3.0,
    "cta_vote": 4.2, "ribbon_minis": 3.2, "facts_board": 4.2, "calendar_flip": 2.6,
    "class_mosaic": 6.5, "fx_delivery": 3.6, "rules_board": 5.0,
}  # fmt: skip
STAGE: dict[str, str] = {
    "keyword": "band", "url_bar": "band", "source_tag": "band", "coupon": "band",
    "search": "full", "two_lane": "full", "matrix": "full", "scatter": "full",
    "waterfall": "full", "leaderboard": "full", "lineup": "full", "title": "full",
    "cta_vote": "full", "facts_board": "full", "ribbon_minis": "band",
    "class_mosaic": "full", "fx_delivery": "overlay",
    "rules_board": "full",
}  # fmt: skip
#: Stage-direction words -> the sound library category they ask for.
DIRECTION_SOUNDS: tuple[tuple[tuple[str, ...], str], ...] = (
    (("record-scratch", "record scratch", "plattenkratzer", "scratch"), "record_scratch"),
    (("kasse", "kassenklingel", "ka-ching"), "cash_register"),
    (("applaus", "jubel", "klatschen"), "crowd_cheer_applause"),
    (("fail", "buzzer", "falsch-sound"), "fail_buzzer"),
    (("feuerwerk knallt", "böller", "knall"), "fireworks"),
)
#: How long a part must have been on screen before a later one may cut it short (its payoff
#: lands late: the result of a computation, the last bar).
MIN_SEEN: dict[str, float] = {
    "equation": 3.8, "bars": 3.0, "stat": 2.8, "barcode": 3.2, "stopwatch": 2.8, "cart": 2.6,
    "waterfall": 5.0, "two_lane": 8.0, "matrix": 5.0, "scatter": 6.0, "rank": 2.0,
    "class_mosaic": 1.0,
}  # fmt: skip
#: A class token ("F1,"): the classes of fireworks said in a row make a mosaic of their articles.
_FCLASS = re.compile(r"f([1-4])")
#: How long a class holds the mosaic at most (the rules said right after it are its chips).
_LADDER_HOLD = 6.5
#: The project pictures that are the articles of the classes F1..F4 (names nobody says aloud).
_CLASS_PICTURES = ("kachela", "kachelb", "kachelc", "kacheld")
_DATE_RANGE = re.compile(r"(\d{1,2})\.,?\s*(\d{1,2})\.\s*(?:und|bis)\s*(\d{1,2})\.(\d{1,2})\.?")


def _classes_named(words: Sequence[SpeechWord]) -> set[int]:
    return {int(m.group(1)) for x in words if (m := _FCLASS.fullmatch(_bare(x.text)))}


def _rule_chips(words: Sequence[SpeechWord]) -> list[tuple[str, float]]:
    """The rules a class carries, as the speaker says them: (chip text, the second it is said)."""
    bare = [_bare(w.text) for w in words]
    text = " ".join(w.text for w in words)
    out: list[tuple[str, float]] = []
    if m := _DATE_RANGE.search(text):
        at = next((w.start for w in words if w.text.startswith(m.group(1))), words[0].start)
        out.append((f"{m.group(1)}.{m.group(2)}. - {m.group(3)}.{m.group(4)}.", at))
    for a, w in enumerate(words):
        nxt = bare[a + 1] if a + 1 < len(bare) else ""
        if bare[a] == "ab" and nxt.isdigit():
            out.append((f"ab {nxt} Jahren", w.start))
        elif bare[a].startswith("ganzj") or (bare[a] == "ganz" and nxt.startswith("jähr")):
            out.append(("ganzjährig", w.start))
        elif bare[a].startswith("behördlich"):
            out.append(("behördliche Erlaubnis", w.start))
        elif bare[a] == "fachkunde":
            out.append(("Fachkunde", w.start))
        elif bare[a].startswith("professionell"):
            out.append(("professionelle Pyrotechniker", w.start))
        elif bare[a] == "silvester" and "neujahr" in bare[a : a + 4] and "nur" in bare[max(0, a - 3) : a]:
            out.append(("nur an Silvester und Neujahr", w.start))
    return sorted(dict.fromkeys(out), key=lambda c: c[1])


#: The same picture comes back after this long at the earliest; any picture after this long.
#: "bei Röder Feuerwerk erhältlich": the place a product is available.
_SHOP = re.compile(
    r"(?:bei|im|auf) (?P<shop>[A-ZÄÖÜ][\w-]+(?: [A-ZÄÖÜ][\w-]+)?).{0,40}?"
    r"(?:erhältlich|bestellen|kaufen|bekommst|findest)"
)
_CLAUSE_START = frozenset({"und", "aber", "dass", "weil", "denn", "sondern", "doch"})
#: What a speaker says is allowed (a tick) or not (a cross): the run of words that says it.
_RULES: tuple[tuple[bool, re.Pattern[str]], ...] = (
    (True, re.compile(r"das ganze jahr(?: über)? (?:gekauft|verkauft|gezündet|verwendet|erworben) werden")),
    (True, re.compile(r"ab \d{1,2} jahren (?:erhältlich|erlaubt|gekauft|verkauft)")),
    (True, re.compile(r"nur (?:für|an|in|zwischen|bei) [^.!?]{3,60}? (?:verwendet|gezündet|gekauft|erworben|abgebrannt) werden")),
    (False, re.compile(r"nicht (?:einfach |mal |nur )?(als [^.!?,]{3,50})")),
)
#: Rules said within this long of the first are one board (a board hides the speaker), at most
#: this many rows; the title (the class) is looked for this long before the first.
_BOARD_SPAN = 8.0
_BOARD_APART = 9.0
_BOARD_ROWS = 4


def _rule_rows(words: Sequence[SpeechWord]) -> list[tuple[bool, str, float, float]]:
    """(allowed, the spoken words, start, end) of every rule the words state, in time order."""
    text, starts = "", []
    for w in words:
        starts.append(len(text))
        text += w.text.casefold() + " "
    out: list[tuple[bool, str, float, float]] = []
    for ok, pat in _RULES:
        for m in pat.finditer(text):
            span = m.group(1) if m.groups() else m.group(0)
            a = m.start(1) if m.groups() else m.start()
            first = max(k for k, s in enumerate(starts) if s <= a)
            last = max(k for k, s in enumerate(starts) if s < a + len(span))
            said = " ".join(w.text for w in words[first : last + 1]).strip(".,!?")
            out.append((ok, said, words[first].start, words[last].end))
    return sorted(out, key=lambda r: r[2])




#: Side parts that sit on the left of the speaker (pictures, the basket); the rest right.
LEFT_PARTS = frozenset({"packshot", "cart", "silhouette", "price_ladder", "clock", "stamp"})


@dataclass(frozen=True, slots=True)
class SceneCue:
    """One scene part to draw: ``at`` = fully visible (timeline seconds), ``duration`` from the
    entry to the end of the exit, ``spec`` = the part's JSON spec, ``products`` = the products
    whose pictures it draws (in order)."""

    component: str
    at: float
    duration: float
    spec: dict[str, Json]
    priority: float
    reason: str
    scene_id: str | None = None
    products: tuple[str, ...] = ()
    side: str = ""
    opportunity_id: str = ""
    #: The part's own stage when the composer's table does not know it (catalog parts).
    stage_hint: str = ""

    @property
    def stage(self) -> str:
        return STAGE.get(self.component) or self.stage_hint or "side"

    @property
    def lane(self) -> str:
        """Where it competes for room: the full picture, the band, or one side."""
        return self.stage if self.stage != "side" else f"side-{self.side}"

    @property
    def end(self) -> float:
        return self.at + self.duration


@dataclass(frozen=True, slots=True)
class ComposeInput:
    speech: Speech
    facts: tuple[FactIn, ...]
    chosen: tuple[Chosen, ...]
    #: Products with a supplied picture (cut-out).
    pictures: frozenset[str] = frozenset()
    #: Extra per-product text facts from the brief ("Typ": Teppich ...), entity -> attr -> text.
    labels: Mapping[str, Mapping[str, str]] = field(default_factory=dict)
    #: "category -> winners" lines of the brief ("Dichte": "Dragon Fury").
    winners: tuple[tuple[str, str], ...] = ()
    #: On-screen text the brief's directions ask for, with the scene they belong to.
    titles: tuple[tuple[str | None, str], ...] = ()
    #: Web addresses the brief names.
    urls: tuple[str, ...] = ()
    #: The brief's amount rows verbatim (label -> value cell with its notes).
    amounts: Mapping[str, str] = field(default_factory=dict)
    #: Timeline windows where the edit already shows footage over the speaker (B-roll, screen
    #: recordings): a full-screen part would hide it.
    footage: tuple[tuple[float, float], ...] = ()
    #: Discount codes the brief writes out (the written spelling is the truth, not the ASR's).
    codes: tuple[str, ...] = ()


# --- small helpers ----------------------------------------------------------------------------


def _bare(text: str) -> str:
    return re.sub(r"[^\wäöüß]+", "", text.casefold())


def de_number(value: Decimal | float, places: int | None = None) -> str:
    """German number text: 1183 -> "1.183", 6.3 -> "6,3", money with 2 places."""
    v = Decimal(str(value))
    if places is None:
        places = max(0, -v.normalize().as_tuple().exponent)  # type: ignore[operator]
    q = f"{v:,.{places}f}"
    return q.replace(",", "_").replace(".", ",").replace("_", ".")


def money(value: Decimal | float) -> str:
    return de_number(value, 2) + " €"


#: Words before a number that say it is rounded.
_APPROX = frozenset(
    {"rund", "fast", "über", "knapp", "gute", "gut", "ungefähr", "etwa", "circa", "ca"}
)

#: Words that name a quantity of a unit in German speech (a comparison says "40 Sekunden mehr
#: Laufzeit", "zehn Meter mehr Höhe").
_UNIT_WORDS: dict[str, tuple[str, ...]] = {
    "s": ("sekund", "laufzeit", "dauer", "länger"), "min": ("minut", "dauer"),
    "m": ("meter", "höhe", "höher"), "g": ("gramm",), "kg": ("kilo",),
}  # fmt: skip


def column_head(attribute: str, unit: str) -> str:
    """A table head: "Effektmenge pro Schuss" (g) -> "g/Schuss", "Schuss pro Sekunde" ->
    "Schuss/s", a long compound -> its last part ("Effekthöhe" -> "Höhe")."""
    head, sep, tail = attribute.partition(" pro ")
    if sep:
        short = {"sekunde": "s", "minute": "min", "stunde": "h"}.get(tail.casefold(), tail)
        return f"{UNIT_TEXT.get(unit, unit) or head}/{short}"
    return attribute  # a table head keeps the brief's own word


def compound_tails(word: str) -> tuple[str, ...]:
    """The last part of a German compound, capitalised ("Brenndauer" -> "Dauer",
    "Effekthöhe" -> "Höhe"): what a speaker says for the column."""
    low = word.casefold()
    return tuple(low[-k:].capitalize() for k in (4, 5, 6) if len(low) > k + 3)


def _with_unit(value: Decimal, unit: str) -> str:
    text = UNIT_TEXT.get(unit, unit)
    return de_number(value) + (f" {text}" if text else "")


UNIT_TEXT = {
    "shots": "", "pcs": "", "EUR": "€", "g": "g", "kg": "kg", "m": "m", "mm": "mm", "s": "s",
    "min": "min", "days": "Tage", "": "",
}  # fmt: skip
#: What a measure is, when the speaker names no noun for it ("Beide 25 mm,").
_MEASURE_NOUN = {"mm": "Kaliber", "s": "Brenndauer", "shots": "Schuss", "days": "Tage"}
#: Words that are never the noun of a measure.
_NOT_A_NOUN = frozenset(
    {"und", "mit", "hier", "die", "der", "das", "den", "dem", "ein", "eine", "wie", "ihr", "wir",
     "haben", "noch", "auch", "sogar", "maximale", "maximal", "richtig", "extrem", "beide", "ganz"}
)  # fmt: skip


def _measure_noun(sent: Sequence[SpeechWord], n: SpeechNumber, until: float) -> str:
    """The noun that says what a measure is: the first capitalised word after it in its clause
    ("25 mm Kaliber," -> "Kaliber", "20 Sekunden Brenndauer" -> "Brenndauer"), else the default
    noun of its unit. Never a unit word (the unit is in the number) and never the NEXT measure's."""
    for x in sent:
        if x.start < n.end - 0.01 or x.start >= until - 0.01:
            continue
        word = x.text.strip(".,!?;:")
        bare = _bare(word)
        if word and word[0].isupper() and bare not in _NOT_A_NOUN and bare not in _SPOKEN_UNITS:
            return word
        if x.text.rstrip().endswith((",", ".", ";", "!", "?")):
            break  # the clause is over
    return _MEASURE_NOUN.get(n.unit, "")


def _distance(a: str, b: str) -> int:
    """Levenshtein distance (short strings)."""
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


class _Words:
    def __init__(self, words: Sequence[SpeechWord]) -> None:
        self.words = sorted(words, key=lambda w: w.start)
        self.bare = [_bare(w.text) for w in self.words]
        self.index = {w.id: i for i, w in enumerate(self.words)}

    def find(
        self, phrase: str, start: float, end: float, *, fuzzy: bool = False
    ) -> SpeechWord | None:
        """First word of ``phrase`` (bare words in sequence) spoken in [start, end). ``fuzzy``
        (names): the recogniser's spelling may differ by two letters and run words together
        ("Dragonfire" for "Dragon Fury")."""
        want = [b for b in (_bare(p) for p in phrase.split()) if b]
        if not want:
            return None
        joined = "".join(want)
        for i, w in enumerate(self.words):
            if w.start < start or w.start >= end:
                continue
            if self.bare[i : i + len(want)] == want:
                return w
            if fuzzy and len(joined) >= 8:
                for k in (1, 2, 3):
                    got = "".join(self.bare[i : i + k])
                    if abs(len(got) - len(joined)) <= 2 and _distance(got, joined) <= 2:
                        return w
            # a short name (4-7 letters) heard with one letter off ("Aion" for "Aeon",
            # "Ahsoka" for "Asoka"): one word, one edit
            if fuzzy and len(want) == 1 and 4 <= len(joined) < 8:
                got = self.bare[i]
                # four letters: only a swapped inner letter ("nice" must never be "Nico")
                short = len(joined) == 4
                if short and not (len(got) == 4 and got[0] == joined[0] and got[-1] == joined[-1]):
                    continue
                if got[:1] == joined[:1] or got[1:] == joined[1:]:
                    if abs(len(got) - len(joined)) <= 1 and _distance(got, joined) <= 1:
                        return w
        return None

    def find_any(self, phrases: Iterable[str], start: float, end: float) -> SpeechWord | None:
        hits = [h for p in phrases if (h := self.find(p, start, end)) is not None]
        return min(hits, key=lambda w: w.start) if hits else None

    def between(self, start: float, end: float) -> list[SpeechWord]:
        return [w for w in self.words if start <= w.start < end]

    def sentences(self, start: float, end: float) -> list[list[SpeechWord]]:
        out: list[list[SpeechWord]] = [[]]
        for w in self.between(start, end):
            out[-1].append(w)
            if re.search(r"[.!?]$", w.text.strip()):
                out.append([])
        return [s for s in out if s]


#: "der lauteste Single-Shot in Deutschland": a claim of the best, the biggest, the most.
_SUPERLATIVE = re.compile(
    r"^(lauteste|größte|beste|stärkste|schnellste|krasseste|günstigste|teuerste|schönste|längste|"
    r"hellste|beliebteste|wildeste|heißeste|gefragteste)(r|n|s|m)?$"
)
#: Where a claim's second line ends ("Single-Shot | in Deutschland").
_CLAIM_BREAK = frozenset("in auf im aus der von für".split())  # noqa: SIM905
#: "F2", "F3": the category of fireworks.
_CATEGORY = re.compile(r"(F[1-4])(?:-\w+)?")
#: "nicht mal einen Schein", "ohne Anmeldung": what is usually needed and is not.
_NO_NEED = re.compile(
    r"(?P<lead>nicht mal einen?|keinen?|ohne(?: eine?n?)?)\s+(?P<noun>Schein|Anmeldung|Lizenz|"
    r"Erlaubnis|Führerschein|Waffenschein|Genehmigung|Registrierung)(?!\w)",
    re.I,
)
#: A running basket total must reach this share of the table's prices to be shown.
_BASKET_SHARE = 0.8
#: The running basket card shows each time the total passes another step of this size.
_BASKET_STEP = Decimal(50)
#: A percentage said this close to a discount code is the code's discount.
_CODE_PERCENT_WINDOW = 12.0
#: A price may come this long before the name; a price card is never shorter than this.
_PRICE_BEFORE = 6.0
_MIN_CARD = 1.6
_NEXT_GRACE = 1.2
#: A rounded price ("um die 75 Euro") may differ this share from the table's price.
_ROUNDED = Decimal("0.03")
#: Words before a price that say it is each one's; how far after the name it may come.
_SHARED = frozenset({"je", "jeweils", "alle", "beide", "jede", "jeder", "jedes", "each"})
_SHARED_WINDOW = 30.0
#: A product's price must follow its name within this many seconds.
_PRICE_WINDOW = 25.0
#: Table columns that hold how many of a product are in the order.
_QUANTITY = frozenset({"menge", "anzahl", "stück", "stueck", "qty", "quantity"})


def _is_age_or_day(sent: Sequence[SpeechWord], n: SpeechNumber) -> bool:
    """"ab 18 Jahren", "am 29. Dezember", "29.12.": an age or a day, never a measure of a product."""
    want = _bare(n.text)
    for k, x in enumerate(sent):
        if _bare(x.text) == want or (want and _bare(x.text).startswith(want) and "." in x.text):
            nxt = _bare(sent[k + 1].text) if k + 1 < len(sent) else ""
            return nxt in _AGE_DAY_WORDS or "." in x.text.strip()[-2:]
    return False


_AGE_DAY_WORDS = frozenset({"jahre", "jahren", "jahr", "tage", "tagen", "tag", "monate", "dezember", "januar", "uhr"})


def _spoken_address(
    words: Sequence[SpeechWord], bare: Sequence[str], parts: Sequence[str]
) -> list[float] | None:
    """The times of the words that say the address, or ``None`` when they do not say it.

    Every name part of the address has to be said, in order, and its ending ("de") as a word of
    its own (or as the end of one written-together word): a sentence that merely starts with
    "Feuerwerk..." is not the address "feuerwerk-vorbestellung.de"."""
    *names, tld = parts
    if (
        len(bare[0]) >= len("".join(parts))
        and bare[0].startswith(names[0])
        and bare[0].endswith(tld)
    ):
        return [words[0].start, words[0].end]
    said: list[float] = []
    at = 0
    for name in names:
        hit = next((j for j in range(at, len(bare)) if bare[j].startswith(name)), None)
        if hit is None:
            return None
        said.append(words[hit].start)
        at = hit + 1
    end = next((j for j in range(at, len(bare)) if bare[j] == tld), None)
    if end is None:
        return None
    said.append(words[end].start)
    return said


def _site_title(url: str) -> str:
    """The result title of an address: its last path part ("lidl.de/feuerwerk-vorbestellung" ->
    "Feuerwerk Vorbestellung"), else the site's name without the ending ("pyroteam-store.de" ->
    "Pyroteam Store")."""
    host, _, path = url.partition("/")
    words = path.rstrip("/").rsplit("/", 1)[-1] if path.strip("/") else host.rsplit(".", 1)[0]
    return " ".join(w.capitalize() for w in re.split(r"[-_.]", words) if w)


def _noun_after(cell: str, value: Decimal) -> str:
    """The word right after ``value`` in a brief cell ("28 verschiedene, 36 Packungen", 36 ->
    "Packungen"), "" when the cell has none."""
    m = re.search(rf"(?<![\d,]){re.escape(de_number(value))}\s+([A-Za-zÄÖÜäöüß]+)", cell)
    return m.group(1).capitalize() if m else ""


def _says_price(n: SpeechNumber, fact: FactIn, approx: bool = False) -> bool:
    """The spoken number is the product's price ("4,50 Euro", "4,50." or "Marina 2295"), or
    rounds it when the speaker says so ("um die 75 Euro" for 74,95: the card shows 74,95)."""
    if n.unit not in ("EUR", ""):
        return False
    if approx and n.unit == "EUR" and abs(n.value - fact.value) <= _ROUNDED * fact.value:
        return True
    return n.value == fact.value or (
        n.unit == "" and n.value >= 100 and n.value == fact.value * 100
    )


#: Word starts that make a scene naming several products a comparison.
_COMPARING = (
    "vergleich", "nebeneinander", "gegenüber", "gegenueber", "günstigst", "guenstigst",
    "teuerst", "beste", "besser", "unterschied", "gewinner", "sieger", "versus",
)  # fmt: skip
#: Words that number a block when they introduce it ("Batterie eins", "Platz drei").
_ORDINALS = frozenset(
    "eins zwei drei vier fünf fuenf sechs sieben acht neun zehn nummer platz rang".split()
)


@dataclass(slots=True)
class _Product:
    name: str
    facts: dict[str, FactIn]
    block: int = 0
    scene: SpeechScene | None = None


# --- the composer ------------------------------------------------------------------------------


class SceneComposer:
    def __init__(self, data: ComposeInput) -> None:
        self.d = data
        self.w = _Words(data.speech.words)
        self.cues: list[SceneCue] = []
        self.dropped: list[tuple[str, str]] = []
        #: Why something was not composed (blocks, unmatched numbers, scheduling).
        self.notes: list[str] = []
        self.n_blocks = 0
        self.products: dict[str, _Product] = {}
        for f in data.facts:
            if f.entity:
                self.products.setdefault(f.entity, _Product(f.entity, {})).facts[f.attribute] = f
        self.blocks = self._blocks()

    # ---- structure ----

    def _blocks(self) -> list[_Product]:
        """Product blocks: a scene whose speech names exactly one product early and states at
        least two of its facts. Ordered by time; block numbers 1..N."""
        found: list[_Product] = []
        for s in self.d.speech.scenes:
            # the recognised scene border may cut the introduction ("Und jetzt das Flaggschiff:
            # Seven Kings" ends up in the previous scene): look a little before the border too
            first = [
                (hit.start, p)
                for p in self.products.values()
                if p.scene is None
                and (hit := self.name_at(p.name, s.start - 8.0, min(s.end, s.start + 6.0)))
                is not None
            ]
            if not first:
                continue
            at, p = min(first, key=lambda x: x[0])
            span = replace(s, start=min(s.start, at - 2.5))
            nums = self._numbers_of(p, span)
            if len(nums) >= 2:
                p.scene = span
                found.append(p)
            self.notes.append(
                f"scene {s.scene_id} {s.start:.1f}-{s.end:.1f}: {p.name} first, "
                f"{len(nums)} matching numbers ({', '.join(f.attribute for _, f in nums)})"
            )
        found.sort(key=lambda p: p.scene.start if p.scene else 0.0)
        # the block number is the product's place in the brief's table (a block the speech
        # analysis misses must not renumber the others)
        table = [name for name, q in self.products.items() if len(q.facts) >= 2]
        for i, p in enumerate(found, start=1):
            p.block = table.index(p.name) + 1 if p.name in table else i
        self.n_blocks = max(len(table), len(found))
        return found

    def name_at(self, name: str, start: float, end: float) -> SpeechWord | None:
        return self.w.find(name, start, end, fuzzy=True)

    def _said(self, name: str, words: Sequence[SpeechWord]) -> bool:
        if words and self.name_at(name, words[0].start, words[-1].start + 0.01) is not None:
            return True
        want = [_bare(x) for x in name.split()]
        bare = [_bare(w.text) for w in words]
        return any(bare[i : i + len(want)] == want for i in range(len(bare)))

    def _numbers_of(self, p: _Product, s: SpeechScene) -> list[tuple[SpeechNumber, FactIn]]:
        """Spoken numbers in the scene that match a fact of the product (value and unit)."""
        out: list[tuple[SpeechNumber, FactIn]] = []
        for n in self.d.speech.numbers:
            if not s.start <= n.start < s.end:
                continue
            f = self._match(p, n, self._approx(n))
            if f is not None:
                out.append((n, f))
        return out

    def _approx(self, n: SpeechNumber) -> bool:
        """The speaker rounds ("rund 6 Gramm", "fast 1,5 Kilogramm", "über 1600 Gramm")."""
        i = self.w.index.get(n.word_ids[0]) if n.word_ids else None
        if i is None:
            return False
        before = " ".join(self.w.bare[max(0, i - 3) : i])
        return any(t in before.split() for t in _APPROX) or "an die" in before or "um die" in before

    @staticmethod
    def _match(p: _Product, n: SpeechNumber, approx: bool = False) -> FactIn | None:
        """The product's fact the spoken number states: same unit (kg said for g counts), the
        same value, or close when the speaker rounds (the table's value is what is shown)."""
        unit = {"shots": "", "pcs": ""}.get(n.unit, n.unit)
        value = n.value
        if unit == "kg":
            unit, value = "g", n.value * 1000
        best: FactIn | None = None
        for f in p.facts.values():
            if unit and f.unit and unit != f.unit:
                continue
            if f.attribute == "Preis" and unit == "":
                pass  # "89,99." said without "Euro" is still the price
            exact = value == f.value
            tol = Decimal("0.2") if approx else Decimal("0.12")
            near = (
                f.unit in ("g", "") and f.value > 0 and abs(value - f.value) <= tol * f.value
                and (approx or "pro" in f.attribute)
                and f.attribute != "Preis"
            )  # fmt: skip
            if exact or near:
                if best is None or (exact and value != best.value):
                    best = f
        return best

    # ---- emit ----

    def add(self, component: str, word: SpeechWord | float, spec: dict[str, Json], *,
            priority: float, reason: str, scene: str | None = None,
            products: tuple[str, ...] = (), duration: float | None = None,
            beats: Sequence[float] = (), opp: str = "", side: str = "") -> None:  # fmt: skip
        t = word if isinstance(word, float) else word.start
        at = max(0.0, t - LEAD)
        spec = dict(spec)
        if beats:
            spec["beats_at"] = [round(max(0.0, b - at), 3) for b in beats]
        self.cues.append(
            SceneCue(
                component=component,
                at=round(at, 3),
                duration=duration or HOLD.get(component, 3.0),
                spec=spec,
                priority=priority,
                reason=reason,
                scene_id=scene,
                products=products,
                side=side or ("left" if component in LEFT_PARTS else "right"),
                opportunity_id=opp,
            )
        )

    def sound_cues(self) -> tuple[tuple[float, str], ...]:
        """Sounds the script's stage directions ask for ("[Record-Scratch, Schnitt ins Studio]"),
        at the moment of the direction in the take, as a sound library category."""
        out: list[tuple[float, str]] = []
        for d in self.d.speech.directions:
            low = d.text.casefold()
            for words, category in DIRECTION_SOUNDS:
                if any(w in low for w in words):
                    out.append((round(d.time, 3), category))
                    break
        return tuple(out)

    def compose(self) -> tuple[SceneCue, ...]:
        for sc in self.d.speech.scenes:
            text = " ".join(w.text for w in self.w.between(sc.start, sc.end))
            nums = [
                f"{n.text}={n.value}{n.unit}"
                for n in self.d.speech.numbers
                if sc.start <= n.start < sc.end
            ]
            self.notes.append(f"words {sc.scene_id} {sc.start:.1f}: {text[:1500]} | numbers {nums}")
        self.product_blocks()
        self.product_prices()
        self._honest_basket()
        self.from_plan()
        self.detectors()
        self.titles()
        self.cues = [c for c in (self._respect_footage(c) for c in self.cues) if c is not None]
        return tuple(schedule(self.cues, self.notes))

    def _honest_basket(self) -> None:
        """A running basket total is only shown when it ends near the real basket: products
        whose price is never said would make "Warenkorb 109,35 €" look like the whole order
        (the table says what every product costs)."""
        running = [c for c in self.cues if c.component == "cart" and "add" in c.spec]
        if not running:
            return
        shown = max(float(str(c.spec.get("to", 0))) for c in running)
        table = sum(float(self._line_total(q) or 0) for q in self.products.values())
        stated = [float(f.value) for f in self.d.facts if not f.entity and f.unit == "EUR"]
        if stated and not any(abs(table - t) < 0.01 for t in stated):
            # the table's quantities are another state of the order than the totals said
            # (one more Medusa after the code): a running sum would contradict the speaker
            self.cues = [c for c in self.cues if c not in running]
            self.notes.append(
                f"running basket dropped: the table adds up to {table:.2f}, no total the brief"
                " states"
            )
            return
        if table > 0 and shown < _BASKET_SHARE * table:
            self.cues = [c for c in self.cues if c not in running]
            self.notes.append(
                f"running basket dropped: {shown:.2f} of {table:.2f} (prices not all said)"
            )

    # ---- every product the speaker prices (cart walks, hauls, any list of products) ----

    @staticmethod
    def _price_fact(p: _Product) -> FactIn | None:
        return next(
            (
                f
                for f in p.facts.values()
                if f.unit == "EUR" and "pro" not in f.attribute.casefold().split()
            ),
            None,
        )

    def _line_total(self, p: _Product) -> Decimal | None:
        """Price x quantity from the table ("Menge"/"Anzahl"); quantity 1 without one."""
        price = self._price_fact(p)
        if price is None:
            return None
        qty = next(
            (
                f.value
                for f in p.facts.values()
                if _bare(f.attribute) in _QUANTITY and f.unit in ("", "pcs")
            ),
            Decimal(1),
        )
        return price.value * qty

    def _mentions(self) -> list[tuple[SpeechWord, _Product, bool]]:
        """Every time a product is named: (word, product, strong). A weak mention is the one
        distinctive word of a longer name ("Crackling-Deems" for "Crackling Beam"); it counts
        only when the product's own price follows (checked by the caller)."""
        out: list[tuple[SpeechWord, _Product, bool]] = []
        tokens: dict[str, int] = {}
        for q in self.products.values():
            for token in {_bare(x) for x in q.name.split()}:
                tokens[token] = tokens.get(token, 0) + 1
        end = self.w.words[-1].end + 1 if self.w.words else 0.0
        for p in self.products.values():
            t = 0.0
            while (hit := self.name_at(p.name, t, end)) is not None:
                out.append((hit, p, True))
                t = hit.start + 0.01
        for p in self.products.values():
            words = [_bare(x) for x in p.name.split()]
            key = max(words, key=len)
            if len(words) < 2 or len(key) < 6 or tokens.get(key, 0) > 1:
                continue
            strong = [h.start for h, q, _ in out if q is p]
            for i, b in enumerate(self.w.bare):
                at = self.w.words[i]
                if b.startswith(key) and not any(abs(t0 - at.start) < 1.0 for t0 in strong):
                    out.append((at, p, False))
        return sorted(out, key=lambda m: m[0].start)

    def product_prices(self) -> None:
        """Each product whose price the speaker says gets its price card, once: the price must
        follow the product's name before another product is named (at most 12 s) and equal the
        table's price. The running basket adds price x quantity from the table and shows each
        time the total passes another 50 euros, so it never claims a partial sum is the order."""
        block_cards = [c for c in self.cues if c.component == "packshot" and "price" in c.spec]
        priced = {pr for c in block_cards for pr in c.products}
        # (time, product, card scene) of every priced product, block cards included
        basket: list[tuple[float, _Product, str | None]] = [
            (c.at + LEAD, self.products[c.products[0]], c.scene_id)
            for c in block_cards
            if c.products and c.products[0] in self.products
        ]
        mentions = self._mentions()
        for i, (word, p, strong) in enumerate(mentions):
            fact = self._price_fact(p)
            if fact is None or p.name in priced:
                continue
            later = [
                m
                for m in mentions[i + 1 :]
                if m[1] is not p and m[0].start > word.start and (m[2] or self._confirmed(m))
            ]
            until = min([word.start + _PRICE_WINDOW] + [m[0].start for m in later[:1]])
            said = next(
                (
                    n
                    for n in self.d.speech.numbers
                    if word.start <= n.start < until and _says_price(n, fact, self._approx(n))
                ),
                None,
            )
            if said is None and strong:
                # "Um die 75 Euro ... ein kompletter Schinken. Superböller ...": just before
                earlier = [m for m in mentions[:i] if m[1] is not p and m[2]]
                since = word.start - _PRICE_BEFORE
                if earlier and earlier[-1][0].start >= since:
                    since = word.start  # another product was named just before: its price
                said = next(
                    (
                        n
                        for n in self.d.speech.numbers
                        if since <= n.start < word.start and n.unit == "EUR"
                        and _says_price(n, fact, self._approx(n))
                    ),
                    None,
                )  # fmt: skip
            at = self._word_of(said) if said is not None else None
            if at is None and strong:
                at = self._shared_price(mentions, i, fact)
                if at is not None:
                    # "Alpha, Aeon, Aidos und Asoka. Die kosten je 4,50": the list shares the
                    # price; it counts in the basket, the card goes to the product named last
                    priced.add(p.name)
                    basket.append((at.start, p, None))
                    self.notes.append(f"{p.name}: shares the price said at {at.start:.1f}")
                    continue
            if at is None:
                if strong:
                    self.notes.append(f"{p.name} named at {word.start:.1f}: no price follows")
                continue
            priced.add(p.name)
            basket.append((at.start, p, None))
            how = "named" if strong else "named in part, its price confirms it"
            nxt = next((m[0].start for m in later), None)
            # the next product's page appears 1.5 s after it is named: the card is gone by then
            room = HOLD["packshot"] if nxt is None else nxt + _NEXT_GRACE - at.start
            hold = min(HOLD["packshot"], room)
            if p.name in self.d.pictures and hold >= _MIN_CARD:
                # the card leaves before the next product is named (its page or card follows)
                self.add(
                    "packshot",
                    at,
                    {"name": p.name, "price": money(fact.value)},
                    priority=0.9,
                    reason=f"product and its price ({how})",
                    products=(p.name,),
                    duration=hold,
                )
        self._lone_price(priced, basket)
        self._running_basket(sorted(basket, key=lambda b: b[0]))

    def _lone_price(
        self, priced: set[str], basket: list[tuple[float, _Product, str | None]]
    ) -> None:
        """A take about ONE pictured product ("Preislich liegt er bei etwa 1,65 Euro"): the price
        is the product's whatever word names it, so its card (and the hero with the counting
        starburst the Short draws from it) comes when the price is said."""
        lone = [p for p in self.products.values() if p.name in self.d.pictures]
        if len(self.products) != 1 or len(lone) != 1 or lone[0].name in priced:
            return
        p = lone[0]
        fact = self._price_fact(p)
        if fact is None:
            return
        said = next(
            (
                n
                for n in self.d.speech.numbers
                if n.unit == "EUR" and _says_price(n, fact, self._approx(n))
            ),
            None,
        )
        at = self._word_of(said) if said is not None else None
        if at is None or any(c.component == "packshot" and abs(c.at - at.start) < 3.0 for c in self.cues):
            return
        priced.add(p.name)
        basket.append((at.start, p, None))
        self.add(
            "packshot",
            at,
            {"name": p.name, "price": money(fact.value)},
            priority=0.9,
            reason="the take's one product and the price said for it",
            products=(p.name,),
            duration=HOLD["packshot"],
        )

    def _running_basket(self, basket: list[tuple[float, _Product, str | None]]) -> None:
        total = Decimal(0)
        for count, (t, p, scene) in enumerate(basket, start=1):
            line = self._line_total(p) or Decimal(0)
            before, total = total, total + line
            if int(total // _BASKET_STEP) > int(before // _BASKET_STEP):
                self.add(
                    "cart",
                    t + 2.9,
                    {
                        "title": "Warenkorb",
                        "from": float(before),
                        "to": float(total),
                        "count_from": count - 1,
                        "count_to": count,
                        "add": {"name": p.name, "price": money(line)},
                    },
                    priority=0.7,
                    reason="running basket total (table price x quantity)",
                    scene=scene,
                )

    def _confirmed(self, mention: tuple[SpeechWord, _Product, bool]) -> bool:
        """A weak mention (one word of the name) is a mention when that product's own price
        follows within the window ("Crackling-Deems ... 4,50"), not a passing word
        ("Cracklingwolke ... die kosten 2,95")."""
        word, q, _ = mention
        fact = self._price_fact(q)
        return fact is not None and any(
            word.start <= n.start < word.start + _PRICE_WINDOW and _says_price(n, fact)
            for n in self.d.speech.numbers
        )

    def _shared_price(
        self, mentions: list[tuple[SpeechWord, _Product, bool]], i: int, fact: FactIn
    ) -> SpeechWord | None:
        """The product's price said for several products after it, before any other price:
        "Alpha, Aeon, Aidos und Asoka. Die kosten je 4,50", "die Agathia ... und die Mephisto.
        Die kosten auch jeweils 9,95", or no figure at all: "Blauer Berber für den exakt
        selben Preis" (the price said last, when it is this product's table price)."""
        word = mentions[i][0]
        prices = sorted(
            (n for n in self.d.speech.numbers if n.unit in ("EUR", "") and n.start > word.start),
            key=lambda n: n.start,
        )
        first = next((n for n in prices if n.unit == "EUR" or _says_price(n, fact)), None)
        if (
            first is not None
            and first.start - word.start <= _SHARED_WINDOW
            and _says_price(first, fact)
        ):
            before = {_bare(w.text) for w in self.w.between(first.start - 3.0, first.start)}
            if before & _SHARED:
                return self._word_of(first)
        same = self.w.find_any(("selben Preis", "gleichen Preis", "denselben Preis"), word.start,
                               word.start + _PRICE_WINDOW)  # fmt: skip
        if same is not None:
            said = [n for n in self.d.speech.numbers if n.unit == "EUR" and n.start < word.start]
            if said and max(said, key=lambda n: n.start).value == fact.value:
                return same
        return None

    def _other_named(self, p: _Product, named: SpeechWord | None, at: SpeechWord) -> bool:
        if named is None or at.start <= named.start:
            return False
        return any(
            q is not p and self.name_at(q.name, named.start + 0.3, at.start) is not None
            for q in self.products.values()
        )

    def _compares(self, at: SpeechWord) -> bool:
        """The speech around ``at`` compares ("mehr als", "die teuerste", "im Vergleich")."""
        bare = [_bare(x.text) for x in self.w.between(at.start - 6.0, at.start + 4.0)]
        pairs = set(pairwise(bare))
        return any(b.startswith(_COMPARING) for b in bare) or bool(
            pairs & {("mehr", "als"), ("weniger", "als")}
        )

    def _brief_totals(self, s: SpeechScene) -> None:
        """A total or count the brief states ("Zwischensumme vor Rabattcode | 512,65 €",
        "Artikel im Warenkorb | 28 verschiedene, 36 Packungen"), said by the speaker exactly or
        rounded ("512 Euro ungefähr"): its card with the brief's figure and words. Once each."""
        totals = [f for f in self.d.facts if not f.entity and f.unit in ("EUR", "")]
        for n in self.d.speech.numbers:
            if not s.start <= n.start < s.end or n.unit not in ("EUR", "", "pcs") or n.value < 10:
                continue
            word = self._word_of(n)
            if word is None:
                continue
            near = {_bare(x.text) for x in self.w.between(n.start - 2.0, n.end + 1.5)}
            rounded = bool(near & _APPROX) or "ungefähr" in near
            euro = n.unit == "EUR"
            fact = next(
                (
                    f
                    for f in totals
                    if (f.unit == "EUR") == euro
                    and (
                        f.value == n.value
                        or (euro and rounded and abs(f.value - n.value) <= _ROUNDED * f.value)
                    )
                ),
                None,
            )
            if fact is None:
                continue
            own = _noun_after(self.d.amounts.get(fact.attribute, ""), fact.value)
            label = _short(fact.attribute) if euro else (own or _short(fact.attribute))
            if any(c.component == "stat" and c.spec.get("label") == label for c in self.cues):
                continue
            if any(
                c.component in ("stat", "cart") and abs(c.at - word.start) < 3.0 for c in self.cues
            ):
                continue
            value: Json = de_number(fact.value, 2) if euro else int(fact.value)
            self.add(
                "stat",
                word,
                {"label": label, "value": value, "unit": "€" if euro else "", "approx": False,
                 "eyebrow": "", "source": ""},
                priority=0.88,
                reason="a total the brief states, as the speaker says it",
                scene=s.scene_id,
                duration=3.4,
            )  # fmt: skip

    def _codes(self, s: SpeechScene) -> None:
        """The speaker gives a discount code ("mit dem Code 5MES..."): the ticket with the
        brief's spelling, typed while it is said, and the discount when a percentage is said
        close by. The spoken token must start like the written code (the recogniser mangles
        codes: "5MESKYOUTUBE" for 5MESCYT), or the brief must hold exactly one code."""
        if not self.d.codes:
            return
        words = self.w.between(s.start, s.end)
        for i, x in enumerate(words):
            if not _bare(x.text).endswith("code"):
                continue
            nxt = words[i + 1 : i + 4]
            token = next((w for w in nxt if re.search(r"\d", w.text) or w.text.isupper()), None)
            if token is None:
                continue
            said = _bare(token.text).upper()
            code = next((c for c in self.d.codes if said[:3] == c[:3].upper()), None)
            if code is None and len(self.d.codes) == 1:
                code = self.d.codes[0]
            if code is None:
                self.notes.append(
                    f"code said at {token.start:.1f} ({token.text}) is not in the brief"
                )
                continue
            spec: dict[str, Json] = {"code": code, "label": "Rabattcode"}
            pct = next(
                (
                    n
                    for n in self.d.speech.numbers
                    if n.unit == "%" and abs(n.start - token.start) <= _CODE_PERCENT_WINDOW
                ),
                None,
            )
            if pct is not None:
                spec["value"] = f"-{de_number(pct.value)} %"
            self.add(
                "coupon",
                x,
                spec,
                priority=0.95,
                reason="the discount code the speaker gives (brief spelling)",
                scene=s.scene_id,
                duration=4.2,
                beats=[token.start, token.end],
            )

    def _respect_footage(self, c: SceneCue) -> SceneCue | None:
        """A full-screen part over footage the edit shows hides that footage: the typed search
        becomes an address bar over it, other full-screen parts give way."""
        if c.stage != "full" or not self.d.footage:
            return c
        covered = sum(max(0.0, min(c.end, b) - max(c.at, a)) for a, b in self.d.footage)
        if covered < 0.4 * c.duration:
            return c
        if c.component == "search":
            spec: dict[str, Json] = {"url": c.spec.get("query", ""), "label": ""}
            if "beats_at" in c.spec:
                spec["beats_at"] = c.spec["beats_at"]
            return replace(c, component="url_bar", spec=spec, duration=3.8)
        self.notes.append(f"over footage: {c.component} at {c.at:.1f} ({c.scene_id}) gives way")
        return None

    # ---- product blocks (repeated block grammar, scoreboards, hand-offs) ----

    def _type(self, name: str) -> str:
        return self.d.labels.get(name, {}).get("Typ", "")

    def _all(self, attribute: str) -> list[tuple[str, Decimal]]:
        """Every product's value of one attribute, in block order (then name)."""
        order = {p.name: p.block or 99 for p in self.products.values()}
        rows = [
            (p.name, p.facts[attribute].value)
            for p in self.products.values()
            if attribute in p.facts
        ]
        return sorted(rows, key=lambda r: (order[r[0]], r[0]))

    def _ranked(self) -> bool:
        """A ranking: the brief's table has a rank column ("Nr.", "Platz", "Rang", "Rank"), or
        most product blocks are introduced with a number ("Batterie eins", "Platz 3")."""
        if any(
            _bare(a).startswith(("nr", "platz", "rang", "rank"))
            for q in self.products.values()
            for a in q.facts
        ):
            return True
        counted = 0
        for p in self.blocks:
            s = p.scene
            word = self.name_at(p.name, s.start, s.end) if s is not None else None
            intro = self.w.between(word.start - 2.0, word.start) if word else []
            if any(_bare(w.text) in _ORDINALS or _bare(w.text).isdigit() for w in intro):
                counted += 1
        return bool(self.blocks) and counted * 2 > len(self.blocks)

    def product_blocks(self) -> None:
        total = Decimal(0)
        count = 0
        n_blocks = self.n_blocks
        ranked = self._ranked()
        for i, p in enumerate(self.blocks):
            s = p.scene
            assert s is not None
            sid = s.scene_id
            kind = self._type(p.name)
            name_word = self.name_at(p.name, s.start, s.end)
            # the card lands on the introduction ("Batterie Nummer 1", "das Flaggschiff:")
            intro = self.w.between(name_word.start - 2.0, name_word.start) if name_word else []
            rank_at = intro[0] if intro else name_word
            # a "2 / 5" card only where the table ranks the products (a cart walk is no ranking)
            if rank_at is not None and ranked:
                spec: dict[str, Json] = {"index": p.block, "total": n_blocks, "name": p.name}
                if kind:
                    spec["chip"] = kind
                self.add(
                    "rank",
                    rank_at,
                    spec,
                    priority=0.95,
                    reason="block intro (repeated block grammar)",
                    scene=sid,
                )
            if (
                name_word is not None
                and p.name in self.d.pictures
                and not any(g.unit == "EUR" for g in p.facts.values())
            ):  # no price in the brief: the product is shown when it is named
                self.add("packshot", name_word.start + 0.6, {"name": p.name}, priority=0.9,
                         reason="the product as it is named", scene=sid, products=(p.name,))  # fmt: skip
            seen: set[str] = set()
            for n, f in self._numbers_of(p, s):
                if f.attribute in seen:
                    continue
                seen.add(f.attribute)
                word = self._word_of(n)
                if word is None:
                    continue
                a = f.attribute
                kind_of = self.attribute_kind(p, f)
                if self._other_named(p, name_word, word):
                    # "Asoka ... Die Crackling Beams kosten 4,50": the figure is the later
                    # product's, even when it equals this product's value
                    self.notes.append(
                        f"{a} at {word.start:.1f} belongs to a later product, not {p.name}"
                    )
                    continue
                if kind_of == "price":
                    count += 1
                    before, total = total, total + f.value
                    if p.name in self.d.pictures:
                        self.add(
                            "packshot",
                            word,
                            {"name": p.name, "price": money(f.value)},
                            priority=0.9,
                            reason="product and its price",
                            scene=sid,
                            products=(p.name,),
                        )
                    del before  # the running basket comes from product_prices (line totals)
                elif kind_of == "count":
                    if not ranked and not self._compares(word):
                        self.notes.append(f"{a} {f.value} of {p.name}: no comparison said")
                        continue
                    rows = self._all(a)
                    self.add(
                        "stat",
                        word,
                        {
                            "label": a,
                            "value": int(f.value),
                            "eyebrow": kind,
                            "compare": [
                                {"label": nm, "value": int(v), "current": nm == p.name}
                                for nm, v in rows
                            ],
                        },
                        priority=0.8,
                        reason=f"{a} vs the other products",
                        scene=sid,
                        beats=[word.start + 1.3],
                    )
                elif kind_of == "total":
                    per, by = self._ratio_parts(p, f)  # type: ignore[misc]
                    exact = per.value == (f.value / by.value).quantize(per.value)
                    tail = per.attribute.rsplit(" pro ", 1)[-1]
                    w2 = self.w.find_any((f"pro {tail}",), word.start, word.start + 8.0)
                    self.add("equation", word, {
                        "terms": [{"value": _with_unit(f.value, f.unit), "label": a},
                                  {"value": _with_unit(by.value, by.unit), "label": by.attribute}],
                        "ops": ["÷"], "result": {"value": _with_unit(per.value, per.unit), "label": f"pro {tail}"},
                        "approx": not exact},
                        priority=0.85, reason="the computation the speaker walks through", scene=sid,
                        beats=[word.start, word.start + 1.0, (w2.start if w2 else word.start + 2.2)])  # fmt: skip
                elif kind_of in ("per", "measure"):
                    if not ranked and not self._compares(word):
                        self.notes.append(f"{a} of {p.name}: no comparison said, no bars")
                        continue
                    rows = self._all(a)
                    self.add("bars", word, {"title": a, "unit": UNIT_TEXT.get(f.unit, f.unit), "approx": kind_of == "per",
                             "bars": [{"label": nm, "value": float(v), "current": nm == p.name} for nm, v in rows]},
                             priority=0.8 if kind_of == "per" else 0.75, reason=f"{a} vs the others", scene=sid)  # fmt: skip
                elif kind_of == "duration":
                    seconds = int(
                        f.value * (60 if f.unit == "min" else 3600 if f.unit == "h" else 1)
                    )
                    self.add(
                        "stopwatch",
                        word,
                        {"seconds": seconds, "label": a},
                        priority=0.75,
                        reason=a,
                        scene=sid,
                    )
                elif kind_of == "rate":
                    other = self._other_rate(p, word, a)
                    spec3: dict[str, Json] = {
                        "rate": float(f.value),
                        "seconds": 3,
                        "label": p.name,
                        "unit": a,
                    }
                    beats: list[float] = []
                    if other is not None:
                        spec3["compare"] = {"label": other[0], "rate": float(other[1])}
                        beats = [word.start, other[2]]
                    self.add("barcode", word, spec3, priority=0.8, reason=f"{a} made visible", scene=sid,
                             beats=beats)  # fmt: skip
            self._handoff(p, self.blocks[i + 1] if i + 1 < len(self.blocks) else None)
            self._claims(s)

    def unit_of(self, attribute: str) -> str:
        return next((p.facts[attribute].unit for p in self.blocks if attribute in p.facts), "")

    def table_columns(self) -> list[str]:
        """The numeric columns every product has, counts and measures first, values per unit
        and rates next, the price last (at most 6)."""
        if not self.blocks:
            return []
        first = self.blocks[0]
        shared = [a for a in first.facts if all(a in p.facts for p in self.blocks)]
        order = {
            "count": 0,
            "measure": 1,
            "duration": 2,
            "per": 3,
            "rate": 4,
            "total": 5,
            "price": 6,
        }
        kinds = {a: self.attribute_kind(first, first.facts[a]) for a in shared}
        cols = sorted(shared, key=lambda a: (order.get(kinds[a], 9), shared.index(a)))
        cols = [a for a in cols if kinds[a] != "total"]  # its per-unit column says it better
        price = [a for a in cols if kinds[a] == "price"]
        return [a for a in cols if kinds[a] != "price"][: 6 - len(price[:1])] + price[:1]

    def two_measures(self) -> tuple[str, str] | None:
        """Two measures per product for a 2x2 map: a value per unit (x) and a rate (y), else
        the first two non-price columns."""
        cols = self.table_columns()
        if not self.blocks:
            return None
        first = self.blocks[0]
        kinds = {a: self.attribute_kind(first, first.facts[a]) for a in cols}
        per = [a for a in cols if kinds[a] == "per"]
        rate = [a for a in cols if kinds[a] == "rate"]
        if per and rate:
            return per[0], rate[0]
        rest = [a for a in cols if kinds[a] != "price"]
        return (rest[0], rest[1]) if len(rest) >= 2 else None

    def _ratio_parts(self, p: _Product, f: FactIn) -> tuple[FactIn, FactIn] | None:
        """``f`` is a total the table also gives per unit ("Effektmenge" with "Effektmenge pro
        Schuss" and "Schuss"): (the per-unit fact, the divisor fact)."""
        for g in p.facts.values():
            head, sep, tail = g.attribute.partition(" pro ")
            if sep and head == f.attribute and tail in p.facts:
                return g, p.facts[tail]
        return None

    def attribute_kind(self, p: _Product, f: FactIn) -> str:
        """What a table column is, from its unit and its name alone: price (EUR), rate (per
        second/minute), per (a value per unit), duration (s, min, h), total (a column the table
        also divides), count (no unit), measure (any other unit)."""
        a = f.attribute.casefold()
        if f.unit == "EUR":
            return "price"
        if " pro " in a or "/" in a:
            return "rate" if re.search(r"(sekunde|minute|stunde)$", a) else "per"
        if f.unit in ("s", "min", "h"):
            return "duration"
        if self._ratio_parts(p, f) is not None:
            return "total"
        return "count" if f.unit in ("", "shots", "pcs") else "measure"

    def _word_of(self, n: SpeechNumber) -> SpeechWord | None:
        for wid in n.word_ids:
            if wid in self.w.index:
                return self.w.words[self.w.index[wid]]
        return None

    def _other_rate(
        self, p: _Product, word: SpeechWord, a: str
    ) -> tuple[str, Decimal, float] | None:
        for q in self.products.values():
            if q.name == p.name or a not in q.facts:
                continue
            hit = self.name_at(q.name, word.start, word.start + 6.0)
            if hit is not None:
                return q.name, q.facts[a].value, hit.start
        return None

    def _handoff(self, p: _Product, nxt: _Product | None) -> None:
        """'Gegen <next>' / 'Im Vergleich zu <other>': the delta as bars with the other product;
        the next product's silhouette closes the block."""
        s = p.scene
        assert s is not None
        for q in self.products.values():
            if q.name == p.name:
                continue
            hit = self.name_at(q.name, s.start + 4.0, s.end)
            if hit is None:
                continue
            tail = " ".join(w.text for w in self.w.between(hit.start, hit.start + 7.0)).casefold()
            shared = [g for g in p.facts.values() if g.attribute in q.facts and g.unit != "EUR"]
            for g in shared:
                attr, unit = g.attribute, UNIT_TEXT.get(g.unit, g.unit)
                said = [w for w in _UNIT_WORDS.get(g.unit, ()) if w in tail]
                said += [t for t in re.findall(r"\w{5,}", attr.casefold()) if t[-5:] in tail]
                if said:
                    self.add(
                        "bars",
                        hit,
                        {
                            "title": attr,
                            "unit": unit,
                            "bars": [
                                {
                                    "label": p.name,
                                    "value": float(p.facts[attr].value),
                                    "current": True,
                                },
                                {
                                    "label": q.name,
                                    "value": float(q.facts[attr].value),
                                    "ghost": True,
                                },
                            ],
                        },
                        priority=0.82,
                        reason=f"hand-off: {p.name} against {q.name}",
                        scene=s.scene_id,
                    )
                    break
            break
        # No silhouette teaser of the next product: a box-shaped product's silhouette is a plain
        # black rectangle on screen (owner review 2026-11-17), and the block's own intro follows.
        del nxt

    def _claims(self, s: SpeechScene) -> None:
        for w in (self.w.find_any(("Laut Lidl",), s.start, s.end),):
            if w is not None:
                self.add(
                    "source_tag",
                    w,
                    {"text": "LAUT LIDL", "kind": "source"},
                    priority=0.6,
                    reason="sourced claim (compliance)",
                    scene=s.scene_id,
                )

    # ---- the plan's other choices, realised with data ----

    def from_plan(self) -> None:
        handled = {c for p in self.blocks if p.scene for c in [p.scene.scene_id]}
        for c in sorted(self.d.chosen, key=lambda c: c.start):
            comp = c.realisation.component
            params = dict(c.realisation.params)
            scene = self._scene(c.scene_id)
            if scene is None or c.scene_id in handled:
                continue
            word = (
                self.w.words[self.w.index[c.anchor_word_id]]
                if c.anchor_word_id in self.w.index
                else None
            )
            if word is None:
                continue
            fn = _PLAN_PARTS.get(comp)
            if fn is None:
                continue
            if fn in (_matrix, _scatter, _spectrum, _leaderboard) and self.named(scene) >= 3:
                continue  # a comparison scene is composed as a whole (detectors)
            fn(self, c, scene, word, params)

    def detectors(self) -> None:
        """Trigger signatures that need no plan choice: they fire on the words and the facts
        alone (a rule stated with 'maximal ... pro', a date, a question, a fact count, the
        products a scene names, the alarm-clock motif and its callback)."""
        blocks = {p.scene.scene_id for p in self.blocks if p.scene}
        scenes = list(self.d.speech.scenes)
        for k, s in enumerate(scenes):
            if s.scene_id in blocks:
                head = self.w.between(s.start, s.end)
                if head:  # a product block may still name the motif time ("0 Uhr")
                    _clock(self, _fake(s, head[0]), s, head[0], {})
                continue
            words = self.w.between(s.start, s.end)
            if not words:
                continue
            fake = _fake(s, words[0])
            _stamp(self, fake, s, words[0], {})
            if not (k == len(scenes) - 1 and self._cta(s)):
                _question(self, fake, s, words[0], {})
            _toast(self, fake, s, words[0], {})
            _source(self, fake, s, words[0], {})
            _clock(self, fake, s, words[0], {})
            for x in words:
                if any(_bare(x.text) == p.split()[0] for p in _OPEN_LOOPS):
                    _redaction(self, fake, s, x, {})
            self._urls(s, k)
            self._codes(s)
            self._brief_totals(s)
            self._parts_to_total(s)
            # a comparison of the products (three named AND compared, not listed in passing):
            # the chart, then the table
            if self.named(s) >= 3 and any(_bare(x.text).startswith(_COMPARING) for x in words):
                _scatter(self, fake, s, words[0], {})
                _spectrum(self, fake, s, words[0], {})
                scat = next(
                    (x for x in self.cues if x.component == "scatter" and x.scene_id == s.scene_id),
                    None,
                )
                after = self.w.between(scat.end + 0.3, s.end) if scat is not None else words
                if after:
                    _matrix(self, _fake(s, after[0]), s, after[0], {})
            for n in self.d.speech.numbers:
                if not s.start <= n.start < s.end or (w := self._word_of(n)) is None:
                    continue
                if n.unit == "date" and not any(
                    x.component == "two_lane" and x.scene_id == s.scene_id for x in self.cues
                ):
                    _date(self, fake, s, w, {})
                elif n.unit in ("", "pcs", "EUR"):
                    _stat_number(self, fake, s, w, {"number_ids": n.id})
            self._comment_prompt(s)
            self._rule_notes(s)
            self._legal(s)
            self._claim(s)
            self._no_need(s)
            self._category(s)
            self._silvester(s)
            self._delivery(s)
            self._facts(s)
            self._lineup(s, words)
            self._picks(s, words)
            if k == len(scenes) - 1:
                self._callback(s, words)
        self._ribbon()
        self._ladders()
        self._rules_boards()

    def _named_pictured(self, before: float) -> list[str]:
        """The products with a supplied picture the speech names before ``before``, in the order
        they are first named."""
        found = [
            (hit.start, p.name)
            for p in self.products.values()
            if p.name in self.d.pictures
            and (hit := self.name_at(p.name, 0.0, before)) is not None
        ]
        return [name for _, name in sorted(found)]

    def _closing_question(self, s: SpeechScene) -> list[SpeechWord] | None:
        """The last sentence of the take when it is a short question to the viewer."""
        sentences = self.w.sentences(s.start, s.end)
        last = sentences[-1] if sentences else []
        text = " ".join(x.text for x in last).strip()
        if text.endswith("?") and 2 <= len(last) <= 9 and not any(ch.isdigit() for ch in text):
            return last
        return None

    def _cta(self, s: SpeechScene) -> bool:
        """The take ends on a question and two or more pictured products were named before it:
        the question with those products as the choices (``cta_vote``)."""
        sent = self._closing_question(s)
        names = self._named_pictured(sent[0].start) if sent else []
        if not sent or len(names) < 2:
            return False
        words = [x.text for x in sent]
        half = (len(words) + 1) // 2
        lines = [" ".join(words)]
        if len(words) > 3:
            lines = [" ".join(words[:half]), " ".join(words[half:])]
        self.add(
            "cta_vote",
            sent[0],
            {"lines": [ln.rstrip("?,.!") + ("?" if ln is lines[-1] else "") for ln in lines],
             "items": [{"name": n} for n in names[:4]]},
            priority=0.88,
            reason="the question to the viewer, the named products as the choices",
            scene=s.scene_id,
            products=tuple(names[:4]),
            duration=max(3.6, sent[-1].end - sent[0].start + 1.6),
        )
        return True

    def _ribbon(self) -> None:
        """The speech counts the products ("drei Artikel") and pictured products follow: the count
        as a ribbon with their pictures peeking in."""
        for n in self.d.speech.numbers:
            if n.unit != "pcs" or not 2 <= n.value <= 4 or (w := self._word_of(n)) is None:
                continue
            names = self._named_pictured(n.start + 40.0)
            names = [x for x in names if self.name_at(x, n.start, n.start + 40.0) is not None]
            if len(names) < 2:
                continue
            self.add(
                "ribbon_minis",
                w,
                {"text": n.text.rstrip(".,!?"), "items": [{} for _ in names[:4]]},
                priority=0.8,
                reason="the products are counted, the pictures of the products to come",
                scene=n.scene_id,
                products=tuple(names[:4]),
                duration=3.4,
            )
            return

    def _claim(self, s: SpeechScene) -> None:
        """The take opens on a superlative ("Das hier ist der lauteste Single-Shot in
        Deutschland"): the product slams in, the claim lands line by line on the spoken words."""
        if any(x.component == "hero_lines" for x in self.cues) or s.start > 1.5:
            return
        names = self._named_pictured(s.end + 30.0)
        sentences = self.w.sentences(s.start, s.end)
        if not names or not sentences:
            return
        sent = sentences[0]
        sup = next((k for k, x in enumerate(sent) if _SUPERLATIVE.search(_bare(x.text))), None)
        if sup is None:
            return
        start = sup - 1 if sup and _bare(sent[sup - 1].text) in {"der", "die", "das"} else sup
        claim = sent[start:]
        # "... der lauteste Böller in ganz Deutschland und das Besondere, ...": the claim ends
        # where the sentence goes on with another clause
        end = next(
            (k for k, x in enumerate(claim) if k >= 2 and _bare(x.text) in _CLAUSE_START), None
        )
        claim = claim[:end] if end else claim
        if len(claim) > 8:
            return
        cut = next((k for k, x in enumerate(claim) if k > 2 and _bare(x.text) in _CLAIM_BREAK), None)
        parts = [claim[:2], claim[2:cut], claim[cut:]] if cut else [claim[:2], claim[2:]]
        parts = [p for p in parts if p]
        lines = [" ".join(x.text.strip(".,!?") for x in p).upper() for p in parts]
        self.add(
            "hero_lines",
            claim[0],
            {"lines": list[Json](lines)},
            priority=0.88,
            reason="the take opens on a superlative claim about the product",
            scene=s.scene_id,
            products=(names[0],),
            beats=[p[0].start for p in parts],
            duration=max(3.4, sent[-1].end - claim[0].start + 1.0),
        )

    def _category(self, s: SpeechScene) -> None:
        """"F2-Feuerwerksartikel", "Kategorie F3": the class as a stamp."""
        for x in self.w.between(s.start, s.end):
            m = _CATEGORY.fullmatch(x.text.strip(".,!?"))
            if m is None or len(_classes_named(self.w.words)) >= 2:
                continue  # classes named in a row get the ladder (``_ladders``), not a stamp each
            self.add(
                "stamp",
                x,
                {"text": f"Kategorie {m.group(1).upper()}"},
                priority=0.8,
                reason="the fireworks category the speaker names",
                scene=s.scene_id,
                duration=2.4,
            )
            return

    def _ladders(self) -> None:
        """Classes named in a row ("F1, Kleinstfeuerwerk ... F2 ist das klassische Silvesterfeuerwerk
        ... F3 ... F4"): a mosaic of their articles, blurred before the first class; at each class its
        article un-blurs and takes the focus, the rules said next (age, season, permit) as chips on
        the words that say them; the closing question gets the articles as the choices."""
        words = self.w.words
        first: dict[int, int] = {}
        for i, x in enumerate(words):
            if m := _FCLASS.fullmatch(_bare(x.text)):
                first.setdefault(int(m.group(1)), i)
        if len(first) < 2:
            return
        order = sorted(first)
        pics = [n for n in _CLASS_PICTURES if n in self.d.pictures]
        slot = {k: pics.index(_CLASS_PICTURES[k - 1]) if _CLASS_PICTURES[k - 1] in pics else -1 for k in order}
        if not pics:
            return
        stops = {k: min([j for j in first.values() if j > first[k]] or [len(words)]) for k in order}
        titles = {
            k: next(
                (
                    words[j].text.strip(".,!?")
                    for j in range(first[k] + 1, stops[k])
                    if _bare(words[j].text).endswith(("feuerwerk", "feuerwerks"))
                ),
                "",
            )
            for k in order
        }
        tiles = [{"label": f"F{k}", "title": titles[k], "pic": slot[k]} for k in order]
        products = tuple(pics)
        # "... gibt es ganze vier Feuerwerkskategorien": the soft mosaic of all of them, none lit yet
        count = next(
            (
                (x, words[k + 1])
                for k, x in enumerate(words[:-1])
                if _bare(x.text) == "vier"
                and _bare(words[k + 1].text).endswith(("kategorien", "klassen"))
                and x.start < words[first[order[0]]].start
            ),
            None,
        )
        if count is not None:
            self.add(
                "class_mosaic",
                count[0],
                {"tiles": list[Json](tiles), "focus": -2, "ribbon": "4 Kategorien"},  # type: ignore[arg-type]
                priority=0.88,
                reason="the number of classes is said before the first one: their articles, still soft",
                scene=None,
                products=products,
                duration=min(3.6, max(2.6, words[first[order[0]]].start - count[0].start + 0.5)),
            )
        # the closing question about the classes: the articles as the choices to vote for
        closing = next(
            (
                x
                for x in reversed(words)
                if _bare(x.text).startswith("kategorie") and words[-1].text.endswith("?")
            ),
            None,
        )
        if closing is not None and closing.start > words[first[order[-1]]].start:
            sent = next(
                (s for s in self.w.sentences(words[0].start, words[-1].end) if closing in s), None
            )
            if sent:
                said = [x.text for x in sent]
                half = (len(said) + 1) // 2
                lines = [" ".join(said)] if len(said) <= 3 else [" ".join(said[:half]), " ".join(said[half:])]
                self.add(
                    "cta_vote",
                    sent[0],
                    {
                        "lines": [ln.rstrip("?,.!") + ("?" if ln is lines[-1] else "") for ln in lines],
                        "items": [{"name": f"F{k}"} for k in order if slot[k] >= 0],
                    },
                    priority=0.92,
                    reason="the closing question about the classes: their articles as the choices",
                    scene=None,
                    products=products,
                    duration=max(4.0, sent[-1].end - sent[0].start + 1.6),
                )
        for pos, k in enumerate(order):
            i, stop = first[k], stops[k]
            head = words[i]
            limit = min(words[stop - 1].end, head.start + _LADDER_HOLD)
            near = [w for w in words[i:stop] if w.start <= limit]
            chips = _rule_chips(near)[:2]
            end = near[-1].end if near else head.end
            self.add(
                "class_mosaic",
                head,
                {
                    "tiles": list[Json](tiles),  # type: ignore[arg-type]
                    "focus": pos,
                    "chips": [c for c, _ in chips],
                },
                priority=0.88,
                reason=f"the class F{k} the speaker names: its article takes the focus in the mosaic",
                scene=None,
                products=products,
                beats=[t for _, t in chips],
                duration=min(_LADDER_HOLD + 0.8, max(3.4, end - head.start + 1.0)),
            )

    def _rules_boards(self) -> None:
        """Rules the speaker states in a row (what is allowed, what is not): one board, a tick or
        a cross per row, each popping on the words that say it."""
        words = self.w.words
        rows = _rule_rows(words)
        boards: list[list[tuple[bool, str, float, float]]] = []
        for r in rows:
            if boards and r[2] - boards[-1][0][2] <= _BOARD_SPAN and len(boards[-1]) < _BOARD_ROWS:
                boards[-1].append(r)
            else:
                boards.append([r])
        for b in boards:
            if len(b) < 2:
                continue
            around = " ".join(
                x.text for x in words if b[0][2] - _BOARD_APART <= x.start <= b[-1][3]
            )
            title = "P1" if re.search(r"\bP1\b", around) else ""
            head = next(x for x in words if x.start >= b[0][2] - 0.01)
            self.add(
                "rules_board",
                head,
                {"title": title, "rows": [{"ok": ok, "text": text} for ok, text, _, _ in b]},
                priority=0.86,
                reason="rules the speaker states in a row: what is allowed and what is not",
                scene=None,
                beats=[a for _, _, a, _ in b],
                duration=max(4.0, b[-1][3] - b[0][2] + 1.8),
            )

    def _delivery(self, s: SpeechScene) -> None:
        """"... ist bei Röder Feuerwerk erhältlich": a shop is named as the place to get it: the
        delivery van drops a parcel and the doorbell rings (the fun way to say "order it")."""
        for sent in self.w.sentences(s.start, s.end):
            text = " ".join(x.text for x in sent)
            m = _SHOP.search(text)
            if m is None:
                continue
            at = next((x for x in sent if _bare(x.text) == _bare(m.group("shop").split()[0])), sent[0])
            self.add(
                "fx_delivery",
                at,
                {"bell": True, "from": "left"},
                priority=0.8,
                reason=f"a shop is named as the place to get it ({m.group('shop')})",
                scene=s.scene_id,
                duration=3.6,
            )
            return

    def _silvester(self, s: SpeechScene) -> None:
        """"... an Silvester ...": the day on a calendar (31. Dezember)."""
        for x in self.w.between(s.start, s.end):
            if any(c.component == "date_chip" and abs(c.at - x.start) < 6.0 for c in self.cues):
                return
            if _bare(x.text) in ("silvester", "silvesterabend"):
                self.add(
                    "date_chip",
                    x,
                    {"label": "SILVESTER", "date": "31.12."},
                    priority=0.75,
                    reason="a day the viewer must remember",
                    scene=s.scene_id,
                )
                return

    def _no_need(self, s: SpeechScene) -> None:
        """"... brauchst du nicht mal einen Schein": the form crossed out, the spoken words as the
        good news."""
        for sent in self.w.sentences(s.start, s.end):
            text = " ".join(x.text for x in sent)
            m = _NO_NEED.search(text)
            if m is None or len(sent) > 16:
                continue
            at = next((x for x in sent if _bare(x.text) == _bare(m.group("noun"))), sent[0])
            lead = m.group("lead").strip(" ,")
            self.add(
                "doc_cross",
                at,
                {"title": m.group("noun").capitalize(), "banner": f"{lead} {m.group('noun')}"},
                priority=0.84,
                reason="something usually needed is not needed",
                scene=s.scene_id,
                duration=3.0,
            )
            return

    def _facts(self, s: SpeechScene) -> None:
        """Two to four measures named in one sentence ("vier 30 Millimeter Rohre ... 25 Gramm NEM"):
        a chip per number, popping as it is said, the noun after it as the label."""
        for sent in self.w.sentences(s.start, s.end):
            a, b = sent[0].start, sent[-1].end
            nums = [
                n
                for n in self.d.speech.numbers
                if a <= n.start <= b
                and n.unit not in ("EUR", "%", "pcs", "date", "time", "uhr")
                and not _is_age_or_day(sent, n)
            ]
            if not 2 <= len(nums) <= 4:
                continue
            items: list[Json] = []
            beats: list[float] = []
            for k, n in enumerate(nums):
                # the number and its unit sign once ("25 mm", never "25 mm mm"), then the noun
                # that names the measure; a neighbour's unit word is never this one's label
                big = _with_unit(n.value, n.unit)
                until = nums[k + 1].start if k + 1 < len(nums) else b + 1.0
                items.append({"big": big, "small": _measure_noun(sent, n, until)})
                beats.append(n.start)
            pictured = self._named_pictured(b)
            first = next(x for x in sent if x.end > nums[0].start)
            self.add(
                "facts_board",
                first,
                {"items": items, "title": "Das steckt drin"},
                priority=0.83,
                reason="measures of one product named in one breath",
                scene=s.scene_id,
                products=tuple(pictured[:1]),
                beats=beats,
                duration=max(3.4, nums[-1].end - nums[0].start + 2.2),
            )
            return

    def _legal(self, s: SpeechScene) -> None:
        """A legal line the speaker says (age limit, days of use): shown with a minimum hold,
        in the speaker's own words (P7)."""
        for sent in self.w.sentences(s.start, s.end):
            text = " ".join(x.text for x in sent).strip()
            if re.search(r"\bab 18\b", text) and len(sent) <= 14:
                # the spoken lead-in ("Und wie immer") is not part of the notice
                text = re.sub(
                    r"^(und\s+)?(wie immer|natürlich|übrigens)[,:]?\s+", "", text, flags=re.I
                )
                text = text[:1].upper() + text[1:]
                self.add("keyword", sent[0], {"text": text.rstrip("."), "eyebrow": "Hinweis"}, priority=0.82,
                         reason="legal line (minimum hold 3 s)", scene=s.scene_id,
                         duration=max(3.5, sent[-1].end - sent[0].start + 1.0))  # fmt: skip
                return

    def _rule_notes(self, s: SpeechScene) -> None:
        """The brief's note on an amount ("39,95 € (gleiche Batterie mehrfach: nur einmal)"),
        stamped when the speaker states it ("... passiert das Ganze nur einmalig")."""
        if any(
            x.component == "stamp" and x.reason.startswith("the brief's rule") for x in self.cues
        ):
            return
        for label, cell in self.d.amounts.items():
            m = re.search(r"\(([^):]{3,40}):\s*([^)]{3,24})\)", cell)
            if m is None:
                continue
            key = _bare(m.group(2).split()[-1])[:6]  # "einmal" matches "einmalig"
            topic = re.findall(r"\w{5,}", label.casefold())
            for x in self.w.between(s.start, s.end):
                if not _bare(x.text).startswith(key):
                    continue
                around = " ".join(
                    y.text for y in self.w.between(x.start - 12.0, x.start + 2.0)
                ).casefold()
                if topic and any(t in around for t in topic):
                    self.add("stamp", x, {"text": m.group(2).upper(), "sub": f"{m.group(1)}"},
                             priority=0.8, reason="the brief's rule, as the speaker states it", scene=s.scene_id)  # fmt: skip
                    return

    def _comment_prompt(self, s: SpeechScene) -> None:
        """'Schreib ... in die Kommentare, was dir wichtiger ist': the question, set in type."""
        for sent in self.w.sentences(s.start, s.end):
            text = " ".join(x.text for x in sent)
            m = re.search(r"Kommentare?,?\s+(.{6,48}?)[.?!]?$", text)
            if m is None:
                continue
            ask = m.group(1).strip(" ,.")
            if len(ask.split()) > 7:
                continue
            # a dependent clause becomes the question ("was dir wichtiger ist" -> "Was ist dir
            # wichtiger")
            q = re.match(r"^(was|wer|welche[rsn]?|wie)\s+(.+?)\s+(ist|sind)$", ask, re.IGNORECASE)
            if q is not None:
                rest = q.group(2).split()
                # "welcher Artikel dein Favorit ist" -> "welcher Artikel ist dein Favorit"
                lead = rest[:1] if rest and rest[0][:1].isupper() else []
                ask = " ".join([q.group(1), *lead, q.group(3), *rest[len(lead) :]])
            self.add("keyword", sent[0], {"text": ask[:1].upper() + ask[1:] + "?", "eyebrow": "Schreib's in die Kommentare"},
                     priority=0.72, reason="the question to the viewer", scene=s.scene_id,
                     duration=max(3.0, sent[-1].end - sent[0].start + 1.0))  # fmt: skip
            return

    def _urls(self, s: SpeechScene, k: int) -> None:
        """An address of the brief, spoken in whatever spelling the recogniser chose ("Lidl.de
        slash Feuerwerk minus Vorbestellung"): the first time as a full-screen search, later as
        an address bar."""
        for url in self.d.urls:
            parts = [_bare(t) for t in re.split(r"[./-]", url) if _bare(t)]
            if len(parts) < 2:
                continue
            for i, x in enumerate(self.w.words):
                if not s.start <= x.start < s.end or not self.w.bare[i].startswith(parts[0]):
                    continue
                said = _spoken_address(self.w.words[i : i + 8], self.w.bare[i : i + 8], parts)
                if said is None:
                    continue
                first = not any(c.component in ("search", "url_bar") for c in self.cues)
                if first:
                    self.add("search", x, {"query": url, "result": {"title": _site_title(url),
                             "url": url, "sub": ""}}, priority=0.9, reason="the address the speaker says, typed",
                             scene=s.scene_id, beats=[said[0], said[-1] + 0.6, said[-1] + 1.8])  # fmt: skip
                else:
                    self.add("url_bar", x, {"url": url, "label": "Link in der Beschreibung"}, priority=0.85,
                             reason="the address again", scene=s.scene_id, beats=said[:2], duration=3.8)  # fmt: skip
                return

    def _parts_to_total(self, s: SpeechScene) -> None:
        """Amounts the brief lists, said one after the other, whose sum is a total the brief
        lists: the bridge to that total (even when the total itself is misheard)."""
        if any(x.component == "waterfall" for x in self.cues):
            return
        money = [f for f in self.d.facts if not f.entity and f.unit == "EUR"]
        spoken: list[tuple[SpeechNumber, FactIn]] = []
        for n in self.d.speech.numbers:
            if not s.start <= n.start < s.end or n.unit not in ("EUR", ""):
                continue
            f = max(
                (f for f in money if f.value == n.value),
                key=lambda f: _ctx_score(self, f, [n]),
                default=None,
            )
            if f is not None and n.value != n.value.to_integral_value():
                spoken.append((n, f))
        for i in range(len(spoken) - 1):
            a, b = spoken[i], spoken[i + 1]
            total = next((f for f in money if f.value == a[0].value + b[0].value), None)
            wa, wb = self._word_of(a[0]), self._word_of(b[0])
            if total is None or wa is None or wb is None:
                continue
            self.add("waterfall", wa, {"unit": "€", "steps": [
                {"label": _short(a[1].attribute), "value": float(a[0].value)},
                {"label": _short(b[1].attribute), "value": float(b[0].value)}],
                "total": {"label": _short(total.attribute), "value": float(total.value)}},
                priority=0.9, reason="parts that add up to the total the brief lists", scene=s.scene_id,
                beats=[wa.start, wb.start, wb.start + 1.6], duration=max(5.5, wb.start - wa.start + 4.0))  # fmt: skip
            return

    def count_word(self) -> tuple[SpeechScene, SpeechWord] | None:
        """The first time the speech counts the products ("Fünf brandneue Batterien") before the
        first block."""
        first = min((p.scene.start for p in self.blocks if p.scene), default=0.0)
        n = str(len(self.blocks))
        for s in self.d.speech.scenes:
            if s.start >= first or len(self.blocks) < 3:
                return None
            for x in self.w.between(s.start, s.end):
                if _NUM_WORDS.get(_bare(x.text)) == n or _bare(x.text) == n:
                    return s, x
        return None

    def _lineup(self, s: SpeechScene, words: Sequence[SpeechWord]) -> None:
        found = self.count_word()
        if found is not None and found[0].scene_id == s.scene_id:
            _lineup(self, _fake(s, found[1]), s, found[1], {})

    def _picks(self, s: SpeechScene, words: Sequence[SpeechWord]) -> None:
        """A scene outside the blocks that names one or two products: their pictures, one on
        each side of the speaker (a pick, a versus)."""
        hits = sorted(
            ((h.start, p.name) for p in self.products.values()
             if p.name in self.d.pictures and (h := self.name_at(p.name, s.start, s.end)) is not None),
        )  # fmt: skip
        if not 1 <= len(hits) <= 2:
            return
        for j, (t, name) in enumerate(hits):
            self.add(
                "packshot",
                float(t),
                {"name": name},
                priority=0.78,
                reason="the product the speaker picks",
                scene=s.scene_id,
                products=(name,),
                side="left" if j == 0 else "right",
                duration=max(2.6, hits[-1][0] - t + 2.4),
            )

    def _callback(self, s: SpeechScene, words: Sequence[SpeechWord]) -> None:
        """The last scene calls back the opening alarm clock: the same time, struck through."""
        first = next(
            (x for x in sorted(self.cues, key=lambda c: c.at) if x.component == "clock"), None
        )
        if first is None or s.start - first.at < 60 or first.at > 60:
            return  # only the opening motif is called back
        self.add(
            "clock",
            words[0],
            {"time": first.spec.get("time", ""), "strike": True, "label": ""},
            priority=0.8,
            reason="callback of the opening motif",
            scene=s.scene_id,
            duration=2.8,
        )

    def named(self, s: SpeechScene) -> int:
        """How many products the scene's speech names."""
        words = self.w.between(s.start, s.end)
        return sum(1 for p in self.products.values() if self._said(p.name, words))

    def _scene(self, sid: str | None) -> SpeechScene | None:
        return next((s for s in self.d.speech.scenes if s.scene_id == sid), None)

    def titles(self) -> None:
        for sid, text in self.d.titles:
            s = self._scene(sid)
            if s is None or not text.strip():
                continue
            self.add(
                "keyword",
                self._card_moment(s, text),
                {"text": text.strip(), "eyebrow": ""},
                priority=0.7,
                reason="on-screen title the brief asks for",
                scene=sid,
                duration=3.2,
            )

    def _card_moment(self, s: SpeechScene, text: str) -> float:
        """Where a card's words are said: the first word of the scene's sentence that shares the
        most words with the card (at least two, or one long word); else the scene's start."""
        want = {w for w in re.findall(r"\w+", text.casefold()) if len(w) > 3}
        best, score = s.start + 0.4, 0
        for sent in self.w.sentences(s.start, s.end):
            said = {w for x in sent for w in re.findall(r"\w+", x.text.casefold())}
            hit = len(want & said)
            if hit > score and (hit >= 2 or any(len(w) > 6 for w in want & said)):
                best, score = sent[0].start, hit
        return best


# --- plan component -> part (each checks its data; nothing without a source) ------------------


def _fake(s: SpeechScene, w: SpeechWord) -> Chosen:
    """A detector's own choice (no plan item behind it)."""
    real = Realisation("graphic", "detector", Layer.EVENT, Feasibility.READY)
    return Chosen("detector", real, w.start, s.end, w.id, s.scene_id, "detector", 0.6)


def _url(
    cmp: SceneComposer, c: Chosen, s: SpeechScene, w: SpeechWord, params: dict[str, str]
) -> None:
    hit = next(
        (x for x in cmp.w.between(w.start - 1.0, w.start + 6.0) if "." in x.text and "/" in x.text),
        None,
    )
    if hit is None:
        return
    url = hit.text.strip(".,;:!?–- ")
    procedure = any(t in c.rationale for t in ("website_procedure",))
    if procedure and not any(x.component == "search" for x in cmp.cues):
        words = [x for x in cmp.w.between(hit.start, hit.start + 2.0)]
        cmp.add(
            "search",
            hit,
            {
                "query": url,  # what the speaker says is typed, nothing invented
                "result": {
                    "title": url.split("/")[-1].replace("-", " ").capitalize(),
                    "url": url,
                    "sub": "",
                },
            },
            priority=0.9,
            reason="the website procedure as a full-screen search",
            scene=s.scene_id,
            beats=[x.start for x in words][:3],
            opp=c.opportunity_id,
        )
        return
    cmp.add(
        "url_bar",
        hit,
        {"url": url, "label": ""},
        priority=0.85,
        reason="spoken address",
        scene=s.scene_id,
        opp=c.opportunity_id,
        duration=3.6,
    )


def date_label(before: str) -> str:
    """What a spoken date is, from the words just before it ("Bestellen kannst du vom" ->
    Bestellstart, "... bis zum" -> Bestellschluss, "Geliefert wird zwischen dem" -> Lieferung)."""
    b = " " + before.casefold()
    tail = b[-40:]
    keys = {"liefer": "Lieferung", "verkaufsstart": "Verkaufsstart", " vom": "start", " ab ": "start",
            " bis": "end"}  # fmt: skip
    pos = {k: tail.rfind(k) for k in keys}
    key = max(pos, key=lambda k: pos[k])  # the keyword closest to the date says what it is
    if pos[key] < 0:
        return ""
    if keys[key] == "end":
        return "Bestellschluss" if "bestell" in b else "Nur bis"
    if keys[key] == "start":
        return "Bestellstart" if "bestell" in b else "Ab"
    return keys[key]


def _date(
    cmp: SceneComposer, c: Chosen, s: SpeechScene, w: SpeechWord, params: dict[str, str]
) -> None:
    for n in cmp.d.speech.numbers:
        if n.unit != "date" or not w.start - 0.5 <= n.start <= w.start + 3.0:
            continue
        day = int(n.value)
        month = round((n.value - day) * 100)
        if not 1 <= day <= 31 or not 1 <= month <= 12:
            return
        before = " ".join(x.text for x in cmp.w.between(n.start - 4.0, n.start))
        label = date_label(before).upper() or "DATUM"
        word = cmp._word_of(n) or w
        if any(x.component == "date_chip" and abs(x.at - word.start) < 2.5 for x in cmp.cues):
            return  # the second date of a range ("29. und 31.") is part of the first chip
        cmp.add(
            "date_chip",
            word,
            {"label": label, "date": f"{day:02d}.{month:02d}."},
            priority=0.7,
            reason="a date the viewer must remember",
            scene=s.scene_id,
            opp=c.opportunity_id,
        )
        return


def _redaction(
    cmp: SceneComposer, c: Chosen, s: SpeechScene, w: SpeechWord, params: dict[str, str]
) -> None:
    if params.get("action") == "remove":
        return
    hit = cmp.w.find_any(_OPEN_LOOPS, w.start - 3.0, w.start + 3.0)
    if hit is None:
        return
    prev = cmp.w.between(hit.start - 2.5, hit.start)
    noun = next(
        (x.text.strip(",.–- ") for x in reversed(prev) if x.text[:1].isupper() and len(x.text) > 3),
        "",
    )
    cmp.add(
        "redaction",
        hit,
        {"hint": "dazu gleich mehr", "text": noun},
        priority=0.75,
        reason="forward reference (open loop)",
        scene=s.scene_id,
        opp=c.opportunity_id,
    )


def _stamp(
    cmp: SceneComposer, c: Chosen, s: SpeechScene, w: SpeechWord, params: dict[str, str]
) -> None:
    for sent in cmp.w.sentences(s.start, s.end):
        text = " ".join(x.text for x in sent)
        m = re.search(r"maximal\s+(\w+)\s+(Stück|Batterien|Artikel)", text, re.IGNORECASE)
        per = re.search(r"(?:pro|von derselben|vom selben|je)\s+(\w+)", text, re.IGNORECASE)
        if m and per:
            n = _NUM_WORDS.get(m.group(1).casefold(), m.group(1))
            cmp.add(
                "stamp",
                sent[0],
                {"text": f"MAX. {n} PRO {per.group(1).upper()}", "sub": ""},
                priority=0.8,
                reason="a rule stated once",
                scene=s.scene_id,
                opp=c.opportunity_id,
            )
            return


#: A forward reference the speaker opens ("dazu gleich mehr", "da komme ich später drauf").
_OPEN_LOOPS = (
    "gleich mehr",
    "dazu gleich",
    "dazu später",
    "später noch",
    "komme ich dann später",
    "dazu kommen wir",
)

_NUM_WORDS = {"zwei": "2", "drei": "3", "vier": "4", "fünf": "5", "sechs": "6", "zehn": "10"}


def _cart_total(
    cmp: SceneComposer, c: Chosen, s: SpeechScene, w: SpeechWord, params: dict[str, str]
) -> None:
    """A big spoken total that the brief lists (the maximum basket): the basket runs up to it."""
    for n in cmp.d.speech.numbers:
        if n.unit != "EUR" or not s.start <= n.start < s.end:
            continue
        fact = next(
            (f for f in cmp.d.facts if not f.entity and f.unit == "EUR" and f.value == n.value),
            None,
        )
        if fact is None or n.value < 1000:
            continue
        word = cmp._word_of(n)
        if word is None or any(
            x.component == "cart" and x.scene_id == s.scene_id for x in cmp.cues
        ):
            continue
        label = fact.attribute.split("(")[0].strip()
        spec: dict[str, Json] = {"title": label, "from": 0, "to": float(n.value)}
        if (m := re.search(r"(\d+) Stück\)", fact.attribute)) is not None:
            spec |= {"count_from": 0, "count_to": int(m.group(1))}
        cmp.add(
            "cart",
            word,
            spec,
            priority=0.85,
            reason="the total the speaker names",
            scene=s.scene_id,
            opp=c.opportunity_id,
            duration=3.4,
        )


def _lineup(
    cmp: SceneComposer, c: Chosen, s: SpeechScene, w: SpeechWord, params: dict[str, str]
) -> None:
    """All products at once, on the first time the speech counts them before the blocks (the
    plan's anchor only says that a line-up helps; the count word says when)."""
    first = cmp.count_word()
    if first is not None:
        s, w = first
    names = [p.name for p in cmp.blocks if p.name in cmp.d.pictures]
    if len(names) < 3 or any(x.component == "lineup" for x in cmp.cues):
        return
    prices = {p.name: money(p.facts["Preis"].value) for p in cmp.blocks if "Preis" in p.facts}
    cmp.add(
        "lineup",
        w,
        {"title": "", "products": [{"name": nm, "price": prices.get(nm, "")} for nm in names]},
        priority=0.85,
        reason="every product at once (list + pictures)",
        scene=s.scene_id,
        products=tuple(names),
        opp=c.opportunity_id,
    )


def _matrix(
    cmp: SceneComposer, c: Chosen, s: SpeechScene, w: SpeechWord, params: dict[str, str]
) -> None:
    if any(x.component == "matrix" for x in cmp.cues) or cmp.named(s) < 3:
        return
    cols = cmp.table_columns()
    if len(cmp.blocks) < 3 or len(cols) < 3:
        return
    head = {a: column_head(a, cmp.unit_of(a)) for a in cols}
    unit = {a: (" " + UNIT_TEXT.get(cmp.unit_of(a), cmp.unit_of(a))).rstrip() for a in cols}
    rows: list[Json] = []
    for p in cmp.blocks:
        row: list[Json] = [p.name]
        for a in cols:
            v = p.facts[a].value
            row.append(money(v) if cmp.unit_of(a) == "EUR" else de_number(v) + unit.get(a, ""))
        rows.append(row)
    winners: dict[str, Json] = {}
    for j, a in enumerate(cols):
        values = [p.facts[a].value for p in cmp.blocks]
        best = min(values) if cmp.unit_of(a) == "EUR" else max(values)  # cheapest, else most
        winners[str(j)] = [i for i, v in enumerate(values) if v == best]  # ties share the win
    approx: list[Json] = [j for j, a in enumerate(cols) if "pro" in a]
    spec: dict[str, Json] = {
        "columns": [head.get(a, a) for a in cols],
        "rows": rows,
        "winners": winners,
        "approx_cols": approx,
    }
    hit = cmp.w.find_any(("gewinnt",), s.start, s.end)
    if (
        hit is not None
    ):  # the speaker names the winners: the table builds there, each winner on its word
        start = (cmp.w.between(hit.start - 2.5, hit.start) or [hit])[0]
        beats: list[Json] = []
        ats: list[float] = []
        for j, a in enumerate(cols):
            word = cmp.w.find_any((head.get(a, a), a, *compound_tails(a)), start.start, s.end + 1.0)
            if word is not None:
                ats.append(round(word.start - start.start, 3))
                beats.append({"col": j, "at": ats[-1]})
        spec["winner_beats"] = beats
        end = start.start + max(ats, default=4.0) + 3.0
        cmp.add(
            "matrix",
            start,
            spec,
            priority=0.9,
            reason="all products side by side, winners as said",
            scene=s.scene_id,
            opp=c.opportunity_id,
            duration=max(6.0, end - start.start),
        )
        return
    cmp.add(
        "matrix",
        w,
        spec,
        priority=0.9,
        reason="all products side by side",
        scene=s.scene_id,
        opp=c.opportunity_id,
    )


def _scatter(
    cmp: SceneComposer, c: Chosen, s: SpeechScene, w: SpeechWord, params: dict[str, str]
) -> None:
    axes = cmp.two_measures()
    if axes is None:
        return
    x_a, y_a = axes
    pts = [p for p in cmp.blocks if x_a in p.facts and y_a in p.facts]
    if len(pts) < 3 or any(x.component == "scatter" for x in cmp.cues) or cmp.named(s) < 3:
        return
    sents = cmp.w.sentences(s.start, s.end)
    hit = sents[0][0] if sents else w
    first_named = min(
        (x for x in (cmp.name_at(p.name, s.start, s.end) for p in pts) if x is not None),
        key=lambda x: x.start,
        default=None,
    )
    if first_named is not None:  # the chart opens shortly before the first product is named
        hit = (cmp.w.between(first_named.start - 2.5, first_named.start) or [first_named])[0]
    stop = cmp.w.find_any(("dazwischen",), s.start, s.end)
    named = {p.name: cmp.name_at(p.name, s.start, s.end) for p in pts}
    beats = [w2.start for p in pts if (w2 := named[p.name]) is not None]
    cmp.add(
        "scatter",
        hit,
        {
            "x": {"label": x_a, "unit": UNIT_TEXT.get(cmp.unit_of(x_a), cmp.unit_of(x_a))},
            "y": {"label": y_a, "unit": UNIT_TEXT.get(cmp.unit_of(y_a), cmp.unit_of(y_a))},
            "points": [
                {
                    "name": p.name,
                    "x": float(p.facts[x_a].value),
                    "y": float(p.facts[y_a].value),
                    "group": cmp._type(p.name),
                }
                for p in pts
            ],
        },  # fmt: skip
        priority=0.92,
        reason="two measures per product: the two philosophies",
        scene=s.scene_id,
        opp=c.opportunity_id,
        beats=beats if len(beats) == len(pts) else (),
        duration=min(14.0, max(6.0, (stop.start + 2.5 - hit.start) if stop else 8.0)),
    )


def _leaderboard(
    cmp: SceneComposer, c: Chosen, s: SpeechScene, w: SpeechWord, params: dict[str, str]
) -> None:
    if not cmp.d.winners or any(x.component == "leaderboard" for x in cmp.cues):
        return
    hit = cmp.w.find_any(("gewinnt",), s.start, s.end)
    if hit is None:
        return
    first = cmp.w.between(hit.start - 2.5, hit.start)
    start = first[0] if first else hit
    cats: list[Json] = []
    beats: list[float] = []
    for cat, who in cmp.d.winners:
        word = cmp.w.find(cat, start.start, s.end + 1.0)
        if word is None:
            continue
        cats.append({"label": cat, "winner": who, "value": ""})
        beats.append(word.start)
    if len(cats) >= 2:
        cmp.add(
            "leaderboard",
            start,
            {"title": "Sieger je Kategorie", "categories": cats},
            priority=0.88,
            reason="the winners the speaker names",
            scene=s.scene_id,
            beats=beats,
            opp=c.opportunity_id,
            duration=max(5.0, (beats[-1] - start.start) + 2.5),
        )


def _spectrum(
    cmp: SceneComposer, c: Chosen, s: SpeechScene, w: SpeechWord, params: dict[str, str]
) -> None:
    axes = cmp.two_measures()
    if axes is None:
        return
    a = axes[0]
    pts = [p for p in cmp.blocks if a in p.facts]
    hit = cmp.w.find_any(("dazwischen", "in der Mitte", "Mittelmaß"), s.start, s.end)
    if hit is None or len(pts) < 3 or any(x.component == "spectrum" for x in cmp.cues):
        return
    lo = min(p.facts[a].value for p in pts)
    hi = max(p.facts[a].value for p in pts)
    # the poles are the types the brief gives the two ends (no types: the measure's own ends)
    low_p = min(pts, key=lambda p: p.facts[a].value)
    high_p = max(pts, key=lambda p: p.facts[a].value)
    left, right = cmp._type(low_p.name) or "weniger", cmp._type(high_p.name) or "mehr"
    mid = next(
        (p.name for p in pts if cmp._type(p.name) and cmp._type(p.name) not in (left, right)), ""
    )
    cmp.add(
        "spectrum",
        hit,
        {
            "left": left,
            "right": right,
            "current": mid,
            "items": [
                {
                    "name": p.name,
                    "pos": float((p.facts[a].value - lo) / (hi - lo)) if hi > lo else 0.5,
                }
                for p in pts
            ],
        },
        priority=0.8,
        reason="where each product sits between the two poles",
        scene=s.scene_id,
        opp=c.opportunity_id,
    )


def _question(
    cmp: SceneComposer, c: Chosen, s: SpeechScene, w: SpeechWord, params: dict[str, str]
) -> None:
    for sent in cmp.w.sentences(s.start, s.end):
        text = " ".join(x.text for x in sent).strip()
        if text.endswith("?") and 2 <= len(sent) <= 7 and not any(ch.isdigit() for ch in text):
            if any(x.component == "keyword" and abs(x.at - sent[0].start) < 1 for x in cmp.cues):
                continue
            cmp.add(
                "keyword",
                sent[0],
                {"text": text, "eyebrow": ""},
                priority=0.7,
                reason="the question to the viewer",
                scene=s.scene_id,
                beats=[x.start for x in sent],
                opp=c.opportunity_id,
                duration=max(2.4, sent[-1].end - sent[0].start + 1.2),
            )


def _waterfall(
    cmp: SceneComposer, c: Chosen, s: SpeechScene, w: SpeechWord, params: dict[str, str]
) -> None:
    """Parts the speaker adds up to a total the brief lists: the bridge from the parts."""
    if any(x.component == "waterfall" for x in cmp.cues):
        return
    spoken = [n for n in cmp.d.speech.numbers if n.unit == "EUR" and s.start <= n.start < s.end]
    totals: dict[Decimal, FactIn] = {}
    for f in cmp.d.facts:
        if f.entity or f.unit != "EUR":
            continue
        old = totals.get(f.value)
        if old is None or _ctx_score(cmp, f, spoken) > _ctx_score(cmp, old, spoken):
            totals[f.value] = f  # the label whose words the speaker says around the number
    for i, n in enumerate(spoken):
        parts = spoken[:i]
        for k in range(2, len(parts) + 1):
            chunk = parts[i - k : i] if i - k >= 0 else []
            if len(chunk) >= 2 and sum(x.value for x in chunk) == n.value and n.value in totals:
                steps: list[Json] = []
                for x in chunk:
                    fx = totals.get(x.value)
                    steps.append(
                        {
                            "label": _short(fx.attribute) if fx is not None else de_number(x.value),
                            "value": float(x.value),
                        }
                    )
                first = cmp._word_of(chunk[0]) or w
                beats = [b.start for x in chunk if (b := cmp._word_of(x)) is not None]
                total_w = cmp._word_of(n)
                cmp.add(
                    "waterfall",
                    first,
                    {
                        "unit": "€",
                        "steps": steps,
                        "total": {"label": _short(totals[n.value].attribute)},
                    },
                    priority=0.9,
                    reason="parts that add up to the total",
                    scene=s.scene_id,
                    beats=[*beats, total_w.start if total_w else beats[-1] + 1.5],
                    opp=c.opportunity_id,
                    duration=max(
                        5.0, (total_w.start if total_w else first.start + 4) - first.start + 2.8
                    ),
                )
                return


def _ctx_score(cmp: "SceneComposer", f: FactIn, spoken: Sequence[SpeechNumber]) -> int:
    near = [n for n in spoken if n.value == f.value]
    ctx = " ".join(
        x.text for n in near for x in cmp.w.between(n.start - 3.0, n.start + 4.0)
    ).casefold()
    return sum(1 for t in re.findall(r"\w{4,}", f.attribute.casefold()) if t in ctx)


def _fit(cmp: "SceneComposer", f: FactIn, n: SpeechNumber) -> tuple[float, bool]:
    """How well a fact's label fits the words around a spoken amount: share of its words said
    nearby, then a label with one amount only (unambiguous) before a shared one."""
    tokens = re.findall(r"\w{4,}", f.attribute.casefold()) or [""]
    unique = sum(1 for g in cmp.d.facts if g.attribute == f.attribute) == 1
    return _ctx_score(cmp, f, [n]) / len(tokens), unique


def _short(label: str) -> str:
    label = re.sub(r"\(.*?\)", "", label).strip()
    return label.split(":")[-1].strip() if ":" in label else label


def _example_sum(
    cmp: SceneComposer, c: Chosen, s: SpeechScene, w: SpeechWord, params: dict[str, str]
) -> None:
    """'<a> Euro plus einmal <b>': an example computation the brief lists (label 'Beispiel')."""
    examples: dict[str, list[FactIn]] = {}
    for f in cmp.d.facts:
        if not f.entity and f.unit == "EUR" and f.attribute.casefold().startswith("beispiel"):
            examples.setdefault(f.attribute, []).append(f)
    for label, parts in examples.items():
        if len(parts) != 2 or any(
            x.component == "equation" and x.scene_id == s.scene_id for x in cmp.cues
        ):
            continue
        ws = [cmp._word_of(n) for n in cmp.d.speech.numbers if s.start <= n.start < s.end and n.unit == "EUR"
              and n.value in (parts[0].value, parts[1].value)]  # fmt: skip
        ws2 = [x for x in ws if x is not None]
        if len(ws2) < 2:
            continue
        total = parts[0].value + parts[1].value
        cmp.add(
            "equation",
            ws2[0],
            {
                "terms": [
                    {"value": money(parts[0].value), "label": label.replace("Beispiel ", "")},
                    {"value": money(parts[1].value), "label": "Spedition"},
                ],
                "ops": ["+"],
                "result": {"value": money(total), "label": "Beispielrechnung"},
                "approx": False,
            },
            priority=0.88,
            reason="the example the speaker computes",
            scene=s.scene_id,
            beats=[ws2[0].start, ws2[1].start, ws2[1].start + 1.2],
            opp=c.opportunity_id,
            duration=4.6,
        )
        return


def _two_lane(
    cmp: SceneComposer, c: Chosen, s: SpeechScene, w: SpeechWord, params: dict[str, str]
) -> None:
    """Before/after with dates: lane one = the steps of the old way (the enumeration after
    'Bisher ...:'), lane two = the spoken dates with their labels."""
    if any(x.component == "two_lane" for x in cmp.cues):
        return
    if len(spoken_days(cmp, s)) < 2:
        return
    sents = cmp.w.sentences(s.start, s.end)
    old = next((x for x in sents if _bare(x[0].text) in ("bisher", "früher")), None)
    if old is None:
        return
    text = " ".join(x.text for x in old)
    if ":" not in text and "," not in text:
        # "Bisher lief das Ganze so ab. Prospekt checken, früh aufstehen, ...": the list is
        # the next sentence
        listing = next(
            (sents[i + 1] for i, x in enumerate(sents) if x is old and i + 1 < len(sents)), None
        )
        if listing is not None:
            old = [*old, *listing]
            text = " ".join(x.text for x in listing)
    steps = [
        " ".join(t.strip(" .").split()[:3])
        for t in re.split(r",|\bund\b", text.split(":", 1)[-1])
        if t.strip(" .")
    ]
    events_old: list[Json] = [{"date": "", "text": t[:28]} for t in steps[:4]]
    days = spoken_days(cmp, s)
    events_new: list[Json] = []
    beats: list[float] = []
    k = 0
    while k < len(days) and len(events_new) < 4:
        day, month, word = days[k]
        before = " ".join(x.text for x in cmp.w.between(word.start - 4.0, word.start))
        label = date_label(before)
        text = f"{day:02d}.{month:02d}."
        nxt = days[k + 1] if k + 1 < len(days) else None
        if nxt is not None and nxt[2].start - word.start < 2.5 and label == "Lieferung":
            d2, m2, _ = nxt
            text = f"{day:02d}.–{d2:02d}.{m2:02d}." if m2 == month else f"{text}–{d2:02d}.{m2:02d}."
            k += 1
        events_new.append({"date": text, "text": label})
        beats.append(word.start)
        k += 1
    old_beats = [w2.start for w2 in old for t in steps[:4] if w2.text.strip(",.:") == t.split()[0]]
    start = old[0]
    end = (beats[-1] if beats else start.start + 6.0) + 2.6
    cmp.add(
        "two_lane",
        start,
        {
            "lanes": [
                {"label": _bare(old[0].text).upper(), "events": events_old},
                {"label": "DIESES JAHR", "events": events_new},
            ],
            "active": 1,
        },
        priority=0.92,
        reason="before and now as two timelines",
        scene=s.scene_id,
        beats=old_beats[: len(events_old)] + beats,
        opp=c.opportunity_id,
        duration=min(24.0, end - start.start),
    )


_DAY = re.compile(r"^(\d{1,2})\.$")


def spoken_days(cmp: SceneComposer, s: SpeechScene) -> list[tuple[int, int, SpeechWord]]:
    """Every spoken day of a scene with its month: full dates ("22. November") and bare days
    that borrow the month of the next date said within 4 s ("vom 9. bis zum 22. November",
    "zwischen dem 29. und 31. Dezember")."""
    dates: list[tuple[int, int, SpeechWord]] = []
    for n in cmp.d.speech.numbers:
        if n.unit == "date" and s.start <= n.start < s.end and (w := cmp._word_of(n)) is not None:
            dates.append((int(n.value), round((n.value - int(n.value)) * 100), w))
    taken = {w.id for _, _, w in dates}
    out = list(dates)
    for w in cmp.w.between(s.start, s.end):
        m = _DAY.match(w.text.strip())
        if m is None or w.id in taken or not 1 <= int(m.group(1)) <= 31:
            continue
        nxt = min(
            (d for d in dates if 0 < d[2].start - w.start <= 4.0),
            key=lambda d: d[2].start,
            default=None,
        )
        prv = max(
            (d for d in dates if 0 < w.start - d[2].start <= 4.0),
            key=lambda d: d[2].start,
            default=None,
        )
        if nxt is not None:
            out.append((int(m.group(1)), nxt[1], w))
        elif prv is not None and int(m.group(1)) > prv[0]:  # "vom 9. November bis zum 22."
            out.append((int(m.group(1)), prv[1], w))
    return sorted(out, key=lambda d: d[2].start)


def _clock(
    cmp: SceneComposer, c: Chosen, s: SpeechScene, w: SpeechWord, params: dict[str, str]
) -> None:
    for n in cmp.d.speech.numbers:
        if n.unit in ("time", "clock", "uhr") and s.start <= n.start < s.end:
            h = int(n.value)
            m = round((n.value - h) * 100)
            word = cmp._word_of(n) or w
            if any(x.component == "clock" and abs(x.at - word.start) < 20 for x in cmp.cues):
                return
            cmp.add(
                "clock",
                word,
                {
                    "time": f"{h:02d}:{m:02d}",
                    "strike": False,
                    "label": "Mitternacht" if (h, m) == (0, 0) else "",
                },
                priority=0.85,
                reason="the alarm-clock motif",
                scene=s.scene_id,
                opp=c.opportunity_id,
            )
            return
    hit = cmp.w.find_any(("4:30", "04:30", "halb fünf"), s.start, s.end)
    if hit is not None and not any(x.component == "clock" for x in cmp.cues):
        cmp.add(
            "clock",
            hit,
            {"time": "04:30", "strike": False, "label": ""},
            priority=0.85,
            reason="the alarm-clock motif",
            scene=s.scene_id,
            opp=c.opportunity_id,
        )


def _toast(
    cmp: SceneComposer, c: Chosen, s: SpeechScene, w: SpeechWord, params: dict[str, str]
) -> None:
    hit = cmp.w.find_any(("Warenkorb legen", "in den Warenkorb"), s.start, s.end)
    if hit is not None and not any(
        x.component == "toast" and x.scene_id == s.scene_id for x in cmp.cues
    ):
        cmp.add(
            "toast",
            hit,
            {"text": "Im Warenkorb", "sub": "", "icon": "cart"},
            priority=0.65,
            reason="the step the speaker names",
            scene=s.scene_id,
            opp=c.opportunity_id,
        )


def _source(
    cmp: SceneComposer, c: Chosen, s: SpeechScene, w: SpeechWord, params: dict[str, str]
) -> None:
    hit = cmp.w.find_any(
        ("direkt von Lidl", "laut Lidl", "von Lidl bekommen"), w.start - 2.0, w.start + 4.0
    )
    if hit is not None:
        cmp.add(
            "source_tag",
            hit,
            {"text": "Infos direkt von Lidl", "kind": "source"},
            priority=0.6,
            reason="sourced claim",
            scene=s.scene_id,
            opp=c.opportunity_id,
        )


def _stat_number(
    cmp: SceneComposer, c: Chosen, s: SpeechScene, w: SpeechWord, params: dict[str, str]
) -> None:
    """A spoken count the brief lists outside the product table ('über 50 Produkte')."""
    for nid in params.get("number_ids", "").split(","):
        n = next((x for x in cmp.d.speech.numbers if x.id == nid), None)
        if n is None or n.unit not in ("", "pcs", "EUR"):
            continue
        word = cmp._word_of(n)
        euro = n.unit == "EUR"
        cands = [
            f for f in cmp.d.facts
            if not f.entity and f.value == n.value and f.unit == ("EUR" if euro else "")
        ]  # fmt: skip
        fact = max(cands, key=lambda f: _fit(cmp, f, n), default=None)
        if fact is None or word is None or n.value < 10 or _ctx_score(cmp, fact, [n]) < 1:
            continue
        cell = cmp.d.amounts.get(fact.attribute, "")
        if euro and sum(1 for f in cmp.d.facts if f.attribute == fact.attribute) > 1:
            # one label, several amounts ("Versand": 5,95 and "ab 79"): the brief's own words
            if cell and not any(
                x.component == "toast" and x.scene_id == s.scene_id for x in cmp.cues
            ):
                seg = next(
                    (
                        t.strip()
                        for t in cell.split(",")
                        if de_number(n.value) in t.replace(".", ",")
                    ),
                    cell,
                )
                cmp.add("toast", word, {"text": fact.attribute, "sub": seg, "icon": "truck"}, priority=0.7,
                        reason="the brief's rule for this amount, verbatim", scene=s.scene_id, duration=4.2)  # fmt: skip
            continue
        if any(
            x.component in ("cart", "waterfall", "equation") and x.at - 1 <= word.start <= x.end
            for x in cmp.cues
        ):
            continue  # the amount is already part of a basket or a computation
        after = cmp.w.between(word.start, word.start + 1.5)
        noun = next((x.text.strip(".,–- ") for x in after[1:] if x.text[:1].isupper()), "")
        # the brief's own noun for this figure ("28 verschiedene, 36 Packungen" -> Packungen):
        # the card states the fact, not the speaker's wording ("über 36 Artikel")
        own = _noun_after(cell, n.value)
        label = _short(fact.attribute) if euro else (own or noun or _short(fact.attribute))
        value: Json = de_number(n.value, 2) if euro else int(n.value)
        cmp.add(
            "stat",
            word,
            {
                "label": label,
                "value": value,
                "unit": "€" if euro else "",
                "approx": False,
                "eyebrow": "",
                "source": (
                    m.group(1) if euro and (m := re.search(r"\(([^)]{4,60})\)", cell)) else ""
                ),
            },
            priority=0.7,
            reason="a count the brief lists",
            scene=s.scene_id,
            opp=c.opportunity_id,
            duration=3.0,
        )
        return


_PLAN_PARTS = {
    "ui_address_bar_url": _url,
    "cam_url_cta_card": _url,
    "ui_search_bar_typing": _url,
    "map_countdown_calendar_flip": _date,
    "ext_split_flap_board": _date,
    "pap_redaction_bars": _redaction,
    "dat_stamp_slam": _stamp,
    "cre_open_loop_hook": _redaction,
    "tx_cart_checkout": _cart_total,
    "dat_stat_counter": _stat_number,
    "cam_multiscreen_video_wall": _lineup,
    "dat_comparison_matrix_build": _matrix,
    "ext_bubble_chart": _scatter,
    "dat_2x2_scatter_map": _scatter,
    "dat_ranking_leaderboard": _matrix,
    "dat_proportional_shapes": _spectrum,
    "tx_kinetic_word_pop": _question,
    "tx_kinetic_typography": _question,
    "dat_waterfall_bridge": _waterfall,
    "tx_scrolling_typography": _waterfall,
    "dat_equation_walkthrough": _example_sum,
    "dat_stepped_cutout_motion": _two_lane,
    "cre_selective_colour_pop": _two_lane,
    "trn_clock_alarm_motif": _clock,
    "trn_match_cut_clocks": _clock,
    "tx_toast_notification": _toast,
    "tx_source_tag_footnote": _source,
}


# --- scheduling ---------------------------------------------------------------------------------


def schedule(cues: Iterable[SceneCue], notes: list[str] | None = None) -> list[SceneCue]:
    """Per stage, no overlap: higher priority first; a later cue may wait up to 0.9 s for its
    stage, an earlier one is cut short when it has been seen for at least 2 s; a full-screen
    scene owns the picture (no side or band part during it). Duplicates (same part, same
    data, within 6 s) are dropped."""
    kept: list[SceneCue] = []
    for c in sorted(cues, key=lambda c: (-c.priority, c.at)):
        if any(_same(k, c) for k in kept):
            if notes is not None:
                notes.append(f"duplicate {c.component} at {c.at:.1f} ({c.scene_id})")
            continue
        placed = _place(c, kept)
        if placed is not None:
            kept.append(placed)
        elif notes is not None:
            notes.append(f"no room: {c.component} at {c.at:.1f} ({c.scene_id}, {c.lane})")
    return sorted(kept, key=lambda c: c.at)


def _same(a: SceneCue, b: SceneCue) -> bool:
    """The same part with the same subject close together (said twice, shown once)."""
    if a.component != b.component or abs(a.at - b.at) > 8.0:
        return False
    keys = ("title", "label", "name", "text", "url", "date")
    return a.spec == b.spec or any(a.spec.get(k) and a.spec.get(k) == b.spec.get(k) for k in keys)


def _conflicts(c: SceneCue, k: SceneCue) -> bool:
    if c.stage == "full" or k.stage == "full":
        return True
    return c.lane == k.lane


#: A cue cut short by a later, stronger one still plays at least this long (s).
_MIN_TRIMMED_HOLD = 2.0


def _place(c: SceneCue, kept: list[SceneCue]) -> SceneCue | None:
    for shift in (0.0, 0.3, 0.6, 0.9):
        cand = replace(c, at=round(c.at + shift, 3))
        clash = [
            k
            for k in kept
            if _conflicts(cand, k) and k.at - GAP < cand.end and cand.at < k.end + GAP
        ]
        if not clash:
            return cand
        # an earlier, already seen part makes room (it is cut short), and a stronger cue that starts
        # later shortens this one instead of driving it out (the closing recap after the last class)
        earlier = [k for k in clash if k.at < cand.at]
        later = [k for k in clash if k.at >= cand.at]
        seen = all(
            cand.at - k.at >= MIN_SEEN.get(k.component, 3.0 if k.stage == "full" else 2.0)
            and (k.stage == "full") == (cand.stage == "full")
            for k in earlier
        )
        room = min(k.at for k in later) - GAP - cand.at if later else None
        if seen and (room is None or (shift == 0.0 and room >= _MIN_TRIMMED_HOLD)):
            for k in earlier:
                kept[kept.index(k)] = replace(k, duration=round(cand.at - GAP - k.at, 3))
            return cand if room is None else replace(cand, duration=round(room, 3))
    return None
