"""A screen recording is structured UI media, not ordinary B-roll.

The engine measures it (change over time, scroll, cursor, text), derives a UI event timeline, finds
the content region to crop to, aligns the events with the narration steps so the recording starts
when the narration reaches that step, plans retiming (trim dead time, never speed up what must be
read) and a virtual camera, and plans the blur of anything personal. Prompt v3 section 5.
"""

from dataclasses import dataclass, field
from enum import StrEnum


@dataclass(frozen=True, slots=True)
class Rect:
    """Normalised to the frame: 0..1 (x0, y0 top-left; x1, y1 bottom-right)."""

    x0: float
    y0: float
    x1: float
    y1: float

    @property
    def w(self) -> float:
        return max(0.0, self.x1 - self.x0)

    @property
    def h(self) -> float:
        return max(0.0, self.y1 - self.y0)

    @property
    def area(self) -> float:
        return self.w * self.h

    def iou(self, other: "Rect") -> float:
        ix = max(0.0, min(self.x1, other.x1) - max(self.x0, other.x0))
        iy = max(0.0, min(self.y1, other.y1) - max(self.y0, other.y0))
        inter = ix * iy
        union = self.area + other.area - inter
        return inter / union if union > 0 else 0.0

    def expand(self, margin: float) -> "Rect":
        return Rect(
            max(0.0, self.x0 - margin),
            max(0.0, self.y0 - margin),
            min(1.0, self.x1 + margin),
            min(1.0, self.y1 + margin),
        )


@dataclass(frozen=True, slots=True)
class TextBox:
    """One recognised text line, visible from ``t0`` to ``t1``."""

    t0: float
    t1: float
    rect: Rect
    text: str
    confidence: float = 1.0


@dataclass(frozen=True, slots=True)
class FrameSample:
    t: float
    #: Mean absolute change against the previous sample, 0..1.
    change: float
    #: Vertical scroll in pixels of the sampled frame (+ = content moved up), 0 when none.
    scroll_dy: float = 0.0
    cursor: tuple[float, float] | None = None
    #: Rectangle of the changing content in this window (the page, not the browser chrome).
    content: Rect | None = None
    #: Mean brightness 0..1 (a recorder's dark UI differs from a white page).
    brightness: float = 0.5


@dataclass(frozen=True, slots=True)
class Measurements:
    width: int
    height: int
    duration: float
    sample_rate: float
    samples: tuple[FrameSample, ...]
    texts: tuple[TextBox, ...] = ()
    #: Static strips found in the recording (taskbar, tab strip): informative.
    static_bands: tuple[Rect, ...] = ()


class EventKind(StrEnum):
    CLICK = "click"
    SCROLL = "scroll"
    NAVIGATE = "navigate"
    TYPE = "type"
    LOAD = "load"
    DEAD = "dead"


@dataclass(frozen=True, slots=True)
class UiEvent:
    id: str
    kind: EventKind
    t0: float
    t1: float
    at: tuple[float, float] | None = None
    #: Text on screen during the event (URL, page title, the clicked word) when OCR gave any.
    text: str = ""


@dataclass(frozen=True, slots=True)
class NarrationStep:
    """One thing the narration does with the recording ("öffnen", "Batterie wählen")."""

    id: str
    text: str
    #: Timeline time at which the narration reaches the step (a spoken word's start).
    start: float
    end: float
    kind_hint: str = ""
    #: The word ids it was extracted from (anchors).
    word_ids: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class SyncPoint:
    step_id: str
    event_id: str
    rec_t: float
    timeline_t: float
    similarity: float


@dataclass(frozen=True, slots=True)
class CropSegment:
    t0: float
    t1: float
    rect: Rect
    confidence: float


@dataclass(frozen=True, slots=True)
class CropPlan:
    segments: tuple[CropSegment, ...]
    #: Source pixels per output pixel at the planned zoom (1 = native); above 1 = soft.
    softness: float
    warnings: tuple[str, ...] = ()

    def rect_at(self, t: float) -> Rect | None:
        for s in self.segments:
            if s.t0 <= t < s.t1:
                return s.rect
        return self.segments[-1].rect if self.segments else None


@dataclass(frozen=True, slots=True)
class PlaySegment:
    """Recording time ``rec0..rec1`` is shown on the timeline from ``tl0`` to ``tl1``."""

    rec0: float
    rec1: float
    tl0: float
    tl1: float
    speed: float
    #: A freeze: the last picture is held.
    freeze: bool = False
    reason: str = ""

    @property
    def tl_duration(self) -> float:
        return self.tl1 - self.tl0


class PiiKind(StrEnum):
    EMAIL = "email"
    PHONE = "phone"
    IBAN = "iban"
    CARD = "card_number"
    ADDRESS = "address"
    NAME = "name"
    ORDER_NUMBER = "order_number"
    ACCOUNT_AREA = "account_area"
    UNCERTAIN = "uncertain_text"


@dataclass(frozen=True, slots=True)
class BlurMask:
    kind: PiiKind
    t0: float
    t1: float
    rect: Rect
    #: Seconds between mask samples (the tracker re-measures this often and on every UI change).
    sample_every: float
    text_hint: str = ""


@dataclass(frozen=True, slots=True)
class HardFail:
    code: str
    t0: float
    t1: float
    detail: str


@dataclass(frozen=True, slots=True)
class CameraKey:
    timeline_t: float
    rect: Rect
    ease: str = "expo_out"
    label: str = ""


@dataclass(frozen=True, slots=True)
class CursorKey:
    timeline_t: float
    x: float
    y: float
    click: bool = False


@dataclass(frozen=True, slots=True)
class RecordingPlan:
    events: tuple[UiEvent, ...]
    start_rec_t: float
    crop: CropPlan
    sync: tuple[SyncPoint, ...]
    playback: tuple[PlaySegment, ...]
    camera: tuple[CameraKey, ...]
    cursor: tuple[CursorKey, ...]
    blur: tuple[BlurMask, ...]
    hard_fails: tuple[HardFail, ...]
    unmatched_steps: tuple[str, ...] = ()
    warnings: tuple[str, ...] = field(default=())
