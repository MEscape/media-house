from dataclasses import replace
from media_house.core.infrastructure.system_clock import SystemClock
from media_house.modules.production_project.application.projects import ProjectCatalog
from media_house.modules.production_project.application.final_step import BuildMetadata, CheckGate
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
# independent video: not sponsored; drop two quoted phrases the reader took for mandatory lines
def unsponsor(p):
    keep = tuple(e for e in p.brief.mandatory if e.text not in ("im Vorjahr hieß es", "Das 1,99-€-Ding") and e.kind != "link")
    return replace(p, settings=replace(p.settings, sponsored=False), brief=replace(p.brief, mandatory=keep))
projects.update(pid, unsponsor, audit=("settings_fix", "independent video: sponsored=False; 3 misread mandatory elements removed"))
r = BuildMetadata(projects, style, clock).execute(pid)
print("metadata", "ok" if not isinstance(r, Err) else r.error.user_message)
drop = ("im Vorjahr hieß es", "Das 1,99-€-Ding", "Zur Aktion:", "{TRACKING_LINK}")
def clean(p):
    lines = []
    for ln in p.metadata.description.splitlines():
        if ln.strip().startswith("Bestellzeitraum:"):
            ln = "Verkauf an Privatpersonen: 29. bis 31.12.2026"
        if any(d in ln for d in drop):
            continue
        lines.append(ln)
    text = "\n".join(lines)
    text = text.replace("Preise können im Markt abweichen", "Quelle der Preise: sonderpreis-baumarkt.de (Händlerseite), Stand 16.11.2026, inkl. MwSt.\nPreise können im Markt abweichen")
    while "\n\n\n" in text:
        text = text.replace("\n\n\n", "\n\n")
    return replace(p, metadata=replace(p.metadata, description=text))
projects.update(pid, clean, audit=("metadata_clean", "stray lines removed, source line added"))
p = projects.get(pid).value
d = p.metadata.description
print(d[:260]); print("..."); print(d[d.index("Verkauf an"):])
g = CheckGate(projects, style).execute(pid).value
print("GATE blockers:", len(g.blocking)); [print("  -", f.rule_id, f.where, f.message[:160]) for f in g.findings if f.severity.value == "blocker"]
print("dirty:", [x.value for x in p.dirty])
