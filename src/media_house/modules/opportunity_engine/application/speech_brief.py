"""A brief from the recording alone: what a Short without a script still says out loud.

A Short is often recorded without a written script. The scene composer and the beat planner
work from the script's scenes and facts table (the number truth), so a take on its own got no
scenes. Here the take IS the script: every sentence becomes a scene and every product the
presenter names (the supplied pictures' names) gets the price he says for it. Only what is
said goes in; nothing is guessed. The owner can save the text, correct it and pass it back as
the real script.
"""

import re
from collections.abc import Sequence
from dataclasses import replace

from media_house.modules.opportunity_engine.application.from_words import TimedWord
from media_house.modules.opportunity_engine.domain.beats import Word, find_phrase, sentences

_WHOLE = re.compile(r"^\d{1,4}$")
_CENTS = re.compile(r"^,\d{1,2}$")
_MONEY = re.compile(r"^(euro|€|eur)\b", re.IGNORECASE)
_AMOUNT = re.compile(r"^\d{1,4}(?:,\d{1,2})?$")


def join_split_numbers(words: Sequence[TimedWord]) -> tuple[TimedWord, ...]:
    """``8`` + ``,99`` (a recogniser splits a price there) back into ``8,99``, one word."""
    out: list[TimedWord] = []
    for w in words:
        if out and _CENTS.match(w.text) and _WHOLE.match(out[-1].text):
            out[-1] = replace(out[-1], text=out[-1].text + w.text, end=w.end)
        else:
            out.append(w)
    return tuple(out)


def _clock(seconds: float) -> str:
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


def _prices(words: Sequence[Word]) -> list[tuple[int, str]]:
    """(word index, "8,99") of every amount the words name in euros."""
    found: list[tuple[int, str]] = []
    for i, w in enumerate(words[:-1]):
        if _AMOUNT.match(w.text) and _MONEY.match(words[i + 1].text):
            found.append((i, w.text))
    return found


def speech_brief(words: Sequence[TimedWord], names: Sequence[str]) -> str:
    """The script text (scenes with the spoken words, a facts table of the products' prices)."""
    joined = join_split_numbers(words)
    said = sentences([Word(w.text, w.start, w.end) for w in joined])
    wanted = [n.strip() for n in names if n.strip()]
    lines: list[str] = []
    for s in said:
        title = " ".join(w.text for w in s.words[:4]).rstrip(".,!?")
        lines += [
            f"## S{s.index + 1:02d} · ca. {_clock(s.start)}-{_clock(s.end)} · {title}",
            "",
            "SPRECHTEXT:",
            s.text,
            "",
        ]
    # the product named last owns the next price: "Platz 3, das X, ... für 8,99 Euro"
    prices: dict[str, str] = {}
    current = ""
    for s in said:
        named_at = {i: n for n in wanted if (i := find_phrase(s, n)) is not None}
        price_at = dict(_prices(s.words))
        for i in range(len(s.words)):
            current = named_at.get(i, current)
            if i in price_at and current and current not in prices:
                prices[current] = price_at[i]
    if prices:
        # three columns: only a table with a second data column is read as one row per product
        lines += ["## Fakten", "", "| Produkt | Preis | Quelle |", "| --- | --- | --- |"]
        lines += [f"| {name} | {price} € | gesprochen |" for name, price in prices.items()]
    return "\n".join(lines) + "\n"
