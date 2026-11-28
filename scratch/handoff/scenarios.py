"""API-level manual-edit scenarios against a COPY of a Resolve project (Resolve's own ripple engine).

    uv.exe run --no-sync python scratch/handoff/scenarios.py "<project>" <label>

Copies the project (export + import as MH_HANDOFF_<label>), then performs ripple deletes the way an
editor's Ripple Delete does, and reports what happened to music, effects, pairs and the main picture.
Drag, trim and range edits need the GUI and are NOT covered here.
"""
import json, sys
sys.path.insert(0, r"C:\Users\L14\Documents\Programming\media-house\scratch\handoff")
from rlib import *

SRC, LABEL = sys.argv[1], sys.argv[2]
OUT = r"C:\Users\L14\Documents\Programming\media-house\scratch\handoff\results_%s.json" % LABEL

def copy(src, label):
    r = resolve(); pm = r.GetProjectManager()
    cur = pm.GetCurrentProject()
    if cur is None or cur.GetName() != src:
        if cur: pm.SaveProject(); pm.CloseProject(cur)
        assert pm.LoadProject(src), f"cannot open {src}"
    drp = rf"C:\Users\L14\Documents\Programming\media-house\scratch\handoff\copy_{label}.drp"
    assert pm.ExportProject(src, drp, True)
    cur = pm.GetCurrentProject(); pm.SaveProject(); pm.CloseProject(cur)
    name = f"MH_HANDOFF_{label}"
    if name in pm.GetProjectsInCurrentFolder().values(): pm.DeleteProject(name)
    assert pm.ImportProject(drp, name)
    p = pm.LoadProject(name); t = p.GetCurrentTimeline() or p.GetTimelineByIndex(1)
    p.SetCurrentTimeline(t); r.OpenPage("edit"); time.sleep(1.5)
    return p, t

def layout(t):
    """names of tracks, items by track as (start, end, uid, name), locks."""
    tracks = {}
    for kind in ("video", "audio"):
        for i in range(1, t.GetTrackCount(kind) + 1):
            tracks[(kind, i)] = dict(name=t.GetTrackName(kind, i), locked=t.GetIsTrackLocked(kind, i),
                items=[(x.GetStart(), x.GetEnd(), x.GetUniqueId(), x.GetName()) for x in t.GetItemListInTrack(kind, i)])
    return tracks

def role_tracks(tracks, word):
    return [k for k, v in tracks.items() if word.lower() in v["name"].lower()]

def metrics(before, after):
    m = {}
    music = role_tracks(before, "music") + role_tracks(before, "ambience")
    m["music_intact"] = all([(a[0], a[1]) for a in before[k]["items"]] == [(a[0], a[1]) for a in after[k]["items"]] for k in music)
    m["music_clips"] = (sum(len(before[k]["items"]) for k in music), sum(len(after[k]["items"]) for k in music))
    sfx = role_tracks(before, "effects")
    m["sfx_clips"] = (sum(len(before[k]["items"]) for k in sfx), sum(len(after[k]["items"]) for k in sfx))
    v1 = [k for k in after if k[0] == "video" and "primary" in after[k]["name"].lower()][0]
    a1 = [k for k in after if k[0] == "audio" and "dialogue" in after[k]["name"].lower()][0]
    vs = sorted(after[v1]["items"]); as_ = sorted(after[a1]["items"])
    m["v1_gaps_after"] = [(vs[i][1], vs[i+1][0]) for i in range(len(vs)-1) if vs[i+1][0] != vs[i][1]]
    # every A1 clip has a V1 clip within 1 frame at its start
    starts = [x[0] for x in vs]
    m["a1_orphans"] = [a[0] for a in as_ if not any(abs(a[0]-s) <= 1 for s in starts)]
    m["timeline_len"] = (max((x[1] for k in before for x in before[k]["items"]), default=0),
                         max((x[1] for k in after for x in after[k]["items"]), default=0))
    moved = {}
    for k in before:
        b = {x[2]: x for x in before[k]["items"]}; a = {x[2]: x for x in after[k]["items"]}
        gone = [u for u in b if u not in a]
        shifted = [u for u in b if u in a and (b[u][0], b[u][1]) != (a[u][0], a[u][1])]
        added = [u for u in a if u not in b]
        if gone or shifted or added:
            moved[f"{k[0][0]}{k[1]} {before[k]['name'][:24]}"] = dict(removed=len(gone), shifted=len(shifted), added=len(added))
    m["touched_tracks"] = moved
    return m

def delete_clip(t, kind, track_i, n, ripple=True):
    items = t.GetItemListInTrack(kind, track_i)
    return t.DeleteClips([items[n]], ripple)

def main():
    p, t = copy(SRC, LABEL)
    res = dict(project=SRC, copy=p.GetName(), start=layout(t))
    prim = [k for k, v in res["start"].items() if k[0] == "video" and "primary" in v["name"].lower()][0][1]
    cover = [k for k, v in res["start"].items() if k[0] == "video" and "cover" in v["name"].lower()][0][1]
    steps = [("A/F1 ripple delete main-picture clip #3 (pair removed)", "video", prim, 2),
             ("C ripple delete a cover/B-roll clip #2", "video", cover, 1),
             ("F2 ripple delete main-picture clip #5", "video", prim, 4),
             ("F3 ripple delete main-picture clip #2", "video", prim, 1)]
    res["steps"] = []
    for label, kind, ti, n in steps:
        before = layout(t)
        try: ok = delete_clip(t, kind, ti, n)
        except Exception as e: ok = f"error {e}"
        after = layout(t)
        res["steps"].append(dict(step=label, ok=ok, **metrics(before, after)))
        print("==", label, "ok=", ok)
        mm = res["steps"][-1]
        for k in ("music_intact", "music_clips", "sfx_clips", "v1_gaps_after", "a1_orphans", "timeline_len"): print("  ", k, mm[k])
        for k, v in mm["touched_tracks"].items(): print("   touched", k, v)
    res["end"] = layout(t)
    json.dump(res, open(OUT, "w"), indent=1)
    print("saved", OUT)
main()
