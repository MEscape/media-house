"""The retailer's own price design is cut out of its brochure page, whatever it looks like."""

import numpy as np
from PIL import Image, ImageDraw

from media_house.modules.brochure_show.domain.model import Box
from media_house.modules.brochure_show.infrastructure.pdfium_reader import price_plate

PAGE = (1000, 1400)
#: Digits 200 px wide, 60 px tall at (400, 700).
DIGITS = Box(400 / 1000, 700 / 1400, 200 / 1000, 60 / 1400)


def _page(background: tuple[int, int, int]) -> Image.Image:
    return Image.new("RGB", PAGE, background)


def _digits(page: Image.Image, ink: tuple[int, int, int]) -> None:
    ImageDraw.Draw(page).rectangle((410, 705, 590, 755), fill=ink)


def test_a_price_on_a_plain_page_is_cut_with_its_own_colours() -> None:
    page = _page((0, 70, 140))  # a blue page
    _digits(page, (255, 240, 0))  # yellow digits
    plate = price_plate(page, DIGITS)
    assert plate is not None
    pixels = np.asarray(plate)
    assert tuple(pixels[plate.height // 2, plate.width // 3, :3]) == (255, 240, 0)
    assert tuple(pixels[plate.height // 2, 8, :3]) == (0, 70, 140)  # the page's blue, not ours


def test_a_red_tag_is_cut_at_its_own_edge() -> None:
    page = _page((250, 250, 250))
    draw = ImageDraw.Draw(page)
    draw.rectangle((380, 690, 640, 770), fill=(200, 0, 20))  # the retailer's tag
    _digits(page, (255, 255, 255))
    plate = price_plate(page, DIGITS)
    assert plate is not None
    assert plate.width < 400  # not the white page around the tag
    assert tuple(np.asarray(plate)[plate.height // 2, 4, :3]) == (200, 0, 20)


def test_a_price_on_a_busy_picture_has_no_plate() -> None:
    rng = np.random.default_rng(1)
    page = Image.fromarray(rng.integers(0, 255, (PAGE[1], PAGE[0], 3), dtype=np.uint8))
    assert price_plate(page, DIGITS) is None
