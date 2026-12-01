"""Stills on screen when talked about, zoomed onto the product printed in them."""

from media_house.modules.opportunity_engine.domain.beats import Word, sentences
from media_house.modules.opportunity_engine.domain.stills import (
    StillIn,
    credits_from_script,
    locate,
    still_cues,
)

_SHELF = StillIn(
    key="still:vitrine_04",
    name="vitrine_04_golden-phoenix-time-machine",
    texts=(("COLOEN", 0.13, 0.17, 0.1, 0.03), ("PHOENIY", 0.11, 0.2, 0.12, 0.03),
           ("POWER", 0.42, 0.6, 0.1, 0.02), ("CIRCUS", 0.43, 0.62, 0.1, 0.02)),
)  # fmt: skip


def _said(text: str) -> list:  # type: ignore[type-arg]
    return sentences([Word(w, i * 0.5, i * 0.5 + 0.4) for i, w in enumerate(text.split())])


def test_ocr_spellings_locate_the_product() -> None:
    r = locate("Golden Phoenix", _SHELF.texts)
    assert r is not None and r.x < 0.2 and r.y < 0.2
    assert locate("Wonderland", _SHELF.texts) is None


def test_talking_about_the_shelf_pans_over_the_products_named() -> None:
    said = _said("In der Vitrine stehen Golden Phoenix und Power Circus. Danach kommt mehr.")
    script = "| S03 | `07_vitrine/…vitrine_04…` | „Vitrine: Heutz via Forum“ |"
    cues = still_cues(said, [_SHELF], ["Golden Phoenix", "Power Circus"], script=script)
    assert len(cues) == 1 and cues[0].full
    assert [r.label for r in cues[0].regions] == ["Golden Phoenix", "Power Circus"]
    assert cues[0].credit == "Vitrine: Heutz via Forum"
    assert credits_from_script(script) == [("vitrine_04", "Vitrine: Heutz via Forum")]


def test_a_product_name_word_is_no_photo_topic() -> None:
    old_box = StillIn(key="still:vorjahr", name="vorjahr_nico-boss-monster")
    said = _said("Neu ist vor allem das Monster auf dem Karton. Danach mehr.")
    assert still_cues(said, [old_box], ["Boss Monster"]) == []


def test_a_brochure_page_is_shown_when_the_sentence_says_what_its_file_name_says() -> None:
    page = StillIn(
        key="still:aldi-sued-prospekt-ab-do-3-12-2026-jugendfeuerwerk",
        name="aldi-sued-prospekt-ab-do-3-12-2026-jugendfeuerwerk",
        texts=(("Jugendfeuerwerk", 0.12, 0.45, 0.3, 0.03),),
    )
    said = _said("Ab dem 3. Dezember gibt es bei Aldi Süd endlich wieder Jugendfeuerwerk zu kaufen.")
    cues = still_cues(said, [page], ["Pyro Superstars"])
    assert len(cues) == 1 and cues[0].full and cues[0].regions[0].label == "jugendfeuerwerk"
