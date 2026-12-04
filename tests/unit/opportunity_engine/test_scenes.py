"""Scene composer: plan choices + verified facts + spoken words -> scheduled scene parts.

Numbers only come from the facts table and are shown only when the speech says them in the
block of their own product; every part is anchored on its word; parts never overlap in their
lane; full-screen parts own the picture."""

from decimal import Decimal

from media_house.modules.opportunity_engine.domain.brief_tables import parse_brief_tables
from media_house.modules.opportunity_engine.domain.model import (
    Chosen,
    FactIn,
    Feasibility,
    Layer,
    Realisation,
    Speech,
    SpeechNumber,
    SpeechScene,
    SpeechWord,
)
from media_house.modules.opportunity_engine.domain.scenes import (
    ComposeInput,
    SceneComposer,
    SceneCue,
    date_label,
    de_number,
    schedule,
    spoken_days,
)


def _speech(text_by_scene: list[tuple[str, float, str]]) -> tuple[Speech, list[SpeechWord]]:
    words: list[SpeechWord] = []
    scenes: list[SpeechScene] = []
    for sid, start, text in text_by_scene:
        toks = text.split()
        for i, t in enumerate(toks):
            words.append(
                SpeechWord(f"w{len(words):04d}", t, start + i * 0.4, start + i * 0.4 + 0.35)
            )
        scenes.append(SpeechScene(sid, sid, start, start + len(toks) * 0.4 + 0.5))
    return Speech(words=tuple(words), scenes=tuple(scenes)), words


def _num(words: list[SpeechWord], token: str, value: str, unit: str, scene: str) -> SpeechNumber:
    w = next(x for x in words if x.text.strip(".,") == token)
    return SpeechNumber(
        f"n{w.id}", token, Decimal(value), unit, (w.id,), w.start, w.end, scene_id=scene
    )


FACTS = (
    FactIn("A Preis", Decimal("79.99"), "EUR", "Alpha One", "Preis"),
    FactIn("A Schuss", Decimal("187"), "", "Alpha One", "Schuss"),
    FactIn("A Effekthöhe", Decimal("40"), "m", "Alpha One", "Effekthöhe"),
    FactIn("B Preis", Decimal("89.99"), "EUR", "Beta Two", "Preis"),
    FactIn("B Schuss", Decimal("180"), "", "Beta Two", "Schuss"),
    FactIn("B Effekthöhe", Decimal("50"), "m", "Beta Two", "Effekthöhe"),
)


def _compose() -> tuple[SceneCue, ...]:
    speech, words = _speech(
        [
            ("S1", 0.0, "Batterie eins: Alpha One. 79,99 Euro. 187 Schuss und rund 40 Meter hoch."),
            ("S2", 20.0, "Batterie zwei: Beta Two. 89,99 Euro. 180 Schuss und 50 Meter hoch."),
        ]
    )
    nums = (
        _num(words, "79,99", "79.99", "EUR", "S1"),
        _num(words, "187", "187", "shots", "S1"),
        _num(words, "40", "40", "m", "S1"),
        _num(words, "89,99", "89.99", "EUR", "S2"),
        _num(words, "180", "180", "shots", "S2"),
        _num(words, "50", "50", "s", "S2"),  # wrong unit: never shown as the height
    )
    speech = Speech(words=speech.words, scenes=speech.scenes, numbers=nums)
    return SceneComposer(
        ComposeInput(
            speech=speech, facts=FACTS, chosen=(), pictures=frozenset({"Alpha One", "Beta Two"})
        )
    ).compose()


def test_each_product_block_gets_rank_packshot_basket_and_its_facts() -> None:
    cues = _compose()
    names = [(c.scene_id, c.component) for c in cues]
    assert ("S1", "rank") in names and ("S2", "rank") in names
    assert ("S1", "packshot") in names and ("S1", "cart") in names
    rank = next(c for c in cues if c.component == "rank" and c.scene_id == "S2")
    assert rank.spec["index"] == 2 and rank.spec["total"] == 2 and rank.spec["name"] == "Beta Two"
    cart = next(c for c in cues if c.component == "cart" and c.scene_id == "S2")
    assert cart.spec["from"] == 79.99 and cart.spec["to"] == 169.98


def test_a_number_with_the_wrong_unit_is_not_shown() -> None:
    cues = _compose()
    heights = [c for c in cues if c.scene_id == "S2" and c.spec.get("title") == "Effekthöhe"]
    assert heights == []


def test_comparisons_take_every_product_from_the_facts() -> None:
    stat = next(c for c in _compose() if c.component == "stat" and c.scene_id == "S1")
    rows = stat.spec["compare"]
    assert isinstance(rows, list) and len(rows) == 2
    assert {"label": "Alpha One", "value": 187, "current": True} in rows


def test_parts_never_overlap_in_their_lane_and_full_scenes_own_the_picture() -> None:
    cues = _compose()
    for a in cues:
        for b in cues:
            if a is b:
                continue
            same = a.lane == b.lane or "full" in (a.stage, b.stage)
            if same:
                assert a.end <= b.at or b.end <= a.at, (a.component, b.component)


def test_schedule_trims_a_seen_part_and_drops_duplicates() -> None:
    a = SceneCue("stat", 0.0, 4.0, {"label": "X", "value": 1}, 0.9, "")
    b = SceneCue("bars", 2.5, 3.0, {"title": "Y"}, 0.8, "")
    twin = SceneCue("stat", 3.0, 4.0, {"label": "X", "value": 1}, 0.7, "")
    out = schedule([a, b, twin])
    assert [c.component for c in out] == ["stat", "bars"]
    assert out[0].end <= out[1].at


def test_dates_are_named_by_the_word_closest_before_them() -> None:
    assert date_label("Bestellen kannst du vom") == "Bestellstart"
    assert date_label("Bestellen kannst du vom 9. bis zum") == "Bestellschluss"
    assert date_label("Geliefert wird zwischen dem") == "Lieferung"
    assert date_label("bei der Lieferung. Du hast bis zum") == "Nur bis"


def test_german_number_text() -> None:
    assert de_number(Decimal("1183")) == "1.183"
    assert de_number(Decimal("6.3")) == "6,3"
    assert de_number(Decimal("2474.75"), 2) == "2.474,75"


def test_brief_tables_read_types_winners_and_titles() -> None:
    script = (
        "## S01 · Cold Open\n\nAbsicht: Titeltext ab Frame 1: „ONLINE BESTELLEN“. Chip: „X“\n\n"
        "| Batterie | Effektmenge pro Schuss | Typ |\n| --- | --- | --- |\n"
        "| Alpha One | 6,3 g | Teppich |\n\n"
        "Kategorie-Sieger (nur von den fünf): Dichte Beta Two · Preis Alpha One\n"
    )
    t = parse_brief_tables(script, {"Alpha One", "Beta Two"})
    assert t.labels == {"Alpha One": {"Typ": "Teppich"}}
    assert t.winners == (("Dichte", "Beta Two"), ("Preis", "Alpha One"))
    assert t.titles == (("S01", "ONLINE BESTELLEN"),)


def test_a_plan_choice_without_data_draws_nothing() -> None:
    speech, words = _speech([("S9", 0.0, "Das ist ein ganz normaler Satz ohne Daten.")])
    real = Realisation("graphic", "dat_waterfall_bridge", Layer.EVENT, Feasibility.BUILD)
    chosen = (Chosen("o1", real, 0.0, 3.0, words[0].id, "S9", "sweep", 0.7),)
    cues = SceneComposer(ComposeInput(speech=speech, facts=FACTS, chosen=chosen)).compose()
    assert cues == ()


def test_bare_days_borrow_the_month_of_the_next_date() -> None:
    speech, words = _speech([("S4", 0.0, "Bestellen kannst du vom 9. bis zum 22. November.")])
    nov = next(w for w in words if w.text == "22.")
    n = SpeechNumber("n1", "22. November", Decimal("22.11"), "date", (nov.id,), nov.start, nov.end)
    speech = Speech(words=speech.words, scenes=speech.scenes, numbers=(n,))
    cmp = SceneComposer(ComposeInput(speech=speech, facts=FACTS, chosen=()))
    days = [(d, m) for d, m, _ in spoken_days(cmp, speech.scenes[0])]
    assert days == [(9, 11), (22, 11)]


def test_parts_follow_the_unit_of_a_column_not_its_name() -> None:
    facts = (
        FactIn("A Kaliber", Decimal("15"), "mm", "Alpha One", "Kaliber"),
        FactIn("B Kaliber", Decimal("20"), "mm", "Beta Two", "Kaliber"),
        FactIn("A Laufzeit", Decimal("80"), "s", "Alpha One", "Laufzeit"),
        FactIn("B Laufzeit", Decimal("40"), "s", "Beta Two", "Laufzeit"),
    )
    speech, words = _speech(
        [("S1", 0.0, "Batterie eins: Alpha One. Kaliber 15 mm und 80 Sekunden.")]
    )
    nums = (_num(words, "15", "15", "mm", "S1"), _num(words, "80", "80", "s", "S1"))
    speech = Speech(words=speech.words, scenes=speech.scenes, numbers=nums)
    composer = SceneComposer(ComposeInput(speech=speech, facts=facts, chosen=()))
    composer.compose()
    parts = {c.component: c.spec for c in composer.cues}  # before scheduling thins them
    bars = parts["bars"]
    assert bars["title"] == "Kaliber" and bars["unit"] == "mm"
    assert parts["stopwatch"] == {"seconds": 80, "label": "Laufzeit"}


def test_text_cards_of_the_directions_become_titles_and_a_forbidden_word_does_not() -> None:
    from media_house.modules.opportunity_engine.domain.brief_tables import parse_brief_tables

    script = (
        "## S03 · Einstieg\n\nAbsicht: Textkarte „PREISE: NOCH NICHT BEKANNT“. "
        "Karte nicht „Verbot“ nennen.\n"
    )
    assert parse_brief_tables(script, set()).titles == (("S03", "PREISE: NOCH NICHT BEKANNT"),)


def test_a_cart_walk_without_numbering_gets_no_rank_cards() -> None:
    speech, words = _speech(
        [
            ("S1", 0.0, "Dann die Alpha One. 79,99 Euro. 187 Schuss und rund 40 Meter hoch."),
            ("S2", 20.0, "Und die Beta Two. 89,99 Euro. 180 Schuss und 50 Meter hoch."),
        ]
    )
    nums = (
        _num(words, "79,99", "79.99", "EUR", "S1"),
        _num(words, "89,99", "89.99", "EUR", "S2"),
    )
    speech = Speech(words=speech.words, scenes=speech.scenes, numbers=nums)
    cues = SceneComposer(
        ComposeInput(speech=speech, facts=FACTS, chosen=(), pictures=frozenset({"Alpha One"}))
    ).compose()
    assert not any(c.component == "rank" for c in cues)


def test_a_running_basket_that_misses_most_prices_is_not_shown() -> None:
    speech, words = _speech(
        [("S1", 0.0, "Batterie eins: Alpha One. 79,99 Euro. 187 Schuss und rund 40 Meter hoch.")]
    )
    nums = (_num(words, "79,99", "79.99", "EUR", "S1"),)
    speech = Speech(words=speech.words, scenes=speech.scenes, numbers=nums)
    cues = SceneComposer(
        ComposeInput(speech=speech, facts=FACTS, chosen=(), pictures=frozenset({"Alpha One"}))
    ).compose()
    # 79,99 of 169,98 in the table: "Warenkorb 79,99 €" would be a wrong total
    assert not any(c.component == "cart" for c in cues)


CART = (
    FactIn("As Preis", Decimal("4.50"), "EUR", "Asoka", "Preis"),
    FactIn("Cb Preis", Decimal("4.50"), "EUR", "Crackling Beam", "Preis"),
    FactIn("Sm Preis", Decimal("9.95"), "EUR", "Smaragd", "Preis"),
    FactIn("Sm Menge", Decimal("2"), "", "Smaragd", "Menge"),
    FactIn("Ma Preis", Decimal("22.95"), "EUR", "Marina", "Preis"),
)


def _cart_walk() -> tuple[SceneCue, ...]:
    speech, words = _speech(
        [
            (
                "S1",
                0.0,
                "Dann Asoka, schöne Sterne. Die Crackling-Deems sind drei Kubis und die kosten "
                "4,50 Euro. Die Smaragd kommt zweimal mit, 9,95 Euro pro Stück. Marina 2295.",
            )
        ]
    )
    nums = (
        _num(words, "4,50", "4.50", "EUR", "S1"),
        _num(words, "zweimal", "2", "", "S1"),
        _num(words, "9,95", "9.95", "EUR", "S1"),
        _num(words, "2295", "2295", "", "S1"),
    )
    speech = Speech(words=speech.words, scenes=speech.scenes, numbers=nums)
    pictures = frozenset({"Asoka", "Crackling Beam", "Smaragd", "Marina"})
    return SceneComposer(
        ComposeInput(speech=speech, facts=CART, chosen=(), pictures=pictures)
    ).compose()


def test_cart_walk_prices_each_product_it_names() -> None:
    cards = {
        c.products[0]: c.spec["price"]
        for c in _cart_walk()
        if c.component == "packshot" and "price" in c.spec
    }
    # the 4,50 after "Crackling-Deems" is the Crackling Beam's, never the Asoka's
    assert cards == {"Crackling Beam": "4,50 €", "Smaragd": "9,95 €", "Marina": "22,95 €"}


def test_count_without_comparison_draws_no_chart() -> None:
    assert not [c for c in _cart_walk() if c.component == "stat" and "compare" in c.spec]


def test_a_price_said_for_a_list_counts_for_every_listed_product() -> None:
    facts = (
        FactIn("Al Preis", Decimal("4.50"), "EUR", "Alpha", "Preis"),
        FactIn("Ae Preis", Decimal("4.50"), "EUR", "Aeon", "Preis"),
        FactIn("As Preis", Decimal("4.50"), "EUR", "Asoka", "Preis"),
    )
    speech, words = _speech([("S1", 0.0, "Alpha, Aeon und Asoka. Die kosten je 4,50 Euro.")])
    nums = (_num(words, "4,50", "4.50", "EUR", "S1"),)
    speech = Speech(words=speech.words, scenes=speech.scenes, numbers=nums)
    composer = SceneComposer(
        ComposeInput(speech=speech, facts=facts, chosen=(), pictures=frozenset({"Asoka"}))
    )
    cues = composer.compose()
    # one card (the product named last), the others share the price in the basket
    assert [c.products for c in cues if c.component == "packshot"] == [("Asoka",)]
    assert sum("shares the price" in n for n in composer.notes) == 2


def test_same_price_and_rounded_price_are_understood() -> None:
    facts = (
        FactIn("Hb Preis", Decimal("5.95"), "EUR", "Honey Badger", "Preis"),
        FactIn("Bb Preis", Decimal("5.95"), "EUR", "Blauer Berber", "Preis"),
        FactIn("Sb Preis", Decimal("74.95"), "EUR", "Superböller", "Preis"),
    )
    speech, words = _speech(
        [
            (
                "S1",
                0.0,
                "Honey Badger für 5,95 Euro. Blauer Berber für den exakt selben Preis. "
                "Superböller, um die 75 Euro.",
            )
        ]
    )
    nums = (_num(words, "5,95", "5.95", "EUR", "S1"), _num(words, "75", "75", "EUR", "S1"))
    speech = Speech(words=speech.words, scenes=speech.scenes, numbers=nums)
    composer = SceneComposer(
        ComposeInput(speech=speech, facts=facts, chosen=(), pictures=frozenset({"Superböller"}))
    )
    cards = {c.products[0]: c.spec["price"] for c in composer.compose() if c.component == "packshot"}
    assert cards == {"Superböller": "74,95 €"}  # the rounded figure shows the table's price
    assert any("Blauer Berber: shares the price" in n for n in composer.notes)


def _order(text: str, nums: tuple[tuple[str, str, str], ...], facts: tuple[FactIn, ...]) -> SceneComposer:
    speech, words = _speech([("S1", 0.0, text)])
    numbers = tuple(_num(words, tok, val, unit, "S1") for tok, val, unit in nums)
    speech = Speech(words=speech.words, scenes=speech.scenes, numbers=numbers)
    pictures = frozenset(f.entity for f in facts if f.entity)
    return SceneComposer(ComposeInput(speech=speech, facts=facts, chosen=(), pictures=pictures))


ORDER = (
    FactIn("A Preis", Decimal("10.00"), "EUR", "Alpha", "Preis"),
    FactIn("B Preis", Decimal("74.95"), "EUR", "Bomber", "Preis"),
    FactIn("Zwischensumme", Decimal("512.65"), "EUR", "", "Zwischensumme vor Rabattcode"),
)


def test_a_total_the_brief_states_gets_its_card_when_said_rounded() -> None:
    cues = _order(
        "Wir kommen bei einer Zwischensumme von 512 Euro ungefähr raus.",
        (("512", "512", "EUR"),),
        ORDER,
    ).compose()
    stat = [c for c in cues if c.component == "stat"]
    assert stat and stat[0].spec["value"] == "512,65"


def test_the_running_basket_never_contradicts_the_stated_total() -> None:
    composer = _order(
        "Alpha für 10,00 Euro. Das war die erste Batterie und jetzt wird es richtig laut "
        "hier. Um die 75 Euro, ein Schinken. Bomber von Funke.",
        (("10,00", "10.00", "EUR"), ("75", "75", "EUR")),
        ORDER,
    )
    cues = composer.compose()
    # the price before the name counts (rounded), but 84,95 is no total the brief states
    assert {c.products[0] for c in cues if c.component == "packshot"} == {"Alpha", "Bomber"}
    assert not [c for c in cues if c.component == "cart"]
    assert any("running basket dropped" in n for n in composer.notes)


def test_a_price_card_leaves_before_the_next_product_shows() -> None:
    cues = _order(
        "Alpha für 10,00 Euro. Bomber kostet 74,95 Euro.",
        (("10,00", "10.00", "EUR"), ("74,95", "74.95", "EUR")),
        ORDER,
    ).compose()
    alpha = next(c for c in cues if c.component == "packshot" and c.products == ("Alpha",))
    bomber_named = 4 * 0.4  # "Bomber" is the 5th word
    assert alpha.at + alpha.duration <= bomber_named + 1.2 + 1e-6


def _spoken(text: str, numbers: list[tuple[str, str, str]]) -> tuple[SceneCue, ...]:
    speech, words = _speech([("S1", 0.0, text)])
    nums = tuple(_num(words, tok, value, unit, "S1") for tok, value, unit in numbers)
    speech = Speech(words=speech.words, scenes=speech.scenes, numbers=nums)
    return SceneComposer(ComposeInput(speech=speech, facts=(), chosen=())).compose()


def test_a_form_that_is_not_needed_is_crossed_out_in_the_speakers_words() -> None:
    cues = _spoken("Du brauchst dafür nicht mal einen Schein.", [])
    cross = next(c for c in cues if c.component == "doc_cross")
    assert cross.spec["title"] == "Schein" and cross.spec["banner"] == "nicht mal einen Schein"


def test_measures_named_in_one_sentence_become_a_facts_board_beat_per_number() -> None:
    cues = _spoken(
        "Jedes der vier 30 Millimeter Rohre enthält satte 25 Gramm NEM.",
        [("vier", "4", ""), ("30", "30", "mm"), ("25", "25", "g")],
    )
    board = next(c for c in cues if c.component == "facts_board")
    items = board.spec["items"]
    assert isinstance(items, list) and len(items) == 3
    assert [i["big"] for i in items] == ["4", "30 mm", "25 g"]  # printed, not as said
    assert len(board.spec["beats_at"]) == 3  # type: ignore[arg-type]


def test_each_measure_prints_its_unit_once_and_names_what_it_is() -> None:
    # "20 millimeter mm", a shot count labelled "millimeter": the unit is in the number, the noun
    # is the speaker's own word for THIS measure, never a neighbour's unit word
    cues = _spoken(
        "Wir haben 25 mm Kaliber, 20 Sekunden Brenndauer und 13 Schuss.",
        [("25", "25", "mm"), ("20", "20", "s"), ("13", "13", "shots")],
    )
    items = next(c for c in cues if c.component == "facts_board").spec["items"]
    assert items == [
        {"big": "25 mm", "small": "Kaliber"},
        {"big": "20 s", "small": "Brenndauer"},
        {"big": "13", "small": "Schuss"},
    ]


def test_a_measure_without_a_noun_gets_the_noun_of_its_unit() -> None:
    cues = _spoken(
        "Beide 25 mm, 20 Sekunden und 13 Schuss.",
        [("25", "25", "mm"), ("20", "20", "s"), ("13", "13", "shots")],
    )
    items = next(c for c in cues if c.component == "facts_board").spec["items"]
    assert [i["small"] for i in items] == ["Kaliber", "Brenndauer", "Schuss"]  # type: ignore[index]


def test_a_take_that_opens_on_a_superlative_claim_slams_the_product_and_the_claim_lines() -> None:
    speech, _ = _speech(
        [("S1", 0.0, "Das hier ist der lauteste Single-Shot in Deutschland. Der Gaohammer ist da.")]
    )
    facts = (FactIn("Preis", Decimal("16"), "EUR", "Gaohammer", "Preis"),)
    cues = SceneComposer(
        ComposeInput(speech=speech, facts=facts, chosen=(), pictures=frozenset({"Gaohammer"}))
    ).compose()
    claim = next(c for c in cues if c.component == "hero_lines")
    assert claim.spec["lines"] == ["DER LAUTESTE", "SINGLE-SHOT", "IN DEUTSCHLAND"]
    assert claim.products == ("Gaohammer",)


def test_a_claim_in_a_long_sentence_stops_before_the_next_clause() -> None:
    speech, _ = _speech(
        [("S1", 0.0, "Das hier ist der lauteste Single-Shot in Deutschland und das Besondere ist der Preis. Der Gaohammer ist da.")]
    )
    facts = (FactIn("Preis", Decimal("16"), "EUR", "Gaohammer", "Preis"),)
    cues = SceneComposer(
        ComposeInput(speech=speech, facts=facts, chosen=(), pictures=frozenset({"Gaohammer"}))
    ).compose()
    lines = next(c for c in cues if c.component == "hero_lines").spec["lines"]
    assert lines == ["DER LAUTESTE", "SINGLE-SHOT", "IN DEUTSCHLAND"]


def test_the_category_and_the_day_get_a_stamp_and_a_calendar() -> None:
    cues = _spoken("Ein F2-Feuerwerksartikel und darf an Silvester gezündet werden.", [])
    stamp = next(c for c in cues if c.component == "stamp")
    assert stamp.spec["text"] == "Kategorie F2"
    day = next(c for c in cues if c.component == "date_chip")
    assert day.spec["date"] == "31.12."











def test_the_price_of_a_takes_one_product_gets_its_card_when_it_is_said() -> None:
    speech, words = _speech(
        [
            ("S1", 0.0, "Der Schallerzeuger von Pyrounion gehört zur Klasse P1."),
            ("S2", 20.0, "Preislich liegt er bei etwa 1,65 Euro pro Stück."),
        ]
    )
    nums = (_num(words, "1,65", "1.65", "EUR", "S2"),)
    speech = Speech(words=speech.words, scenes=speech.scenes, numbers=nums)
    facts = (FactIn("Preis", Decimal("1.65"), "EUR", "Pyrounion", "Preis"),)
    cues = SceneComposer(
        ComposeInput(speech=speech, facts=facts, chosen=(), pictures=frozenset({"Pyrounion"}))
    ).compose()
    card = next(c for c in cues if c.component == "packshot" and c.spec.get("price"))
    assert card.products == ("Pyrounion",)
    assert card.at > 20.0  # when the price is said, not where the name was


_KACHELN = frozenset({"kachela", "kachelb", "kachelc", "kacheld"})


def _classes(extra: list[tuple[str, float, str]] | None = None) -> list[SceneCue]:
    speech, _ = _speech(
        [
            ("S0", 0.0, "Es gibt ganze vier Feuerwerkskategorien."),
            ("S1", 4.0, "F1, Kleinstfeuerwerk."),
            ("S2", 7.0, "Bereits ab 12 Jahren erhältlich und ganzjährig erlaubt."),
            ("S3", 16.0, "F2 ist das klassische Silvesterfeuerwerk."),
            ("S4", 20.0, "Es ist ab 18 Jahren und zwischen dem 29., 12. und 31.12. erhältlich."),
            ("S5", 34.0, "F3, das Mittelfeuerwerk."),
            ("S6", 37.0, "Hierbei brauchst du bereits eine behördliche Erlaubnis und Fachkunde."),
            ("S7", 44.0, "F4, Großfeuerwerk für professionelle Pyrotechniker."),
            *(extra or []),
        ]
    )
    return SceneComposer(ComposeInput(speech=speech, facts=(), chosen=(), pictures=_KACHELN)).compose()


def test_classes_named_in_a_row_get_a_mosaic_that_moves_its_focus_with_the_speaker() -> None:
    cues = _classes()
    mosaic = [c for c in cues if c.component == "class_mosaic"]
    assert [c.spec["focus"] for c in mosaic] == [-2, 0, 1, 2, 3]
    assert mosaic[0].spec["ribbon"] == "4 Kategorien"
    tiles = mosaic[1].spec["tiles"]
    assert [x["title"] for x in tiles] == [  # type: ignore[union-attr]
        "Kleinstfeuerwerk", "Silvesterfeuerwerk", "Mittelfeuerwerk", "Großfeuerwerk",
    ]  # fmt: skip
    assert [x["pic"] for x in tiles] == [0, 1, 2, 3]  # type: ignore[union-attr]
    assert mosaic[1].spec["chips"] == ["ab 12 Jahren", "ganzjährig"]
    assert mosaic[2].spec["chips"][0] == "ab 18 Jahren"  # type: ignore[index]
    assert mosaic[3].spec["chips"] == ["behördliche Erlaubnis", "Fachkunde"]
    assert all(c.products == ("kachela", "kachelb", "kachelc", "kacheld") for c in mosaic)
    assert not any(c.component == "stamp" for c in cues)  # the mosaic replaces a stamp per class


def test_without_the_class_articles_there_is_no_mosaic() -> None:
    speech, _ = _speech([("S1", 0.0, "F1, Kleinstfeuerwerk."), ("S2", 6.0, "F2 ist das Silvesterfeuerwerk.")])
    cues = SceneComposer(ComposeInput(speech=speech, facts=(), chosen=())).compose()
    assert not any(c.component == "class_mosaic" for c in cues)


def test_the_closing_question_about_the_classes_offers_their_articles_as_the_choices() -> None:
    cues = _classes([("S8", 52.0, "Welche dieser Kategorien habt ihr schon alle gezündet?")])
    vote = next(c for c in cues if c.component == "cta_vote")
    assert [i["name"] for i in vote.spec["items"]] == ["F1", "F2", "F3", "F4"]  # type: ignore[union-attr]
    assert vote.spec["lines"][-1].endswith("?")  # type: ignore[index]
    assert not any(c.component == "category_ladder" for c in cues)


def test_a_stronger_cue_that_starts_later_shortens_an_earlier_one_instead_of_dropping_it() -> None:
    early = SceneCue("class_mosaic", 10.0, 9.0, {"focus": 3}, 0.88, "F4 head")
    late = SceneCue("cta_vote", 16.0, 4.2, {"lines": ["x"]}, 0.9, "closing")
    kept = schedule([early, late])
    assert [c.at for c in kept] == [10.0, 16.0]
    assert kept[0].duration < 6.0 and kept[0].end <= 16.0
