"""Import the owner's photos into My Reaction Library and generate the pose collection."""
import sys, time
from pathlib import Path
sys.path.insert(0, "scratch/studio")
from boot import start
from media_house.modules.thumbnail_design.application.contracts import POSES, ReactionLibrary
from media_house.shared.concurrency import JobContext
from media_house.shared.errors import Err

app = start()
try:
    lib = app.container.resolve(ReactionLibrary)
    ctx = JobContext.detached()
    photos = [Path(f"C:/Users/L14/Pictures/GOPR{n}.JPG") for n in (1997, 1993, 1994, 1995, 1996)]
    imported = lib.import_photos(photos, ctx)
    if isinstance(imported, Err):
        sys.exit(f"import failed: {imported.error}")
    for e in imported.value:
        print("photo", e.info.asset_id, e.info.name, e.info.expression.value, e.info.gaze.value)
    t = time.time()
    poses = [p.pose_id for p in POSES]
    out = lib.generate(poses, ctx)
    if isinstance(out, Err):
        sys.exit(f"generate failed: {out.error}")
    for e in out.value.made:
        print("made", e.info.asset_id, e.info.name, e.path)
    for label, why in out.value.failed:
        print("FAILED", label, why)
    print("seconds", round(time.time() - t))
finally:
    app.shutdown()
