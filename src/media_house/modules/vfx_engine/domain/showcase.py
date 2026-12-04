"""The showcase composite: a second recording shown in a rounded window over the main picture.

A hook shows the speaker and, with them, what the video is about. The window opens big at centre
stage, the main picture calmed behind it (blurred and dimmed everywhere except an ellipse around
the speaker), then it shrinks into a corner and the speaker's picture comes back. The window can
stay a mosaic for its whole life (a teaser the viewer wants to see unmasked) or resolve to the
sharp picture. Pure: numbers only, the FFmpeg graph is built in
``infrastructure/showcase_render.py``.
"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class WindowRect:
    """Left / top edge and width of a 16:9 window, as fractions of the frame."""

    x: float
    y: float
    width: float


@dataclass(frozen=True, slots=True)
class ShowcaseSound:
    """A sound laid under the composite: ``at`` is where it starts, or where it ENDS when
    ``ends_at`` (a riser that leads into the window opening); ``file`` is a path."""

    at: float
    file: str
    gain_db: float = -8.0
    ends_at: bool = False


@dataclass(frozen=True, slots=True, kw_only=True)
class ShowcaseLayout:
    #: Where the window opens (centre stage) and where it settles (a corner).
    big: WindowRect = WindowRect(0.17, 0.09, 0.66)
    small: WindowRect = WindowRect(0.62, 0.04, 0.36)
    #: The window is open from ``start`` to ``end`` (seconds from the clip's start); it moves from
    #: ``big`` to ``small`` over ``shrink_s`` from ``shrink_at`` (0: it opens at ``small``).
    start: float = 0.0
    end: float = 0.0
    shrink_at: float = 0.0
    shrink_s: float = 0.8
    fade_in: float = 0.25
    fade_out: float = 0.35
    #: Corner radius and border width, as fractions of the frame width.
    radius: float = 0.016
    border: float = 0.0035
    border_color: str = "0xF4DE19"
    #: Opening mosaic stages (block px at the window's size), coarse to fine, then sharp, unless
    #: ``veil`` is set.
    mosaic: tuple[int, ...] = (96, 48, 24, 12)
    mosaic_step: float = 0.14
    #: A mosaic that never resolves: the window pulses between these block sizes every ``pulse`` s.
    veil: tuple[int, ...] = ()
    pulse: float = 0.6
    #: The calmed backdrop: blur sigma (px at 1080p) and brightness shift; 0 = untouched.
    backdrop_blur: float = 14.0
    backdrop_dim: float = -0.10
    #: The speaker stays sharp inside this ellipse: centre and radii as frame fractions.
    keep: tuple[float, float, float, float] = (0.52, 0.62, 0.20, 0.42)
    #: The backdrop settles / lifts over this long around the window.
    backdrop_ramp: float = 0.5
    #: The part of the second recording shown: left, top and width as fractions of its frame (a
    #: 16:9 crop; ``None``: all of it), and an FFmpeg ``eq`` setting to lift a dark picture.
    source_crop: tuple[float, float, float] | None = None
    source_eq: str = ""

    @property
    def moves(self) -> bool:
        return self.shrink_at > 0

    def problem(self) -> str:
        """Why the layout cannot be drawn (empty: it can)."""
        for p in (self.big, self.small):
            if not 0 < p.width <= 1:
                return "the window width must be a fraction of the frame in (0, 1]"
            # a 16:9 window in a 16:9 frame is as tall (as a fraction) as it is wide
            if p.x < 0 or p.y < 0 or p.x + p.width > 1 or p.y + p.width > 1:
                return "the window must lie inside the frame"
        if self.end <= self.start:
            return "the window must be open for some time"
        if self.source_crop is not None:
            x, y, w = self.source_crop
            if w <= 0 or x < 0 or y < 0 or x + w > 1 or y + w > 1:
                return "the source crop must lie inside the picture"
        if self.moves and not self.start < self.shrink_at < self.end:
            return "the window must shrink while it is open"
        for sizes in (self.mosaic, self.veil):
            coarse_to_fine = list(sizes) == sorted(sizes, reverse=True)
            if any(b < 2 for b in sizes) or not coarse_to_fine:
                return "mosaic blocks must run from coarse to fine, at least 2 px"
        return ""
