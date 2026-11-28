"""The handoff: how a built timeline presents itself to the person who edits it next.

Pure rules, no Resolve calls. They answer three questions the editor has when the project opens:

* what is this clip?   a readable name and a colour by what the track holds;
* what can I break?    music and ambience run under the whole piece and are LOCKED, so a ripple
  delete of a dialogue gap closes the gap in picture, speech, sound effects and graphics but never
  cuts a hole in the music (Resolve ripples every unlocked track; ``Timeline.SetTrackLock`` is the
  only guard the scripting API offers, and it only takes effect on the Edit page);
* is it still right?   ``check_handoff`` reads a snapshot of the live timeline and says, per rule,
  whether the project is as handed over.

A lock or a colour a person changed later is theirs: the adapter writes them when it creates the
timeline and never again.
"""

from itertools import pairwise

from media_house.modules.resolve_adapter.domain.live import LiveItem, TimelineSnapshot
from media_house.modules.resolve_adapter.domain.report import CheckRecord
from media_house.modules.resolve_adapter.domain.translate import Expected, ExpectedItem
from media_house.modules.resolve_adapter.domain.values import Area, Verification

#: Picture and its own sound are cut at different precision (the sound at the sample, the picture
#: at the frame): a linked pair may differ by this many frames at either end.
PAIR_TOLERANCE = 1
#: A head or tail of unused source shorter than this is no room to extend a cut.
MIN_HANDLE_FRAMES = 6


def _live_by_element(
    expected: Expected, snapshot: TimelineSnapshot, element_item: dict[str, str]
) -> dict[str, tuple[ExpectedItem, LiveItem]]:
    found: dict[str, tuple[ExpectedItem, LiveItem]] = {}
    for item in expected.items:
        live = snapshot.item(element_item.get(item.element_id, "")) or snapshot.item_for(
            item.element_id
        )
        if live is not None:
            found[item.element_id] = (item, live)
    return found


def check_handoff(
    expected: Expected,
    snapshot: TimelineSnapshot,
    element_item: dict[str, str],
    handles: dict[str, tuple[int, int]],
) -> tuple[CheckRecord, ...]:
    """Every handoff rule against the live timeline.

    ``handles`` maps an element id to the frames of unused source before and after the clip (only
    where the file's length is known)."""
    pairs = _live_by_element(expected, snapshot, element_item)
    return (
        _locks(expected, snapshot),
        _names_and_colors(pairs),
        _links(expected, pairs, snapshot),
        _music_independent(expected, pairs, snapshot),
        _primary_continuity(expected, pairs),
        _handles(expected, handles),
        _empty_tracks(expected, snapshot),
    )


def _locks(expected: Expected, snapshot: TimelineSnapshot) -> CheckRecord:
    want = [t for t in expected.tracks if t.lock]
    if not want:
        return CheckRecord(Area.TRACK, "handoff: locked layers", Verification.NOT_CHECKED, "none")
    wrong = [
        t.name
        for t in want
        if (live := snapshot.track(t.kind, t.index)) is not None and not live.locked
    ]
    if wrong:
        return CheckRecord(
            Area.TRACK,
            "handoff: locked layers",
            Verification.FAILED,
            "not locked (a lock needs the Edit page; or a person unlocked it): " + ", ".join(wrong),
        )
    return CheckRecord(
        Area.TRACK,
        "handoff: locked layers",
        Verification.VERIFIED,
        ", ".join(t.name for t in want) + " locked: a ripple delete leaves them in place",
    )


def _names_and_colors(pairs: dict[str, tuple[ExpectedItem, LiveItem]]) -> CheckRecord:
    wrong_color = [
        e for e, (item, live) in pairs.items() if item.color and live.color != item.color
    ]
    wrong_name = [e for e, (item, live) in pairs.items() if item.label and live.name != item.label]
    total = len(pairs)
    if not total:
        return CheckRecord(Area.CLIP, "handoff: clip names and colours", Verification.NOT_CHECKED)
    if wrong_color or wrong_name:
        return CheckRecord(
            Area.CLIP,
            "handoff: clip names and colours",
            Verification.PARTIALLY_VERIFIED,
            f"{len(wrong_name)} names and {len(wrong_color)} colours of {total} differ "
            "(renamed or recoloured by a person, or not applied)",
        )
    return CheckRecord(
        Area.CLIP,
        "handoff: clip names and colours",
        Verification.VERIFIED,
        f"{total} clips named and coloured by role",
    )


def _links(
    expected: Expected,
    pairs: dict[str, tuple[ExpectedItem, LiveItem]],
    snapshot: TimelineSnapshot,
) -> CheckRecord:
    wanted = {frozenset({i.element_id, i.link}) for i in expected.items if i.link}
    if not wanted:
        return CheckRecord(Area.AUDIO, "handoff: picture and sound", Verification.NOT_CHECKED)
    broken: list[str] = []
    off: list[str] = []
    for pair in wanted:
        a, b = sorted(pair)
        if a not in pairs or b not in pairs:
            continue
        (_, la), (_, lb) = pairs[a], pairs[b]
        if lb.item_id not in la.linked or la.item_id not in lb.linked:
            broken.append(a)
        elif (
            abs(la.start - lb.start) > PAIR_TOLERANCE
            or abs(la.duration - lb.duration) > PAIR_TOLERANCE
        ):
            off.append(a)
    if broken or off:
        return CheckRecord(
            Area.AUDIO,
            "handoff: picture and sound",
            Verification.FAILED,
            f"{len(broken)} pairs not linked, {len(off)} pairs out of step"
            + (f" (first: {(broken or off)[0]})" if broken or off else ""),
        )
    return CheckRecord(
        Area.AUDIO,
        "handoff: picture and sound",
        Verification.VERIFIED,
        f"{len(wanted)} pairs linked, in step within {PAIR_TOLERANCE} frame",
    )


def _music_independent(
    expected: Expected,
    pairs: dict[str, tuple[ExpectedItem, LiveItem]],
    snapshot: TimelineSnapshot,
) -> CheckRecord:
    roles = {(t.kind, t.index): t.role for t in expected.tracks}
    coupled = [
        e
        for e, (item, live) in pairs.items()
        if roles.get((item.kind, item.track_index)) in {"music", "ambience", "sfx"} and live.linked
    ]
    if coupled:
        return CheckRecord(
            Area.AUDIO,
            "handoff: independent audio",
            Verification.FAILED,
            f"{len(coupled)} music/ambience/effect clips are linked to something: {coupled[0]}",
        )
    return CheckRecord(
        Area.AUDIO,
        "handoff: independent audio",
        Verification.VERIFIED,
        "music, ambience and effects are linked to no picture or dialogue",
    )


def _primary_continuity(
    expected: Expected, pairs: dict[str, tuple[ExpectedItem, LiveItem]]
) -> CheckRecord:
    primary = {t.index for t in expected.tracks if t.kind == "video" and t.role == "primary"}
    lives = sorted(
        (
            live
            for item, live in pairs.values()
            if item.kind == "video" and item.track_index in primary
        ),
        key=lambda i: i.start,
    )
    problems: list[str] = []
    for before, after in pairwise(lives):
        if after.start != before.end:
            kind = "gap" if after.start > before.end else "overlap"
            problems.append(f"{kind} of {abs(after.start - before.end)} frames at {before.end}")
    if problems:
        return CheckRecord(
            Area.CLIP,
            "handoff: main picture is continuous",
            Verification.PARTIALLY_VERIFIED,
            f"{len(problems)} joins not flush: " + "; ".join(problems[:3]),
        )
    return CheckRecord(
        Area.CLIP,
        "handoff: main picture is continuous",
        Verification.VERIFIED,
        f"{len(lives)} clips, every join flush",
    )


def _handles(expected: Expected, handles: dict[str, tuple[int, int]]) -> CheckRecord:
    cuttable = [i for i in expected.items if i.kind == "video" and i.element_id in handles] or []
    if not cuttable:
        return CheckRecord(Area.CLIP, "handoff: source handles", Verification.NOT_CHECKED)
    tight = sorted(
        (min(handles[i.element_id]), i.element_id)
        for i in cuttable
        if min(handles[i.element_id]) < MIN_HANDLE_FRAMES
    )
    detail = f"{len(cuttable) - len(tight)} of {len(cuttable)} picture clips have at least "
    detail += f"{MIN_HANDLE_FRAMES} frames of source on both sides"
    if tight:
        detail += f"; tightest: {tight[0][1]} ({tight[0][0]} frames)"
    return CheckRecord(
        Area.CLIP,
        "handoff: source handles",
        Verification.VERIFIED,
        detail,
    )


def _empty_tracks(expected: Expected, snapshot: TimelineSnapshot) -> CheckRecord:
    used = {(i.kind, i.track_index) for i in expected.items}
    empty = [t.name for t in expected.tracks if (t.kind, t.index) not in used]
    return CheckRecord(
        Area.TRACK,
        "handoff: empty tracks",
        Verification.VERIFIED,
        (
            "kept as ready lanes for what an editor adds: " + ", ".join(empty)
            if empty
            else "no empty track"
        ),
    )


def handle_frames(left_offset: int, used: int, media_frames: int | None) -> tuple[int, int] | None:
    """Unused source before and after a clip, in frames of its file; ``None`` if the file's
    length is unknown."""
    if media_frames is None:
        return None
    return max(0, left_offset), max(0, media_frames - left_offset - used)
