import sys; sys.path.insert(0, r"C:\Users\L14\Documents\Programming\media-house\scratch\handoff")
from rlib import *
p = project(); t = p.GetCurrentTimeline()
x = t.GetItemListInTrack("audio", 6)[1]
for n in ("Sfx - Dry pop up", "Sfx Dry pop up @ x", "Sfx Dry 00:00:00.047", "Sfx Dry 00.047", "Sfx \u00b7 Dry", "A \u00e4 b", "A / b", "x"*80, "x"*40):
    print(ascii(n), x.SetName(n), "->", ascii(x.GetName())[:50])
