"""The deterministic script: scenes by function, every number from the fact table, every
unknown a slot. It is what a run produces with no model at all, and what a model's script is
checked against. It states nothing it was not given.
"""

import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass

from media_house.modules.production_project.domain.brief import BriefModel, Fact
from media_house.modules.production_project.domain.concepts import StoryConcept
from media_house.modules.production_project.domain.facts import ProductRow
from media_house.modules.production_project.domain.script import Script, parse_script
from media_house.modules.production_project.domain.script_tools import render_script
from media_house.modules.production_project.domain.slots import slot_key
from media_house.modules.production_project.domain.values import ElementKind


@dataclass(frozen=True, slots=True)
class ScaffoldInputs:
    title: str
    products: tuple[ProductRow, ...]
    facts: tuple[Fact, ...]
    brief: BriefModel | None
    concept: StoryConcept | None
    catchphrase: str
    #: ``name`` of the optional blocks that exist (the brief's optional elements).
    spedition_block: bool = True


def scaffold_script(inputs: ScaffoldInputs) -> Script:
    """Scenes named by function, in plain words (never a motto)."""
    return parse_script(render_script(_build(inputs), title=inputs.title))


@dataclass(frozen=True, slots=True)
class SceneSpec:
    scene_id: str
    title: str
    intent: str
    function: str
    graphics: str
    spoken: tuple[str, ...]


def script_from_specs(specs: Sequence[SceneSpec]) -> Script:
    """Scenes (from the scaffold or a model) in the transcript format, read back through the
    one parser so every source gives the same structure."""
    lines: list[str] = []
    for spec in specs:
        lines.extend(
            [
                f"## {spec.scene_id} · ca. 0:00-0:01 · {spec.title}",
                f"Absicht: {spec.intent}",
                f"Funktion: {spec.function}",
            ]
        )
        if spec.graphics:
            lines.append(f"Grafik: {spec.graphics}")
        lines.extend(["", "SPRECHTEXT:", *spec.spoken, ""])
    return parse_script("\n".join(lines))


def _build(i: ScaffoldInputs) -> Script:
    specs: list[SceneSpec] = []

    def scene(
        sid: str, title: str, intent: str, function: str, graphics: str, spoken: Sequence[str]
    ) -> None:
        specs.append(SceneSpec(sid, title, intent, function, graphics, tuple(spoken)))

    concept = i.concept
    known = {fact.key: fact for fact in i.facts}
    online = "order_window" in known
    all_prices = bool(i.products) and all(r.price is not None for r in i.products)
    editorial = any("umlabel" in f.value.casefold() for f in i.facts if f.kind == "description")

    def fact_or_slot(stem: str, subject: str, unit: str = "") -> str:
        key = f"{stem}_{subject}"
        if key in known:
            return "{{fact:" + key + "}}"
        return "{" + slot_key(stem, subject) + "}" + (f" {unit}" if unit else "")

    def source_description(key: str) -> str:
        fact = known.get(key)
        if fact is None:
            return ""
        # Historical specifications stay in the evidence table, not in current product claims.
        text = re.sub(r"\([^)]*Vorjahr[^)]*\)", "", fact.value, flags=re.I)
        sentences = re.split(r"(?<=[.!?])\s+", text)
        return " ".join(
            sentence
            for sentence in sentences
            if not re.search(r"vorjahrespreis|\d[,.]\d{2}\s*€", sentence, re.I)
        ).strip()

    detail_rows = tuple(
        row
        for row in i.products
        if row.price is not None
        or any(f"{stem}_{row.subject}" in known for stem in ("shots", "kaliber", "duration"))
    )
    overview_rows = tuple(row for row in i.products if row not in detail_rows)

    sid = _ids()
    scene(
        next(sid),
        "Einstieg",
        "Ein Satz, der sofort neugierig macht.",
        "hook",
        "Titelkarte mit der Zahl der Produkte",
        [
            concept.hook if concept else "{{fact:product_count}} Produkte. {AUFHAENGER_HOOK}",
            "[kurze Pause, Blick in die Kamera]",
        ],
    )
    scene(
        next(sid),
        "Zusammenhang",
        "Der Einstieg fließt aus deinem Alltag in das Thema.",
        "context",
        "",
        [
            "Mich interessiert, was auf der Verpackung steht und was sich damit vergleichen lässt.",
            "Ein neuer Name sagt noch nichts über den Effekt."
            if editorial
            else "Wir vergleichen die Artikel nur untereinander. Der Preis ist ein Argument, "
            "aber nicht das einzige: Es zählt, was du am Himmel sehen willst.",
        ],
    )
    scene(
        next(sid),
        "Das Angebot",
        "Was es gibt, wann man bestellen kann und was begrenzt ist.",
        "facts",
        "Quellenkarte: Region, Stand und ungeprüfte Angaben getrennt ausweisen",
        [
            *(["Bestellen kannst du vom {{fact:order_window}}."] if online else []),
            *(
                ["Geliefert wird im Zeitraum {{fact:delivery_window}}."]
                if "delivery_window" in known
                else []
            ),
            *(
                ["Pro Artikel gibt es höchstens {{fact:max_per_artikel}} Stück."]
                if "max_per_artikel" in known
                else []
            ),
            *(
                []
                if all_prices
                else [
                    "Preise gibt es noch keine. Darum auch keine Preisrangliste, "
                    "die trage ich nach, sobald sie da sind.",
                    "Vorjahrespreise sind nur ein Anker, keine Zusage für diese Saison.",
                ]
            ),
        ]
        or [
            "Die Angaben aus dem Briefing gleichen wir vor der Veröffentlichung mit den Quellen ab."
        ],
    )

    def opener(k: int, n: int, name: str) -> str:
        if k == 1:
            return f"Los geht's mit {name}."
        if k == n and n > 2:
            return f"Zuletzt: {name}."
        return (f"Nummer {k}: {name}.", f"Dann {name}.", f"{name} ist der nächste Kandidat.")[k % 3]

    for k, row in enumerate(detail_rows, start=1):
        s = row.subject
        details = [
            "{{fact:" + f"{stem}_{s}" + "}}"
            for stem in ("shots", "kaliber", "duration")
            if f"{stem}_{s}" in known
        ]
        mass_line = (
            f"Dazu {{{{fact:effektmasse_{s}}}}} Effektmasse. [VERIFY]"
            if f"effektmasse_{s}" in known
            else f"Effektmasse: {fact_or_slot('effektmasse', s, 'Gramm')}."
        )
        effect = source_description(f"effekt_{s}")
        facts_lines = [
            *([f"{', '.join(details)}. [VERIFY]"] if details else []),
            *([f"Der Preis: {{{{fact:price_{s}}}}}."] if row.price is not None else []),
            mass_line,
            f"Der Effekt: {effect}. [VERIFY]"
            if effect
            else f"Der Effekt: {fact_or_slot('effekt', s)}.",
        ]
        note = source_description(f"assessment_{s}")
        verdict = (
            [f"{note} [VERIFY]"]
            if note
            else [f"Meine Einordnung zu {row.name}: {{{slot_key('einordnung', s)}}}."]
        )
        # The special thing first for every second article: no two scenes share one shape.
        body = [*verdict, *facts_lines] if k % 2 == 0 and note else [*facts_lines, *verdict]
        scene(
            next(sid),
            row.name,
            f"{row.name}: was daran besonders ist, mit Zahl und Bild.",
            "product",
            f"Packshot {row.name}; Datenkarte mit Quellenstatus. "
            + (f"Preis {{{{fact:price_{s}}}}}. " if row.price is not None else "Preis: offen. ")
            + "Nur vorhandene Werte zeigen; fehlende Angaben nicht ergänzen.",
            [opener(k, len(detail_rows), row.name), *body],
        )
    if overview_rows:
        names = ", ".join(row.name for row in overview_rows)
        scene(
            next(sid),
            "Klassiker und Rückkehrer",
            f"Diese Artikel vollständig zeigen: {names}",
            "product",
            "Übersicht mit allen Namen und Bildern; fehlende Daten als offen kennzeichnen",
            [
                "[schneller, Schnelldurchlauf]",
                f"Dazu kommen die Klassiker: {names}. [VERIFY]",
                "Zu denen habe ich noch keine aktuellen Daten, also nehme ich nichts "
                "aus dem Vorjahr mit.",
                "Ob sie bei dir im Regal stehen, zeigt der Prospekt.",
            ],
        )
    scene(
        next(sid),
        "Preise im Vergleich",
        "Die Produkte untereinander vergleichen, nie mit anderen Anbietern.",
        "comparison",
        "Vergleichstabelle der Produkte",
        [
            "Unter diesen {{fact:product_count}} Artikeln liegt der Preisabstand "
            "bei {{fact:price_spread}}.",
            "Zusammen kosten alle {{fact:product_count}} Artikel {{fact:price_total}}.",
        ]
        if all_prices
        else [
            "Mit Preisen rechne ich dir Kosten pro Schuss und pro Gramm Effektmasse aus.",
            "Bis dahin zählt, was belegt ist. Und wenig Schuss heißt nicht wenig Wirkung.",
        ],
    )
    scene(
        next(sid),
        "Technik im Vergleich",
        "Zeigen, wie die Aufbauten sich unterscheiden.",
        "comparison",
        "Vergleich der Effektmasse pro Schuss",
        [
            f"Pro Schuss steckt in {r.name} etwa "
            f"{{{{fact:mass_per_shot_{r.subject}}}}} Effektmasse."
            for r in i.products
            if f"mass_per_shot_{r.subject}" in known
        ]
        or [
            "Für den Technikvergleich brauchen wir Schusszahl, Kaliber und Effektmasse zusammen. "
            "Fehlen diese Angaben, bleibt die Bewertung offen.",
            "Ein ähnlicher Karton ist noch kein Beweis für eine Umlabelung. "
            "Dazu müssen Daten und Herkunft zusammenpassen."
            if editorial
            else "Wirkung und Aufbau zählen zusammen. Die Zahlen allein sagen noch nicht alles.",
        ],
    )
    scene(
        next(sid),
        "So bestellst du" if online else "Was wir noch prüfen",
        "Den Weg zur Bestellung zeigen.",
        "cta",
        "Bildschirmaufnahme der Bestellseite" if online else "Quellenvergleich und offene Punkte",
        [
            "Der Link zur Bestellung steht unten in der Beschreibung.",
            "Bestellen kannst du vom {{fact:order_window}}.",
            "Die Lieferung kommt im Zeitraum {{fact:delivery_window}}.",
        ]
        if online
        else [
            "Das ist der Stand heute. Die Prospekte bringen Preise und Regionen.",
            "Und: Fehlt ein Artikel in der Vitrine, heißt das noch nicht, dass er gestrichen ist.",
        ],
    )
    if i.spedition_block:
        scene(
            next(sid),
            "Zur Spedition",
            "Optional: ein positiver Satz zur Lieferung per Spedition.",
            "facts",
            "",
            [
                "[OPTIONAL: spedition]",
                "Die Lieferung per Spedition ist für diese Menge praktisch. {SPEDITION_ERFAHRUNG}",
                "[/OPTIONAL]",
            ],
        )
    scene(
        next(sid),
        "Meine Wahl",
        "Eine ehrliche Auswahl innerhalb des Angebots.",
        "pick",
        "Das gewählte Produkt als Freisteller",
        [
            "Welcher Artikel passt zu dir? {DEIN_PICK}",
            "Meine Auswahl bleibt vorläufig, solange Daten oder aktuelle Preise fehlen.",
        ],
    )
    safety = (
        next((e.text for e in i.brief.mandatory if e.kind is ElementKind.LINE), "")
        if i.brief
        else ""
    )
    scene(
        next(sid),
        "Sicherheit",
        "Den Sicherheitshinweis sagen.",
        "facts",
        "",
        ["[ruhiger, sachlicher Ton]", safety or "{SICHERHEITSHINWEIS}"],
    )
    scene(
        next(sid),
        "Der Bogen zum Anfang",
        "Der Gag vom Anfang kommt zurück.",
        "callback",
        "",
        [
            "[2 s Pause]",
            "Neu auf dem Karton heißt also noch lange nicht neu am Himmel. "
            "Was belegt ist, steht oben. Der Rest bleibt eine Frage, bis der Prospekt antwortet."
            if editorial
            else (
                concept.callback
                if concept and not concept.concept_id.startswith("det-")
                else "{CALLBACK}"
            ),
        ],
    )
    scene(
        next(sid),
        "Abschluss",
        "Eine Frage an die Zuschauer, dann die Catchphrase.",
        "outro",
        "Kommentar-Aufruf",
        [
            "Schreib mir in die Kommentare, welcher Artikel dein Favorit ist.",
            f"Und wie immer: {i.catchphrase}.",
        ],
    )
    scene(
        next(sid),
        "Endscreen",
        "Der Endscreen des Kanals, ohne Sprechtext.",
        "outro",
        "Feuer-Endscreen mit Abonnieren-Aufruf",
        [],
    )
    return script_from_specs(specs)


def _ids() -> Iterator[str]:
    k = 1
    while True:
        yield f"S{k:02d}"
        k += 1
