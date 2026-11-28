"""Read-only look at the open Resolve project: timelines, tracks, clip counts, links, colors."""

import json
import os
import sys

api = r"C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting"
os.environ["RESOLVE_SCRIPT_API"] = api
os.environ["RESOLVE_SCRIPT_LIB"] = r"C:\Program Files\Blackmagic Design\DaVinci Resolve\fusionscript.dll"
sys.path.append(api + r"\Modules")
import DaVinciResolveScript as dvr  # noqa: E402

r = dvr.scriptapp("Resolve")
print("resolve", r.GetVersionString() if r else None, r.GetProductName() if r else None)
pm = r.GetProjectManager()
print("projects", pm.GetProjectsInCurrentFolder())
p = pm.GetCurrentProject()
print("current", p.GetName() if p else None)
if p:
    n = p.GetTimelineCount()
    for i in range(1, n + 1):
        t = p.GetTimelineByIndex(i)
        print("TL", i, t.GetName(), t.GetStartFrame(), t.GetEndFrame(), t.GetSetting("timelineFrameRate"))
        for kind in ("video", "audio"):
            for ti in range(1, t.GetTrackCount(kind) + 1):
                items = t.GetItemListInTrack(kind, ti)
                print(
                    " ",
                    kind,
                    ti,
                    repr(t.GetTrackName(kind, ti)),
                    "n=",
                    len(items),
                    "locked=",
                    t.GetIsTrackLocked(kind, ti),
                    "sub=",
                    t.GetTrackSubType(kind, ti) if kind == "audio" else "",
                )
