"""The article list of a brief, read by a model but accepted only where the brief proves it.

A brief about an order, a haul or a prospectus is a list: article names, quantities, shots, prices
and a few totals. The deterministic reader cannot tell "Funke Honey Badger 5er" from "Im Warenkorb
ist ein Guthaben von 500 €". A model can, so it reads the list, and code decides what is kept:
every article and figure must come with the words of the brief it comes from, the name must stand
in those words, and every number must stand in them too. What fails is dropped, never repaired.
The accepted articles become facts (``product``, ``shots``, ``price``, ...) like any parsed brief,
so the fact checks and the formulas (price per shot) work on them. Pure: no I/O, no model.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass

from media_house.modules.production_project.domain.brief import Fact, Source
from media_house.modules.production_project.domain.brief_parser import quote_in_brief
from media_house.modules.production_project.domain.numbers import (
    fold,
    format_number,
    parse_number,
    slugify,
)


@dataclass(frozen=True, slots=True)
class LlmArticle:
    #: The article's name as written in the brief ("Argento Marina").
    name: str
    #: Brand or maker if the brief gives it ("Argento"), else "".
    brand: str
    #: How many packs, as written (2 for "2x"), 1 when not stated.
    quantity: int
    #: Shots or pieces per pack when the brief gives them, else 0.
    shots: int
    #: The unit price as written ("3,32 €" or "84"), "" when the brief gives none.
    price: str
    #: The brief's own category or role ("Verbund", "Mini-Batterie", "Böller").
    category: str
    #: The words of the brief this article comes from, copied exactly.
    quote: str


@dataclass(frozen=True, slots=True)
class LlmFigure:
    #: What the number is ("Gesamtbetrag inkl. Steuern", "Rabattcode 5MESCYT").
    label: str
    #: The value as written ("505,75").
    value: str
    #: ``€``, ``%``, ``Schuss``, ``Stück`` or "".
    unit: str
    quote: str


@dataclass(frozen=True, slots=True)
class LlmCatalogue:
    articles: tuple[LlmArticle, ...]
    figures: tuple[LlmFigure, ...]


_NUMBERS = re.compile(r"\d[\d.,]*")


def _numbers_stand_in(value: str, quote: str) -> bool:
    wanted = {parse_number(n) for n in _NUMBERS.findall(value)} - {None}
    have = {parse_number(n) for n in _NUMBERS.findall(quote)} - {None}
    return wanted <= have


def _article_problem(a: LlmArticle, brief_text: str) -> str:
    """Why one article is not proven by the brief ("" = proven)."""
    if not quote_in_brief(a.quote, brief_text):
        return f"„{a.name}“: das Zitat steht nicht wörtlich im Briefing."
    if fold(a.name) not in fold(a.quote):
        return f"„{a.name}“ steht nicht in seinem Zitat."
    if a.price and not _numbers_stand_in(a.price, a.quote):
        return f"„{a.name}“: der Preis „{a.price}“ fehlt im Zitat."
    if a.shots > 1 and str(a.shots) not in _digits(a.quote):
        return f"„{a.name}“: Schusszahl {a.shots} fehlt im Zitat (Gruppenüberschrift mitzitieren)."
    return ""


def catalogue_problems(catalogue: LlmCatalogue, brief_text: str) -> list[str]:
    """What is wrong with the whole answer (so the model can answer again); empty = usable.

    A few unproven entries are no reason to refuse: ``accepted`` drops them. The answer is refused
    only when most of it is unproven, because then the model did not read the list."""
    if not catalogue.articles:
        return ["Keine Artikel gefunden. Lies die Liste der Artikel im Briefing."]
    bad = [p for a in catalogue.articles if (p := _article_problem(a, brief_text))]
    if len(bad) * 10 <= len(catalogue.articles) * 3 and len(catalogue.articles) - len(bad) >= 2:
        return []
    return bad[:8]


def _digits(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


def accepted(catalogue: LlmCatalogue, brief_text: str) -> LlmCatalogue:
    """Only what the brief proves: single articles and figures that fail are dropped."""
    seen: set[str] = set()
    articles: list[LlmArticle] = []
    for a in catalogue.articles:
        key = fold(a.name)
        ok = (
            key
            and key not in seen
            and quote_in_brief(a.quote, brief_text)
            and key in fold(a.quote)
            and (not a.price or _numbers_stand_in(a.price, a.quote))
            and (a.shots <= 1 or str(a.shots) in _digits(a.quote))
            and 1 <= a.quantity <= 500
        )
        if ok:
            seen.add(key)
            articles.append(a)
    figures = tuple(
        f
        for f in catalogue.figures
        if f.label.strip()
        and quote_in_brief(f.quote, brief_text)
        and _numbers_stand_in(f.value, f.quote)
    )
    return LlmCatalogue(tuple(articles), figures)


_GROSS_WORDS = re.compile(r"inkl\.?\s*(?:der\s+)?(?:MwSt|USt|Mehrwertsteuer)|brutto", re.IGNORECASE)
_NET_WORDS = re.compile(r"\bnetto", re.IGNORECASE)


def price_label(brief_text: str) -> str:
    """What the brief's prices are: "Preis inkl. MwSt." when the brief says so more often than
    "netto" (a shelf price list for consumers), otherwise "Preis netto" (the long-standing
    default, the agency briefs state net prices)."""
    gross = len(_GROSS_WORDS.findall(brief_text))
    return "Preis inkl. MwSt." if gross > len(_NET_WORDS.findall(brief_text)) else "Preis netto"


def _article_facts(a: LlmArticle, subject: str, price_name: str = "Preis netto") -> list[Fact]:
    src = Source("Briefing (Artikelliste)", a.quote.strip())
    out = [
        Fact(
            f"product_{subject}",
            "Produkt",
            a.name.strip(),
            "",
            src,
            kind="product",
            subject=subject,
        )
    ]

    def add(stem: str, label: str, value: str, unit: str = "", kind: str = "spec") -> None:
        out.append(
            Fact(
                f"{stem}_{subject}",
                f"{label} ({a.name})",
                value,
                unit,
                src,
                kind=kind,
                subject=subject,
            )
        )

    if a.quantity > 1:
        add("quantity", "Menge", str(a.quantity), "Packungen")
    if a.shots:
        add("shots", "Schüsse", str(a.shots), "Schuss")
    if a.price and (value := parse_number(a.price)) is not None:
        add("price", price_name, format_number(value, 2), "€", "price")
    if a.category.strip():
        add("category", "Kategorie", a.category.strip(), "", "description")
    if a.brand.strip():
        add("brand", "Marke", a.brand.strip(), "", "description")
    return out


def catalogue_facts(catalogue: LlmCatalogue, brief_text: str = "") -> tuple[Fact, ...]:
    """The accepted articles and figures as facts, each carrying the brief's own words."""
    out: list[Fact] = []
    taken: set[str] = set()
    for a in catalogue.articles:
        subject = slugify(a.name)
        if subject and subject not in taken:
            taken.add(subject)
            out.extend(_article_facts(a, subject, price_label(brief_text)))
    for f in catalogue.figures:
        key = f"figure_{slugify(f.label)}"
        if key in {fact.key for fact in out}:
            continue
        source = Source("Briefing (Zahlen)", f.quote.strip())
        out.append(Fact(key, f.label.strip(), f.value.strip(), f.unit.strip(), source))
    return tuple(out)


_SENTENCE_WORDS = re.compile(
    r"\b(ist|sind|liegt|liegen|kostet|bleiben|bleibt|verrechnet|beträgt|gilt|wird|werden|hat|haben)\b",
    re.IGNORECASE,
)


def drop_sentence_products(facts: Sequence[Fact]) -> tuple[Fact, ...]:
    """Without a model: a "product" whose name is a sentence ("Steuern liegt bei", "plus") is a
    price line the reader misread. Remove it and its price, so no fact check judges against it."""
    bad = {
        f.subject
        for f in facts
        if f.kind == "product"
        and (
            len(f.value.split()) > 6
            or _SENTENCE_WORDS.search(f.value)
            or f.value.strip().casefold() in {"plus", "netto", "brutto", "summe", "gesamt"}
            or f.value.strip().startswith("(")
        )
    }
    return tuple(f for f in facts if f.subject not in bad or not f.subject)
