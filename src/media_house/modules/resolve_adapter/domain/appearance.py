"""How a clip looks to the editor: its readable name and its colour. Pure rules."""

#: Resolve's clip colours, one per track role (picture cool, sound warm). Only a handful: a
#: timeline in sixteen colours says nothing.
ROLE_COLORS: dict[str, str] = {
    "primary": "Blue",
    "cover": "Teal",
    "graphics": "Purple",
    "captions": "Yellow",
    "effects": "Pink",
    "dialogue": "Green",
    "production": "Olive",
    "music": "Orange",
    "ambience": "Tan",
    "sfx": "Apricot",
}


def color_for(role: str) -> str:
    """The clip colour of a track role ("" = none)."""
    return ROLE_COLORS.get(role, "")


#: Resolve's ``TimelineItem.SetName`` answers False (and keeps the old name) for a name with any
#: of these (measured on 21.1: ``:`` as in a timecode, ``/``): they become a dot or a dash.
_REFUSED = str.maketrans(
    {":": ".", "/": "-", "\\": "-", "*": "-", "?": "-", '"': "'", "<": "-", ">": "-", "|": "-"}
)


def readable_name(name: str) -> str:
    """The clip name a person sees: the builder's own label as one readable line Resolve accepts."""
    one_line = " ".join(name.translate(_REFUSED).split())
    return one_line if len(one_line) <= 80 else one_line[:79] + "…"
