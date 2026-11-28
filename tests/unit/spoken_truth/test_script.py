"""Product tables: only cells that hold a value become facts."""

from media_house.modules.spoken_truth.domain.script import parse_facts


def test_a_prose_cell_is_no_value_and_a_value_cell_gives_its_first_figure() -> None:
    table = (
        "| Artikel | Brenndauer | Vorbild |\n| --- | --- | --- |\n"
        "| Plasma Pulse | ca. 80 s (Etikett druckt 80m) | kein Vorbild, Neuheiten-Seite 2026 |\n"
    )
    facts = {(f.attribute, f.value) for f in parse_facts(table)}
    assert {a for a, _ in facts} == {"Brenndauer"}
    assert [v for a, v in facts if a == "Brenndauer"] == [80]
