"""Is the speaker framed well in the delivered vertical picture?

Judged on RENDERED frames (a face found in each sampled frame of the delivered file), never on the
crop the plan intended. A frame whose face is hidden (a full-screen card, the speaker out of
shot) says nothing and is skipped. Pure: boxes come in, findings go out.

Boxes are fractions of the output frame (x, y = top-left corner), so the rules hold for any
resolution. The thresholds are one place to tune; the vertical rules follow the usual short-form
framing: the face sits in the upper half with room above the head, never cut by an edge, big enough
to read, and does not wander across the frame from one cut to the next.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise
from statistics import median


@dataclass(frozen=True, slots=True)
class FaceBox:
    x: float
    y: float
    w: float
    h: float

    @property
    def centre(self) -> tuple[float, float]:
        return (self.x + self.w / 2, self.y + self.h / 2)


@dataclass(frozen=True, slots=True)
class FramingSample:
    """One sampled frame: when, and the largest face in it (``None``: no face visible)."""

    at: float
    face: FaceBox | None


@dataclass(frozen=True, slots=True)
class CompositionBar:
    #: The face's centre x may lie this far from the middle of the frame.
    centre_x_tolerance: float = 0.08
    #: The face centre's y must lie in this band (share of the height, from the top).
    centre_y: tuple[float, float] = (0.17, 0.45)
    #: Gap above the face box (share of the height): air above the head, not a third of the frame.
    headroom: tuple[float, float] = (0.06, 0.34)
    #: The face's height as a share of the frame height: readable, not a close-up of a nose.
    face_height: tuple[float, float] = (0.08, 0.34)
    #: A frame is "outside" when part of the face box leaves the frame by more than this.
    edge_slack: float = 0.01
    #: Share of the face frames that may break one rule before the rule fails.
    allowed_share: float = 0.15
    #: Between two samples (half a second) the face may move this far across the frame: a camera
    #: step or a punch-in does, a crop that hunts for the face does not.
    max_step: float = 0.12
    #: Fewer face frames than this: nothing to judge.
    min_frames: int = 4


@dataclass(frozen=True, slots=True)
class CompositionFinding:
    code: str
    measured: str
    limit: str
    #: The timestamps of the worst frames (at most five), so a person can look at them.
    examples: tuple[float, ...]


@dataclass(frozen=True, slots=True)
class CompositionVerdict:
    findings: tuple[CompositionFinding, ...]
    measured: tuple[tuple[str, str], ...]
    frames_judged: int

    @property
    def passed(self) -> bool:
        return not self.findings


def judge_composition(
    samples: Sequence[FramingSample], bar: CompositionBar | None = None
) -> CompositionVerdict:
    bar = bar or CompositionBar()
    faces = [(s.at, s.face) for s in samples if s.face is not None]
    if len(faces) < bar.min_frames:
        return CompositionVerdict((), (("face_frames", str(len(faces))),), len(faces))
    found: list[CompositionFinding] = []
    measured: list[tuple[str, str]] = [("face_frames", str(len(faces)))]
    cx = [f.centre[0] for _, f in faces]
    measured.append(("face_centre_x_median", f"{median(cx):.3f}"))
    measured.append(("face_centre_y_median", f"{median(f.centre[1] for _, f in faces):.3f}"))
    measured.append(("face_height_median", f"{median(f.h for _, f in faces):.3f}"))

    def share_rule(code: str, bad: list[float], limit: str) -> None:
        share = len(bad) / len(faces)
        measured.append((code, f"{share:.2f}"))
        if share > bar.allowed_share:
            found.append(CompositionFinding(code, f"{share:.2f}", limit, tuple(bad[:5])))

    lo_y, hi_y = bar.centre_y
    lo_h, hi_h = bar.headroom
    lo_f, hi_f = bar.face_height
    share_rule(
        "face_off_centre",
        [t for t, f in faces if abs(f.centre[0] - 0.5) > bar.centre_x_tolerance],
        f"|x-0.5|<={bar.centre_x_tolerance}",
    )
    share_rule(
        "face_centre_y",
        [t for t, f in faces if not lo_y <= f.centre[1] <= hi_y],
        f"{lo_y}-{hi_y}",
    )
    share_rule(
        "headroom",
        [t for t, f in faces if not lo_h <= f.y <= hi_h],
        f"{lo_h}-{hi_h}",
    )
    share_rule(
        "face_cut_by_edge",
        [
            t
            for t, f in faces
            if f.x < -bar.edge_slack
            or f.y < -bar.edge_slack
            or f.x + f.w > 1 + bar.edge_slack
            or f.y + f.h > 1 + bar.edge_slack
        ],
        "0",
    )
    share_rule(
        "face_size",
        [t for t, f in faces if not lo_f <= f.h <= hi_f],
        f"{lo_f}-{hi_f}",
    )
    # wandering: consecutive frames whose face jumps further than a camera step should
    jumps = [
        b[0]
        for a, b in pairwise(faces)
        if abs(b[1].centre[0] - a[1].centre[0]) > bar.max_step
        or abs(b[1].centre[1] - a[1].centre[1]) > bar.max_step
    ]
    share_rule("face_jumps", jumps, f"step<={bar.max_step}")
    return CompositionVerdict(tuple(found), tuple(measured), len(faces))
