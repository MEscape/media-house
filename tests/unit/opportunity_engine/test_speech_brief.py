"""A Short without a script: the take's own words become the brief (scenes + prices)."""

from media_house.modules.opportunity_engine.application.contracts import SuggestCommand, TimedWord
from media_house.modules.opportunity_engine.application.speech_brief import (
    join_split_numbers,
    speech_brief,
)
from media_house.modules.opportunity_engine.module import _suggester
from media_house.modules.spoken_truth.application.build_spoken_truth import BuildSpokenTruth

SAID = (
    "Und diese drei Artikel solltet ihr euch ansehen. "
    "Auf Platz 3 das Pyro Superstars für 8 ,99 Euro. "
    "Auf Platz 2 die Pyrokiste für 4 ,99 Euro. "
    "Und mein Highlight die dicken Brummer für 1 ,99 Euro. "
    "Welchen Artikel würdet ihr euch holen?"
)


def _words() -> tuple[TimedWord, ...]:
    out, t = [], 0.0
    for w in SAID.split():
        out.append(TimedWord(w, t, t + 0.35))
        t += 0.4 if not w.endswith(".") else 1.5
    return tuple(out)


def test_a_price_the_recogniser_split_is_one_word_again() -> None:
    texts = [w.text for w in join_split_numbers(_words())]
    assert "8,99" in texts and ",99" not in texts


def test_every_named_product_gets_the_price_said_for_it() -> None:
    brief = speech_brief(_words(), ("Pyro Superstars", "Pyrokiste", "Dicke Brummer"))
    assert "| Pyro Superstars | 8,99 € | gesprochen |" in brief
    assert "| Pyrokiste | 4,99 € | gesprochen |" in brief
    assert "| Dicke Brummer | 1,99 € | gesprochen |" in brief
    assert brief.count("SPRECHTEXT:") == 5


def test_the_brief_feeds_the_scene_composer_without_a_script() -> None:
    names = ("Pyro Superstars", "Pyrokiste", "Dicke Brummer")
    result = _suggester(BuildSpokenTruth()).suggest(
        SuggestCommand("t", join_split_numbers(_words()), script_text=speech_brief(_words(), names),
                       pictures=names)
    )
    assert result.scenes, "scenes come from the take's own words"


def test_a_short_gets_the_count_ribbon_the_price_cards_and_the_closing_vote() -> None:
    names = ("Pyro Superstars", "Pyrokiste", "Dicke Brummer")
    words = join_split_numbers(_words())
    result = _suggester(BuildSpokenTruth()).suggest(
        SuggestCommand("t", words, script_text=speech_brief(words, names), pictures=names)
    )
    parts = {c.component: c for c in result.scenes}
    assert "ribbon_minis" in parts and parts["ribbon_minis"].spec["text"] == "drei Artikel"
    assert "cta_vote" in parts and len(parts["cta_vote"].products) == 3
    lines = parts["cta_vote"].spec["lines"]
    assert isinstance(lines, list) and isinstance(lines[-1], str) and lines[-1].endswith("?")
    assert "keyword" not in parts, "the closing question is the vote, not a second caption"
