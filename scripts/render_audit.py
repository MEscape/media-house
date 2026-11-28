"""Systems auditor: check a finished pipeline run against its own rules and the project's facts.

    uv run python scripts/render_audit.py --home ~/mh-pyro-home --script P/00_kontext/x.md \
        [--out report.md] [--since 2026-11-18T08:00]

Independent of the planners: it reads what the run actually put on the timeline (the stored
timeline specification, graphics plan and sound design plan of the newest run in the home) and
judges it with its own rules. ``video_scorecard.py`` measures the rendered pixels and sound; this
one checks the content:

* every price card shows the facts table's price of the product it names;
* the running basket adds the table's price x quantity and never exceeds the order;
* every number on a stat card was said near it;
* music is never missing by accident (a track that ran out, no track found);
* speech pauses on the talking picture longer than 2.5 s (nothing else on screen);
* products of the table that are named but get no picture (card, packshot or page);
* the same overlay effect more than twice.

Exit code 0 = no failure, 1 = failures (warnings do not fail).
"""

import argparse
import json
import re
import sys
from datetime import datetime
from fractions import Fraction
from pathlib import Path
from typing import Any

_GAP = 2.5
_NAME_REACH = 10.0
#: How far before its price a product may be named (the scene composer's window).
_PRICE_REACH = 25.0


def _sec(v: Any) -> float:
    if isinstance(v, dict) and "numerator" in v:
        return v["numerator"] / v["denominator"]
    return float(v)


def _newest(home: Path, kind: str, since: datetime | None) -> dict[str, Any] | None:
    best: tuple[float, dict[str, Any]] | None = None
    for f in (home / "data/media/other").glob("*/*/*.json"):
        mtime = f.stat().st_mtime
        if since is not None and mtime < since.timestamp():
            continue
        if best is not None and mtime <= best[0]:
            continue
        try:
            head = f.read_text(encoding="utf-8")
        except OSError:
            continue
        if f'"document_type": "{kind}"' not in head and f'"document_type":"{kind}"' not in head:
            continue
        best = (mtime, json.loads(head))
    return best[1] if best else None


def _facts(script: str) -> tuple[dict[str, dict[str, str]], dict[str, str]]:
    """Product rows (name -> column -> cell) and the summary rows of the brief's tables."""
    rows: dict[str, dict[str, str]] = {}
    summary: dict[str, str] = {}
    head: list[str] = []
    for line in script.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            head = []
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if set("".join(cells)) <= set("-: "):
            continue
        if not head:
            head = cells
            continue
        if len(cells) == 2:
            summary[cells[0]] = cells[1]
        else:
            rows[cells[0]] = dict(zip(head[1:], cells[1:], strict=False))
    return rows, summary


def _euro(text: str) -> Fraction | None:
    m = re.search(r"(\d+(?:\.\d{3})*(?:,\d+)?)\s*€", text)
    if not m:
        return None
    return Fraction(m.group(1).replace(".", "").replace(",", "."))


def _fold(text: str) -> str:
    return re.sub(r"[^a-z0-9äöüß]+", "", text.casefold())


def _keys(name: str) -> list[str]:
    """The name folded whole, and its distinctive words (5+ letters) as the recogniser may split
    or mishear the rest ("Crackling-Deems" still says "crackling")."""
    words = [_fold(w) for w in name.split()]
    return [_fold(name), *[w for w in words if len(w) >= 4]]


def _edits(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def _named(name: str, text: str) -> bool:
    """The name is said in ``text``: whole, or one of its distinctive words heard with a slip
    (one letter off up to 7 letters, two from 8: "Ahsoka", "Pyrodrone", "Schreckschrauben")."""
    folded = _fold(text)
    if _fold(name) in folded:
        return True
    heard = [_fold(w) for w in re.split(r"[\s,.!?;:-]+", text) if w]
    for key in _keys(name)[1:] or [_fold(name)]:
        limit = 1 if len(key) < 8 else 2
        if any(abs(len(h) - len(key)) <= limit and _edits(h, key) <= limit for h in heard):
            return True
    return False


def _speech(srt: str) -> list[tuple[float, float, str]]:
    out = []
    for block in srt.strip().split("\n\n"):
        lines = block.splitlines()
        if len(lines) < 3:
            continue
        stamps = re.findall(r"(\d+):(\d+):(\d+),(\d+)", lines[1])
        if len(stamps) != 2:
            continue
        t = [int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000 for h, m, s, ms in stamps]
        out.append((t[0], t[1], " ".join(lines[2:])))
    return out


def audit(
    home: Path, script: str, since: datetime | None
) -> tuple[list[str], list[str], dict[str, Any]]:
    fails: list[str] = []
    warns: list[str] = []
    timeline = _newest(home, "timeline_specification", since)
    graphics = _newest(home, "graphics_plan", since)
    sound = _newest(home, "sound_design_plan", since)
    if timeline is None or graphics is None or sound is None:
        return ["no complete run found in the home (timeline, graphics, sound)"], [], {}
    rows, summary = _facts(script)
    price_of = {n: _euro(r.get("Preis", "")) for n, r in rows.items()}
    qty_of = {
        n: int(r.get("Menge") or 1) for n, r in rows.items() if (r.get("Menge") or "1").isdigit()
    }
    said = _speech(timeline["subtitles"]["srt"])
    fps = 30000 / 1001
    cards: list[tuple[float, float, str, dict[str, Any], str]] = []
    for g in graphics["graphics"]:
        req = g["request"]
        content = req["content"]
        a = g["frames"]["start_frame"] / fps
        b = g["frames"]["end_frame"] / fps
        spec: dict[str, Any] = {}
        if content.get("scene"):
            try:
                spec = json.loads(content["scene"])
            except ValueError:
                spec = {}
        part = content.get("headline", "") if req["kind"] == "scene" else req["kind"]
        cards.append((a, b, part, spec, content.get("variant", "")))

    def at(t: float) -> str:
        return f"{int(t // 60)}:{t % 60:04.1f}"

    # 1 prices
    priced = 0
    for a, _, part, spec, _ in cards:
        if part == "packshot" and "price" in spec:
            priced += 1
            name, shown = spec.get("name", ""), _euro(str(spec["price"]))
            table = price_of.get(name)
            if table is None:
                fails.append(f"{at(a)} price card for {name!r}: not in the facts table")
            elif shown != table:
                fails.append(f"{at(a)} price card {name}: shows {spec['price']}, table {table}")
            # the card must follow its product's name: the same price of another product
            # ("Asoka 4,50" over "die Crackling Beams kosten 4,50") is a wrong card
            # the composer's rule: the name before the price, no other product named between
            near = [t for s0, e0, t in said if a - _PRICE_REACH < e0 and s0 < a + 1.0]
            hit = max((k for k, t in enumerate(near) if _named(name, t)), default=None)
            others = [
                o
                for o in rows
                if o != name and hit is not None and any(_named(o, t) for t in near[hit + 1 :])
            ]
            if hit is None or others:
                fails.append(f"{at(a)} price card {name}: {name} is not named before it")
    # 2 running basket
    order = _euro(summary.get("Zwischensumme vor Rabattcode", "")) or sum(
        (p * qty_of.get(n, 1) for n, p in price_of.items() if p is not None), Fraction(0)
    )
    for a, _, part, spec, _ in cards:
        if part == "cart" and "to" in spec:
            to = Fraction(str(spec["to"])).limit_denominator(100)
            if order and to > order + Fraction(1, 100):
                fails.append(
                    f"{at(a)} basket {float(to):.2f} € exceeds the order {float(order):.2f} €"
                )
    # 3 stat numbers said nearby
    for a, b, part, spec, _ in cards:
        if part != "stat":
            continue
        value = str(spec.get("value", ""))
        digits = re.sub(r"\D", "", value)
        near = " ".join(t for s, e, t in said if s < b + 5 and e > a - 5)
        if digits and digits not in re.sub(r"\D", "", near):
            warns.append(
                f"{at(a)} stat {spec.get('label')} {value!r}: the figure is not said near it"
            )
        if spec.get("compare"):
            warns.append(
                f"{at(a)} stat {spec.get('label')} compares {len(spec['compare'])} products"
            )
    # 4 music never missing by accident
    for free in sound.get("music_free", []):
        why = free.get("reason", "")
        if any(k in why for k in ("ran out", "no suitable track")):
            fails.append(
                f"{at(_sec(free['timeline_start']))}-{at(_sec(free['timeline_end']))} no music: {why}"
            )
    # 5 speech pauses on the bare talking picture
    full = [
        (a, b)
        for a, b, part, _, v in cards
        if v in ("full", "hero") or part in ("product_sticker",)
    ]
    covers = [
        (v["start_frame"] / fps, v["end_frame"] / fps) for v in timeline["video"] if v["layer"] > 0
    ]
    bookends = [
        (_sec(f["timeline_start"]), _sec(f["timeline_end"]))
        for f in sound.get("music_free", [])
        if "intro" in f.get("reason", "") or "outro" in f.get("reason", "")
    ]
    busy = full + covers + bookends
    intro_end = max((s for s, _, _ in said[:1]), default=0.0)
    for (s0, e0, _), (s1, _, _) in zip(said, said[1:], strict=False):
        gap = s1 - e0
        if gap <= _GAP or s0 < intro_end:
            continue
        shown = sum(max(0.0, min(s1, b) - max(e0, a)) for a, b in busy)
        if shown < 0.5 * gap:
            fails.append(f"{at(e0)} {gap:.1f} s without speech on the talking picture")
    # 6 named products without a picture
    end = said[-1][1] if said else 0.0
    for name in rows:
        key = _fold(name)
        hits = [s for s, _, t in said if key and key in _fold(t)]
        if not hits:
            continue
        t0 = hits[0]
        pictured = any(
            a - 1 < t0 + _NAME_REACH
            and b > t0 - 1
            and (spec.get("name") == name or part == "product_sticker")
            for a, b, part, spec, _ in cards
        ) or any(a < t0 + 6 and b > t0 for a, b in covers)
        if not pictured and t0 < end:
            warns.append(f"{at(t0)} {name} is named but no card, packshot or page shows it")
    # 7 repeated overlays
    counts: dict[str, int] = {}
    for _, _, part, _, v in cards:
        if v == "overlay" and part.startswith("fx_"):
            counts[part] = counts.get(part, 0) + 1
    for part, n in counts.items():
        if n > 2:
            warns.append(f"overlay {part} used {n} times")
    stats = {
        "price_cards": priced,
        "products_in_table": len(rows),
        "overlays": sum(counts.values()),
        "graphics": len(cards),
        "music_cues": len([m for m in sound.get("music", []) if m.get("segments")]),
    }
    return fails, warns, stats


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", type=Path, required=True)
    ap.add_argument("--script", type=Path, required=True)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--since", type=datetime.fromisoformat)
    a = ap.parse_args()
    fails, warns, stats = audit(a.home.expanduser(), a.script.read_text(encoding="utf-8"), a.since)
    lines = [
        "# Systems audit",
        "",
        f"stats: {json.dumps(stats)}",
        "",
        f"## Failures ({len(fails)})",
    ]
    lines += [f"- {f}" for f in fails] or ["- none"]
    lines += ["", f"## Warnings ({len(warns)})"] + ([f"- {w}" for w in warns] or ["- none"])
    text = "\n".join(lines) + "\n"
    if a.out:
        a.out.write_text(text, encoding="utf-8")
    sys.stdout.write(text)
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
