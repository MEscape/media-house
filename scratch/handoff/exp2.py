import sys; sys.path.insert(0, r"C:\Users\L14\Documents\Programming\media-house\scratch\handoff")
from rlib import *
p = project("MH_HANDOFF_BASELINE"); t = p.GetCurrentTimeline()
print("lock retest", t.SetTrackLock("audio", 3, True)); time.sleep(0.5); print(" read", t.GetIsTrackLocked("audio", 3))
t.SetTrackLock("audio", 3, False)
# link read-back
v = t.GetItemListInTrack("video", 1); a = t.GetItemListInTrack("audio", 1)
print("V1[0] linked:", [(x.GetTrackTypeAndIndex(), x.GetStart()) for x in v[0].GetLinkedItems()])
print("A3 music linked:", len(t.GetItemListInTrack("audio", 3)[0].GetLinkedItems()))
# BASELINE ripple delete V1 clip #2 (index 1), nothing locked
before = snap(t)
print("ripple delete V1 clip 2:", t.DeleteClips([v[1]], True))
after = snap(t)
for l in diff(before, after): print(" ", l)
