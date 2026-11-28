"""Short product names heard with one letter off are found; common words are not."""

from media_house.modules.opportunity_engine.domain.model import SpeechWord
from media_house.modules.opportunity_engine.domain.scenes import _Words


def _index(*texts: str) -> _Words:
    return _Words([SpeechWord(f"w{i}", t, float(i), i + 0.5) for i, t in enumerate(texts)])


def test_recogniser_spellings_of_short_names_are_found():
    w = _index("Albert", "Alpha,", "Aion,", "Eidos", "und", "Ahsoka.")
    assert w.find("Aeon", 0, 9, fuzzy=True).text == "Aion,"
    assert w.find("Aidos", 0, 9, fuzzy=True).text == "Eidos"
    assert w.find("Asoka", 0, 9, fuzzy=True).text == "Ahsoka."


def test_four_letter_names_need_their_first_and_last_letter():
    w = _index("das", "ist", "nice", "und", "Wecko")
    assert w.find("Nico", 0, 9, fuzzy=True) is None
    assert w.find("Weco", 0, 9, fuzzy=True) is None
    assert w.find("Aeon", 0, 9, fuzzy=False) is None
