# ruff: noqa: RUF001
"""German numbers, spoken or written, as exact values.

``neunundsiebzig neunundneunzig Euro`` and ``79,99 Euro`` are the same price; ``2.474,75`` is
two thousand four hundred seventy-four euros and 75 cents (a dot before exactly three digits is a
thousands separator in German). Values are ``Decimal``, never floats. Pure, deterministic.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

_UNITS: dict[str, int] = {
    "null": 0,
    "ein": 1,
    "eins": 1,
    "eine": 1,
    "einen": 1,
    "einem": 1,
    "einer": 1,
    "zwei": 2,
    "drei": 3,
    "vier": 4,
    "fuenf": 5,
    "sechs": 6,
    "sieben": 7,
    "acht": 8,
    "neun": 9,
    "zehn": 10,
    "elf": 11,
    "zwoelf": 12,
    "dreizehn": 13,
    "vierzehn": 14,
    "fuenfzehn": 15,
    "sechzehn": 16,
    "siebzehn": 17,
    "achtzehn": 18,
    "neunzehn": 19,
}
_TENS: dict[str, int] = {
    "zwanzig": 20,
    "dreissig": 30,
    "vierzig": 40,
    "fuenfzig": 50,
    "sechzig": 60,
    "siebzig": 70,
    "achtzig": 80,
    "neunzig": 90,
}
_ARTICLE_LIKE = frozenset({"ein", "eine", "einen", "einem", "einer"})
_MONTHS = {
    "januar": 1,
    "februar": 2,
    "maerz": 3,
    "märz": 3,
    "april": 4,
    "mai": 5,
    "juni": 6,
    "juli": 7,
    "august": 8,
    "september": 9,
    "oktober": 10,
    "november": 11,
    "dezember": 12,
}
#: Unit words -> canonical unit.
_UNIT_WORDS: dict[str, str] = {
    "euro": "EUR",
    "€": "EUR",
    "eur": "EUR",
    "cent": "ct",
    "gramm": "g",
    "g": "g",
    "kilogramm": "kg",
    "kg": "kg",
    "meter": "m",
    "m": "m",
    "sekunden": "s",
    "sekunde": "s",
    "sek": "s",
    "s": "s",
    "minuten": "min",
    "minute": "min",
    "min": "min",
    "prozent": "%",
    "%": "%",
    "uhr": "uhr",
    "schuss": "shots",
    "schuesse": "shots",
    "schüsse": "shots",
    "stueck": "pcs",
    "stück": "pcs",
    "batterien": "pcs",
    "batterie": "pcs",
    "artikel": "pcs",
    "tage": "days",
    "tagen": "days",
    "millimeter": "mm",
    "mm": "mm",
}
#: "30mm", "38mm", "25g": a recogniser writes a measure without the space.
_GLUED_UNIT = re.compile(r"^(\d+(?:,\d+)?)(mm|g|kg|m)\.?$")
_DIGITS = re.compile(r"^\d{1,3}(\.\d{3})*(,\d+)?$|^\d+(,\d+)?$|^\d+\.\d+$")
_DATE = re.compile(r"^(\d{1,2})\.(\d{1,2})\.?$")
_TIME = re.compile(r"^(\d{1,2}):(\d{2})$")
_DAY = re.compile(r"^(\d{1,2})\.?$")
_TIMES_WORD = re.compile(r"^(.+)mal$")
_FRACTIONS = {"drittel": 3, "viertel": 4, "fuenftel": 5, "fünftel": 5, "halb": 2, "haelfte": 2}


def fold(word: str) -> str:
    """Lower case, umlauts and ß spelled out, no punctuation at the ends."""
    w = word.casefold().strip(" \t.,;:!?\"'“”„()[]«»–—")
    return w.replace("ß", "ss").replace("ä", "ae").replace("ö", "oe").replace("ü", "ue")


def _below_hundred(w: str) -> int | None:
    if w in _UNITS:
        return _UNITS[w]
    if w in _TENS:
        return _TENS[w]
    if "und" in w:
        left, _, right = w.partition("und")
        if left in _UNITS and left not in ("null",) and right in _TENS:
            return _TENS[right] + _UNITS[left]
    return None


def _below_thousand(w: str) -> int | None:
    if not w:
        return 0
    if "hundert" in w:
        left, _, right = w.partition("hundert")
        mult = 1 if not left else _UNITS.get(left)
        rest = _below_hundred(right) if right else 0
        if mult is None or mult == 0 or rest is None:
            return None
        return mult * 100 + rest
    return _below_hundred(w)


def parse_cardinal(word: str) -> int | None:
    """A German cardinal written as one word (``vierhundertvierundneunzig`` -> 494), else None."""
    w = fold(word)
    if not w or not w.isalpha():
        return None
    if "tausend" in w:
        left, _, right = w.partition("tausend")
        mult = 1 if not left else _below_thousand(left)
        rest = _below_thousand(right)
        if mult is None or mult == 0 or rest is None:
            return None
        return mult * 1000 + rest
    return _below_thousand(w)


def parse_digits(token: str) -> Decimal | None:
    """``2.474,75`` -> 2474.75; ``1.183`` -> 1183; ``6,3`` -> 6.3; ``187`` -> 187."""
    t = token.strip().rstrip(".")
    if not t or not _DIGITS.match(t):
        return None
    if "," in t:
        t = t.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", t):
        t = t.replace(".", "")
    try:
        return Decimal(t)
    except InvalidOperation:
        return None


@dataclass(frozen=True, slots=True)
class Mention:
    """A number found in a token sequence: ``tokens[start:end]``."""

    start: int
    end: int
    value: Decimal
    unit: str
    text: str


def _unit_at(tokens: Sequence[str], i: int) -> tuple[str, int]:
    if i < len(tokens):
        u = _UNIT_WORDS.get(fold(tokens[i]))
        if u is not None:
            return u, 1
    return "", 0


def extract_mentions(tokens: Sequence[str]) -> list[Mention]:
    out: list[Mention] = []
    i, n = 0, len(tokens)
    while i < n:
        tok = tokens[i]
        f = fold(tok)
        raw = tok.strip(" ,;:!?\"'“”„()[]«»–—")
        m_time = _TIME.match(raw)
        if m_time:
            val = Decimal(int(m_time[1])) + Decimal(int(m_time[2])) / 100
            used = 1 + (1 if i + 1 < len(tokens) and fold(tokens[i + 1]) == "uhr" else 0)
            out.append(Mention(i, i + used, val, "time", " ".join(tokens[i : i + used])))
            i += used
            continue
        m_date = _DATE.match(raw)
        if m_date and 1 <= int(m_date[2]) <= 12 and 1 <= int(m_date[1]) <= 31:
            val = Decimal(int(m_date[1])) + Decimal(int(m_date[2])) / 100
            after = fold(tokens[i + 1]) if i + 1 < n else ""
            before = fold(tokens[i - 1]) if i else ""
            if after == "uhr" or (before == "um" and not raw.endswith(".")):
                # a recogniser writes "1:11 Uhr" as "1.11 Uhr": a time of day, not the 1st of November
                used = 2 if after == "uhr" else 1
                out.append(Mention(i, i + used, val, "time", " ".join(tokens[i : i + used])))
                i += used
                continue
            if after in _UNIT_WORDS:
                pass  # "20.09 Euro": a price written with a point, handled as a plain number below
            else:
                out.append(Mention(i, i + 1, val, "date", raw))
                i += 1
                continue
        glued = _GLUED_UNIT.match(raw)
        if glued is not None:  # "30mm": one token, a number and its unit
            out.append(
                Mention(
                    i, i + 1, parse_digits(glued[1]) or Decimal(0), _UNIT_WORDS[glued[2]], raw
                )
            )
            i += 1
            continue
        d = parse_digits(raw)
        if d is not None:
            # "22. November"
            nxt = fold(tokens[i + 1]) if i + 1 < n else ""
            if raw.endswith(".") or _DAY.match(raw):
                month = _MONTHS.get(nxt)
                if month is not None and d == d.to_integral_value() and 1 <= d <= 31:
                    out.append(
                        Mention(
                            i, i + 2, d + Decimal(month) / 100, "date", f"{raw} {tokens[i + 1]}"
                        )
                    )
                    i += 2
                    continue
            unit, used = _unit_at(tokens, i + 1)
            end = i + 1 + used
            if unit == "EUR" and d == d.to_integral_value() and end < n:
                cents = parse_cardinal(tokens[end])
                if cents is not None and cents < 100 and fold(tokens[end]) not in _ARTICLE_LIKE:
                    d += Decimal(cents) / 100
                    end += 1
            text = " ".join(tokens[i:end])
            out.append(Mention(i, end, d, unit, text))
            i = end
            continue
        card = parse_cardinal(tok)
        if card is not None:
            nxt_f = fold(tokens[i + 1]) if i + 1 < n else ""
            if (
                f in _ARTICLE_LIKE
                and nxt_f not in ("komma", "euro", "mal")
                and not _UNIT_WORDS.get(nxt_f)
            ):
                i += 1  # an article, not a number
                continue
            frac = _FRACTIONS.get(nxt_f)
            if frac is not None and nxt_f != "halb":
                out.append(
                    Mention(
                        i,
                        i + 2,
                        (Decimal(card) / Decimal(frac)).quantize(Decimal("0.0001")),
                        "ratio",
                        f"{tokens[i]} {tokens[i + 1]}",
                    )
                )
                i += 2
                continue
            if nxt_f == "komma" and i + 2 < n:
                j, digits = i + 2, ""
                while j < n:
                    dc = parse_cardinal(tokens[j])
                    dg = parse_digits(tokens[j])
                    if dc is not None and dc < 10:
                        digits += str(dc)
                    elif dg is not None and "," not in tokens[j] and "." not in tokens[j]:
                        digits += str(int(dg))
                        j += 1
                        break
                    else:
                        break
                    j += 1
                if digits:
                    value = Decimal(f"{card}.{digits}")
                    unit, used = _unit_at(tokens, j)
                    end = j + used
                    out.append(Mention(i, end, value, unit, " ".join(tokens[i:end])))
                    i = end
                    continue
            # "neunundsiebzig neunundneunzig Euro" = 79,99 ; "494 Euro fünfundneunzig" = 494,95
            c2 = parse_cardinal(tokens[i + 1]) if i + 1 < n else None
            if c2 is not None and c2 < 100 and card < 1000 and _is_euro(tokens, i + 2):
                out.append(
                    Mention(
                        i,
                        i + 3,
                        Decimal(card) + Decimal(c2) / 100,
                        "EUR",
                        " ".join(tokens[i : i + 3]),
                    )
                )
                i += 3
                continue
            if nxt_f == "euro" and i + 2 < n:
                c3 = parse_cardinal(tokens[i + 2])
                if c3 is not None and c3 < 100:
                    out.append(
                        Mention(
                            i,
                            i + 3,
                            Decimal(card) + Decimal(c3) / 100,
                            "EUR",
                            " ".join(tokens[i : i + 3]),
                        )
                    )
                    i += 3
                    continue
            unit, used = _unit_at(tokens, i + 1)
            end = i + 1 + used
            out.append(Mention(i, end, Decimal(card), unit, " ".join(tokens[i:end])))
            i = end
            continue
        mt = _TIMES_WORD.match(f)
        if mt and f != "mal":
            base = parse_cardinal(mt[1]) if mt[1] != "ein" else 1
            if base is not None and base >= 2:
                out.append(Mention(i, i + 1, Decimal(base), "x", tok))
                i += 1
                continue
        if f == "doppelt" or f == "doppelte":
            out.append(Mention(i, i + 1, Decimal(2), "x", tok))
        i += 1
    return out


def _is_euro(tokens: Sequence[str], i: int) -> bool:
    return i < len(tokens) and fold(tokens[i]) in ("euro", "eur", "€")
