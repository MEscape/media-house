"""SFX rules of a graphics-first Short: one sound per KIND of moment, derived from the plan itself.

    every pop-up (emoji, sticker, chip, mini card, fact card)   -> pop
    every wipe / scene change / fly-in                          -> whoosh
    every slam (rank, keyword, stamp, hero line)                -> impact
    every spoken sum of money                                   -> cashier
    a cross-out -> buzzer, a confirmation -> success

Levels are RELATIVE to the voice: every file is peak-normalised in ``compose`` to the category's target
(dBFS below), so the same kind of moment always sounds equally loud whatever the file.
"""

import re

#: peak level (dBFS) each category is normalised to before mixing; the voice peaks at about -4 dBFS.
TARGET_PEAK_DB = {
    "core/pop": -20.0, "core/whoosh": -19.0, "core/swish_swipe": -19.0, "core/impact": -15.0,
    "core/cinematic_hit": -14.0, "core/cash_register": -16.0, "core/correct_success": -18.0,
    "core/fail_buzzer": -19.0, "core/riser": -22.0, "core/click": -22.0, "special/fireworks": -9.0,
}
MONEY = re.compile(r"euro|€|dollar|cent\b", re.I)
MIN_GAP = 0.16  # the same sound twice closer than this is one sound


def _beat_cues(b: dict) -> list[tuple[float, str]]:
    t0, kind = b["t0"], b["type"]
    c: list[tuple[float, str]] = []
    logos = [(t0 + lg["dt"], "pop") for lg in b.get("logos", [])]
    if kind == "calendar":
        c += [(t0 + 0.05, "whoosh"), (t0 + 1.28, "impact"), (t0 + 1.3, "pop")]
    elif kind == "brochure":
        c += [(t0 + 0.05, "whoosh"), (t0 + 0.28, "pop"), (t0 + 1.0, "click"), (t0 + 1.12, "pop")]
    elif kind == "ribbon":
        c += [(t0 + 0.05, "whoosh")] + [(t0 + m["dt"], "pop") for m in b.get("minis", [])]
    elif kind == "article":
        c += [(t0 + 0.1, "impact"), (t0 + 0.38, "whoosh")]
        if b.get("tag"):
            c.append((t0 + 0.4, "pop"))
        if b.get("price"):
            c.append((b["priceAt"] + 0.05, "pop"))
    elif kind == "stamp":
        c.append((t0 + 0.05, "impact"))
    elif kind == "slam":
        c.append((t0 + 0.05, "impact"))
    elif kind == "hero":
        c += [(t0 + 0.12, "impact")] + [(ln["t"] + 0.05, "impact") for ln in b.get("lines", [])]
    elif kind == "doc":
        c += [(t0 + 0.05, "whoosh"), (b.get("xAt", t0 + 0.8), "buzzer"), (b.get("bannerAt", t0 + 1.3), "success")]
    elif kind == "facts":
        c += [(t0 + 0.08, "whoosh")] + [(t0 + it.get("dt", 0.9), "pop") for it in b.get("items", [])]
    elif kind == "cta":
        c += [(t0 + 0.05, "whoosh")] + [(t0 + 0.55 + i * 0.22, "pop") for i, _ in enumerate(b.get("items", []))]
        c.append((t0 + 1.4, "pop"))
    return c + logos


SOUND = {"pop": "core/pop", "whoosh": "core/swish_swipe", "impact": "core/impact", "click": "core/click",
         "buzzer": "core/fail_buzzer", "success": "core/correct_success", "cash": "core/cash_register"}


def derive(plan: dict, words: list, extra: list[dict] | None = None) -> list[dict]:
    """The SFX cue list of a plan: ``[{t, cat, k}]`` (k = which file of the category, stable per slot)."""
    cues: list[tuple[float, str]] = []
    for b in plan["beats"]:
        cues += _beat_cues(b)
    cues += [(w["t"], "swish") for w in plan.get("wipes", [])]
    cues += [(e["t"] + 0.08, "pop") for e in plan.get("emoji", [])]
    # every spoken sum of money: the cashier on the word that names it (one per phrase)
    last = -9.0
    for w in words:
        if MONEY.search(w.text) and w.start - last > 1.2:
            cues.append((w.start, "cash"))
            last = w.start
    out: list[dict] = []
    seen: dict[str, float] = {}
    for t, kind in sorted(cues):
        cat = "core/swish_swipe" if kind == "swish" else SOUND[kind]
        if t - seen.get(cat, -9.0) < MIN_GAP:
            continue
        seen[cat] = t
        out.append({"t": round(max(0.0, t), 3), "cat": cat, "k": 0})  # k = 0: ONE file per kind
    for e in extra or []:  # explicit one-offs (a riser, the BOOM)
        out.append({"k": 0, **e})
    return sorted(out, key=lambda c: c["t"])
