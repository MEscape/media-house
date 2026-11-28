import json
from media_house.core.infrastructure.system_clock import SystemClock
from media_house.modules.production_project.application.projects import ProjectCatalog
from media_house.modules.production_project.application.brief_step import RunRiskPanel
from media_house.modules.production_project.application.material_step import PlanMaterial
from media_house.modules.production_project.application.context_step import BuildContext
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
pid = next(s.project_id for s in projects.list() if s.title == "Pyroteam-Store Bestell-Video")
def run(name, r):
    if isinstance(r, Err):
        print("FAILED", name, "->", r.error.user_message); return None
    print("ok", name); return r.value
from dataclasses import replace
from media_house.modules.production_project.domain.brief_parser import parse_brief
cur = projects.get(pid).value
fresh = parse_brief(cur.brief_text, reference_year=2026)
have = {(e.kind, e.text.casefold()) for e in cur.brief.mandatory}
add = [e for e in fresh.mandatory if (e.kind, e.text.casefold()) not in have]
if add:
    ids = len(cur.brief.mandatory)
    add = [replace(e, element_id=f"m{ids + i + 1:02d}") for i, e in enumerate(add)]
    projects.update(pid, lambda p: replace(p, brief=replace(p.brief, mandatory=(*p.brief.mandatory, *add))), audit=("brief_elements", ", ".join(e.text for e in add)))
    print("added mandatory:", [e.text for e in add])
run("risk panel", RunRiskPanel(projects, style, clock).execute(pid))
run("material plan", PlanMaterial(projects, clock).execute(pid))
run("context", BuildContext(projects, style, clock).execute(pid))
run("metadata", BuildMetadata(projects, style, clock).execute(pid))
p = projects.get(pid).value
print("dirty:", [d.value for d in p.dirty])
print("risks:", len(p.risks)); [print("  -", r.severity.value, r.kind.value, r.where, "|", r.quote[:70]) for r in p.risks[:25]]
print("requirements:", len(p.requirements)); [print("  -", getattr(r, 'name', r)) for r in p.requirements[:6]]
m = p.metadata
if m:
    print("TITLES:", *m.titles, sep="\n  "); print("DESCRIPTION:\n", m.description); print("TAGS:", m.tags)
g = CheckGate(projects, style).execute(pid).value
print("GATE blockers:", len(g.blocking)); [print("  -", f.rule_id, f.where, f.message[:140]) for f in g.findings if f.severity.value == "blocker"]
