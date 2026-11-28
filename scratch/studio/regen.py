"""Tag the owner's photos (direction, profiles) and regenerate poses with the edit method."""
import sys, time
from dataclasses import replace
sys.path.insert(0, "scratch/studio")
from boot import start
from media_house.modules.thumbnail_design.application.contracts import Gaze, ReactionKind, ReactionLibrary
from media_house.shared.concurrency import JobContext
from media_house.shared.errors import Err
TAGS = {"GOPR1993": (Gaze.CAMERA, ()), "GOPR1997": (Gaze.LEFT, ()), "GOPR1996": (Gaze.RIGHT, ()),
        "GOPR1994": (Gaze.LEFT, ("profile",)), "GOPR1995": (Gaze.RIGHT, ("profile",))}
POSES = ["shocked_hands_head_r", "pointing_r", "mouth_open_r", "excited_fists", "suspicious_r",
         "confused_shrug", "laughing", "scared_l", "pointing_l", "shocked_hands_head_l"]
app = start()
try:
    lib = app.container.resolve(ReactionLibrary)
    for e in lib.entries():
        if e.info.kind is ReactionKind.ORIGINAL and e.info.name in TAGS:
            gaze, labels = TAGS[e.info.name]
            lib.update(replace(e.info, gaze=gaze, labels=labels)); print("tagged", e.info.name, gaze.value, labels)
    t = time.time()
    out = lib.generate(POSES, JobContext.detached())
    if isinstance(out, Err): sys.exit(f"failed: {out.error}")
    for e in out.value.made: print("made", e.info.asset_id, e.info.name, e.path)
    for label, why in out.value.failed: print("NOT MADE", label, why)
    print("seconds", round(time.time() - t))
finally:
    app.shutdown()
