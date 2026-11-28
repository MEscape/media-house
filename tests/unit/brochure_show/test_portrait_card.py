"""The portrait stage keeps its info card (name, price) clear of the caption band."""

from media_house.modules.brochure_show.domain.look import Look

#: The portrait caption band (visual_style_engine identity): y from 0.62 to 0.72 of the frame.
_CAPTION_BOTTOM = 0.72


def test_portrait_info_card_starts_below_the_caption_band() -> None:
    look = Look.portrait()
    _x, top, _w, height = look.card
    assert top >= look.height * _CAPTION_BOTTOM
    assert top + height <= look.height
