"""Rule detectors: a hit outside an allowed brand moment fails the graphic."""

from collections.abc import Sequence

from media_house.modules.style_gate.domain.model import (
    Calibration,
    Feel,
    Finding,
    GateResult,
    StyleFacts,
    Thresholds,
)


def evaluate(
    facts: StyleFacts, feel: Feel = Feel.CLEAN, th: Thresholds | None = None
) -> GateResult:
    th = th or Thresholds()
    if facts.brand_moment or feel is Feel.BRAND_COMIC:
        return GateResult(facts.name, True, (), "brand moment keeps the comic look")
    f: list[Finding] = []
    punch = feel is Feel.PUNCH
    if facts.boil_or_wobble:
        f.append(Finding("line_boil", f"{facts.boil_or_wobble} boiling or wobbling outlines"))
    if facts.halftone:
        f.append(Finding("material", "halftone texture on an information graphic"))
    if facts.squash_stretch and not punch:
        f.append(Finding("squash_stretch", "squash and stretch without physical motivation"))
    if facts.comic_burst:
        f.append(Finding("comic_burst", "comic burst shape"))
    if facts.elastic_or_bounce and not punch:
        f.append(Finding("bounce", "elastic or bounce easing"))
    if facts.shake and not punch:
        f.append(Finding("shake", "screen or element shake"))
    if facts.sparks:
        f.append(Finding("sparks", "spark particles on an information graphic"))
    limit = th.back_overshoot_punch if punch else th.back_overshoot_clean
    if facts.back_overshoot > limit:
        f.append(Finding("overshoot", f"back ease {facts.back_overshoot:g} > {limit:g}"))
    if facts.outline_px > th.outline_clean_px:
        f.append(
            Finding("outline", f"outline {facts.outline_px:g} px > {th.outline_clean_px:g} px")
        )
    if facts.sticker_edge:
        f.append(Finding("sticker_edge", "white sticker edge (allowed only on packshots)"))
    if facts.display_face:
        f.append(Finding("font_role", "comic display face outside a brand moment"))
    if facts.emoji:
        f.append(Finding("emoji", "emoji or icon decoration"))
    return GateResult(facts.name, not f, tuple(f))


def calibrate(
    references: Sequence[StyleFacts], baselines: Sequence[StyleFacts], feel: Feel = Feel.CLEAN
) -> Calibration:
    """References must pass and the baseline must fail, or the gate is wrong (v2 section 8)."""
    ref_bad = tuple(r.name for r in references if not evaluate(r, feel).passed)
    base_ok = tuple(b.name for b in baselines if evaluate(b, feel).passed)
    return Calibration(not ref_bad, len(base_ok) < len(baselines) and not base_ok, ref_bad, base_ok)
