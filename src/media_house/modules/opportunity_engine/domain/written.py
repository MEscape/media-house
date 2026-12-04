"""Spoken to written: what a viewer should READ for what the speaker SAYS.

On a card or chip a number is a digit and a unit is its sign ("vier" -> "4", "30 Millimeter" ->
"30 mm", "25 Gramm" -> "25 g", "16 Euro" -> "16 €"). One glossary for every part that shows a
measure; a word the glossary does not know stays as it was said. Pure: no I/O.
"""

import re
from decimal import Decimal

_UNITS: dict[str, str] = {
    "millimeter": "mm", "zentimeter": "cm", "meter": "m", "kilometer": "km",
    "gramm": "g", "kilogramm": "kg", "kilo": "kg", "tonne": "t",
    "milliliter": "ml", "liter": "l", "prozent": "%", "euro": "€", "cent": "ct",
    "sekunden": "s", "sekunde": "s", "minuten": "min", "minute": "min", "stunden": "h",
    "stunde": "h", "grad": "°", "watt": "W", "kilowatt": "kW", "volt": "V", "dezibel": "dB",
    "schuss": "Schuss", "schüsse": "Schuss", "jahren": "Jahre", "jahre": "Jahre",
}  # fmt: skip

_NUMBERS: dict[str, int] = {
    "null": 0, "ein": 1, "eins": 1, "eine": 1, "einen": 1, "zwei": 2, "drei": 3, "vier": 4,
    "fünf": 5, "sechs": 6, "sieben": 7, "acht": 8, "neun": 9, "zehn": 10, "elf": 11,
    "zwölf": 12, "dreizehn": 13, "vierzehn": 14, "fünfzehn": 15, "sechzehn": 16,
    "siebzehn": 17, "achtzehn": 18, "neunzehn": 19, "zwanzig": 20, "dreißig": 30,
    "vierzig": 40, "fünfzig": 50, "hundert": 100, "tausend": 1000,
}  # fmt: skip


def _bare(word: str) -> str:
    return re.sub(r"[^\wäöüß-]+", "", word.casefold())


def written_unit(word: str) -> str:
    """The sign of a spoken unit ("Millimeter" -> "mm"); the word itself when it is not one."""
    return _UNITS.get(_bare(word), word.strip(".,!?;:"))


def written_number(text: str) -> str:
    """A spoken number as digits ("vier" -> "4", "4er" -> "4er", "16,5" stays); else unchanged."""
    bare = _bare(text)
    return str(_NUMBERS[bare]) if bare in _NUMBERS else text.strip(".,!?;:")


def written_measure(number: str, unit: str, value: Decimal | None = None) -> str:
    """A measure as it is printed: "30" + "mm" -> "30 mm", "25" + "g" -> "25 g", "4" -> "4"."""
    digits = written_number(number) if value is None else f"{value.normalize():f}"
    sign = _UNITS.get(_bare(unit), unit)
    return f"{digits} {sign}".strip() if sign else digits


UNIT_WORDS = frozenset(_UNITS)
