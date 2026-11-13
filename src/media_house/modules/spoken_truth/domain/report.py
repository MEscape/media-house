"""``divergence_report.md``: what was said differently from the script."""

from media_house.modules.spoken_truth.domain.model import DivergenceKind, SpokenTruth

_ORDER = (
    DivergenceKind.SUBSTITUTION,
    DivergenceKind.ASR_UNCERTAIN,
    DivergenceKind.OMISSION,
    DivergenceKind.INSERTION,
    DivergenceKind.REORDER,
    DivergenceKind.RETAKE,
    DivergenceKind.OPTIONAL_DROPPED,
    DivergenceKind.MINOR,
)


def _t(seconds: float) -> str:
    m, s = divmod(seconds, 60)
    return f"{int(m)}:{s:04.1f}"


def divergence_report(t: SpokenTruth) -> str:
    lines = [f"# Divergence report: {t.source_id}", ""]
    if not t.script_present:
        lines += ["No script was given: nothing to compare. Spoken numbers are listed below.", ""]
    lines += [
        f"* words recognised: {len(t.words)}; speech rate {t.speech_rate:.2f} words/s",
        f"* scenes found in the speech: {', '.join(s.scene_id for s in t.scenes) or 'none'}",
        f"* number conflicts: {len(t.conflicts)}",
        "",
    ]
    if t.conflicts:
        lines += ["## Number conflicts (never resolved silently)", ""]
        for c in t.conflicts:
            sp = f"said `{c.spoken.text}`" if c.spoken else "not said"
            sc = f"script `{c.script.text}`" if c.script else "not in the script"
            when = f" at {_t(c.spoken.start)}" if c.spoken and c.spoken.start is not None else ""
            lines.append(f"* **{c.scene_id or '?'}**{when}: {sp}; {sc} ({c.reason})")
        lines += ["", "Options for each: " + "; ".join(t.conflicts[0].options) + ".", ""]
    for kind in _ORDER:
        ds = [d for d in t.divergences if d.kind == kind]
        if not ds:
            continue
        lines += [f"## {kind.value} ({len(ds)})", ""]
        for d in ds:
            flag = " **number**" if d.number_related else ""
            note = f" ({d.note})" if d.note else ""
            lines.append(
                f"* {d.scene_id or '?'} {_t(d.start)}{flag}: "
                f"script `{d.script_text}` -> said `{d.spoken_text}`{note}"
            )
        lines.append("")
    if t.scenes:
        lines += ["## Scene boundaries from the real speech", ""]
        for s in t.scenes:
            prior = (
                f" (script window {_t(s.prior_start)}-{_t(s.prior_end)})"
                if s.prior_start is not None and s.prior_end is not None
                else ""
            )
            lines.append(
                f"* {s.scene_id} {_t(s.start)}-{_t(s.end)}, coverage {s.coverage:.0%}{prior}"
            )
        lines.append("")
    if t.notes:
        lines += ["## Notes", ""] + [f"* {n}" for n in t.notes] + [""]
    return "\n".join(lines)
