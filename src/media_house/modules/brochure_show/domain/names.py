"""Comparable forms of names and spoken numbers (pure text rules, German first)."""

import re
import unicodedata


def fold(text: str) -> str:
    """Lower case, umlauts spelled out, accents and punctuation gone, one space between words
    ("Wolken-kratzer®" == "wolken kratzer", "Fingerspitzengefühl" == "fingerspitzengefuehl")."""
    text = (
        text.casefold().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    )
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text).split())


def slug(text: str) -> str:
    return fold(text).replace(" ", "-") or "item"


def squash(text: str) -> str:
    """Folded without spaces: "Thunder King 12" == "thunderking12" (speech recognisers split
    and join compound names freely)."""
    return fold(text).replace(" ", "")


_UNITS = {
    "null": 0, "ein": 1, "eins": 1, "eine": 1, "einen": 1, "zwei": 2, "drei": 3, "vier": 4,
    "fuenf": 5, "sechs": 6, "sieben": 7, "acht": 8, "neun": 9, "zehn": 10, "elf": 11,
    "zwoelf": 12, "dreizehn": 13, "vierzehn": 14, "fuenfzehn": 15, "sechzehn": 16,
    "siebzehn": 17, "achtzehn": 18, "neunzehn": 19,
}  # fmt: skip
_TENS = {
    "zwanzig": 20, "dreissig": 30, "vierzig": 40, "fuenfzig": 50, "sechzig": 60,
    "siebzig": 70, "achtzig": 80, "neunzig": 90,
}  # fmt: skip


def number_word(word: str) -> int | None:
    """A German number word up to 999 ("neunundneunzig" = 99, "hundertzwanzig" = 120) or digits."""
    w = fold(word).replace(" ", "")
    if w.isdigit():
        return int(w)
    total = 0
    if "hundert" in w:
        head, _, w = w.partition("hundert")
        total = (_UNITS.get(head, 0) if head else 1) * 100
        if not w:
            return total
    if w in _UNITS:
        return total + _UNITS[w]
    if w in _TENS:
        return total + _TENS[w]
    unit, sep, ten = w.partition("und")
    if sep and unit in _UNITS and ten in _TENS:
        return total + _UNITS[unit] + _TENS[ten]
    return None
