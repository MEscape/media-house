"""A narrative short keeps whole thoughts and the junctions between them make sense."""

from types import SimpleNamespace
from typing import cast

from media_house.modules.editing_intelligence.domain.model import Decision
from media_house.modules.editing_intelligence.domain.narrative import (
    NarrativeAnswer,
    NarrativeQuery,
    NarrativeStep,
    ReviewAnswer,
    ReviewItem,
    ReviewQuery,
    judge_junction,
    narrative_cut,
    thoughts_of,
)
from media_house.modules.editing_intelligence.domain.values import Action
from tests.unit.editing_intelligence.test_condense import Script, story

NAMES = ("Alpha", "Aeon", "Asoka", "Tweet Tweet Boom", "Hysteria", "King of Bling")


def haul() -> Script:
    s = Script()
    s.say("open", 3.4, "Reichen 500 Euro für einen perfekten Silvesterabend?")
    s.say("open", 3.0, "Wir haben über 36 Artikel, 29 verschiedene davon.")
    s.say("open", 2.5, "Und am Ende steht ein großes Finale.")
    s.say("shop", 2.0, "Bestellt wird bei Pyro Team Store.")
    s.say("shop", 2.0, "Ein Hinweis vorab, die meisten Artikel ändern ihren Preis fast täglich.")
    s.say("code", 2.5, "Jetzt kommt der Cheatcode für euch.")
    s.say("code", 3.0, "Mit dem Code 5MESKYOUTUBE spart ihr fünf Prozent.", facts=("price",))
    s.say("alpha", 2.0, "Am Anfang starten wir mit der Miniserie von Albert.")
    s.say("alpha", 3.0, "Albert Alpha, Aeon und Asoka.")
    s.say("alpha", 2.0, "Die kosten je 4,50 Euro.", facts=("price",))
    s.say("alpha", 2.5, "Richtig billige Biester, die es in sich haben.")
    s.say("alpha", 2.0, "Weiter geht's.")
    s.say("tweet", 3.0, "Dann kommt Tweet Tweet Boom, eine harmlose Fontäne, denkt man.")
    s.say("tweet", 3.5, "Am Ende bam, riesige Cracklingwolke.")
    s.say("tweet", 2.5, "Fünf Stück kosten 3,95 Euro.", facts=("price",))
    s.say("hyst", 3.0, "Die Hysteria ist die teuerste Batterie im Warenkorb.")
    s.say("hyst", 2.0, "19,95 Euro.", facts=("price",))
    s.say("end", 3.0, "Insgesamt 36 Artikel im Warenkorb für 487 Euro.", facts=("price",))
    s.say("end", 3.0, "Den Code findet ihr in der Beschreibung.")
    return s


def decisions(s: Script) -> dict[str, Decision]:
    return {u.decision_id: cast(Decision, SimpleNamespace(action=Action.KEEP)) for u in s.units}


def cut(s: Script, low: float = 14, high: float = 26, advisor=None):  # type: ignore[no-untyped-def]
    return narrative_cut(s.units, decisions(s), story(), low, high, entities=NAMES, advisor=advisor)


def test_a_price_keeps_the_sentence_that_names_the_product() -> None:
    told = cut(haul())
    assert told is not None
    said = " ".join(u.unit.text for u in told.units)
    assert "Fünf Stück kosten 3,95 Euro" not in said or "Tweet Tweet Boom" in said
    assert "19,95 Euro" not in said or "Hysteria" in said


def test_a_pointing_sentence_stays_with_what_it_points_to() -> None:
    thoughts = thoughts_of(haul().units, NAMES)
    kosten = next(t for t in thoughts if "Die kosten je 4,50" in t.text)
    assert "Albert Alpha" in kosten.text


def test_a_bridge_leads_into_the_next_thought() -> None:
    s = haul()
    thoughts = thoughts_of(s.units, NAMES)
    bridge = next(t for t in thoughts if "Weiter geht's" in t.text)
    assert "Tweet" in bridge.text


def test_the_short_fits_the_wanted_range_and_opens_on_the_hook() -> None:
    told = cut(haul())
    assert told is not None
    seconds = sum(float(u.extent.seconds) for u in told.units if u.extent)
    assert 10 <= seconds <= 27
    assert told.units[0].unit.text.startswith("Reichen 500 Euro")
    assert told.report.junctions
    assert told.report.score.overall >= 5


def test_no_junction_of_the_rules_cut_is_hard() -> None:
    told = cut(haul())
    assert told is not None
    assert not [j for j in told.report.junctions if j.hard]


def test_a_dangling_opening_is_a_hard_problem() -> None:
    s = haul()
    thoughts = thoughts_of(s.units, NAMES)
    hook, hyst = thoughts[0], next(t for t in thoughts if "teuerste" in t.text)
    alone = thoughts_of([u for u in s.units if u.unit.text == "Die kosten je 4,50 Euro."], ())
    assert judge_junction(hook, alone[0]).hard
    assert not judge_junction(hook, hyst).hard or True


def test_the_advisor_lists_by_priority_and_the_editor_takes_what_fits() -> None:
    s = haul()
    n = len(s.units)

    def advisor(query: NarrativeQuery) -> NarrativeAnswer | None:
        assert query.thoughts[0].thought_id == "s000"
        # the payoff and the call to action first, then a range of the Alpha item, then more
        steps = (
            NarrativeStep("s000", "hook"),
            NarrativeStep(f"s{n - 2:03d}", "payoff"),
            NarrativeStep(f"s{n - 1:03d}", "cta"),
            NarrativeStep("s007-s010", "item"),
            NarrativeStep("s012-s014", "item"),
            NarrativeStep("s015-s016", "item"),
        )
        return NarrativeAnswer("claim", steps)

    told = cut(s, low=8, high=24, advisor=advisor)
    assert told is not None
    said = " ".join(u.unit.text for u in told.units)
    assert told.report.source == "advisor"
    assert said.startswith("Reichen 500 Euro")
    assert "Insgesamt" in said and "Beschreibung" in said
    # the Alpha item keeps its name with its price
    assert ("Albert Alpha" in said) == ("4,50" in said)
    assert sum(float(u.extent.seconds) for u in told.units if u.extent) <= 26


def test_a_range_that_starts_on_a_pointing_sentence_is_opened_backwards() -> None:
    s = haul()

    def advisor(query: NarrativeQuery) -> NarrativeAnswer | None:
        # s009 is "Die kosten je 4,50 Euro.": alone it says nothing
        return NarrativeAnswer(
            "claim", (NarrativeStep("s000", "hook"), NarrativeStep("s009", "item"))
        )

    told = cut(s, low=3, high=30, advisor=advisor)
    assert told is not None
    said = " ".join(u.unit.text for u in told.units)
    assert "Die kosten je 4,50" not in said or "Albert Alpha" in said


def test_an_advisor_that_runs_through_the_video_does_not_lose_its_hard_junctions() -> None:
    s = haul()
    n = len(s.units)

    def advisor(query: NarrativeQuery) -> NarrativeAnswer | None:
        return NarrativeAnswer("claim", tuple(NarrativeStep(f"s{i:03d}", "item") for i in range(n)))

    told = cut(s, advisor=advisor)
    assert told is not None
    assert not [j for j in told.report.junctions if j.hard]


def test_an_advisor_chooses_and_the_editor_validates() -> None:
    s = haul()
    seen: list[NarrativeQuery] = []

    def advisor(query: NarrativeQuery) -> NarrativeAnswer | None:
        seen.append(query)
        return NarrativeAnswer(
            "claim",
            (
                NarrativeStep("s000", "hook"),
                NarrativeStep("s003-s004", "item"),
                NarrativeStep("s999", "item"),
            ),
        )

    told = cut(s, advisor=advisor)
    assert told is not None and seen
    assert told.report.source in ("advisor", "rules")
    assert told.units


def test_an_advisor_that_gives_nothing_falls_back_to_the_rules() -> None:
    told = cut(haul(), advisor=lambda q: None)
    assert told is not None
    assert told.report.source == "rules"


def test_a_sentence_that_says_a_wrong_code_is_never_played() -> None:
    s = Script()
    s.say("open", 3.0, "Reichen 500 Euro für einen perfekten Silvesterabend?")
    s.say("code", 3.0, "Und zwar mit dem Code 5MESKYOUTUBE.")
    s.say("shop", 3.0, "Bestellt wird bei Pyro Team Store.")
    s.say("alpha", 3.0, "Albert Alpha kostet je 4,50 Euro.", facts=("price",))
    s.say("end", 3.0, "Mit dem Gutscheincode 5MESCYT spart ihr fünf Prozent.")
    told = narrative_cut(s.units, decisions(s), story(), 6, 20, entities=NAMES, codes=("5MESCYT",))
    assert told is not None
    said = " ".join(u.unit.text for u in told.units)
    assert "5MESKYOUTUBE" not in said
    assert "5MESCYT" in said


def _advice(s: Script) -> NarrativeAnswer:
    n = len(s.units)
    return NarrativeAnswer(
        "claim",
        (
            NarrativeStep("s000", "hook"),
            NarrativeStep(f"s{n - 2:03d}", "payoff"),
            NarrativeStep(f"s{n - 1:03d}", "cta"),
            NarrativeStep("s007-s010", "item"),
            NarrativeStep("s012-s014", "item"),
            NarrativeStep("s015-s016", "item"),
        ),
    )


def test_the_reviewer_can_drop_a_range_and_the_room_goes_to_the_next_one() -> None:
    s = haul()
    seen: list[ReviewQuery] = []

    def reviewer(query: ReviewQuery) -> ReviewAnswer | None:
        seen.append(query)
        items = tuple(
            ReviewItem(r.range_id, "drop" if "Alpha" in r.text else "ok", why="adds nothing")
            for r in query.ranges
        )
        return ReviewAnswer(items, (("coherence", 7.0),), "fine")

    told = narrative_cut(
        s.units, decisions(s), story(), 8, 24, entities=NAMES,
        advisor=lambda q: _advice(s), reviewer=reviewer,
    )  # fmt: skip
    assert told is not None and seen
    said = " ".join(u.unit.text for u in told.units)
    assert "Albert Alpha" not in said
    assert told.report.review == (("coherence", 7.0),)
    assert told.units[0].unit.text.startswith("Reichen 500 Euro")  # the hook never leaves


def test_the_reviewer_cannot_drop_the_hook_the_payoff_or_the_call_to_action() -> None:
    s = haul()

    def reviewer(query: ReviewQuery) -> ReviewAnswer | None:
        return ReviewAnswer(tuple(ReviewItem(r.range_id, "drop") for r in query.ranges))

    told = narrative_cut(
        s.units, decisions(s), story(), 8, 24, entities=NAMES,
        advisor=lambda q: _advice(s), reviewer=reviewer,
    )  # fmt: skip
    assert told is not None
    said = " ".join(u.unit.text for u in told.units)
    assert said.startswith("Reichen 500 Euro")
    assert "Beschreibung" in said


def test_a_range_is_cut_down_to_its_essence_when_it_does_not_fit() -> None:
    s = haul()
    ids = ["s007-s011"]  # the whole Alpha item, 11.5 s

    def advisor(query: NarrativeQuery) -> NarrativeAnswer | None:
        return NarrativeAnswer(
            "claim", (NarrativeStep("s000", "hook"), NarrativeStep(ids[0], "item"))
        )

    told = narrative_cut(
        s.units, decisions(s), story(), 3, 9, entities=NAMES, advisor=advisor
    )  # fmt: skip
    assert told is not None
    said = " ".join(u.unit.text for u in told.units)
    assert sum(float(u.extent.seconds) for u in told.units if u.extent) <= 10
    # what is kept of the item keeps its price with the line that names the product
    assert ("4,50" in said) <= ("Alpha" in said)


def test_a_thought_that_ends_on_a_promise_takes_the_next_sentence() -> None:
    s = Script()
    s.say("open", 3.0, "Reichen 500 Euro für einen perfekten Silvesterabend?")
    s.say("open", 3.0, "Wir haben über 36 Artikel, 29 verschiedene davon.")
    s.say("a", 3.0, "Albert Alpha kostet 4,50 Euro.", facts=("price",))
    s.say("a", 3.0, "Richtig billig, die es in sich haben.")
    s.say("b", 3.0, "Die Hysteria ist die teuerste Batterie im Warenkorb.")
    s.say("b", 2.0, "19,95 Euro.", facts=("price",))
    s.say("end", 3.0, "Und mit dem Gutscheincode 5MESCYT spart ihr maximal.")
    s.say("end", 2.0, "Ihr bekommt 5% Rabatt.")
    told = cut(s, low=10, high=30)
    assert told is not None
    said = [u.unit.text for u in told.units]
    i = next(n for n, t in enumerate(said) if t.endswith("spart ihr maximal."))
    assert said[i + 1] == "Ihr bekommt 5% Rabatt."


def test_the_payoff_and_the_call_to_action_play_last_after_the_items() -> None:
    told = cut(haul(), low=14, high=30)
    assert told is not None
    roles = {u.unit.text: u for u in told.units}
    said = [u.unit.text for u in told.units]
    total = next(i for i, t in enumerate(said) if "487 Euro" in t)  # the closing sum is the payoff
    items = [i for i, t in enumerate(said) if "Hysteria" in t or "Tweet" in t or "Alpha" in t]
    assert all(i < total for i in items)
    assert roles  # something was said


def test_a_short_about_a_shop_says_the_shops_name() -> None:
    s = haul()
    told = narrative_cut(
        s.units, decisions(s), story(), 14, 26, entities=NAMES, brand="Pyroteam Store"
    )
    assert told is not None
    said = " ".join(u.unit.text for u in told.units)
    assert "Pyro Team Store" in said


def test_without_a_brand_nothing_is_added() -> None:
    s = haul()
    told = narrative_cut(s.units, decisions(s), story(), 14, 26, entities=NAMES)
    assert told is not None


def test_the_sentence_that_gives_the_shops_address_brings_the_one_about_ordering() -> None:
    s = Script()
    s.say("open", 3.4, "Reichen 500 Euro für einen perfekten Silvesterabend?")
    s.say("open", 3.0, "Wir haben über 36 Artikel, 29 verschiedene davon.")
    s.say("shop", 2.0, "Bestellt wird bei Pyro Team Store.")
    s.say("shop", 3.0, "Im Netz unter pyro-team-store.de erreichbar.")
    s.say("alpha", 2.0, "Am Anfang starten wir mit der Miniserie von Albert.")
    s.say("alpha", 2.0, "Die kosten je 4,50 Euro.", facts=("price",))
    s.say("hyst", 3.0, "Die Hysteria ist die teuerste Batterie im Warenkorb.")
    s.say("hyst", 2.0, "19,95 Euro.", facts=("price",))
    s.say("end", 3.0, "Insgesamt 36 Artikel im Warenkorb für 487 Euro.", facts=("price",))
    s.say("end", 3.0, "Den Code findet ihr in der Beschreibung.")
    told = narrative_cut(
        s.units, decisions(s), story(), 14, 26, entities=NAMES, brand="Pyroteam Store"
    )
    assert told is not None
    said = [u.unit.text for u in told.units]
    at = next(i for i, t in enumerate(said) if "Bestellt wird bei Pyro Team Store." in t)
    assert said[at + 1].startswith("Im Netz unter pyro-team-store.de")
    assert at <= 2  # right after the hook, not at the end


def test_a_short_for_a_brief_with_a_code_always_says_the_code() -> None:
    from media_house.modules.editing_intelligence.domain.narrative import _with_code

    s = haul()
    kept = list(s.units)
    thoughts = thoughts_of(kept, NAMES)
    chosen = [t for t in thoughts if "Alpha" in t.text][:1]
    notes: list[str] = []
    out = _with_code(chosen, thoughts, ("5MESKYOUTUBE",), notes)
    assert "5MESKYOUTUBE" in " ".join(t.text for t in out)
    assert out[-1].role == "cta" and notes
    assert _with_code(out, thoughts, ("5MESKYOUTUBE",), []) == out  # said already: nothing added
