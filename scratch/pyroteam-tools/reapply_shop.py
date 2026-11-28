import importlib.util, sys, shutil
from pathlib import Path
from datetime import datetime
spec = importlib.util.spec_from_file_location("planner", "scripts/plan_video_from_brief.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
from media_house.shared.filesystem.paths import AppPaths
home = AppPaths.for_user().data_dir
db = home / "production_project.db"
shutil.copy2(db, home / f"production_project.db.bak-{datetime.now():%Y%m%d-%H%M%S}-pre-reapply")
from media_house.core.infrastructure.system_clock import SystemClock
from media_house.modules.production_project.application.projects import ProjectCatalog
from media_house.modules.production_project.application.story_step import EditFacts
from media_house.modules.production_project.infrastructure.sqlite_store import SqliteProjectStore
clock = SystemClock()
projects = ProjectCatalog(SqliteProjectStore(db), clock)
pid = next(s.project_id for s in projects.list() if s.title == "Pyroteam-Store Bestell-Video")
left = m.apply_shop_data(projects, EditFacts(projects, clock), pid, Path("scratch/pyroteam-shop/shop-data.json"))
p = m.value(projects.get(pid))
print("not placed:", left, "| facts", len(p.facts), "| slots filled", sum(1 for s in p.slots if s.filled), "of", len(p.slots))
