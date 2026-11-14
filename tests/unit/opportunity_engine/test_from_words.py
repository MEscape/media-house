# ruff: noqa: RUF001, E501
"""The pipeline entry point: timeline words + the script -> graphics that carry only verified text."""

from media_house.modules.opportunity_engine.application.contracts import (
    SuggestCommand,
    TimedWord,
)
from media_house.modules.opportunity_engine.module import _suggester
from media_house.modules.spoken_truth.application.build_spoken_truth import BuildSpokenTruth

SCRIPT = """## S01 · ca. 0:00-0:20 · Batterie 1/2: Alpha

SPRECHTEXT:
Batterie eins: Alpha. 79,99 Euro. 187 Schuss in 110 Sekunden.

## S02 · ca. 0:20-0:40 · Ende

SPRECHTEXT:
Bestellen kannst du bis zum 22. November. Das ist Werbung.

## Fakten

| Batterie | Preis | Schuss |
| --- | --- | --- |
| Alpha | 79,99 € | 187 |
"""


def _words(text: str) -> tuple[TimedWord, ...]:
    out, t = [], 0.0
    for w in text.split():
        out.append(TimedWord(w, t, t + 0.35))
        t += 0.4
    return tuple(out)


def test_spoken_verified_numbers_become_graphics_and_nothing_else_is_invented() -> None:
    body = "Batterie eins Alpha 79,99 Euro 187 Schuss in 110 Sekunden Bestellen kannst du bis zum 22. November Das ist Werbung"
    result = _suggester(BuildSpokenTruth()).suggest(
        SuggestCommand("t", _words(body), script_text=SCRIPT)
    )
    shown = {t for g in result.suggestions.graphics for t in g.slots.values()}
    spoken = {"79,99 €", "187", "110", "22.11."}
    assert result.suggestions.graphics, "a script with facts must give graphics"
    for g in result.suggestions.graphics:
        for key, value in g.slots.items():
            if key in {"value", "text", "price", "date"} and any(ch.isdigit() for ch in value):
                digits = "".join(ch for ch in value if ch.isdigit())
                assert any(digits.startswith("".join(c for c in s if c.isdigit())) for s in spoken) or digits in {
                    "7999"
                }, (g.kind, value)
    assert shown


def test_a_number_the_speaker_changed_is_not_shown() -> None:
    body = "Batterie eins Alpha 89,99 Euro 187 Schuss"  # script says 79,99
    result = _suggester(BuildSpokenTruth()).suggest(
        SuggestCommand("t", _words(body), script_text=SCRIPT)
    )
    for g in result.suggestions.graphics:
        assert "8999" not in g.slots.get("price", "") and "89,99" not in g.slots.get("value", "")
