import sys; sys.path.insert(0, r"C:\Users\L14\Documents\Programming\media-house\scratch\handoff")
from rlib import *
p = project(); t = p.GetCurrentTimeline(); print(p.GetName())
for kind, i in (("video",1),("video",2),("audio",1),("audio",3),("audio",6),("video",4)):
    for x in t.GetItemListInTrack(kind, i)[:2]:
        mp = x.GetMediaPoolItem()
        print(kind[0], i, repr(x.GetName()), "| pool:", mp.GetName() if mp else None, "|", (mp.GetClipProperty("File Path") if mp else "")[-60:])
