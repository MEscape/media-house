"""The owner's reaction library: what each reaction picture shows, and which one fits a concept.

A reaction is a library picture tagged ``reaction``. What it shows (expression, gaze, gesture)
and its review state live in the picture's metadata under ``reaction.*`` keys, so the Media
Library stays the only store. Originals are the owner's photos; generated ones are made FROM
those photos (identity references) and always start as ``pending`` until the owner approves them.

``POSES`` is the catalogue the library can generate. Each pose names what changes (expression,
gesture, gaze) and nothing else: the person stays the same.
"""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Final

from media_house.modules.thumbnail_design.domain.brief import JsonValue


class Expression(StrEnum):
    SHOCKED = "shocked"
    EXCITED = "excited"
    POINTING = "pointing"
    CONFUSED = "confused"
    SUSPICIOUS = "suspicious"
    THINKING = "thinking"
    LAUGHING = "laughing"
    SMILING = "smiling"
    SERIOUS = "serious"
    DISAPPOINTED = "disappointed"
    SCARED = "scared"
    NEUTRAL = "neutral"
    OTHER = "other"


class Gaze(StrEnum):
    """Where the person looks, as seen in the picture (``right`` = towards the picture's right)."""

    CAMERA = "camera"
    LEFT = "left"
    RIGHT = "right"
    UP = "up"
    DOWN = "down"


class ReactionKind(StrEnum):
    ORIGINAL = "original"  # the owner's own photo or a footage frame
    GENERATED = "generated"  # made from the originals by an image model


class ReactionStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


#: How strongly an expression reads in the feed (a thumbnail wants the strong ones).
INTENSITY: Final[dict[Expression, int]] = {
    Expression.SHOCKED: 3,
    Expression.SCARED: 3,
    Expression.EXCITED: 3,
    Expression.LAUGHING: 2,
    Expression.POINTING: 2,
    Expression.CONFUSED: 2,
    Expression.SUSPICIOUS: 2,
    Expression.DISAPPOINTED: 2,
    Expression.THINKING: 1,
    Expression.SMILING: 1,
    Expression.SERIOUS: 1,
    Expression.NEUTRAL: 0,
    Expression.OTHER: 0,
}

_KEY = "reaction"


@dataclass(frozen=True, slots=True, kw_only=True)
class ReactionInfo:
    asset_id: str
    name: str
    expression: Expression = Expression.OTHER
    gaze: Gaze = Gaze.CAMERA
    gesture: str = ""
    kind: ReactionKind = ReactionKind.ORIGINAL
    status: ReactionStatus = ReactionStatus.APPROVED
    favorite: bool = False
    pose_id: str = ""
    labels: tuple[str, ...] = ()

    @property
    def usable(self) -> bool:
        """Originals are usable as they are; generated pictures only once approved."""
        return self.status is ReactionStatus.APPROVED or (
            self.kind is ReactionKind.ORIGINAL and self.status is not ReactionStatus.REJECTED
        )

    def to_metadata(self) -> dict[str, JsonValue]:
        return {
            _KEY: {
                "expression": self.expression.value,
                "gaze": self.gaze.value,
                "gesture": self.gesture,
                "kind": self.kind.value,
                "status": self.status.value,
                "pose_id": self.pose_id,
                "labels": list(self.labels),
            }
        }

    @classmethod
    def from_metadata(
        cls, asset_id: str, name: str, metadata: Mapping[str, JsonValue], *, favorite: bool = False
    ) -> "ReactionInfo":
        raw = metadata.get(_KEY)
        data: Mapping[str, JsonValue] = raw if isinstance(raw, dict) else {}

        def enum[E: StrEnum](kind: type[E], key: str, default: E) -> E:
            try:
                return kind(str(data.get(key, default.value)))
            except ValueError:
                return default

        labels = data.get("labels")
        kind = enum(ReactionKind, "kind", ReactionKind.ORIGINAL)
        default_status = (
            ReactionStatus.PENDING if kind is ReactionKind.GENERATED else ReactionStatus.APPROVED
        )
        return cls(
            asset_id=asset_id,
            name=name,
            expression=enum(Expression, "expression", Expression.OTHER),
            gaze=enum(Gaze, "gaze", Gaze.CAMERA),
            gesture=str(data.get("gesture", "")),
            kind=kind,
            status=enum(ReactionStatus, "status", default_status),
            favorite=favorite,
            pose_id=str(data.get("pose_id", "")),
            labels=tuple(str(x) for x in labels) if isinstance(labels, list) else (),
        )


@dataclass(frozen=True, slots=True)
class PoseSpec:
    pose_id: str
    label: str
    expression: Expression
    gaze: Gaze
    gesture: str
    #: What to show, for the image model (the identity part of the prompt is shared).
    direction: str


#: The poses a thumbnail needs most (face left of the picture looking right is the channel's
#: default; the mirrored side exists so a face on the right never has to be flipped).
POSES: Final[tuple[PoseSpec, ...]] = (
    PoseSpec(
        "shocked_hands_head_r",
        "Shocked, hands on head (looks right)",
        Expression.SHOCKED,
        Gaze.RIGHT,
        "hands on head",
        "genuinely shocked: mouth wide open, eyebrows raised high, eyes wide, both hands on their "
        "head; head turned slightly towards the right side of the image, eyes looking to the right",
    ),
    PoseSpec(
        "pointing_r",
        "Excited, pointing right",
        Expression.POINTING,
        Gaze.CAMERA,
        "pointing right",
        "excited open smile showing teeth, eyebrows up, looking into the camera, pointing with "
        "their index finger across their body to the right side of the image",
    ),
    PoseSpec(
        "mouth_open_r",
        "Amazed, mouth open (looks right)",
        Expression.SHOCKED,
        Gaze.RIGHT,
        "",
        "amazed, mouth open in an O, eyes wide, looking to the right side of the image at "
        "something incredible; head turned a little to the right",
    ),
    PoseSpec(
        "excited_fists",
        "Excited, fists up",
        Expression.EXCITED,
        Gaze.CAMERA,
        "fists up",
        "very excited and happy, big open-mouth smile, both fists raised at chest height, "
        "looking into the camera",
    ),
    PoseSpec(
        "suspicious_r",
        "Suspicious squint (looks right)",
        Expression.SUSPICIOUS,
        Gaze.RIGHT,
        "hand on chin",
        "suspicious and sceptical: one eyebrow raised, eyes slightly squinted, lips pressed, one "
        "hand on their chin, looking sideways to the right side of the image",
    ),
    PoseSpec(
        "confused_shrug",
        "Confused shrug",
        Expression.CONFUSED,
        Gaze.CAMERA,
        "shrug",
        "confused: eyebrows pulled together, head slightly tilted, palms up in a shrug, looking "
        "into the camera",
    ),
    PoseSpec(
        "thinking_up",
        "Thinking (looks up)",
        Expression.THINKING,
        Gaze.UP,
        "finger on chin",
        "thinking hard: index finger on their chin, eyes looking up to the right, mouth closed",
    ),
    PoseSpec(
        "laughing",
        "Laughing",
        Expression.LAUGHING,
        Gaze.CAMERA,
        "",
        "laughing out loud, eyes squeezed with joy, head tilted back slightly, natural laugh",
    ),
    PoseSpec(
        "scared_l",
        "Scared, leaning back (looks left)",
        Expression.SCARED,
        Gaze.LEFT,
        "hands up defensive",
        "scared and startled, leaning back, both hands raised defensively, eyes wide, mouth "
        "open, looking to the left side of the image",
    ),
    PoseSpec(
        "pointing_l",
        "Excited, pointing left",
        Expression.POINTING,
        Gaze.CAMERA,
        "pointing left",
        "excited open smile, looking into the camera, pointing with their index finger to the left "
        "side of the image",
    ),
    PoseSpec(
        "shocked_hands_head_l",
        "Shocked, hands on head (looks left)",
        Expression.SHOCKED,
        Gaze.LEFT,
        "hands on head",
        "genuinely shocked: mouth wide open, eyebrows raised high, eyes wide, both hands on their "
        "head; head turned slightly towards the left side of the image, eyes looking to the left",
    ),
    PoseSpec(
        "disappointed",
        "Disappointed facepalm",
        Expression.DISAPPOINTED,
        Gaze.DOWN,
        "facepalm",
        "disappointed: one hand on their forehead in a facepalm, eyes closed or looking down, "
        "mouth turned down",
    ),
)

POSES_BY_ID: Final = {p.pose_id: p for p in POSES}


def pose_prompt(pose: PoseSpec, closeups: int, appearance: str = "") -> str:
    """An EDIT of the owner's own photo (image 1), with head close-ups (images 2..) as identity.

    Editing a real photo keeps the face far better than describing a new one (owner check,
    2026-11-15: the first, generate-from-description batch looked "not like me"). Only the
    pose and the expression change. ``appearance`` is the owner's own note on their look.
    """
    note = f" {appearance.strip()}" if appearance.strip() else ""
    last = 1 + closeups
    return (
        f"Image 1 is a real photo of a person. Images 2-{last} are close-ups of the SAME person "
        "from other angles. Edit image 1: change ONLY the pose and the facial expression to: "
        f"{pose.direction}. The face must stay exactly this person - copy it from the "
        "close-ups: the same eye shape and size, eyelids, eyebrows, nose shape, lip shape and "
        "thickness, jawline, face length, ears, skin tone, freckles and moles, and exactly the "
        f"same hair (style, length, colour).{note} Do not enlarge the eyes, do not smooth the "
        "skin, do not make the face rounder, younger or prettier. A natural, real expression of "
        "THIS person. Same clothes. Upper body from mid-chest up, the whole hair in frame. Plain "
        "flat light-grey background, soft even studio light, sharp focus. Photorealistic "
        "photograph, not an illustration."
    )


def base_photo(originals: Sequence[ReactionInfo], pose: PoseSpec) -> ReactionInfo | None:
    """The owner's photo to edit for a pose: the same head direction, never a profile shot."""
    usable = [r for r in originals if "profile" not in r.labels]
    if not usable:
        usable = list(originals)
    want = pose.gaze if pose.gaze in (Gaze.LEFT, Gaze.RIGHT) else Gaze.CAMERA
    for gaze in (want, Gaze.CAMERA):
        found = next((r for r in usable if r.gaze is gaze), None)
        if found is not None:
            return found
    return usable[0] if usable else None


@dataclass(frozen=True, slots=True)
class ReactionNeed:
    """What a concept wants from the face."""

    expressions: tuple[Expression, ...]
    #: Where the face sits in the picture: it should look into the picture, i.e. the other way.
    face_on_left: bool = True


@dataclass(frozen=True, slots=True)
class ReactionPick:
    reaction: ReactionInfo
    #: Mirror the picture so the person looks into the composition.
    mirror: bool
    why: str


def facing(info: ReactionInfo) -> Gaze:
    """Where the reaction directs attention: the gaze, or a pointing hand when looking at us."""
    if info.gaze is Gaze.CAMERA and "pointing" in info.gesture:
        if "right" in info.gesture:
            return Gaze.RIGHT
        if "left" in info.gesture:
            return Gaze.LEFT
    return info.gaze


def _gaze_fit(gaze: Gaze, face_on_left: bool) -> tuple[int, bool]:
    """(score, mirror) for a gaze: looking into the picture wins, camera is fine."""
    towards = Gaze.RIGHT if face_on_left else Gaze.LEFT
    away = Gaze.LEFT if face_on_left else Gaze.RIGHT
    if gaze is towards:
        return 3, False
    if gaze in (Gaze.CAMERA, Gaze.UP, Gaze.DOWN):
        return 2, False
    if gaze is away:
        return 1, True  # mirroring works, but flips the hair parting: last resort
    return 0, False


def pick_reaction(
    reactions: Iterable[ReactionInfo], need: ReactionNeed, *, exclude: Iterable[str] = ()
) -> ReactionPick | None:
    """The best usable reaction for a concept, deterministic (ties: favourite, then id)."""
    skip = set(exclude)
    best: tuple[tuple[int, ...], ReactionPick] | None = None
    for r in reactions:
        if not r.usable or r.asset_id in skip:
            continue
        if r.expression in need.expressions:
            fit = len(need.expressions) - need.expressions.index(r.expression)
            fit_why = f"{r.expression.value} fits the concept"
        else:
            fit = 0
            fit_why = f"{r.expression.value} (no better match in the library)"
        gaze, mirror = _gaze_fit(facing(r), need.face_on_left)
        key = (fit * 10 + gaze * 3 + INTENSITY[r.expression], int(r.favorite), -len(r.asset_id))
        pick = ReactionPick(
            r,
            mirror,
            fit_why + (", mirrored to look into the picture" if mirror else ""),
        )
        if (
            best is None
            or key > best[0]
            or (key == best[0] and r.asset_id < best[1].reaction.asset_id)
        ):
            best = (key, pick)
    return None if best is None else best[1]


def with_status(info: ReactionInfo, status: ReactionStatus) -> ReactionInfo:
    return replace(info, status=status)
