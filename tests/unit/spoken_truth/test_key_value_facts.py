"""A key/value facts table (Brief-to-Cut's layout) is read by its keys: the product of a slug is
the value of its ``product_<slug>`` row, free text and source columns are not facts."""

from decimal import Decimal

from media_house.modules.spoken_truth.domain.script import parse_facts

TABLE = """
| Schlüssel | Wert | Quelle | geprüft |
| --- | --- | --- | --- |
| product_plasma-pulse | Plasma Pulse | S. 2 | nein |
| shots_plasma-pulse | 100 Schuss | S. 2 | nein |
| kaliber_plasma-pulse | 15 mm | S. 2 | nein |
| assessment_plasma-pulse | Neu laut Forum; Karton druckt "80m" statt Sekunden. | S. 2 | nein |
"""


def test_key_value_rows_become_product_facts() -> None:
    facts = parse_facts(TABLE)
    assert [(f.entity, f.attribute, f.value, f.unit) for f in facts] == [
        ("Plasma Pulse", "Schuss", Decimal("100"), "shots"),
        ("Plasma Pulse", "Kaliber", Decimal("15"), "mm"),
    ]
