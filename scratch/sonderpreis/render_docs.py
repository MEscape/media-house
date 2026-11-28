import json
from pathlib import Path
from media_house.core.infrastructure.system_clock import SystemClock
from media_house.modules.production_project.application.projects import ProjectCatalog
from media_house.modules.production_project.domain.facts import substitute_facts
from media_house.modules.production_project.infrastructure.sqlite_store import SqliteProjectStore
from media_house.shared.filesystem.paths import AppPaths
home = AppPaths.for_user().data_dir
projects = ProjectCatalog(SqliteProjectStore(home / "production_project.db"), SystemClock())
pid = next(s.project_id for s in projects.list() if s.title.startswith("Sonderpreis"))
p = projects.get(pid).value
out = Path("docs/sonderpreis-baumarkt"); out.mkdir(parents=True, exist_ok=True)
text, unknown = substitute_facts(p.script, p.facts)
assert not unknown, unknown
head = ("> Stand 16.11.2026. Alle Zahlen sind aus der Faktentabelle eingesetzt (Quelle: Händlerseite sonderpreis-baumarkt.de, Stand 16.11.2026).\n"
        "> Zeilen mit `{URTEIL_…}`, `{ZAEHLER}` und `{FAVORIT}` sind Urteile, die nur der Creator abgeben kann: ohne Eintrag entfällt der Satz.\n\n")
(out / "transcript.md").write_text(head + text, encoding="utf-8")
bp = json.loads(p.blueprint)
lines = ["# Story-Plan: Sonderpreis Baumarkt Feuerwerk 2026-27", "",
 f"**Versprechen:** {bp['promise']}", "", f"**Einsatz:** {bp['stakes']}", "", f"**Leitfrage:** {bp['central_question']}", "",
 f"**Mechanik:** {bp['mechanic']}", "", f"**Schlusspointe:** {bp['payoff']}", "", "## Szenen", ""]
for b in bp["beats"]:
    opens = f" Öffnet: {'; '.join(b['opens'])}." if b["opens"] else ""
    closes = f" Löst auf: {', '.join(b['closes'])}." if b["closes"] else ""
    lines += [f"**{b['scene_id']} · {b['function']} · {b['emotion']} {b['intensity']}/5**", f"- Frage: {b['question']}", f"- Zeigt: {b['reveal']}",
              f"- Artikel: {', '.join(b['covers']) or '–'}" if len(b["covers"]) <= 8 else f"- Artikel: {len(b['covers'])} Artikel (siehe Briefing, Abschnitt 3)",
              f"-{opens}{closes} Brücke: {b['bridge'] or '–'}", ""]
(out / "story-plan.md").write_text("\n".join(lines), encoding="utf-8")
m = p.metadata
(out / "youtube-description.md").write_text("# YouTube: Titel, Beschreibung, Tags\n\n## Titel (3 Optionen)\n" + "\n".join(f"- {t}" for t in m.titles) +
  "\n\n## Beschreibung\n\n" + m.description + "\n\n## Tags\n" + ", ".join(m.tags) + "\n\n## Angepinnter Kommentar (Entwurf)\n"
  "Quelle aller Preise: sonderpreis-baumarkt.de (Händlerseite), Stand 16.11.2026, inkl. MwSt. Preise können im Markt abweichen. "
  "Feuerwerk der Kategorie F2 nur für Erwachsene ab 18. Verkauf an Privatpersonen nur 29. bis 31.12. Welches Urteil seht ihr anders?\n", encoding="utf-8")
print("written", [f.name for f in out.iterdir()], len(text))
