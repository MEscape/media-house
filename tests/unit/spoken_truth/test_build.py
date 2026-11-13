# ruff: noqa: RUF001, E501
from media_house.modules.spoken_truth.application.build_spoken_truth import BuildSpokenTruth
from media_house.modules.spoken_truth.application.contracts import (
    BuildSpokenTruthCommand,
    DivergenceKind,
    WordIn,
    divergence_report,
    from_json,
    to_json,
)
from media_house.modules.spoken_truth.domain.model import SpokenTruth

SCRIPT = """# Script

## S01 · ca. 0:00–0:20 · Eins

SPRECHTEXT:
Batterie eins: Pure Impact. 79,99 Euro, die günstigste der fünf. 187 Schuss. {KALIBER_MM: „Das Kaliber liegt bei … Millimetern.“} Das Ergebnis ist ein dichter Effektteppich.

## S02 · ca. 0:20–0:40 · Zwei

SPRECHTEXT:
Batterie zwei: Dragon Fury. 89,99 Euro. Das Ganze läuft in nur 70 Sekunden ab.

## S03 · ca. 0:40–1:00 · Drei

[OPTIONAL]
SPRECHTEXT:
Ein Bonus, den niemand braucht.
[/OPTIONAL]

## Fakten

| Batterie | Preis | Schuss |
| --- | --- | --- |
| Pure Impact | 79,99 € | 187 |
| Dragon Fury | 89,99 € | 180 |
"""


def _words(
    text: str, start: float = 5.0, gap: float = 0.05, conf: float = 0.9
) -> tuple[WordIn, ...]:
    out: list[WordIn] = []
    t = start
    for w in text.split():
        out.append(WordIn(w, t, t + 0.3, conf))
        t += 0.3 + gap
    return tuple(out)


def _build(spoken: str, **kw: object) -> SpokenTruth:
    return BuildSpokenTruth().build(
        BuildSpokenTruthCommand("take", _words(spoken), script_text=SCRIPT, **kw)  # type: ignore[arg-type]
    )


def _kinds(t: SpokenTruth) -> list[DivergenceKind]:
    return [d.kind for d in t.divergences]


FAITHFUL = (
    "Batterie eins: Pure Impact. 79,99 Euro, die günstigste der fünf. 187 Schuss. "
    "Das Ergebnis ist ein dichter Effektteppich. "
    "Batterie zwei: Dragon Fury. 89,99 Euro. Das Ganze läuft in nur 70 Sekunden ab."
)


def test_a_faithful_take_has_no_real_divergence() -> None:
    t = _build(FAITHFUL)
    assert [s.scene_id for s in t.scenes] == ["S01", "S02"]
    assert t.conflicts == ()
    assert set(_kinds(t)) <= {DivergenceKind.OPTIONAL_DROPPED, DivergenceKind.MINOR}
    assert "scene S03 is not in this recording" in t.notes


def test_a_changed_number_is_a_conflict_not_a_silent_pick() -> None:
    t = _build(FAITHFUL.replace("89,99", "98,99"))
    assert len(t.conflicts) == 1
    c = t.conflicts[0]
    assert c.spoken is not None and c.script is not None
    assert (c.spoken.text, c.script.text) == ("98,99 Euro.", "89,99 Euro.")
    assert any(d.kind == DivergenceKind.SUBSTITUTION and d.number_related for d in t.divergences)
    # the words stay what was heard
    assert "98,99" in {w.text for w in t.words}


def test_a_spoken_number_in_words_matches_the_written_one() -> None:
    t = _build(FAITHFUL.replace("79,99 Euro", "neunundsiebzig neunundneunzig Euro"))
    assert t.conflicts == ()
    verified = [n for n in t.numbers if n.status.value == "verified"]
    assert any(str(n.value) == "79.99" for n in verified)


def test_an_omitted_sentence_and_an_inserted_one_are_reported() -> None:
    omitted = _build(FAITHFUL.replace("187 Schuss. ", ""))
    assert DivergenceKind.OMISSION in _kinds(omitted)
    assert any(c.reason == "number in the script was not said" for c in omitted.conflicts)
    inserted = _build(FAITHFUL.replace("Dragon Fury.", "Dragon Fury. Das ist wirklich krass geil."))
    assert DivergenceKind.INSERTION in _kinds(inserted)


def test_the_slot_sentence_that_was_not_said_is_optional_not_an_omission() -> None:
    t = _build(FAITHFUL)
    dropped = [d for d in t.divergences if d.kind == DivergenceKind.OPTIONAL_DROPPED]
    assert dropped and "Kaliber" in dropped[0].script_text


def test_a_retaken_phrase_is_a_retake() -> None:
    spoken = FAITHFUL.replace(
        "Das Ergebnis ist ein dichter Effektteppich.",
        "Das Ergebnis ist ein dichter Das Ergebnis ist ein dichter Effektteppich.",
    )
    assert DivergenceKind.RETAKE in _kinds(_build(spoken))


def test_scene_boundaries_come_from_the_speech() -> None:
    t = _build(FAITHFUL)
    s1, s2 = t.scenes
    assert s1.prior_start == 0.0 and s1.start == 5.0
    assert s2.start > s1.end


def test_pauses_and_cut_points() -> None:
    words = list(_words("eins zwei drei")) + list(_words("vier fünf", start=8.0))
    t = BuildSpokenTruth().build(BuildSpokenTruthCommand("t", tuple(words)))
    assert any(p.kind.value == "scene_gap" for p in t.pauses)
    assert len(t.cut_points) == 1 and 6.0 < t.cut_points[0] < 8.0
    assert not t.script_present


def test_json_round_trip_and_report() -> None:
    t = _build(FAITHFUL.replace("89,99", "98,99"))
    again = from_json(to_json(t))
    assert again == t
    report = divergence_report(t)
    assert "Number conflicts" in report and "98,99" in report


DIRECTED = """## S06 · ca. 1:58-2:18 · Regeln

SPRECHTEXT:
Maximal-Warenkorb? 2.474,75 Euro. Nein, ich bestell nicht 25. [Blick aufs Konto] Aber ich hab nachgerechnet.
"""


def test_a_direction_lands_after_the_word_that_precedes_it() -> None:
    spoken = (
        "Maximal-Warenkorb? 2.474,75 Euro. Nein, ich bestell nicht 25. Aber ich hab nachgerechnet."
    )
    t = BuildSpokenTruth().build(
        BuildSpokenTruthCommand("take", _words(spoken), script_text=DIRECTED)
    )
    (d,) = t.directions
    assert d.text == "Blick aufs Konto"
    assert t.word(d.after_word_id or "") is not None
    assert t.word(d.after_word_id or "").text == "25."  # type: ignore[union-attr]


def test_fact_tables_keep_entity_and_attribute() -> None:
    from media_house.modules.spoken_truth.domain.script import parse_facts

    facts = parse_facts(SCRIPT)
    pure = [f for f in facts if f.entity == "Pure Impact"]
    assert {f.attribute for f in pure} == {"Preis", "Schuss"}


def test_a_number_replaced_by_a_word_is_a_conflict_without_crashing() -> None:
    spoken = FAITHFUL.replace("187 Schuss", "viele Schuss")
    t = _build(spoken)
    assert any(c.script is not None and c.spoken is None for c in t.conflicts)
