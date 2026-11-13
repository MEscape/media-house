"""Number integrity gate (prompt v3 8.3): every number on a rendered graphic is in the ledger.

OCR of the rendered frames gives text lines; every German number in them must equal a ledger value
whose status is ``verified``. A number the ledger does not know, or one that is unverified or in
conflict, fails the gate: it may not reach the final render.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from media_house.modules.opportunity_engine.domain.model import LedgerEntry

_NUMBER = re.compile(
    r"(?<![\d.,])\d{1,3}(?:\.\d{3})+(?:,\d+)?(?![\d.])|(?<![\d.,])\d+(?:,\d+)?(?![\d.,]\d)"
)
_TIME_OR_DATE = re.compile(r"\d{1,2}[:.]\d{2}(?:[:.]\d{2,4})?\.?")


@dataclass(frozen=True, slots=True)
class RenderedText:
    t: float
    text: str


@dataclass(frozen=True, slots=True)
class IntegrityIssue:
    t: float
    text: str
    value: str
    reason: str


def _value(text: str) -> Decimal | None:
    try:
        return Decimal(text.replace(".", "").replace(",", "."))
    except InvalidOperation:
        return None


def check_numbers(
    rendered: Sequence[RenderedText], ledger: Sequence[LedgerEntry]
) -> list[IntegrityIssue]:
    by_value: dict[Decimal, list[LedgerEntry]] = {}
    for e in ledger:
        by_value.setdefault(e.value.normalize(), []).append(e)
    out: list[IntegrityIssue] = []
    for r in rendered:
        cleaned = _TIME_OR_DATE.sub(" ", r.text)  # clock times and dates are not ledger values
        for m in _NUMBER.finditer(cleaned):
            v = _value(m.group(0))
            if v is None:
                continue
            entries = by_value.get(v.normalize())
            if not entries:
                out.append(IntegrityIssue(r.t, r.text, m.group(0), "number is not in the ledger"))
            elif not any(e.status == "verified" for e in entries):
                bad = entries[0].status
                out.append(IntegrityIssue(r.t, r.text, m.group(0), f"ledger status is {bad}"))
    return out
