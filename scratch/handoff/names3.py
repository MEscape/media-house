import sys; sys.path.insert(0, r"C:\Users\L14\Documents\Programming\media-house\scratch\handoff")
from rlib import *
r = resolve(); pm = r.GetProjectManager(); cur = pm.GetCurrentProject()
print("current", cur.GetName() if cur else None)
if not cur or cur.GetName() != "MH Handoff C1":
    if cur: pm.SaveProject(); pm.CloseProject(cur)
    assert pm.LoadProject("MH Handoff C1")
p = pm.GetCurrentProject(); t = p.GetCurrentTimeline()
for kind in ("video","audio"):
    for i in range(1, t.GetTrackCount(kind)+1):
        its = t.GetItemListInTrack(kind, i)
        named = [x for x in its if x.GetMediaPoolItem() and x.GetName() != x.GetMediaPoolItem().GetName()]
        print(kind[0], i, len(its), "renamed:", len(named), "fusion:", sum(1 for x in its if x.GetFusionCompCount()))
