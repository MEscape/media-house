import sys
from pathlib import Path
from media_house.core.infrastructure.system_clock import SystemClock
from media_house.modules.production_project.application.projects import ProjectCatalog
from media_house.modules.production_project.application.story_step import EditScript, LintScript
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
pid = next(s.project_id for s in projects.list() if s.title == "Pyroteam-Store Bestell-Video")
text = Path(sys.argv[1]).read_text(encoding="utf-8")
if len(sys.argv) > 2 and sys.argv[2] == "apply":
    r = EditScript(projects, style, RecordPreference(style_store, clock), clock, None).set_text(pid, text, sys.argv[3] if len(sys.argv) > 3 else "Revision")
    if isinstance(r, Err): raise SystemExit(r.error.user_message)
rep = LintScript(projects, style).execute(pid)
lint = rep.value
c = lint.craft
print("craft", c.score, c.verdict, {k.key: k.score for k in c.criteria}, "minutes", c.measures.minutes if hasattr(c.measures,'minutes') else c.measures)
for f in lint.findings:
    if f.rule_id.startswith("facts.unverified"): continue
    print(f"[{f.severity.value}] {f.rule_id} {f.where}: {f.message[:160]} | quote={f.quote!r}")
