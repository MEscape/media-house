from media_house.modules.opportunity_engine.domain.written import (
    written_measure,
    written_number,
    written_unit,
)


def test_spoken_numbers_and_units_are_printed_as_digits_and_signs() -> None:
    assert written_number("vier") == "4"
    assert written_number("16,5") == "16,5"
    assert written_unit("Millimeter") == "mm"
    assert written_unit("Gramm.") == "g"
    assert written_unit("Raketen") == "Raketen"  # not in the glossary: as said
    assert written_measure("30", "Millimeter") == "30 mm"
    assert written_measure("sechzehn", "Euro") == "16 €"
    assert written_measure("vier", "") == "4"
