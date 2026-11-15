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
            words.append(SpeechWord(f"w{len(words):04d}", t, start + i * 0.4, start + i * 0.4 + 0.35))
        scenes.append(SpeechScene(sid, sid, start, start + len(toks) * 0.4 + 0.5))
    return Speech(words=tuple(words), scenes=tuple(scenes)), words


def _num(words: list[SpeechWord], token: str, value: str, unit: str, scene: str) -> SpeechNumber:
    w = next(x for x in words if x.text.strip(".,") == token)
    return SpeechNumber(f"n{w.id}", token, Decimal(value), unit, (w.id,), w.start, w.end, scene_id=scene)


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
    speech, words = _speech([("S1", 0.0, "Batterie eins: Alpha One. Kaliber 15 mm und 80 Sekunden.")])
    nums = (_num(words, "15", "15", "mm", "S1"), _num(words, "80", "80", "s", "S1"))
    speech = Speech(words=speech.words, scenes=speech.scenes, numbers=nums)
    composer = SceneComposer(ComposeInput(speech=speech, facts=facts, chosen=()))
    composer.compose()
    parts = {c.component: c.spec for c in composer.cues}  # before scheduling thins them
    bars = parts["bars"]
    assert bars["title"] == "Kaliber" and bars["unit"] == "mm"
    assert parts["stopwatch"] == {"seconds": 80, "label": "Laufzeit"}
