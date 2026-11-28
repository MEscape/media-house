import sys; sys.path.insert(0, r"C:\Users\L14\Documents\Programming\media-house\scratch\handoff")
from rlib import *
p = project(); t = p.GetCurrentTimeline()
for kind, i in (("video",1),("video",2),("audio",1),("audio",3),("audio",6)):
    x = t.GetItemListInTrack(kind, i)[0]
    print(kind[0], i, [ (m["name"], m["note"]) for m in x.GetMarkers().values()])
