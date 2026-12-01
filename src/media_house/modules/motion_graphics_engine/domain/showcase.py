"""Showcase decisions: where a named brand or product with a prepared picture is SHOWN.

Whenever the speaker names something the library holds a picture of (a battery's packshot, the
ALDI or Weco logo), the viewer should see it: the picture flies in with the sticker's shine and
flies out again. This module decides, for every sighting, whether it becomes

* ``hero``: a full-screen card (the cut-out large on its own ground). The owner prefers full-screen
  graphics; a product's introduction ("Neuheit eins: Plasma Pulse") or a comparison with an older
  version earns one,
* ``side``: the sticker beside the speaker (a passing re-mention, or no room for a full card),
* ``logo``: a small brand bug in the upper corner (brands are named often; they are reminders),
* nothing, with the reason (too soon after the same picture, the frame is busy, density cap).

And, for every full-screen card, the plate behind it: ``grid`` (the dark grid with drifting
embers: calm, readable, for data-heavy moments) or ``fire`` (the fireworks stock footage through
a light vignette: emotion, for reveals) — alternating so a run of cards never looks the same, and
``fire`` only when a clean fireworks plate exists.

Pure and deterministic: same sightings, same decisions. Every decision carries its reason.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction

#: A full-screen card needs this much free time around it (no other full-screen card, no cover).
_HERO_ROOM = Fraction(3, 1)
_HERO_HOLD = Fraction(27, 10)
_SIDE_HOLD = Fraction(23, 10)
_LOGO_HOLD = Fraction(2, 1)
#: The same picture is not shown again within this time (unless a comparison asks for it).
_REPEAT_AFTER = Fraction(40, 1)
#: A brand bug repeats at most this often.
_LOGO_REPEAT_AFTER = Fraction(75, 1)
#: Two showcases never start closer than this.
_GAP = Fraction(5, 2)
#: Showcases per minute of timeline at most (a dense passage stays readable).
_PER_MINUTE = 6
#: Full-screen hero cards per minute at most (talking must stay the backbone).
_HERO_PER_MINUTE = 3
#: Names said in quick succession (a recap "A, B, C, D"): at most this many showcases per window.
_BURST_WINDOW = Fraction(10)
_BURST_MAX = 2
#: Full-screen cards this close together read as a slideshow, not an edit.
_HERO_GAP = Fraction(12)
#: The talking picture is not blurred again this soon after a blur or a full-screen card.
_FOCUS_REST = Fraction(6)


@dataclass(frozen=True, slots=True)
class Sighting:
    """An entity named at ``at`` (timeline seconds) that has a picture.

    ``intro``: the name is introduced here (an ordinal or "Neuheit/Nummer/Platz" just before it,
    or the first words of a section). ``past``: the speaker means an older version ("letztes
    Jahr ..."), so the picture is last season's box and the moment is a comparison."""

    entity: str
    at: Fraction
    image: str
    logo: bool = False
    intro: bool = False
    past: bool = False


@dataclass(frozen=True, slots=True)
class Busy:
    """Something already planned on screen: a graphic or a cover shot."""

    start: Fraction
    end: Fraction
    full_frame: bool = False
    images: frozenset[str] = frozenset()
    #: Cover footage (another picture plays): no overlay belongs on it, a hero may replace it.
    cover: bool = False
    #: A side graphic that may wait until a full-screen card is over (the caller moves it).
    movable: bool = False


@dataclass(frozen=True, slots=True)
class Showcase:
    entity: str
    image: str
    at: Fraction
    duration: Fraction
    #: ``hero`` | ``side`` | ``logo``
    mode: str
    #: plate of a hero: ``grid`` | ``fire`` ("" for overlays)
    plate: str
    #: overlays: whether the talking picture behind it is blurred
    blur: bool
    reason: str


@dataclass(frozen=True, slots=True)
class Skipped:
    entity: str
    at: Fraction
    reason: str


def _overlaps(a0: Fraction, a1: Fraction, b0: Fraction, b1: Fraction) -> bool:
    return a0 < b1 and b0 < a1


def plan_showcases(
    sightings: Sequence[Sighting],
    busy: Sequence[Busy],
    *,
    duration: Fraction,
    fire_plate: bool,
    prefer_full: bool = True,
    rapid: bool = False,
) -> tuple[list[Showcase], list[Skipped]]:
    """Decide every sighting (earliest first). ``fire_plate``: a clean fireworks plate exists.
    ``rapid``: a Short's rapid fire, every named article gets a very short full-screen card."""
    if rapid:
        return _rapid(sightings, busy, fire_plate=fire_plate, duration=duration)
    taken: list[Busy] = list(busy)
    shown_at: dict[str, Fraction] = {}
    out: list[Showcase] = []
    skipped: list[Skipped] = []
    last_plate = ""
    minutes = max(Fraction(1), duration / 60)
    cap = int(_PER_MINUTE * minutes)
    hero_cap = int(_HERO_PER_MINUTE * minutes)
    for s in sorted(sightings, key=lambda s: (s.at, s.entity)):
        last = shown_at.get(s.entity)
        repeat = _LOGO_REPEAT_AFTER if s.logo else _REPEAT_AFTER
        if last is not None and s.at - last < repeat and not s.past:
            skipped.append(Skipped(s.entity, s.at, f"shown {float(s.at - last):.0f}s ago"))
            continue
        if len(out) >= cap:
            skipped.append(Skipped(s.entity, s.at, "density cap reached"))
            continue
        if any(abs(o.at - s.at) < _GAP for o in out):
            skipped.append(Skipped(s.entity, s.at, "another showcase is starting here"))
            continue
        if any(
            s.image in b.images and _overlaps(s.at - 2, s.at + 2, b.start, b.end) for b in taken
        ):
            skipped.append(Skipped(s.entity, s.at, "the picture is already on screen"))
            continue
        recent = [o for o in out if o.mode != "logo" and s.at - o.at < _BURST_WINDOW]
        if not s.logo and len(recent) >= _BURST_MAX:
            skipped.append(Skipped(s.entity, s.at, "names in quick succession (a recap)"))
            continue
        heroes = sum(1 for o in out if o.mode == "hero")
        decision: Showcase | None = None
        if s.logo:
            start, end = s.at, s.at + _LOGO_HOLD
            if any(
                _overlaps(start, end, b.start, b.end) and (b.full_frame or b.cover) for b in taken
            ):
                skipped.append(Skipped(s.entity, s.at, "full-screen card or cover footage here"))
                continue
            decision = Showcase(s.entity, s.image, s.at, _LOGO_HOLD, "logo", "", False,
                                "brand named: small bug in the corner")  # fmt: skip
        else:
            spaced = all(s.at - o.at >= _HERO_GAP for o in out if o.mode == "hero")
            want_hero = (
                prefer_full and (s.intro or s.past or last is None) and heroes < hero_cap and spaced
            )
            h0, h1 = s.at - _HERO_ROOM / 2, s.at + _HERO_HOLD + _HERO_ROOM / 2
            # an introduction or a comparison outranks side graphics: they wait for the card
            strong = s.intro or s.past
            hero_free = not any(
                _overlaps(h0, h1, b.start, b.end) and (b.full_frame or not b.cover) and
                not _small(b) and not (strong and b.movable) for b in taken
            )  # fmt: skip
            if want_hero and hero_free:
                plate = _plate(s, last_plate, fire_plate)
                last_plate = plate
                why = (
                    "introduced here" if s.intro else
                    "compared with an older version" if s.past else "first time named"
                )  # fmt: skip
                decision = Showcase(s.entity, s.image, s.at, _HERO_HOLD, "hero", plate, False,
                                    f"{why}: full-screen card on the {plate} plate")  # fmt: skip
            else:
                start, end = s.at, s.at + _SIDE_HOLD
                clash = [b for b in taken if _overlaps(start, end, b.start, b.end)]
                if any(b.full_frame or b.cover for b in clash):
                    skipped.append(
                        Skipped(s.entity, s.at, "full-screen card or cover footage here")
                    )
                    continue
                if len(clash) >= 2:
                    skipped.append(Skipped(s.entity, s.at, "two graphics already on screen"))
                    continue
                # A first or comparing mention that could not get the full screen still deserves
                # attention: centre + blurred speaker. A passing re-mention stays at the side.
                rested = all(s.at - o.at >= _FOCUS_REST for o in out if o.blur or o.mode == "hero")
                focus = (s.intro or s.past or last is None) and not clash and rested
                decision = Showcase(
                    s.entity, s.image, s.at, _SIDE_HOLD, "side", "", focus,
                    ("no room for a full-screen card: centre sticker, speaker blurred" if focus
                     else "named again: sticker beside the speaker"),
                )  # fmt: skip
        out.append(decision)
        shown_at[s.entity] = s.at
        taken.append(
            Busy(decision.at - Fraction(1, 2), decision.at + decision.duration,
                 full_frame=decision.mode == "hero", images=frozenset({s.image}))
        )  # fmt: skip
    return out, skipped


#: Rapid fire (a Short): every named article is a full-screen card of at most this length (s),
#: cut in as its name is said and cut out as the next one comes; shorter is not worth it.
#: Long enough to read the name and the price and to see the product move (the owner, 2026-11-30:
#: the 1.1 s flashes were "too short, especially the pop-out").
_RAPID_HOLD = Fraction(17, 5)
_RAPID_MIN = Fraction(1, 2)
#: The last article of an edit stays up until the video ends when that is at most this far off
#: (the closing line about it is spoken over its card).
_RAPID_LAST_MAX = Fraction(5)
#: The same article is not shown again within this time.
_RAPID_REPEAT = Fraction(8)


def _rapid(
    sightings: Sequence[Sighting], busy: Sequence[Busy], *, fire_plate: bool, duration: Fraction
) -> tuple[list[Showcase], list[Skipped]]:
    """Every article the speaker names (that has a picture) as a full-screen card, very fast: the
    card is cut in when the name is said and lasts ``_RAPID_HOLD`` seconds or until the next
    article's card. Not over cover footage (another full picture) or another full-screen card."""
    out: list[Showcase] = []
    skipped: list[Skipped] = []
    shown: dict[str, Fraction] = {}
    ordered = sorted((s for s in sightings if not s.logo), key=lambda s: (s.at, s.entity))
    covers = [b for b in busy if b.cover or b.full_frame]
    for i, s in enumerate(ordered):
        last = shown.get(s.entity)
        if last is not None and s.at - last < _RAPID_REPEAT and not s.past:
            skipped.append(Skipped(s.entity, s.at, f"shown {float(s.at - last):.0f}s ago"))
            continue
        later = [n.at for n in ordered[i + 1 :] if n.entity != s.entity and n.at > s.at]
        if later:
            hold = min(_RAPID_HOLD, later[0] - s.at)
        else:
            left = duration - s.at  # the last article: its card stays for the line about it
            hold = min(left if left <= _RAPID_LAST_MAX else _RAPID_HOLD, left)
        if hold < _RAPID_MIN:
            skipped.append(Skipped(s.entity, s.at, "the next article is named right away"))
            continue
        end = s.at + hold
        if any(_overlaps(s.at, end, b.start, b.end) for b in covers):
            skipped.append(Skipped(s.entity, s.at, "full-screen card or cover footage here"))
            continue
        plate = "grid"  # a Short always sits on the black grid: never footage, never alternating
        out.append(
            Showcase(s.entity, s.image, s.at, hold, "hero", plate, False,
                     f"rapid fire: every named article is a full-screen card ({plate} plate)")
        )  # fmt: skip
        shown[s.entity] = s.at
    return out, skipped


def _small(b: Busy) -> bool:
    """A short graphic (a chip, a tag) a full-screen card may cover."""
    return not b.full_frame and not b.cover and b.end - b.start <= Fraction(3, 2)


def _plate(s: Sighting, last: str, fire: bool) -> str:
    """Reveals (introductions) get the fireworks plate, comparisons the calm grid (two boxes and
    their data must read); never the same plate twice in a row when both are possible."""
    if not fire:
        return "grid"
    wish = "grid" if s.past else "fire"
    if wish == last:
        return "grid" if wish == "fire" else "fire"
    return wish
