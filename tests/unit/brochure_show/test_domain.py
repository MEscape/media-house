"""Brochure show domain: page reading, speech mapping, stage plan, motion (synthetic pages)."""

from media_house.modules.brochure_show.domain.assign import FORBIDDEN, assign
from media_house.modules.brochure_show.domain.layout import read_page
from media_house.modules.brochure_show.domain.look import Look
from media_house.modules.brochure_show.domain.mentions import Word, find_mentions
from media_house.modules.brochure_show.domain.model import (
    Box,
    Brochure,
    ImageBlock,
    PagePrimitives,
    TextRun,
    hamming,
)
from media_house.modules.brochure_show.domain.motion import frame_state
from media_house.modules.brochure_show.domain.names import number_word, squash
from media_house.modules.brochure_show.domain.stage import (
    Mode,
    StageRules,
    TimedMention,
    plan_stage,
    sheets_of,
)


def _body(y: float) -> TextRun:
    return TextRun("Batteriefeuerwerk mit goldenen Effekten", Box(0.05, y, 0.3, 0.007))


def _page(index: int, label: str) -> PagePrimitives:
    """Two products: a left column (name, picture, split price) and a right one whose name
    sits top right while its price sits bottom right; plus a page-sized background."""
    runs = (
        TextRun("Sky\x02", Box(0.06, 0.05, 0.08, 0.012)),
        TextRun("Rocket", Box(0.06, 0.066, 0.1, 0.012)),
        TextRun("(3)", Box(0.165, 0.067, 0.012, 0.006)),
        _body(0.085),
        _body(0.095),
        TextRun("36 Schuss", Box(0.06, 0.40, 0.12, 0.013)),
        TextRun("19", Box(0.06, 0.43, 0.08, 0.033)),
        TextRun(",", Box(0.142, 0.454, 0.02, 0.014)),
        TextRun("99", Box(0.15, 0.431, 0.044, 0.016)),
        TextRun("Thunder King 12", Box(0.6, 0.05, 0.21, 0.015)),
        TextRun("(3)", Box(0.815, 0.051, 0.012, 0.006)),
        _body(0.07),
        TextRun("ca. 45 g NEM", Box(0.6, 0.08, 0.1, 0.008)),
        TextRun("(4)", Box(0.705, 0.081, 0.012, 0.006)),
        TextRun("3,99", Box(0.62, 0.60, 0.12, 0.033)),
        TextRun(label, Box(0.95, 0.975, 0.02, 0.009)),
    )
    images = (
        ImageBlock(0, Box(0.0, 0.0, 1.0, 1.0), 1000, 1700, False),
        ImageBlock(1, Box(0.05, 0.13, 0.35, 0.25), 300, 300, True),
        ImageBlock(2, Box(0.55, 0.3, 0.4, 0.4), 300, 400, True),
        ImageBlock(3, Box(0.25, 0.42, 0.1, 0.05), 90, 90, False),  # effect thumbnail
    )
    return PagePrimitives(index, 448.0, 850.0, runs, images)


def _brochure() -> Brochure:
    pages = (read_page(_page(0, "12"), prefix="t-"), read_page(_page(1, "13"), prefix="t-"))
    return Brochure("t", "Test", pages)


def test_a_page_yields_its_products_with_prices_and_pictures() -> None:
    page = read_page(_page(0, "12"))
    by_name = {i.name: i for i in page.items}
    assert set(by_name) == {"SkyRocket", "Thunder King 12"}  # soft hyphen joined, NEM line no name
    sky, king = by_name["SkyRocket"], by_name["Thunder King 12"]
    assert sky.price is not None and sky.price.cents == 1999
    assert king.price is not None and king.price.cents == 399
    assert sky.picture_index == 1 and king.picture_index == 2  # never the background
    assert sky.pack == "36 Schuss"
    assert page.label == "12"
    assert sky.focus.covered_by(Box(0, 0, 1, 1)) == 1.0


def test_assignment_never_forces_a_forbidden_pair() -> None:
    cost = [[0.1, FORBIDDEN], [0.2, 0.3]]
    assert assign(cost, leave=1.0) == {0: 0, 1: 1}
    assert assign([[FORBIDDEN]], leave=1.0) == {}


def test_spoken_numbers_and_squashed_names() -> None:
    assert number_word("neunundneunzig") == 99
    assert number_word("zwölf") == 12
    assert squash("Thunder King 12") == "thunderking12"
    assert hamming("ff00", "ff01") == 1


def test_speech_maps_to_products_and_pages() -> None:
    b = _brochure()
    words = [
        Word("Seite", 1.0, 1.3), Word("dreizehn", 1.3, 1.8),
        Word("Thunder", 3.0, 3.3), Word("King", 3.3, 3.5), Word("zwölf", 3.5, 3.9),
        Word("für", 4.0, 4.1), Word("3,99", 4.1, 4.6),
        Word("das", 8.0, 8.1), Word("ist", 8.1, 8.2), Word("wunderbar", 8.2, 8.6),
    ]  # fmt: skip
    found = find_mentions(words, [b])
    assert found[0].item_id is None and found[0].page == 1  # "Seite 13"
    named = [m for m in found if m.item_id]
    assert [m.item_id for m in named] == ["t-p02-thunder-king-12"]  # on page 13, not 12
    assert "price" in named[0].evidence


def test_the_plan_holds_quick_mentions_together_and_focuses_long_ones() -> None:
    b = _brochure()
    sky, king = (i.item_id for i in b.pages[0].items)
    mentions = [
        TimedMention(2.0, 2.5, "t", 0, sky, 1.0),
        TimedMention(2.8, 3.2, "t", 0, king, 1.0),  # 0.8 s later: framed together
        TimedMention(20.0, 20.5, "t", 1, king, 1.0),
    ]
    plan = plan_stage(mentions, [b], 40.0, StageRules())
    modes = [s.mode for s in plan.shots]
    assert modes[0] is Mode.HOST
    together = next(s for s in plan.shots if s.mode is Mode.ITEM)
    assert set(together.item_ids) == {sky, king}
    assert any(f.item_id == king for f in plan.focuses)
    # the whole timeline is covered, shots in order, no overlap
    assert all(a.end <= b2.start + 1e-9 for a, b2 in zip(plan.shots, plan.shots[1:], strict=False))
    state = frame_state(plan, Look(), 25.0)
    assert state.focus is not None and 0.0 < state.focus.amount <= 1.0


def test_spreads_pair_even_and_odd_pages() -> None:
    sheets = sheets_of(_brochure())
    assert [s.pages for s in sheets] == [(0, 1)]
    assert abs(sheets[0].width - 2 * 448 / 850) < 1e-9


def test_long_talk_without_a_product_alternates_host_and_brochure() -> None:
    b = _brochure()
    plan = plan_stage([], [b], 60.0, StageRules())
    modes = [s.mode for s in plan.shots]
    assert Mode.HOST in modes and Mode.SHEET in modes
    assert (
        max(s.end - s.start for s in plan.shots) <= StageRules().talk_host + StageRules().min_hold
    )
    assert abs(plan.shots[-1].end - 60.0) < 1e-6


def test_a_short_keeps_the_brochure_one_size_without_the_host_layout() -> None:
    plan = plan_stage([], [_brochure()], 40.0, StageRules.short())
    assert plan.shots and all(s.mode is not Mode.HOST for s in plan.shots)
    assert {s.view for s in plan.shots} == {plan.shots[0].sheet.whole}
    assert Mode.HOST in {s.mode for s in plan_stage([], [_brochure()], 40.0, StageRules()).shots}


def test_a_long_hold_gives_way_to_the_host_layout_only_when_asked() -> None:
    from media_house.modules.brochure_show.domain.stage import Shot, _vary_long_talk

    sheet = sheets_of(_brochure())[0]
    held = Shot(0.0, 12.0, Mode.SHEET, sheet, sheet.whole)
    out = _vary_long_talk([held], StageRules(hold_max=3.2, talk_host=2.2, talk_sheet=2.2))
    assert out[0].mode is Mode.SHEET and out[1].mode is Mode.HOST
    assert _vary_long_talk([held], StageRules()) == [held]


def test_a_lone_quote_mark_is_not_part_of_a_name() -> None:
    from media_house.modules.brochure_show.domain.layout import _unquoted

    assert _unquoted("Color-Stars/ Einhornpups“") == "Color-Stars/ Einhornpups"
    assert _unquoted("„Super“ Batterie") == "„Super“ Batterie"


def test_a_capital_letter_mark_and_a_quote_across_runs_make_names() -> None:
    runs = (
        _body(0.5),
        _body(0.52),
        TextRun("Jugendfeuerwerk", Box(0.03, 0.89, 0.15, 0.012)),
        TextRun("„Little Monster“", Box(0.03, 0.906, 0.138, 0.011)),
        TextRun("K", Box(0.169, 0.906, 0.006, 0.005)),
        TextRun("4.99*", Box(0.19, 0.893, 0.12, 0.036)),
        TextRun("Feuerwerkssortiment", Box(0.64, 0.827, 0.18, 0.012)),
        TextRun("„Snap", Box(0.643, 0.842, 0.049, 0.011)),
        TextRun("&", Box(0.695, 0.842, 0.015, 0.011)),
        TextRun("Sparkle“", Box(0.713, 0.842, 0.07, 0.012)),
        TextRun("**", Box(0.785, 0.842, 0.01, 0.003)),
    )
    page = PagePrimitives(0, 448.0, 850.0, runs, ())
    assert [i.name for i in read_page(page).items] == ["Snap & Sparkle", "Little Monster"]


def test_an_assortment_shown_as_its_parts_takes_no_single_picture() -> None:
    runs = (
        _body(0.5),
        TextRun("Feuerwerkssortiment", Box(0.64, 0.827, 0.18, 0.012)),
        TextRun("„Sparkle“", Box(0.64, 0.842, 0.1, 0.012)),
        TextRun("**", Box(0.745, 0.842, 0.01, 0.003)),
    )
    parts = tuple(
        ImageBlock(k, Box(0.7, 0.3 + 0.12 * k, 0.25, 0.1), 300, 120, True, 0.9) for k in range(3)
    )
    page = PagePrimitives(0, 448.0, 850.0, runs, parts)
    assert read_page(page).items[0].picture is None
