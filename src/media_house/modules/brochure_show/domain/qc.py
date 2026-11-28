"""Quality checks of a brochure show plan, with timestamps (what a reviewer would flag).

* FOLLOW: a confident product mention the stage never framed (the brochure did not follow).
* READABLE: the product's name is set too small on screen while the camera rests on it.
* RESTLESS / STATIC: too many camera moves in a minute, or a long stretch with no change.
* FOCUS: no focus moment for many minutes, or focus moments that crowd each other.
* COVERAGE: share of talking time the camera spends on a named product.

The render itself is checked by the caller (frames at these timestamps); these are the plan's
own promises.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from media_house.modules.brochure_show.domain.look import Look
from media_house.modules.brochure_show.domain.mentions import Mention
from media_house.modules.brochure_show.domain.model import Brochure
from media_house.modules.brochure_show.domain.motion import camera_for
from media_house.modules.brochure_show.domain.stage import Mode, StagePlan, StageRules

#: A product name on screen smaller than this (pixels of cap height) is hard to read.
MIN_NAME_PX = 18.0
MAX_MOVES_PER_MINUTE = 14
MAX_STATIC_SECONDS = 25.0
MAX_MINUTES_WITHOUT_FOCUS = 3.0


@dataclass(frozen=True, slots=True)
class Finding:
    at: float
    check: str
    severity: str  # "info" | "warn" | "fail"
    message: str


def assess(
    plan: StagePlan,
    mentions: Sequence[Mention],
    brochures: Sequence[Brochure],
    look: Look,
    rules: StageRules,
) -> list[Finding]:
    items = {i.item_id: i for b in brochures for i in b.items}
    out: list[Finding] = []
    shots = list(plan.shots)

    for m in mentions:
        if m.item_id is None or m.score < rules.min_score:
            continue
        framed = any(
            m.item_id in s.item_ids and s.start - 2.5 <= m.start <= s.end + 0.5 for s in shots
        ) or any(
            m.item_id in (f.item_id, f.partner_id) and f.start - 2.5 <= m.start <= f.end + 0.5
            for f in plan.focuses
        )
        if not framed:
            out.append(
                Finding(m.start, "follow", "warn", f"'{items[m.item_id].name}' named, not framed")
            )

    for s in shots:
        if s.mode is not Mode.ITEM:
            continue
        cam = camera_for(s.view, look.stage, look, s.sheet)
        for iid in s.item_ids:
            it = items.get(iid)
            if it is None:
                continue
            px = it.name_box.h * cam.scale
            if px < MIN_NAME_PX:
                out.append(
                    Finding(s.start, "readable", "warn", f"'{it.name}' name {px:.0f}px on screen")
                )

    moves = [s.start for s in shots[1:]]
    for k, t in enumerate(moves):
        window = [x for x in moves[k:] if x - t < 60.0]
        if len(window) > MAX_MOVES_PER_MINUTE:
            out.append(Finding(t, "restless", "warn", f"{len(window)} camera moves in one minute"))
            break
    for s in shots:
        if s.end - s.start > MAX_STATIC_SECONDS:
            out.append(
                Finding(
                    s.start, "static", "info", f"{s.end - s.start:.0f}s without a change ({s.mode})"
                )
            )

    last = 0.0
    for f in plan.focuses:
        if f.start - last > MAX_MINUTES_WITHOUT_FOCUS * 60:
            out.append(
                Finding(last, "focus", "info", f"{(f.start - last) / 60:.1f} min without focus")
            )
        last = f.end
    talk = sum(s.end - s.start for s in shots)
    on_item = sum(s.end - s.start for s in shots if s.mode is Mode.ITEM)
    if talk > 0:
        out.append(
            Finding(
                0.0,
                "coverage",
                "info",
                f"camera on a product {100 * on_item / talk:.0f}% of the time",
            )
        )
    return sorted(out, key=lambda f: f.at)
