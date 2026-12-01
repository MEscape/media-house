"""Build one graphics-first Short end to end.

    .venv/Scripts/python -m scripts.gfx_short.make_short aldi [--skip-gfx]
"""

import argparse
import glob
import json
import re
import sys
from pathlib import Path

from scripts.gfx_short import plates
from scripts.gfx_short.build_project import blank_moments, render_mov, write_project
from scripts.gfx_short.compose import compose
from scripts.gfx_short.sfx_rules import derive
from scripts.gfx_short.timeline import at, build

HOME = Path.home()
ASSETS = HOME / "Documents" / "MediaHouseAssets"
OUT = HOME / "mh-shorts-out" / "gfx"
SHORTS = HOME / "Downloads" / "shorts"
ALDI = HOME / "Downloads" / "aldi-jugendfeuerwerk-shorts"
GAOO = HOME / "Downloads" / "gaoo-hammer-short"
EMOJI = ASSETS / "emoji" / "fluent3d"
VFX = ASSETS / "vfx" / "overlays"


def music_file(video_id: str) -> Path:
    return Path(glob.glob(str(ASSETS / "music" / "yungbrooke" / "*" / f"*{video_id}*"))[0])


def portrait_broll(n: int = 4, words: tuple[str, ...] = ("firework",), portrait: bool = True) -> list[Path]:
    idx = json.loads((ASSETS / "broll" / "index.json").read_text(encoding="utf-8"))["clips"]
    hits = [c for c in idx if (c["height"] > c["width"] or not portrait)
            and any(w in (c["title"] + c["description"]).lower() for w in words)]
    return [ASSETS / c["file"] for c in hits[:n]]


HOT = re.compile(r"\d|dezember|aldi|jugendfeuerwerk|pyro|superstars|pyrokiste|brummer|highlight|euro|abgeliefert|"
                 r"artikel|platz|laut|single|shot|schein|f2|titan|nem|gaohammer|hammershot|viererpack|boom", re.I)


def emoji(t, code, x, y, size=220, dur=1.6, rot=None):
    e = {"t": round(t, 3), "src": f"img/emoji/{code}.png", "x": x, "y": y, "size": size, "dur": dur}
    if rot is not None:
        e["rot"] = rot
    return e


def aldi(words, cuts) -> dict:
    P = "img/"

    def A(t, n=0, **k):
        return at(words, t, n, **k)

    end = cuts[-1].end
    logo_aldi, weco = P + "aldi.png", P + "weco.png"
    w3, w4, w5, w6 = A("Und"), A("Auf", 0), A("Auf", 1), A("Die", 1)
    w7, w8 = A("Und", 1), A("Aber")
    t_cal1 = A("Aldi")
    weco_logo = [{"src": weco, "x": 930, "y": 470, "w": 190, "dt": 0.6, "rot": 7}]
    beats = [
        {"type": "calendar", "t0": 0.0, "t1": t_cal1 + 0.05, "from": "NOVEMBER", "to": "DEZEMBER", "day": "3",
         "sub": "AB DONNERSTAG", "logos": [{"src": logo_aldi, "x": 860, "y": 1250, "w": 300, "dt": 0.9, "rot": -7}]},
        {"type": "brochure", "t0": t_cal1, "t1": w3 + 0.25, "page": P + "prospekt.png", "hl": [20, 140, 380, 745],
         "zoom": 1.75, "dy": 190, "chip": "AB DO. 3.12.", "label": "JUGENDFEUERWERK",
         "logos": [{"src": logo_aldi, "x": 190, "y": 560, "w": 300, "dt": 0.55, "rot": -6}]},
        {"type": "ribbon", "t0": w3 + 0.25, "t1": w4 - 0.1, "text": "TOP 3",
         "minis": [{"src": P + "kiste.png", "n": 2, "dt": max(0.1, A("drei") - (w3 + 0.25))},
                   {"src": P + "superstars.png", "n": 3, "dt": max(0.3, A("Artikel") - (w3 + 0.25) - 0.1)},
                   {"src": P + "brummer.png", "n": 1, "dt": max(0.5, A("ansehen") - (w3 + 0.25) - 0.35)}]},
        {"type": "article", "t0": w4 - 0.12, "t1": w5 - 0.1, "rank": "PLATZ 3", "tag": "ALDI SÜD", "name": "PYRO SUPERSTARS",
         "nameSize": 112, "img": P + "superstars.png", "price": 8.99, "priceAt": A("8"), "nameAt": A("Pyro"),
         "accent": "#7b2cbf", "glow": "rgba(160,90,255,.55)", "logos": weco_logo},
        {"type": "article", "t0": w5 - 0.1, "t1": w6 - 0.1, "rank": "PLATZ 2", "tag": "ALDI SÜD", "name": "PYROKISTE",
         "nameSize": 130, "img": P + "kiste.png", "price": 4.99, "priceAt": A("4"), "nameAt": A("Pyrokiste"),
         "accent": "#0b7bd1", "glow": "rgba(60,170,255,.55)", "logos": weco_logo},
        {"type": "stamp", "t0": A("abgeliefert") - 0.05, "t1": w7 - 0.05, "text": "ABGELIEFERT", "y": 640, "size": 100,
         "w": 940, "color": "#1faa59"},
        {"type": "article", "t0": w7 - 0.08, "t1": w8 - 0.05, "rank": "HIGHLIGHT", "rankSize": 112, "tag": "MEIN FAVORIT",
         "name": "DICKE BRUMMER", "nameSize": 112, "img": P + "brummer.png", "price": 1.99, "priceAt": A("1"),
         "nameAt": A("dicken"), "accent": "#f2a900", "glow": "rgba(255,225,60,.6)", "plate": P + "dark.jpg",
         "logos": weco_logo},
        {"type": "cta", "t0": w8 - 0.05, "t1": end + 0.2, "lines": ["WELCHEN", "ARTIKEL", "WÜRDEST", "DU HOLEN?"], "hot": 3,
         "chip": "SCHREIB'S IN DIE KOMMENTARE", "items": [
             {"src": P + "superstars.png", "name": "Pyro Superstars", "n": 3, "color": "#7b2cbf"},
             {"src": P + "kiste.png", "name": "Pyrokiste", "n": 2, "color": "#0b7bd1"},
             {"src": P + "brummer.png", "name": "Dicke Brummer", "n": 1, "color": "#f2a900"}]},
    ]
    wipes = [{"t": t_cal1 - 0.18}, {"t": w3 + 0.05}, {"t": w4 - 0.3}, {"t": w5 - 0.28}, {"t": w6 - 0.3},
             {"t": w7 - 0.27}, {"t": w8 - 0.24}]
    ems = [emoji(A("Jugendfeuerwerk"), "1f386", 900, 700, 230, 1.5), emoji(A("ansehen"), "1f440", 900, 420, 220, 1.3),
           emoji(w4 + 0.5, "1f949", 900, 700, 230, 2.6), emoji(w5 + 0.5, "1f948", 900, 700, 230, 2.6),
           emoji(A("abgeliefert") + 0.1, "1f525", 160, 900, 260, 1.4, -8), emoji(w7 + 0.5, "1f947", 900, 700, 230, 3.0),
           emoji(w8 + 0.7, "1f4ac", 920, 360, 230, 2.0), emoji(w8 + 1.0, "2753", 150, 560, 200, 1.8, -12),
           emoji(0.9, "2728", 160, 560, 160, 1.2, -10),
           emoji(A("abgeliefert") + 0.35, "2705", 900, 520, 200, 1.3)]
    beats.append({"type": "rain", "t0": A("1") - 0.12, "t1": A("1") + 2.3, "count": 70, "z": 36})
    sfx = derive({"beats": beats, "wipes": wipes, "emoji": ems}, words, [{"t": w8 + 0.55, "cat": "core/riser"}])
    arts = [b for b in beats if b["type"] == "article"]
    fx = [{"t": b["t0"] + 0.04, "file": VFX / "impact_flash.mp4"} for b in arts]
    fx += [{"t": b["t0"] + 0.45, "file": VFX / "sparks_burst.mp4"} for b in arts]
    fx += [{"t": A("abgeliefert"), "file": VFX / "speed_lines.mp4"}, {"t": t_cal1 - 0.2, "file": VFX / "light_leak_warm.mp4"}]
    clips = portrait_broll(3)
    broll = []
    if clips:
        broll = [{"t": w3 + 0.25, "dur": 0.5, "file": clips[0], "ss": 1.0},
                 {"t": A("richtig") - 0.2, "dur": 1.0, "file": clips[1 % len(clips)], "ss": 2.0}]
    cap_words = [{"w": w.text, "s": w.start, "e": w.end, "hot": bool(HOT.search(w.text))} for w in words]
    return {"duration": round(end, 3), "beats": beats, "wipes": wipes, "emoji": ems, "captions": True,
            "captionY": 1560, "words": cap_words, "sfx": sfx, "fx": fx, "broll": broll,
            "music": {"file": music_file("dn8kU4TtL24"), "start": 13.0, "gain_db": -9}}


CONFIGS = {
    "aldi": {
        "src": SHORTS / "f1-feuerwerk-aldi-short.MP4", "words": OUT / "aldi_words.json",
        "segments": [(3.28, 8.05), (12.2, 15.95), (19.32, 23.4), (26.0, 30.35), (32.75, 35.5), (37.5, 42.1),
                     (46.1, 49.95)],
        "fixes": {}, "plan": aldi,
        "files": {"img/aldi.png": ALDI / "06_gfx/aldi-sued-logo.png", "img/weco.png": ALDI / "06_gfx/weco-logo.jpg",
                  "img/prospekt.png": ALDI / "04_arc/aldi-sued-prospekt-ab-do-3-12-2026-jugendfeuerwerk.png"},
        "cutouts": {"img/superstars.png": ALDI / "03_pck/pyro-superstars.png",
                    "img/kiste.png": ALDI / "03_pck/pyrokiste.png",
                    "img/brummer.png": ALDI / "03_pck/dicke-brummer.png"},
    },
    "gaoo": {
        "src": SHORTS / "lautester-single-shot-short.MP4", "words": OUT / "gaoo_words.json",
        "segments": [(6.45, 12.98), (19.0, 25.5), (38.1, 39.3), (46.0, 47.6), (51.2, 55.1), (58.6, 61.4),
                     (64.3, 66.8), (70.9, 74.5)],
        "fixes": {20: (19.05, 19.45), 41: (51.3, 51.8), 51: (64.36, 64.62)},
        "plan": lambda words, cuts: __import__("scripts.gfx_short.plan_gaoo", fromlist=["gaoo"]).gaoo(words, cuts),
        "files": {"img/gaoo.png": GAOO / "06_gfx/gaoo-logo.png"},
        "cutouts": {"img/hammer.png": GAOO / "03_pck/gaoo-hammer-single-shots.png"},
    },
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--skip-gfx", action="store_true")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    cfg = CONFIGS[a.name]
    work = OUT / a.name
    work.mkdir(parents=True, exist_ok=True)
    cuts, words = build(cfg["words"], cfg["segments"], cfg["fixes"])
    plan = cfg["plan"](words, cuts)
    plates.paper().save(work / "paper.jpg", quality=92)
    plates.dark().save(work / "dark.jpg", quality=92)
    files = {"img/paper.jpg": work / "paper.jpg", "img/dark.jpg": work / "dark.jpg", **cfg["files"]}
    for name, src in cfg["cutouts"].items():
        dest = work / Path(name).name
        plates.cutout(str(src), str(dest))
        files[name] = dest
    for c in {Path(e["src"]).stem for e in plan["emoji"]}:
        files[f"img/emoji/{c}.png"] = EMOJI / f"{c}.png"
    plan["assets"] = {"paper": "img/paper.jpg", "dark": "img/dark.jpg"}
    music = plan.pop("music")
    sfx_cues, fx, broll = plan.pop("sfx"), plan.pop("fx"), plan.pop("broll")
    (work / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    gfx = work / "gfx.mov"
    if not a.skip_gfx:
        write_project(work / "proj", plan, files)
        gfx.unlink(missing_ok=True)
        render_mov(work / "proj", gfx, workers=a.workers)
        for attempt in (1, 2):
            blank = blank_moments(gfx, plan)
            if not blank:
                break
            print(f"graphics render has blank moments {blank[:8]} (attempt {attempt})", flush=True)
            if attempt == 2:
                raise SystemExit("graphics render stayed blank: not composing")
            gfx.unlink(missing_ok=True)
            render_mov(work / "proj", gfx, workers=max(2, a.workers // 2))
    punches = [1.0 if i % 2 == 0 else 1.13 for i in range(len(cuts))]
    out = work / f"{a.name}-short.mp4"
    compose(cfg["src"], cuts, punches, gfx, fx, broll, sfx_cues, music, plan["duration"], out,
            plan.get("tail", 0.0))
    print("done", out, round(out.stat().st_size / 1e6, 1), "MB")


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    main()
