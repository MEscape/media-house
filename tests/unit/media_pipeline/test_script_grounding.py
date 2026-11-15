"""Figure text is grounded in the script: misheard words repaired, unverified numbers withheld."""

from media_house.modules.media_pipeline.application.script_grounding import ground_concept

SCRIPT = (
    "Du hast bis zum 22. November Zeit. Der Verkaufsstart bei Lidl ist am 29. Dezember, und das "
    "nationale Sortiment umfasst dieses Jahr über 50 Produkte. Bestellen kannst du vom 9. bis zum "
    "22. November. Geliefert wird zwischen dem 29. und 31. Dezember. 40 Meter und 110 Sekunden."
)


def test_no_script_changes_nothing() -> None:
    assert ground_concept("bis zum 22. Januar", "") == "bis zum 22. Januar"


def test_a_phrase_the_script_contains_stays() -> None:
    assert ground_concept("bis zum 22. November", SCRIPT) == "bis zum 22. November"
    assert ground_concept("über 50", SCRIPT) == "über 50"


def test_a_misheard_month_is_repaired_to_the_scripts_words() -> None:
    assert ground_concept("bis zum 22. Januar", SCRIPT) == "bis zum 22. November"


def test_a_joined_list_is_grounded_part_by_part_without_repeats() -> None:
    out = ground_concept("29. Dezember, Jahr über 50", SCRIPT)
    assert out is not None and "29" in out and "über 50" in out and "Jahr" not in out


def test_a_number_the_script_never_says_is_withheld() -> None:
    assert ground_concept("2474,75 Euro", SCRIPT) is None
    assert ground_concept("17 Millionen", SCRIPT) is None


def test_words_the_script_does_not_say_are_withheld_but_close_ad_libs_stay() -> None:
    assert ground_concept("Packshot Sticker über", SCRIPT) is None  # a stage direction, not speech
    assert ground_concept("dieses Jahr über 50 Produkte", SCRIPT) == "dieses Jahr über 50 Produkte"


def test_figures_of_the_script_are_kept() -> None:
    assert ground_concept("110 Sekunden", SCRIPT) == "110 Sekunden"
    assert ground_concept("2.474,75 €", "Maximal 2474,75 € im Warenkorb") == "2.474,75 €"
