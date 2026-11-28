import sys; sys.path.insert(0, r"C:\Users\L14\Documents\Programming\media-house\scratch\handoff")
from rlib import *
for label, locks in (("lockmusic", [("audio",3),("audio",4)]), ("lockmusic_sfx", [("audio",3),("audio",4),("audio",6)])):
    p, t = fresh(label)
    print("==", label, "timelines:", p.GetTimelineCount(), t.GetName())
    for k, i in locks: print(" lock", k, i, t.SetTrackLock(k, i, True), "readback", t.GetIsTrackLocked(k, i))
    v = t.GetItemListInTrack("video", 1)
    before = snap(t)
    print(" ripple delete:", t.DeleteClips([v[1]], True))
    for l in diff(before, snap(t)): print("  ", l)
