"""Personal data and payment screens in a recording.

OCR text lines are classified with patterns (an email, a phone number, an IBAN, a card number, a
street address, "Hallo <name>", an order number, account menus). Every hit becomes a blur mask
that is re-measured often (and on every UI change); text the OCR is unsure about and that looks
like data is blurred too (uncertainty means blur). A payment step in the output is a hard fail.
"""

import re
from collections.abc import Sequence

from media_house.modules.screen_recording_intelligence.domain.model import (
    BlurMask,
    HardFail,
    PiiKind,
    TextBox,
    UiEvent,
)

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
_PHONE = re.compile(
    r"(?:\b(?:tel|telefon|mobil|handy|fax)\b\W*[\d +()/-]{7,}"
    r"|(?:\+|00)\d{2}[\s/-]?\d[\d\s/-]{7,}|\b0\d{2,4}[\s/-]\d{5,9}\b)",
    re.IGNORECASE,
)
_IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]{4}){3,7}\b")
_CARD = re.compile(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)")
_ADDRESS = re.compile(
    r"\b[A-ZÄÖÜ][\wäöüß.-]+(?:straße|strasse|str\.|weg|allee|platz|gasse|ring)\s*\d+[a-z]?\b|\b\d{5}\s+[A-ZÄÖÜ][a-zäöüß]+",
    re.IGNORECASE,
)
_GREETING = re.compile(
    r"\b(hallo|hi|willkommen|guten (tag|morgen|abend))[,\s]+[A-ZÄÖÜ][a-zäöüß]{2,}", re.IGNORECASE
)
_ORDER = re.compile(r"(bestell|auftrags|kunden)(nummer|nr\.?)\W*\w*\d{5,}", re.IGNORECASE)
_ACCOUNT = (
    "mein konto",
    "meinkonto",
    "abmelden",
    "anmelden",
    "registrieren",
    "mein profil",
    "kundenkonto",
    "mein lidl",
    "meine bestellungen",
)
_PAYMENT = (
    "zahlungsart",
    "kreditkarte",
    "iban",
    "paypal",
    "zahlungspflichtig",
    "jetzt kaufen",
    "jetzt bezahlen",
    "bezahlen",
    "zur kasse",
    "kasse",
    "checkout",
    "rechnungsadresse",
    "lieferadresse",
    "bestellung abschließen",
    "bestellung abschliessen",
)
_LOW_CONFIDENCE = 0.5
_SAMPLE_S = 0.2
_MARGIN = 0.008


def _luhn_ok(digits: str) -> bool:
    total, alt = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if alt:
            d = d * 2 - 9 if d * 2 > 9 else d * 2
        total += d
        alt = not alt
    return total % 10 == 0


def classify(text: str, confidence: float = 1.0) -> PiiKind | None:
    low = text.casefold()
    if _EMAIL.search(text):
        return PiiKind.EMAIL
    if _IBAN.search(text.upper()):
        return PiiKind.IBAN
    digits = re.sub(r"[ -]", "", text)
    m = _CARD.search(text)
    if m and _luhn_ok(re.sub(r"\D", "", m.group(0))):
        return PiiKind.CARD
    if _ORDER.search(text):
        return PiiKind.ORDER_NUMBER
    if _ADDRESS.search(text):
        return PiiKind.ADDRESS
    if _GREETING.search(text):
        return PiiKind.NAME
    if any(a in low for a in _ACCOUNT):
        return PiiKind.ACCOUNT_AREA
    if _PHONE.search(text) and "€" not in text:
        return PiiKind.PHONE
    if confidence < _LOW_CONFIDENCE and (re.search(r"\d{4,}", digits) or "@" in text):
        return PiiKind.UNCERTAIN
    return None


def plan_blur(
    texts: Sequence[TextBox], events: Sequence[UiEvent]
) -> tuple[tuple[BlurMask, ...], tuple[HardFail, ...]]:
    masks: list[BlurMask] = []
    fails: list[HardFail] = []
    change_times = [e.t0 for e in events if e.kind.value in ("navigate", "click", "scroll")]
    for tb in texts:
        kind = classify(tb.text, tb.confidence)
        low = tb.text.casefold()
        pay = next((w for w in _PAYMENT if w in low), None)
        if pay is not None:
            fails.append(HardFail("payment_step", tb.t0, tb.t1, f"'{pay}' visible: {tb.text[:60]}"))
        if kind is None:
            continue
        # sample often, and exactly at every UI change inside the window
        sample = _SAMPLE_S if not any(tb.t0 <= c <= tb.t1 for c in change_times) else _SAMPLE_S / 2
        masks.append(BlurMask(kind, tb.t0, tb.t1, tb.rect.expand(_MARGIN), sample, tb.text[:40]))
    return tuple(masks), tuple(fails)
