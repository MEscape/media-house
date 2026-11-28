"""Small Resolve harness for the handoff experiments (scratch, Windows python)."""
import os, sys, time
api = r"C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting"
os.environ["RESOLVE_SCRIPT_API"] = api
os.environ["RESOLVE_SCRIPT_LIB"] = r"C:\Program Files\Blackmagic Design\DaVinci Resolve\fusionscript.dll"
sys.path.append(api + r"\Modules")
import DaVinciResolveScript as dvr

def resolve(): return dvr.scriptapp("Resolve")

def project(name=None):
    r = resolve(); pm = r.GetProjectManager(); cur = pm.GetCurrentProject()
    if name and (cur is None or cur.GetName() != name):
        raise SystemExit(f"open project is {cur.GetName() if cur else None!r}, not {name!r}")
    return cur

def snap(t):
    """{(kind, track): [(start, end, name, unique id)]} for every item."""
    out = {}
    for kind in ("video", "audio"):
        for ti in range(1, t.GetTrackCount(kind) + 1):
            out[(kind, ti)] = [(i.GetStart(), i.GetEnd(), i.GetName(), i.GetUniqueId())
                               for i in t.GetItemListInTrack(kind, ti)]
    return out

def diff(a, b):
    lines = []
    for key in sorted(set(a) | set(b)):
        ka = {x[3]: x for x in a.get(key, [])}; kb = {x[3]: x for x in b.get(key, [])}
        gone = [ka[u] for u in ka if u not in kb]
        new = [kb[u] for u in kb if u not in ka]
        moved = [(ka[u], kb[u]) for u in ka if u in kb and ka[u][:2] != kb[u][:2]]
        if gone or new or moved:
            lines.append(f"{key[0][0]}{key[1]}: removed={len(gone)} added={len(new)} moved={len(moved)}"
                         + (f" first_move {moved[0][0][:2]}->{moved[0][1][:2]}" if moved else ""))
    return lines or ["(no change)"]

BASE = r"C:\Users\L14\Documents\Programming\media-house\scratch\handoff\base.drp"
_n = [0]
def fresh(label):
    """A new throwaway project from base.drp; returns (project, timeline)."""
    r = resolve(); pm = r.GetProjectManager()
    name = f"MH_HANDOFF_{label}"
    cur = pm.GetCurrentProject()
    if cur and cur.GetName() == name:
        pm.SaveProject(); pm.CloseProject(cur)
    if name in pm.GetProjectsInCurrentFolder().values():
        pm.DeleteProject(name)
    assert pm.ImportProject(BASE, name), "import failed"
    p = pm.LoadProject(name); assert p, "load failed"
    t = p.GetCurrentTimeline() or p.GetTimelineByIndex(1); p.SetCurrentTimeline(t)
    return p, t
