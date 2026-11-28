# Resolve handoff: a timeline the next editor can touch safely

Task: make the DaVinci Resolve project the pipeline delivers easy, safe and predictable to edit by hand,
without changing the video (clips, timing, look, sound). Scope: `resolve_adapter` only. Rule from the
owner (2026-11-20): improve the system, never hand-edit Resolve.

Environment: Resolve Studio 21.1.0.14, Windows, scripting through `uv.exe` Python. Test material: the
Pyroteam Short (v34 build, timeline `e64814554f64`, 65 picture + 38 sound clips, 7 video + 6 audio tracks).

## 1. Baseline (cycle 1): what the delivered project was, measured

Read from the live project (`MH Pyroteam Store Short v27`, same adapter code as today):

| Finding | Evidence |
| --- | --- |
| Tracks already follow roles (V1 primary, V2 cover/B-roll, V3-V6 graphics lanes, V7 captions, V8 overlays, A1 dialogue, A3/A4 music + crossfade lane, A6 effects) and are named | `GetTrackName` |
| Clips are called by a 32-character file hash, not by what they are | `GetName` on every item |
| No clip colour, no flag; every clip carries a tag marker | `GetClipColor` empty, `GetMarkers` 1 per clip |
| Nothing is locked: **one ripple delete of one dialogue clip moved the music, the effects, the graphics lanes and the captions** (all 9 tracks with clips changed) | `Timeline.DeleteClips([clip], True)` on a copy, before/after diff |
| Picture and its sound are linked, music/effects are linked to nothing | `TimelineItem.GetLinkedItems` |
| Sources are placed from the full media file, so handles exist whenever the cut is not at the file's edge | source in 42, 932, 1499 ... |

The pain the owner described is real and reproducible: Resolve ripples **every unlocked track**.

## 2. What Resolve's scripting can and cannot do (measured on 21.1)

| Wanted | API | Result |
| --- | --- | --- |
| Lock a track | `SetTrackLock` | Answers `True` on every page, **takes effect only on the Edit page** (read-back `GetIsTrackLocked` was `False` on Deliver). Locked music stayed in place under a ripple delete. |
| Auto Select / sync lock per track | none | Not scriptable. |
| Track colour | none | Not scriptable. Clip colours are (`SetClipColor`). |
| Name a clip | `TimelineItem.SetName` | Works, read back. |
| Read links | `TimelineItem.GetLinkedItems` | Works (the old report said "the link cannot be read back"). |
| Ripple delete | `Timeline.DeleteClips(items, True)` | Works: used for the tests. |
| Move, trim, extend, range delete | none | GUI only. |
| Fades | `TimelineItem.SetFades` | New in 21.1 (not used here; the mix owns fades). |

## 2b. Options compared (cycle 2)

| Option | Keeps music out of a ripple | Keeps related things together | Cost / risk | Verdict |
| --- | --- | --- | --- | --- |
| A. Lock the continuous layers (music, ambience) | yes (measured) | yes: dialogue, picture, effects, graphics still ripple together | one click to unlock the music; lock only works on Edit page | **chosen** |
| B. Put music in a compound clip / nested timeline | yes | n/a | hides the music, opening it to change a track is slower; no API to open a compound's insides; breaks the mix engine's layout | rejected |
| C. Lock everything but the clip being edited | yes | no: kills ripple, which the owner wants kept | editor must unlock 10 tracks per edit | rejected |
| D. Import through FCPXML/OTIO/DRT to get track flags | unknown | unknown | new export path, loses what the adapter verifies (clip tags, Fusion keyframes) | rejected (not worth the risk) |
| E. Make music one clip | helps nothing by itself | n/a | the crossfade lane is the design of `music_and_sound_design` | rejected, kept as is |

## 3. Architecture (what was built)

`resolve_adapter/domain/handoff.py`, `domain/appearance.py`, wired in `application/execution.py`
(`_tracks`, `_unlock_layers`, `_lock_layers`, `_style`, `_handles`, `verify`), `ports.py`/`scripting.py`
(`open_page`, `lock_track`, `style_items`, colour and links in `LiveItem`).

1. Open the Edit page (a lock needs it).
2. Name and colour clips by role: names come from the builder (`Dialogue · file @ 00:01.2`).
3. Lock the continuous layers (`lock_roles`: music, ambience) after everything is placed.
4. Read it all back and report `handoff: ...` checks: locks, names and colours, picture/sound linked and in
   step, independent audio, flush main picture, source handles, empty lanes.

Written once: a run that updates an existing timeline unlocks its own locked layers to place clips, locks them
again, never relocks a layer a person unlocked, never recolours or renames.

Config: `ResolveAdapterConfig.handoff` (default on), `lock_roles`.

*(The remaining sections are filled in as the cycles complete.)*
