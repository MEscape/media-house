"""Sonderpreis: blueprint + concept + risk panel, material plan, context, metadata, gate."""
import json
from dataclasses import replace
from media_house.core.infrastructure.system_clock import SystemClock
from media_house.modules.production_project.application.projects import ProjectCatalog
from media_house.modules.production_project.application.brief_step import RunRiskPanel
from media_house.modules.production_project.application.material_step import PlanMaterial
from media_house.modules.production_project.application.context_step import BuildContext
from media_house.modules.production_project.application.final_step import BuildMetadata, CheckGate
from media_house.modules.production_project.domain.blueprint import LlmBeat, LlmBlueprint, blueprint_problems, blueprint_to_json
from media_house.modules.production_project.domain.facts import products
from media_house.modules.production_project.domain.brief_parser import parse_brief
from media_house.modules.production_project.infrastructure.sqlite_store import SqliteProjectStore
from media_house.modules.style_memory.application.guide import GuideStyle
from media_house.modules.style_memory.infrastructure.sqlite_store import SqliteStyleStore
from media_house.shared.errors import Err
from media_house.shared.filesystem.paths import AppPaths

home = AppPaths.for_user().data_dir
clock = SystemClock()
projects = ProjectCatalog(SqliteProjectStore(home / "production_project.db"), clock)
style = GuideStyle(SqliteStyleStore(home / "style_memory.db"))
pid = next(s.project_id for s in projects.list() if s.title.startswith("Sonderpreis"))
cur = projects.get(pid).value
names = [r.name for r in products(cur.facts)]
def find(*keys):
    out = []
    for k in keys:
        hit = [n for n in names if k.lower() in n.lower()]
        assert hit, k
        out += [h for h in hit if h not in out]
    return out
G = {
 1: find("Orc", "Greater Lion"),
 4: find("Jubiläumsbox"),
 5: find("Fingerspitzengefühl", "King Rocker", "Supergeil", "Strammer Max", "Kickbox King", "Gewitter Gigant"),
 6: find("Wave Maker", "Tantor", "Miracle Maker", "Pyro Meister", "Downforce", "Zorro", "Steppenwolf", "Hammerboy"),
 7: find("Blizzard Storm", "Fallas", "Greater Lion", "Chainsaw", "Wunderbar"),
 8: find("All-in Pyro", "All Inclusive"),
 9: find("Orc", "Tiroler", "MILF", "Wolkenkratzer", "Night Crawlers", "Turbo Polyp"),
 10: find("Petrol Rockets", "Drachenboot", "Pyro Party", "Thunder Kong", "Römisches Licht", "X-Treme"),
}
used = {n for v in G.values() for n in v}
G[11] = [n for n in names if n not in used]
def B(n, fn, q, reveal, emo, inten, bridge, opens=(), closes=()):
    return LlmBeat(f"S{n:02d}", fn, tuple(G.get(n, [])), q, reveal, emo, inten, tuple(opens), tuple(closes), bridge)
beats = (
 B(1,"hook","Ist das Sortiment neu, und warum steht eine Batterie zweimal drin?","Vier Orc-Fontänen für 1,99 € gegen die Greater Lion für 99,99 €; zwei offene Fragen.","überraschung",4,"Wo kommen die Zahlen her, und wie rechnet das Video?",["L1: Ist das Sortiment neu oder nur neu etikettiert?","L2: Warum steht eine Batterie zweimal drin, mit zwei Preisen?"]),
 B(2,"context","Woher stammen die Preise, und wie wird geurteilt?","Händlerseite Stand 16.11.2026, Preise inkl. MwSt., UVP nur als Händlerangabe, Urteil Kaufen/Egal/Liegenlassen; das Prospekt ist noch nicht auffindbar.","ernst",2,"Als Erstes: Was hat sich gegenüber dem Vorjahr geändert?"),
 B(3,"comparison","Ist es dasselbe wie letztes Jahr?","Von 22 Artikeln im Bestellformular 2025 stehen 21 wieder da: 11 gleich, 6 um 4 Cent teurer, 4 billiger, zusammen −4,22 €.","skepsis",3,"Und was steckt in der Jubiläumsbox?",closes=["L1"]),
 B(4,"product","Was steckt in der Jubiläumsbox für 50 €?","50,00 € statt UVP 75,00 € laut Händler, Lesli, 20-jähriges Jubiläum; eine Artikelliste steht nicht auf der Seite.","neugier",3,"Dann die Billig-Batterien: Wie viel Himmel gibt es für wenig Geld?",["L3: Was ist in der Jubiläumsbox?"]),
 B(5,"product","Was taugen die Batterien bis 10 €?","Preis je Schuss von 0,07 € bis 0,32 €, aber immer mit Kaliber lesen.","humor",3,"Ab hier wird es teurer: die Mittelklasse."),
 B(6,"product","Welche Batterie der Mittelklasse lohnt sich?","Zorro mit 1,28 € je Schuss ist der teuerste Schuss; Downforce ist 2,45 € billiger als 2025.","skepsis",3,"Und was bringen die großen Kisten?"),
 B(7,"product","Lohnen sich die großen Verbunde?","Blizzard Storm 128 Schuss für 49,95 €, Greater Lion 144 Schuss für 99,99 €, Wunderbar 19,99 € statt UVP 39,95 €.","spannung",4,"Jetzt die Falle vom Anfang."),
 B(8,"comparison","Warum steht eine Batterie zweimal drin?","All-in Pyro 27,99 € und All Inclusive 32,95 € tragen dieselbe CE-Nummer 1008-F2-69245595: 4,96 € Unterschied.","überraschung",5,"Dann zum Boden: Fontänen und Vulkane.",closes=["L2"]),
 B(9,"product","Was bringen Fontänen und Vulkane für kleines Geld?","Orc und Tiroler für je 1,99 €, MILF mit rund 3 Minuten laut Händler.","humor",3,"Und was ist mit den Raketen?"),
 B(10,"product","Lohnen Raketen, Sortimente und Bombenrohre?","Petrol Rockets 16,99 €, Drachenboot Festival 14,99 €, Pyro Party Familypack 6,99 €.","neugier",3,"Der Rest passt in einen Atemzug."),
 B(11,"product","Was ist mit dem Rest des Sortiments?","17 weitere Artikel zwischen 1,99 € und 9,99 €; Jugendfeuerwerk F1 ab 12.","ernst",2,"Gibt es dieses Jahr wieder Sondermärkte?"),
 B(12,"context","Gibt es wieder Sondermärkte?","Nur Vorjahr belegt (Forum); für 2026/27 offen.","skepsis",3,"Zeit für die Abrechnung.",["L4: Gibt es die Sondermärkte wieder?"]),
 B(13,"callback","Was bleibt übrig, und was würde ich holen?","Zähler Kaufen/Egal/Liegenlassen, ein Favorit; erste Frage beantwortet, Box-Inhalt und Sondermärkte bleiben offen.","stolz",5,"Noch ein ernstes Wort vor dem Abschluss.",closes=["L3","L4"]),
 B(14,"cta","Was muss man zu Sicherheit und Recht wissen?","Erwachsene ab 18, Verkauf 29.–31.12., Abbrennen nur 31.12./1.1., Abstand, Schutzbrille, feste Aufstellung, Verbotszonen; Quelle und Aufruf zum Kommentar.","ernst",3,""),
)
plan = LlmBlueprint(
 "Ich prüfe das Feuerwerk-Sortiment von Sonderpreis Baumarkt 2026/27 Artikel für Artikel gegen die Händlerseite und gegen das Vorjahr.",
 "Wer bis zum Ende bleibt, erfährt, ob es neu ist, welche Batterie zweimal mit zwei Preisen im Regal steht und was sich lohnt.",
 "Ist das Sonderpreis-Sortiment 2026/27 neu, und was lohnt sich davon?",
 "Urteilsstempel Kaufen / Egal / Liegenlassen je Artikel, mitlaufende Preis-je-Schuss-Leiter mit Kaliber, Zähler gleich / teurer / billiger im Vorjahresvergleich.",
 "Soweit vergleichbar ist es dasselbe Sortiment mit ein paar Preisschildern drauf; die doppelte Batterie ist laut CE-Nummer derselbe Artikel.",
 beats)
probs = blueprint_problems(plan, names)
print("blueprint problems:", probs)
if not probs:
    projects.update(pid, lambda p: replace(p, blueprint=blueprint_to_json(plan)), audit=("set_blueprint", "revised to match the final script"))
    print("blueprint stored:", len(beats), "scenes")
# concept: replace the placeholder text of the chosen deterministic concept
def fixc(p):
    out = []
    for c in p.concepts:
        out.append(replace(c, logline="Prospekt-Check: Das Sonderpreis-Sortiment 2026/27 Artikel für Artikel, mit Urteil und Vorjahresvergleich.",
            hook="Vier Crackling-Fontänen für 1,99 €, eine Batterie mit 144 Schuss für 99,99 €: Ist das neu, und warum steht eine Batterie zweimal drin?",
            red_thread="Roter Faden: Check mit Urteilsstempel (Kaufen / Egal / Liegenlassen) und Vorjahresvergleich; zwei offene Fragen im Einstieg, Auflösung in der Mitte und am Ende.",
            retention=("Zähler: gleich / teurer / billiger im Vorjahresvergleich", "Preis-je-Schuss-Leiter mit Kaliber"),
            callback="Die doppelte Batterie vom Anfang wird in Szene 8 aufgelöst, das Vorjahr in Szene 3.",
            titles=("Sonderpreis Baumarkt Feuerwerk 2026/27: Schrott, Schnäppchen oder dasselbe wie letztes Jahr?", "Dieselbe Batterie, zwei Preise! Das Sonderpreis-Sortiment 2026/27 im Check", "Das 1,99-€-Feuerwerk, das alle kaufen sollten (und was ihr liegen lasst)")) if c.concept_id == p.chosen_concept else c)
    return replace(p, concepts=tuple(out))
r = projects.update(pid, fixc, audit=("concept_fix", "placeholder text replaced"))
print("concept:", "ok" if not isinstance(r, Err) else r.error.user_message)
# mandatory elements from the brief reader
cur = projects.get(pid).value
fresh = parse_brief(cur.brief_text, reference_year=2026)
have = {(e.kind, e.text.casefold()) for e in cur.brief.mandatory}
add = [e for e in fresh.mandatory if (e.kind, e.text.casefold()) not in have]
if add:
    ids = len(cur.brief.mandatory)
    add = [replace(e, element_id=f"m{ids + i + 1:02d}") for i, e in enumerate(add)]
    projects.update(pid, lambda p: replace(p, brief=replace(p.brief, mandatory=(*p.brief.mandatory, *add))), audit=("brief_elements", ", ".join(e.text for e in add)))
    print("added mandatory:", [e.text for e in add])
def run(name, r):
    if isinstance(r, Err):
        print("FAILED", name, "->", r.error.user_message); return None
    print("ok", name); return r.value
run("risk panel", RunRiskPanel(projects, style, clock).execute(pid))
run("material plan", PlanMaterial(projects, clock).execute(pid))
run("context", BuildContext(projects, style, clock).execute(pid))
run("metadata", BuildMetadata(projects, style, clock).execute(pid))
p = projects.get(pid).value
print("dirty:", [d.value for d in p.dirty])
print("risks:", len(p.risks)); [print("  -", r.severity.value, r.kind.value, r.where, "|", r.quote[:70]) for r in p.risks[:25]]
print("requirements:", len(p.requirements))
m = p.metadata
if m:
    print("TITLES:", *m.titles, sep="\n  "); print("DESCRIPTION:\n", m.description); print("TAGS:", m.tags)
g = CheckGate(projects, style).execute(pid).value
print("GATE blockers:", len(g.blocking)); [print("  -", f.rule_id, f.where, f.message[:140]) for f in g.findings if f.severity.value == "blocker"]
