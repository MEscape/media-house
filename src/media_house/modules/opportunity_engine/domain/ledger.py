"""The number ledger: every number a graphic may print, with provenance.

Facts come from the brief's tables, speech numbers from the real take. A speech number that
equals a fact is ``verified`` (two independent sources); one that a sum, product or quotient of
facts reproduces is ``verified`` with its formula; one that differs from the script is a
``conflict``; the rest is ``unverified`` (and marked, so it cannot reach the final render).
"""

from collections.abc import Sequence
from decimal import ROUND_HALF_UP, Decimal
from itertools import combinations

from media_house.modules.opportunity_engine.domain.model import (
    FactIn,
    LedgerEntry,
    SpeechNumber,
)

_MAX_K = 25


def _q(value: Decimal, places: int) -> Decimal:
    return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def _places(value: Decimal) -> int:
    return max(0, -value.normalize().as_tuple().exponent)  # type: ignore[operator]


def display_of(value: Decimal, unit: str) -> str:
    """German display: ``494,95 €``, ``1.183 g``, ``6,3 g``."""
    places = _places(value)
    text = f"{_q(value, places):,.{places}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    suffix = {"EUR": " €", "g": " g", "m": " m", "s": " s", "%": " %"}.get(unit, "")
    return f"{text}{suffix}"


def build_ledger(numbers: Sequence[SpeechNumber], facts: Sequence[FactIn]) -> list[LedgerEntry]:
    entries: list[LedgerEntry] = []
    fact_by_value: dict[Decimal, FactIn] = {}
    for f in facts:
        fact_by_value.setdefault(f.value.normalize(), f)
    for i, f in enumerate(facts):
        entries.append(
            LedgerEntry(
                id=f"F{i + 1:03d}",
                label=f.label,
                value=f.value,
                unit=f.unit,
                source="fact",
                status="unverified",
                display=display_of(f.value, f.unit),
            )
        )
    # bases for derivations: facts and the numbers that were said
    bases = [(f.label, f.value) for f in facts]
    derived = _derivations(numbers, facts, bases)
    seen_fact_hits: set[Decimal] = set()
    for n in numbers:
        if n.unit in ("date", "time", "x", "ratio"):
            continue
        key = n.value.normalize()
        status = n.status
        label = n.fact
        formula = ""
        if status != "conflict":
            if key in fact_by_value:
                status, label = "verified", fact_by_value[key].label
                seen_fact_hits.add(key)
            elif (hit := derived.get(key)) is not None:
                status, formula = "verified", hit
                label = label or "derived"
        entries.append(
            LedgerEntry(
                id=f"S{len(entries) + 1:03d}",
                label=label or n.text,
                value=n.value,
                unit=n.unit,
                source="speech" if not formula else "derived",
                status=status,
                formula=formula,
                display=display_of(n.value, n.unit),
                word_ids=n.word_ids,
            )
        )
    # a fact is verified by speech or by derivation when the speech says the same value
    spoken_keys = {n.value.normalize() for n in numbers if n.status != "conflict"}
    out: list[LedgerEntry] = []
    for e in entries:
        if e.source == "fact" and e.value.normalize() in spoken_keys:
            e = LedgerEntry(
                id=e.id,
                label=e.label,
                value=e.value,
                unit=e.unit,
                source=e.source,
                status="verified",
                display=e.display,
            )
        out.append(e)
    return out


def _derivations(
    numbers: Sequence[SpeechNumber],
    facts: Sequence[FactIn],
    bases: Sequence[tuple[str, Decimal]],
) -> dict[Decimal, str]:
    """value -> formula, for every spoken value that facts reproduce (cent-exact or rounded)."""
    targets = {n.value.normalize(): n.value for n in numbers if n.unit not in ("date", "time")}
    found: dict[Decimal, str] = {}

    def check(result: Decimal, formula: str) -> None:
        for key, target in targets.items():
            if key in found:
                continue
            places = _places(target)
            if _q(result, places) == _q(target, places) and result != 0:
                found[key] = formula

    by_attr: dict[str, list[FactIn]] = {}
    for f in facts:
        if f.attribute:
            by_attr.setdefault(f.attribute, []).append(f)
    for attr, group in by_attr.items():
        if len(group) >= 3:
            total = sum((g.value for g in group), Decimal(0))
            check(total, f"sum of all {attr}")
            for k in range(2, _MAX_K + 1):
                check(total * k, f"{k} x sum of all {attr}")
    uniq_map: dict[Decimal, tuple[str, Decimal]] = {}
    for lbl, v in bases:
        uniq_map[v.normalize()] = (lbl, v)
    uniq = list(uniq_map.values())
    for (la, a), (lb, b) in combinations(uniq, 2):
        check(a + b, f"{la} + {lb}")
        check(abs(a - b), f"|{la} - {lb}|")
        if b != 0:
            check(a / b, f"{la} / {lb}")
        if a != 0:
            check(b / a, f"{lb} / {la}")
    for lbl, v in uniq:
        for k in range(2, _MAX_K + 1):
            check(v * k, f"{k} x {lbl}")
    # a total plus a derived multiple (494,95 + 199,75)
    sums = dict(found)
    for (ka, fa), (kb, fb) in combinations(list(sums.items()), 2):
        check(ka + kb, f"({fa}) + ({fb})")
    return found
