import sys; sys.path.insert(0, "scratch/handoff")
from ed import sub
R = "src/media_house/modules/resolve_adapter/"

# --- live.py
sub(R+"domain/live.py", '''    #: Resolve property name -> value, only the ones Resolve answered.
    properties: tuple[tuple[str, float], ...] = ()

    def prop(''', '''    #: Resolve property name -> value, only the ones Resolve answered.
    properties: tuple[tuple[str, float], ...] = ()
    #: The clip colour ("" = none) and the ids of the items it is linked to (picture and sound).
    color: str = ""
    linked: tuple[str, ...] = ()

    def prop(''')
sub(R+"domain/live.py", '''@dataclass(frozen=True, slots=True)
class LiveMarker:''', '''@dataclass(frozen=True, slots=True)
class ItemStyle:
    """The name and colour a clip is handed over with (an empty field is left as it is)."""

    item_id: str
    name: str = ""
    color: str = ""


@dataclass(frozen=True, slots=True)
class LiveMarker:''')

# --- config.py
sub(R+"domain/config.py", '''#: The oldest Resolve the adapter drives (the documented scripting API this was written from).
MIN_RESOLVE_VERSION = (18, 0)
''', '''#: The oldest Resolve the adapter drives (the documented scripting API this was written from).
MIN_RESOLVE_VERSION = (18, 0)

#: Track roles locked on delivery: layers that run under the whole piece. Resolve ripples every
#: unlocked track, so a locked music track is never cut by a ripple delete on the dialogue.
DEFAULT_LOCKED_ROLES: tuple[str, ...] = ("music", "ambience")
''')
sub(R+"domain/config.py", '''    #: Block when a source file is missing or changed since the timeline was built.
    require_media: bool = True
''', '''    #: Hand the timeline over ready to edit: readable clip names and colours by role, the Edit
    #: page open, the continuous layers locked (``lock_roles``). Written once, when the timeline
    #: is made; whatever a person changes afterwards stays.
    handoff: bool = field(default=True, metadata={"label": "Prepare for editing", "group": "handoff"})
    lock_roles: tuple[str, ...] = DEFAULT_LOCKED_ROLES
    #: Block when a source file is missing or changed since the timeline was built.
    require_media: bool = True
''')

# --- translate.py
sub(R+"domain/translate.py", '''    index: int  # Resolve's, 1 = bottom
    name: str
    enabled: bool
''', '''    index: int  # Resolve's, 1 = bottom
    name: str
    enabled: bool
    #: What the track holds (the builder's role) and whether it is locked on delivery.
    role: str = ""
    lock: bool = False
''')
sub(R+"domain/translate.py", '''    #: A recording of the main picture or the cover footage (an auto grade applies to it).
    gradable: bool = False
''', '''    #: A recording of the main picture or the cover footage (an auto grade applies to it).
    gradable: bool = False
    #: What the editor sees: the clip's readable name and its colour (by track role). Not part of
    #: ``fields``: they are written once and never merged, a person's rename or recolour stays.
    label: str = ""
    color: str = ""
''')
sub(R+"domain/translate.py", "    tracks, index_of = _tracks(facts)\n", "    tracks, index_of = _tracks(facts, config)\n")
sub(R+"domain/translate.py", '''def _tracks(facts: TimelineFacts) -> tuple[tuple[ExpectedTrack, ...], dict[str, int]]:
    """Resolve's tracks, bottom to top: the builder's stacking order, then its lane."""
    found: list[ExpectedTrack] = []''', '''def _tracks(
    facts: TimelineFacts, config: ResolveAdapterConfig
) -> tuple[tuple[ExpectedTrack, ...], dict[str, int]]:
    """Resolve's tracks, bottom to top: the builder's stacking order, then its lane."""
    locked = {r.strip().lower() for r in config.lock_roles} if config.handoff else set()
    found: list[ExpectedTrack] = []''')
sub(R+"domain/translate.py", '''            found.append(ExpectedTrack(track.track_id, kind, position, track.name, track.enabled))''', '''            found.append(
                ExpectedTrack(
                    track.track_id,
                    kind,
                    position,
                    track.name,
                    track.enabled,
                    role=track.role,
                    lock=track.role in locked,
                )
            )''')
sub(R+"domain/translate.py", '''        gradable=clip.kind == "video" and clip.clip_kind in {"primary", "cover"} and card is None,
    )''', '''        gradable=clip.kind == "video" and clip.clip_kind in {"primary", "cover"} and card is None,
        label=readable_name(clip.name) if config.handoff else "",
        color=color_for(next((t.role for t in facts.tracks if t.track_id == clip.track_id), ""))
        if config.handoff
        else "",
    )''')
