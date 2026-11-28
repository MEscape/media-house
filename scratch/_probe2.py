import os, sys
api = r"C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting"
os.environ["RESOLVE_SCRIPT_API"] = api
os.environ["RESOLVE_SCRIPT_LIB"] = r"C:\Program Files\Blackmagic Design\DaVinci Resolve\fusionscript.dll"
sys.path.append(api + r"\Modules")
import DaVinciResolveScript as dvr
r = dvr.scriptapp("Resolve")
p = r.GetProjectManager().GetCurrentProject()
t = p.GetCurrentTimeline()
print("TL", t.GetName(), t.GetStartFrame(), t.GetEndFrame())
print("markers", len(t.GetMarkers()))
for f, m in sorted(t.GetMarkers().items())[:12]:
    print("  M", f, m.get("color"), m.get("name"), "|", (m.get("note") or "")[:70])
for kind in ("video", "audio"):
    for ti in range(1, t.GetTrackCount(kind) + 1):
        for it in t.GetItemListInTrack(kind, ti)[:5]:
            mp = it.GetMediaPoolItem()
            print(kind[0], ti, it.GetStart(), it.GetEnd(), it.GetDuration(), "src", it.GetSourceStartFrame(), it.GetSourceEndFrame(),
                  repr(it.GetName())[:40], "color=", it.GetClipColor(), "flags=", it.GetFlagList(),
                  "mk=", len(it.GetMarkers()), "enabled=", it.GetClipEnabled())
