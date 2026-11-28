import sys; sys.path.insert(0, r"C:\Users\L14\Documents\Programming\media-house\scratch\handoff")
from rlib import *
r = resolve(); pm = r.GetProjectManager(); p = project(); name = p.GetName(); print(name)
t = p.GetCurrentTimeline()
a = t.GetItemListInTrack("video", 1)[0]; b = t.GetItemListInTrack("audio", 6)[0]; c = t.GetItemListInTrack("video", 6)[0]
print("before", a.GetName()[:20], "|", b.GetName()[:20], "|", c.GetName()[:30])
print(a.SetName("ZZ test v1"), b.SetName("ZZ test sfx"), a.GetName(), b.GetName())
pm.SaveProject(); pm.CloseProject(p); p = pm.LoadProject(name); t = p.GetCurrentTimeline()
a = t.GetItemListInTrack("video", 1)[0]; b = t.GetItemListInTrack("audio", 6)[0]
print("after reload", a.GetName()[:30], "|", b.GetName()[:30])
