import sys, json
sys.path.insert(0, r"C:\Users\L14\Documents\Programming\media-house\scratch\handoff")
from rlib import *
r = resolve(); pm = r.GetProjectManager()
def dump(name):
    cur = pm.GetCurrentProject()
    if cur.GetName() != name:
        pm.SaveProject(); pm.CloseProject(cur); assert pm.LoadProject(name)
    p = pm.GetCurrentProject(); t = p.GetCurrentTimeline(); out = {}
    for kind in ("video", "audio"):
        for i in range(1, t.GetTrackCount(kind) + 1):
            items = t.GetItemListInTrack(kind, i)
            out[f"{kind[0]}{i}"] = dict(name=t.GetTrackName(kind, i), locked=t.GetIsTrackLocked(kind, i),
                items=[(x.GetStart(), x.GetEnd(), x.GetSourceStartFrame(), x.GetSourceEndFrame(), x.GetClipEnabled(), x.GetName(), x.GetClipColor(), len(x.GetLinkedItems())) for x in items])
    return out
a = dump("MH Handoff C0 baseline"); b = dump("MH Handoff C1")
print("page", r.GetCurrentPage())
same = True
for k in a:
    pa = [x[:5] for x in a[k]["items"]]; pb = [x[:5] for x in b[k]["items"]]
    if pa != pb: same = False; print("DIFF positions", k, len(pa), len(pb))
print("clip positions/source/enabled identical:", same, "tracks:", len(a), len(b))
for k in b:
    it = b[k]["items"]
    print(k, repr(b[k]["name"]), "locked", a[k]["locked"], "->", b[k]["locked"], "n", len(it),
          "colors", sorted({x[6] for x in it}), "ex:", (it[0][5][:42] if it else ""), "| base ex:", (a[k]["items"][0][5][:20] if a[k]["items"] else ""))
print("linked pairs base/new:", sum(x[7]>0 for k in a for x in a[k]["items"]), sum(x[7]>0 for k in b for x in b[k]["items"]))
