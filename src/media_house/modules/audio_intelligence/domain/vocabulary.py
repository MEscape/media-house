"""Names the recogniser must spell as the owner gave them ("Pyrounion", heard as "Pyronion").

Whisper's prompt only nudges; a brand it has never seen still comes out as a near word. A word
that is a close misspelling of one vocabulary name (same first letter, 0.86+ alike, neither is
the start of the other, so an inflection like "Feuerwerks" is left alone) is written as the name.
Pure and deterministic: the same transcript and vocabulary give the same words.
"""

import re
from difflib import SequenceMatcher

_CORE = re.compile(r"^(\W*)([\w-]+)(\W*)$", re.UNICODE)
_MIN_LENGTH = 5
_ALIKE = 0.86


def vocabulary_terms(prompt: str) -> tuple[str, ...]:
    """The single words of a prompt ("Pyrounion, Röder Feuerwerk, NEM") long enough to fix."""
    words = (w.strip(" ,.;:") for w in re.split(r"[\s,;]+", prompt))
    return tuple(dict.fromkeys(w for w in words if len(w) >= _MIN_LENGTH))


def respell(word: str, terms: tuple[str, ...]) -> str:
    """``word`` as the vocabulary spells it when it is a near miss of a name, else unchanged."""
    m = _CORE.match(word)
    if m is None or not terms:
        return word
    lead, core, tail = m.groups()
    low = core.casefold()
    if len(low) < _MIN_LENGTH:
        return word
    for term in terms:
        t = term.casefold()
        if low == t:
            return f"{lead}{term}{tail}"
        if low[0] != t[0] or low.startswith(t) or t.startswith(low):
            continue
        if SequenceMatcher(None, low, t).ratio() >= _ALIKE:
            return f"{lead}{term}{tail}"
    return word


def respell_text(text: str, terms: tuple[str, ...]) -> str:
    return " ".join(respell(w, terms) for w in text.split(" ")) if terms else text
