import os, sys, json
api = r"C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting"
os.environ["RESOLVE_SCRIPT_API"] = api
os.environ["RESOLVE_SCRIPT_LIB"] = r"C:\Program Files\Blackmagic Design\DaVinci Resolve\fusionscript.dll"
sys.path.append(api + r"\Modules")
import DaVinciResolveScript as dvr
r = dvr.scriptapp("Resolve"); pm = r.GetProjectManager()
src = "MH Pyroteam Store Short v27"; dst = "MH_HANDOFF_BASELINE"
drp = r"C:\Users\L14\Documents\Programming\media-house\scratch\handoff\base.drp"
cur = pm.GetCurrentProject()
print("cur", cur.GetName())
if cur.GetName() != src:
    pm.SaveProject(); pm.CloseProject(cur); cur = pm.LoadProject(src)
print("export", pm.ExportProject(src, drp, True))
print("import", pm.ImportProject(drp, dst))
p = pm.LoadProject(dst); print("loaded", p.GetName())
t = p.GetCurrentTimeline() or p.GetTimelineByIndex(1)
p.SetCurrentTimeline(t)
it = t.GetItemListInTrack("video", 1)[0]
print("item methods:", [m for m in dir(it) if not m.startswith("_")])
print("SetName", it.SetName("TEST name"), "->", it.GetName())
print("SetClipColor", it.SetClipColor("Blue"), it.GetClipColor())
print("lock", t.SetTrackLock("audio", 3, True), t.GetIsTrackLocked("audio", 3))
print("tl methods:", [m for m in dir(t) if not m.startswith("_")])
