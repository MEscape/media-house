"""Showcase decisions: hero vs side vs logo, plate choice, repeats and busy frames."""

from fractions import Fraction as F  # noqa: N817

from media_house.modules.motion_graphics_engine.domain.showcase import (
    _RAPID_HOLD,
    Busy,
    Sighting,
    plan_showcases,
)


def _plan(sightings: list[Sighting], busy: list[Busy] = (), fire: bool = True):  # type: ignore[assignment,no-untyped-def]
    return plan_showcases(sightings, busy, duration=F(300), fire_plate=fire)


def test_an_introduced_product_gets_a_full_screen_card_on_the_fireworks_plate() -> None:
    shows, _ = _plan([Sighting("Plasma Pulse", F(10), "img", intro=True)])
    assert shows[0].mode == "hero" and shows[0].plate == "fire"


def test_plates_alternate_and_comparisons_get_the_calm_grid() -> None:
    shows, _ = _plan([
        Sighting("A", F(10), "a", intro=True), Sighting("B", F(30), "b", intro=True),
        Sighting("C", F(60), "c", past=True),
    ])  # fmt: skip
    assert [s.plate for s in shows] == ["fire", "grid", "fire"]  # past wants grid, last was grid
    shows, _ = _plan([Sighting("C", F(60), "c", past=True)])
    assert shows[0].plate == "grid"


def test_no_fire_plate_means_grid() -> None:
    shows, _ = _plan([Sighting("A", F(10), "a", intro=True)], fire=False)
    assert shows[0].plate == "grid"


def test_a_re_mention_soon_after_is_skipped_and_later_is_a_side_sticker() -> None:
    shows, skipped = _plan([
        Sighting("A", F(10), "a", intro=True), Sighting("A", F(20), "a"),
        Sighting("A", F(80), "a"),
    ])  # fmt: skip
    assert [s.mode for s in shows] == ["hero", "side"]
    assert "ago" in skipped[0].reason
    assert not shows[1].blur


def test_a_busy_frame_turns_a_hero_into_a_blurred_centre_sticker() -> None:
    busy = [Busy(F(25, 2), F(15))]  # a graphic right after: no room for 2.7 s of full screen
    shows, _ = _plan([Sighting("A", F(10), "a", intro=True)], busy)
    assert shows[0].mode == "side" and shows[0].blur


def test_logos_are_small_bugs_and_never_over_full_screen_cards() -> None:
    shows, skipped = _plan(
        [Sighting("ALDI", F(10), "logo", logo=True), Sighting("ALDI", F(200), "logo", logo=True)],
        [Busy(F(199), F(204), full_frame=True)],
    )
    assert [s.mode for s in shows] == ["logo"]
    assert "full-screen" in skipped[0].reason


def test_full_screen_cards_keep_their_distance() -> None:
    shows, _ = _plan([Sighting("A", F(10), "a", intro=True), Sighting("B", F(16), "b", intro=True)])
    assert [s.mode for s in shows] == ["hero", "side"]


def test_rapid_fire_makes_every_named_article_a_short_full_screen_card() -> None:
    from fractions import Fraction

    from media_house.modules.motion_graphics_engine.domain.showcase import Sighting, plan_showcases

    seen = [
        Sighting("Aeon", Fraction(2), "img-a"),
        Sighting("Asoka", Fraction(5, 2) + Fraction(1, 2), "img-b"),  # named 1 s later
        Sighting("Alpha", Fraction(5), "img-c"),
        Sighting("Aeon", Fraction(8), "img-a"),  # again within 8 s: not twice
    ]
    shows, skipped = plan_showcases(seen, [], duration=Fraction(40), fire_plate=False, rapid=True)
    assert [s.entity for s in shows] == ["Aeon", "Asoka", "Alpha"]
    assert all(s.mode == "hero" and s.duration <= _RAPID_HOLD for s in shows)
    assert all(s.plate == "grid" for s in shows)  # a Short always sits on the black grid
    assert shows[0].duration == Fraction(1)  # cut out as the next article's card comes
    assert [s.entity for s in skipped] == ["Aeon"]


def test_rapid_fire_keeps_the_last_article_up_until_the_video_ends() -> None:
    from fractions import Fraction

    from media_house.modules.motion_graphics_engine.domain.showcase import Sighting, plan_showcases

    seen = [Sighting("Aeon", Fraction(10), "img-a"), Sighting("Knight", Fraction(54), "img-k")]
    shows, _ = plan_showcases(seen, [], duration=Fraction(56), fire_plate=False, rapid=True)
    assert shows[0].duration <= _RAPID_HOLD  # a middle article never outstays the hold
    assert shows[1].duration == Fraction(2)  # the last one stays for the line about it
    far = [Sighting("Knight", Fraction(30), "img-k")]
    (only,), _ = plan_showcases(far, [], duration=Fraction(56), fire_plate=False, rapid=True)
    assert only.duration == _RAPID_HOLD  # not for half a minute
