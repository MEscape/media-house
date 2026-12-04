"""Money read aloud as euros and cents ("495 und 52 Cent") is an amount."""

from media_house.modules.vfx_engine.domain.fx_select import _amount


def test_euros_and_cents_without_the_word_euro_are_an_amount() -> None:
    assert _amount("Mit Steuern landen wir bei 495 und 52 Cent.") == 495.52


def test_a_price_with_euro_is_still_read() -> None:
    assert _amount("Das kostet 3,78 Euro.") == 3.78


def test_cents_alone_are_no_amount() -> None:
    assert _amount("Er hat 92 Cent gespart.") is None
