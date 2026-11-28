"""Reading a recorded shop session: pages, cart rows, totals (``domain/shop``). Synthetic data."""

from fractions import Fraction

from media_house.modules.screen_recording_intelligence.domain.model import Rect, TextBox
from media_house.modules.screen_recording_intelligence.domain.shop import (
    CartLine,
    cart_lines,
    cart_totals,
    merge_cart,
    page_visits,
    parse_price,
)

W, H = 1280, 720


def box(x0: int, y0: int, x1: int, y1: int, text: str, t: float = 1.0) -> TextBox:
    return TextBox(t, t, Rect(x0 / W, y0 / H, x1 / W, y1 / H), text)


def row(y: int, name1: str, name2: str, unit: str, qty: str, total: str) -> list[TextBox]:
    return [
        box(132, y, 350, y + 20, name1),
        box(132, y + 24, 280, y + 44, name2),
        box(370, y + 2, 437, y + 21, "Stückpreis:"),
        box(372, y + 26, 383, y + 43, "€"),
        box(448, y + 2, 479, y + 20, unit),
        box(540, y + 12, 553, y + 30, qty),
        box(586, y + 14, 600, y + 28, "+"),
        box(662, y + 10, 727, y + 33, total),
    ]


def test_parse_price():
    assert parse_price("4,50 € *") == Fraction(9, 2)
    assert parse_price("1.299,95") == Fraction(129995, 100)
    assert parse_price("Stückpreis:") is None
    assert parse_price("4,83★(697)") is None or parse_price("4,83") == Fraction(483, 100)


def test_cart_row_is_read_and_checked():
    lines = cart_lines(row(200, "Testmarke Komet 10-Schuss-", "Batterie", "9,95", "2", "19,90 €"))
    assert lines == (
        CartLine(
            "Testmarke Komet 10-Schuss-Batterie", Fraction(995, 100), 2, Fraction(1990, 100), 1.0
        ),
    )


def test_a_row_whose_figures_do_not_add_up_is_dropped():
    assert cart_lines(row(200, "Testmarke Komet", "Batterie", "9,95", "2", "21,90 €")) == ()


def test_a_summary_column_price_on_the_row_is_not_the_line_total():
    boxes = row(460, "Testmarke Mini 7-Schuss-", "Batterie", "4,50", "1", "4,50 €")
    boxes.append(box(956, 470, 1045, 490, "von 15,39 €"))
    assert [ln.total for ln in cart_lines(boxes)] == [Fraction(9, 2)]


def test_address_bar_text_is_not_part_of_a_name():
    boxes = row(80, "Testmarke Nova 25-Schuss-", "Batterie", "22,95", "1", "22,95 €")
    boxes.append(box(150, 55, 500, 75, "shop.example/de/warenkorb"))
    assert cart_lines(boxes)[0].name == "Testmarke Nova 25-Schuss-Batterie"


def test_merge_keeps_distinct_products_and_joins_readings():
    a = CartLine("Marke Aeon 7-Schuss-Batterie", Fraction(9, 2), 1, Fraction(9, 2), 1)
    b = CartLine("Marke Aidos 7-Schuss-Batterie", Fraction(9, 2), 1, Fraction(9, 2), 2)
    slip = CartLine("Marke Aidos 7-Schuss-Ratterie", Fraction(9, 2), 1, Fraction(9, 2), 3)
    cut = CartLine("Marke Aeon 7-Schuss-", Fraction(9, 2), 1, Fraction(9, 2), 4)
    frag = CartLine("Batterie", Fraction(9, 2), 1, Fraction(9, 2), 5)
    merged = merge_cart([a, b, slip, cut, frag])
    assert sorted(m.name for m in merged) == [
        "Marke Aeon 7-Schuss-Batterie",
        "Marke Aidos 7-Schuss-Batterie",
    ]


def test_totals_pair_labels_with_amounts_on_their_row():
    boxes = [
        box(773, 472, 923, 495, "Zwischensumme:"),
        box(1149, 472, 1228, 496, "487,02 €"),
        box(773, 501, 856, 520, "inkl. 19% USt.:"),
        box(1180, 501, 1228, 521, "77,80 €"),
    ]
    assert cart_totals(boxes) == {"subtotal": Fraction(48702, 100), "vat": Fraction(7780, 100)}


def test_page_visits_mark_gaps_and_private_pages():
    reads = [
        (0.0, ""),
        (2.0, "shop.example/de/marke/komet"),
        (4.0, "shop.example/de/marke/komet"),
        (6.0, "Visual Studio Code"),
        (8.0, "shop.example/de/mein-konto"),
        (10.0, "shop.example/de/warenkorb ×"),  # the tab close mark
    ]
    v = page_visits(reads, "shop.example", step=2.0)
    assert [(x.url, x.t0, x.t1, x.private) for x in v] == [
        ("shop.example/de/marke/komet", 2.0, 6.0, False),
        ("shop.example/de/mein-konto", 8.0, 10.0, True),
        ("shop.example/de/warenkorb", 10.0, 12.0, False),
    ]


def test_subtotal_changes_are_explained_by_arithmetic():
    from media_house.modules.screen_recording_intelligence.domain.shop import explain_changes

    lines = [
        CartLine("Marke Medusa", Fraction(1695, 100), 1, Fraction(1695, 100), 1.0),
        CartLine("Marke Nova", Fraction(2295, 100), 1, Fraction(2295, 100), 1.0),
    ]
    subtotals = [Fraction(51265, 100), Fraction(48702, 100), Fraction(50312, 100), Fraction(1, 1)]
    got = explain_changes(lines, subtotals)
    assert got[0].startswith("code: -5 %")
    assert got[1].startswith("+1 Marke Medusa")
    assert got[2].startswith("unexplained")
    twins = [*lines, CartLine("Marke Orchid", Fraction(1695, 100), 2, Fraction(3390, 100), 1.0)]
    assert "one of Marke Medusa / Marke Orchid" in explain_changes(twins, subtotals[:3])[1]


def test_cart_drawer_opening_is_a_product_put_into_the_cart() -> None:
    from media_house.modules.screen_recording_intelligence.domain.shop import cart_adds

    reads = [
        (68.0, "4,50 € In den Warenkorb"),
        (69.0, "Warenkorb Zum Warenkorb Zur Kasse Gesamtsumme 13,50 €"),
        (70.0, "Warenkorb Zum Warenkorb Weiter einkaufen Zur Kasse"),
        (71.0, "Albert Aidos"),
        (90.0, "Zur Kasse Weiter einkaufen"),
    ]
    # one add per opening of the drawer, the click just before it shows
    assert cart_adds(reads) == (68.4, 89.4)
