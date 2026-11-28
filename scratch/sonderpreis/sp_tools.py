"""Sonderpreis project tools: facts (relabel + extra figures), script apply + lint."""
import sys
from dataclasses import replace
from pathlib import Path
from media_house.core.infrastructure.system_clock import SystemClock
from media_house.modules.production_project.application.projects import ProjectCatalog
from media_house.modules.production_project.application.story_step import EditScript, LintScript
from media_house.modules.production_project.domain.facts import Fact, Source
from media_house.modules.production_project.infrastructure.sqlite_store import SqliteProjectStore
from media_house.modules.style_memory.application.guide import GuideStyle
from media_house.modules.style_memory.application.memory import RecordPreference
from media_house.modules.style_memory.infrastructure.sqlite_store import SqliteStyleStore
from media_house.shared.errors import Err
from media_house.shared.filesystem.paths import AppPaths

home = AppPaths.for_user().data_dir
clock = SystemClock()
projects = ProjectCatalog(SqliteProjectStore(home / "production_project.db"), clock)
style_store = SqliteStyleStore(home / "style_memory.db")
style = GuideStyle(style_store)
pid = next(s.project_id for s in projects.list() if s.title.startswith("Sonderpreis"))
cmd = sys.argv[1]

if cmd == "facts":
    def fix(p):
        out = []
        for f in p.facts:
            if f.kind == "price" and f.label.startswith("Preis netto"):
                f = replace(f, label=f.label.replace("Preis netto", "Preis inkl. MwSt.", 1))
            out.append(f)
        have = {f.key for f in out}
        forms = Source("Händler-Bestellformular 2025", "Downforce 19,95")
        spb = "Händlerseite sonderpreis-baumarkt.de, 16.11.2026"
        extra = [
            Fact("figure_artikel-mit-gleichem-preis", "Artikel mit gleichem Preis wie 2025", "11", "Artikel", Source("Briefing Abschnitt 4", "gleich geblieben (11): Blizzard Storm 49,95; Thunder Kong Premium 4,99; Steppenwolf 33,33 ..."), True),
            Fact("figure_anzahl-artikel-in-sammelszene", "Artikel in der Sammelszene (F1, Party, Zubehör)", "17", "Artikel", Source("Briefing Abschnitt 3.5", "17 weitere Artikel, alle zwischen 1,99 € und 9,99 €"), True),
            Fact("figure_f1-mindestalter", "Mindestalter Kategorie F1", "12", "Jahren", Source(spb, "Kategorie: F1 (erhältlich ab 12 Jahren)"), True),
            Fact("figure_f2-mindestalter", "Mindestalter Kategorie F2", "18", "Jahren", Source(spb, "Kategorie: F2 (nicht erhältlich unter 18 Jahren)"), True),
            Fact("figure_drachenboot-raketen", "Raketen im Drachenboot Festival", "9", "Raketen", Source(spb, "Familiensortiment mit 9 Raketen und unterschiedlichen anderen Artikeln"), True),
            Fact("figure_pyro-party-raketen", "Raketen im Pyro Party Familypack", "5", "Raketen", Source(spb, "Familiensortiment mit 5 Raketen und unterschiedlichen anderen Artikeln"), True),
            Fact("figure_thunder-kong-bombenrohre", "Bombenrohre im Thunder Kong Premium Pack", "5", "Bombenrohre", Source(spb, "fünf hochwertige Bombenrohre"), True),
            Fact("figure_preis-downforce-2025", "Preis Downforce 2025 laut Händler-Bestellformular", "19,95", "€", forms, True),
        ]
        add = [f for f in extra if f.key not in have]
        return replace(p, facts=(*out, *add))
    r = projects.update(pid, fix, audit=("facts_fix", "price label inkl. MwSt.; five briefing figures"))
    print("facts updated" if not isinstance(r, Err) else r.error.user_message)
    raise SystemExit(0)

text = Path(sys.argv[2]).read_text(encoding="utf-8")
if len(sys.argv) > 3 and sys.argv[3] == "apply":
    r = EditScript(projects, style, RecordPreference(style_store, clock), clock, None).set_text(pid, text, sys.argv[4] if len(sys.argv) > 4 else "Revision")
    if isinstance(r, Err):
        raise SystemExit(r.error.user_message)
lint = LintScript(projects, style).execute(pid).value
c = lint.craft
print("craft", c.score, c.verdict, {k.key: k.score for k in c.criteria}, "minutes", getattr(c.measures, "minutes", c.measures))
for f in lint.findings:
    if f.rule_id.startswith("facts.unverified"):
        continue
    print(f"[{f.severity.value}] {f.rule_id} {f.where}: {f.message[:170]} | quote={f.quote!r}")
