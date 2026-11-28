"""Story profiles, meme cues, controlled comparisons and the article list of a brief."""

from pathlib import Path

from media_house.modules.production_project.domain.brief import Fact, Source
from media_house.modules.production_project.domain.catalogue import (
    LlmArticle,
    LlmCatalogue,
    LlmFigure,
    accepted,
    catalogue_facts,
    catalogue_problems,
    drop_sentence_products,
)
from media_house.modules.production_project.domain.comparisons import (
    check_comparisons,
    offers_for,
    render_offers,
)
from media_house.modules.production_project.domain.craft import delivery_kind, evaluate_script
from media_house.modules.production_project.domain.facts import products
from media_house.modules.production_project.domain.profiles import (
    StoryProfile,
    profile_from_json,
    profile_to_json,
    render_profile,
    suggest_profile,
)
from media_house.modules.production_project.domain.project import ProjectSettings
from media_house.modules.production_project.domain.script import parse_script
from media_house.shared.errors import Err, Ok
from tests.unit.production_project.fakes import FakeEvidence
from tests.unit.production_project.world import build_world

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "brief_to_cut" / "lidl_brief.txt"


# --- profiles -----------------------------------------------------------------------------


def test_the_profile_is_suggested_from_the_words_of_the_brief_with_reasons() -> None:
    order = suggest_profile("Bestell-Video: Warenkorb, Rabattcode 5MESCYT, Checkout.")
    assert order.profile.type == "order" and "warenkorb" in " ".join(order.reasons).casefold()
    assert suggest_profile("Das Prospekt der Filiale, neues Sortiment.").profile.type == "brochure"
    assert suggest_profile("Sind das Umlabelungen? Neu oder umbenannt?").profile.type == "check"
    assert suggest_profile("Unboxing: das Paket wurde zugeschickt.").profile.type == "unboxing"
    assert suggest_profile("Top 10 Ranking, Platz 1 bis 10").profile.type == "ranking"
    assert suggest_profile("Ein Short, hochkant, unter 60 Sekunden").profile.form == "short"


def test_default_voice_is_story_with_humor_and_the_alternatives_include_the_channel_voice() -> None:
    s = suggest_profile("Warenkorb Bestellung")
    assert s.profile.voice == "story_funny"
    assert any(p.voice == "mesc" for p in s.alternatives)


def test_only_the_funny_voice_gets_meme_rules_and_the_profile_round_trips() -> None:
    funny = render_profile(StoryProfile("order", "story_funny", "long"))
    plain = render_profile(StoryProfile("order", "mesc", "long"))
    assert "MEME-REGELN" in funny and "MEME-REGELN" not in plain
    assert "Kurzform" in render_profile(StoryProfile("test", "story", "short"))
    p = StoryProfile("vlog", "story", "short")
    assert profile_from_json(profile_to_json(p)) == p
    assert profile_from_json('{"type": "x", "voice": "y", "form": "z"}') is None


# --- meme cues ----------------------------------------------------------------------------

FUNNY = StoryProfile("order", "story_funny", "long")


def _scene(*lines: str, title: str = "Warenkorb") -> str:
    return f"## S01 · ca. 0:00-0:30 · {title}\nFunktion: product\nSPRECHTEXT:\n" + "\n".join(lines)


def _memes(*lines: str, title: str = "Warenkorb"):  # type: ignore[no-untyped-def]
    report = evaluate_script(parse_script(_scene(*lines, title=title)), profile=FUNNY)
    return report.criterion("memes")


def test_a_cue_after_a_short_punchline_with_a_known_tag_is_clean() -> None:
    m = _memes(
        "Der Kontostand sagt tschüss.",
        "[MEME: panik | Kontostand nach dem Checkout]",
        "Und dann kommen die Böller.",
        "Ich habe zweihundert Stück gekauft, ohne zu rechnen, weil Silvester ist.",
        "Das war dumm. Aber lustig.",
    )
    assert m is not None and "1 davon einwandfrei" in m.evidence
    assert delivery_kind("MEME: panik | x") == ""


def test_bad_cues_are_named_one_by_one() -> None:
    m = _memes(
        "Das ist ein sehr langer Satz, der garantiert keine kurze Pointe sein kann, oder doch.",
        "[MEME: panik | Kontostand]",
        "Kurz.",
        "[MEME: erfunden | Etwas]",
        "Noch kurz.",
        "[MEME: stolz | Noch ein Hinweis direkt danach]",
    )
    assert m is not None
    problems = " | ".join(p.problem for p in m.passages)
    assert "keine kurze Pointe" in problems and "keins von" in problems
    assert "zu dicht" in problems.casefold()


def test_no_cue_with_a_meme_voice_is_reported_and_the_channel_voice_has_no_such_check() -> None:
    assert _memes("Ein Satz.", "Noch ein Satz.").score == 0
    plain = evaluate_script(
        parse_script(_scene("Ein Satz.")), profile=StoryProfile("order", "mesc", "long")
    )
    assert plain.criterion("memes") is None


def test_memes_do_not_belong_in_safety_scenes() -> None:
    m = _memes("Das war knapp.", "[MEME: schock | Böller in der Hand]", title="Sicherheit")
    assert m is not None and any("ernsten Szene" in p.problem for p in m.passages)


# --- comparisons --------------------------------------------------------------------------


def _fact(key: str, value: str, subject: str, unit: str = "", kind: str = "spec") -> Fact:
    return Fact(key, key, value, unit, None, kind=kind, subject=subject)


CMP_FACTS = (
    _fact("product_a", "Alpha", "a", kind="product"),
    _fact("kaliber_a", "20", "a", "mm"),
    _fact("height_a", "70", "a", "m"),
    _fact("effektmasse_a", "12", "a", "g"),
)


def test_only_matching_everyday_references_are_offered() -> None:
    text = render_offers(CMP_FACTS)
    assert "Alpha" in text and "10-Cent" in text  # 20 mm is a 10-cent coin (19.75 mm)
    assert "Stockwerke" in text  # 70 m / 3 m = 23.3
    assert "Zuckerwürfel" in text  # 12 g / 3 g = 4
    assert offers_for(()) == () and render_offers(()) == ""


def test_a_counted_comparison_that_does_not_match_the_figure_is_flagged() -> None:
    wrong = parse_script(_scene("Alpha steigt auf vierzig Stockwerke.", title="Alpha"))
    right = parse_script(_scene("Alpha steigt auf 23 Stockwerke.", title="Alpha"))
    assert check_comparisons(wrong, CMP_FACTS)
    assert not check_comparisons(right, CMP_FACTS)


# --- the article list ---------------------------------------------------------------------

BRIEF = (
    "Mini-Batterien: Albert Alpha, Aeon (je 7 Schuss, je ca. 3,32 €). Summe 505,75 € inkl. Steuern."
)


def _article(name: str, **kw: object) -> LlmArticle:
    base: dict[str, object] = {
        "brand": "Albert",
        "quantity": 1,
        "shots": 7,
        "price": "3,32 €",
        "category": "Mini-Batterien",
        "quote": "Albert Alpha, Aeon (je 7 Schuss, je ca. 3,32 €)",
    }
    base.update(kw)
    return LlmArticle(name, **base)  # type: ignore[arg-type]


def test_only_what_the_brief_proves_becomes_an_article() -> None:
    cat = LlmCatalogue(
        (
            _article("Albert Alpha"),
            _article("Aeon"),
            _article("Erfunden", quote="Erfunden steht nirgends"),
            _article("Aeon", shots=9),
            _article("Aidos", quote="Albert Alpha, Aeon (je 7 Schuss, je ca. 3,32 €)"),
        ),
        (
            LlmFigure("Gesamt inkl. Steuern", "505,75", "€", "Summe 505,75 € inkl. Steuern"),
            LlmFigure("Falsch", "999", "€", "Summe 505,75 € inkl. Steuern"),
        ),
    )
    ok = accepted(cat, BRIEF)
    assert [a.name for a in ok.articles] == ["Albert Alpha", "Aeon"]
    assert [f.label for f in ok.figures] == ["Gesamt inkl. Steuern"]
    assert catalogue_problems(cat, BRIEF)  # the model is told what to fix
    facts = catalogue_facts(ok)
    keys = {f.key for f in facts}
    assert {
        "product_albert-alpha",
        "shots_aeon",
        "price_aeon",
        "figure_gesamt-inkl-steuern",
    } <= keys
    assert next(f for f in facts if f.key == "price_aeon").value == "3,32"
    assert [r.name for r in products(facts)] == ["Albert Alpha", "Aeon"]


def test_a_consumer_price_list_names_its_prices_inclusive_of_vat() -> None:
    cat = LlmCatalogue((_article("Zorro", price="33,33 €", quote="| Zorro | 33,33 € |"),), ())
    gross = "Preise inkl. MwSt. Alle Preise inkl. MwSt. Nie netto sagen. | Zorro | 33,33 € |"
    net = "Alle Preise netto, ohne MwSt. Nettopreise. brutto nur im Warenkorb. | Zorro | 33,33 € |"
    assert next(f for f in catalogue_facts(cat, gross) if f.key == "price_zorro").label == (
        "Preis inkl. MwSt. (Zorro)"
    )
    assert next(f for f in catalogue_facts(cat, net) if f.key == "price_zorro").label == (
        "Preis netto (Zorro)"
    )
    assert next(f for f in catalogue_facts(cat) if f.key == "price_zorro").label == (
        "Preis netto (Zorro)"
    )


def test_sentences_misread_as_products_are_dropped_without_a_model() -> None:
    src = Source("x", "y")
    facts = (
        Fact("product_plus", "Produkt", "plus", "", src, kind="product", subject="plus"),
        Fact("price_plus", "Preis", "80,77", "€", src, kind="price", subject="plus"),
        Fact(
            "product_steuern",
            "Produkt",
            "Steuern liegt bei",
            "",
            src,
            kind="product",
            subject="steuern",
        ),
        Fact("product_ok", "Produkt", "Argento Marina", "", src, kind="product", subject="ok"),
    )
    kept = drop_sentence_products(facts)
    assert [f.key for f in kept] == ["product_ok"]


# --- the workflow -------------------------------------------------------------------------


def test_the_panel_can_suggest_then_confirm_a_profile() -> None:
    world = build_world(FakeEvidence({}, {}))
    created = world.workflow.create_project(
        ProjectSettings("video", "Video", "Lidl", "ranking", 2026)
    )
    assert isinstance(created, Ok)
    pid = created.value.project_id
    assert isinstance(world.workflow.extract_brief(pid, FIXTURE.read_text(encoding="utf-8")), Ok)
    proposal = world.workflow.suggest_profile(pid)
    assert isinstance(proposal, Ok) and not proposal.value.confirmed and proposal.value.reasons
    chosen = world.workflow.set_profile(pid, "unboxing", "story", "short")
    assert isinstance(chosen, Ok) and chosen.value.confirmed
    assert chosen.value.profile == StoryProfile("unboxing", "story", "short")
    assert isinstance(world.workflow.set_profile(pid, "nope", "story", "short"), Err)
