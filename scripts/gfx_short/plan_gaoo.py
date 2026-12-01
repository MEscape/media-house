"""Beat plan of the Gaoo Hammer Short (lautester Single Shot)."""

from scripts.gfx_short.sfx_rules import derive
from scripts.gfx_short.timeline import at


def gaoo(words, cuts) -> dict:
    from scripts.gfx_short.make_short import HOT, VFX, emoji, music_file, portrait_broll

    P = "img/"

    def A(t, n=0, **k):
        return at(words, t, n, **k)

    end = cuts[-1].end + 1.3
    hammer = P + "hammer.png"
    g_logo = [{"src": P + "gaoo.png", "x": 170, "y": 1180, "w": 230, "dt": 1.0, "rot": -7}]
    t2, t3, t4, t5, t7, t8 = A("und"), A("Der", 1), A("Silvester"), A("Jedes"), A("Der", 3), A("Aber")
    t6 = A("Titan")
    boom = A("Hammershot") - 0.05
    n5 = t5 - 0.05
    beats = [
        {"type": "hero", "t0": 0.0, "t1": t2 - 0.05, "img": hammer,
         "lines": [{"text": "DER LAUTESTE", "t": A("lauteste"), "size": 150},
                   {"text": "SINGLE SHOT", "t": A("Single"), "size": 150, "color": "#ffd400"},
                   {"text": "DEUTSCHLANDS", "t": A("Deutschland"), "size": 140}], "logos": g_logo},
        {"type": "doc", "t0": t2 - 0.02, "t1": t3 - 0.05, "title": "ERLAUBNIS FÜR SPRENGSTOFFE",
         "banner": "KEIN SCHEIN NÖTIG", "xAt": A("nicht"), "bannerAt": A("Schein") - 0.1},
        {"type": "ribbon", "t0": t3 - 0.05, "t1": t4 - 0.05, "text": "GAOHAMMER"},
        {"type": "stamp", "t0": A("F2"), "t1": t4 - 0.05, "text": "KATEGORIE F2", "y": 640, "size": 100,
         "w": 960, "color": "#e63946"},
        {"type": "calendar", "t0": t4 - 0.05, "t1": A("verkauft") + 0.1, "from": "DEZEMBER", "to": "DEZEMBER",
         "day": "31", "sub": "SILVESTER", "bandColor": "#0b3d91"},
        {"type": "stamp", "t0": A("verkauft") + 0.1, "t1": n5, "text": "AB 18", "y": 640, "size": 150, "w": 700,
         "color": "#1faa59"},
        {"type": "facts", "t0": n5, "t1": t6 - 0.05, "title": "DAS STECKT DRIN", "img": hammer, "items": [
            {"big": "4", "small": "ROHRE", "dt": A("vier") - n5, "color": "#ffd400"},
            {"big": "30", "small": "MM KALIBER", "dt": A("30mm") - n5, "color": "#fff"},
            {"big": "25g", "small": "NEM PRO ROHR", "dt": A("25g") - n5, "color": "#ffd400"},
            {"big": "F2", "small": "AB 18", "dt": A("NEM,") - n5, "color": "#e63946", "fg": "#fff"}]},
        {"type": "slam", "t0": t6, "t1": t7 - 0.05, "text": "TITAN-SALUT", "size": 190, "y": 700, "color": "#ffd400"},
        {"type": "article", "t0": t7 - 0.08, "t1": t8 - 0.06, "rank": "4ER-PACK", "rankSize": 120, "tag": "GAOO",
         "name": "HAMMER SINGLE SHOT", "nameSize": 92, "img": hammer, "price": 15.95, "priceAt": A("16"),
         "nameAt": t7 + 0.15, "accent": "#e63946", "plate": P + "dark.jpg", "glow": "rgba(255,70,70,.5)",
         "priceNote": "ca. 16 EURO"},
        {"type": "slam", "t0": boom, "t1": end, "text": "BOOM!", "size": 330, "y": 760, "color": "#ffd400",
         "amp": 34},
    ]
    wipes = [{"t": t2 - 0.22}, {"t": t3 - 0.27}, {"t": t4 - 0.28}, {"t": n5 - 0.23}, {"t": t7 - 0.3}]
    ems = [emoji(A("lauteste") + 0.1, "1f50a", 900, 1450, 230, 1.6), emoji(A("Schein") + 0.1, "1f6ab", 160, 520, 220, 1.6),
           emoji(A("18"), "1f51e", 880, 420, 230, 1.6), emoji(t6, "1f4a5", 150, 1050, 260, 1.5),
           emoji(A("kostet"), "1f4b0", 900, 560, 220, 1.4), emoji(A("klingt"), "1f50a", 900, 520, 240, 1.6),
           emoji(A("Hammershot"), "1f92f", 160, 1000, 300, 1.4, -10)]
    beats.append({"type": "rain", "t0": A("16") - 0.15, "t1": A("16") + 2.2, "count": 64, "z": 36})
    sfx = derive({"beats": beats, "wipes": wipes, "emoji": ems}, words,
                 [{"t": boom - 0.85, "cat": "core/riser"}, {"t": boom, "cat": "special/fireworks"},
                  {"t": boom, "cat": "core/cinematic_hit"}, {"t": boom + 0.02, "cat": "core/impact"}])
    fx = [{"t": 0.6, "file": VFX / "shockwave.mp4"}, {"t": A("lauteste"), "file": VFX / "speed_lines.mp4"},
          {"t": A("nicht"), "file": VFX / "alarm_pulse.mp4"}, {"t": t6, "file": VFX / "impact_flash.mp4"},
          {"t": t6 + 0.05, "file": VFX / "shockwave.mp4"}, {"t": t7 + 0.04, "file": VFX / "impact_flash.mp4"},
          {"t": t7 + 0.45, "file": VFX / "sparks_burst.mp4"}, {"t": boom, "file": VFX / "impact_flash.mp4"},
          {"t": boom, "file": VFX / "shockwave.mp4"}, {"t": boom + 0.05, "file": VFX / "sparks_burst.mp4"}]
    # the ending: a real test of the shot, third-party footage kept in the vault with its creator as credit
    from scripts.gfx_short.make_short import ASSETS
    import json

    vault = json.loads((ASSETS / "library" / "library.json").read_text(encoding="utf-8"))["entries"]
    test = next(e for e in vault if e["key"] == "footage:gaoo-hammer-single-shots-test-1")
    clip = ASSETS / "library" / test["file"]
    # the bang is 1.8 s into the clip: it lands on the BOOM
    broll = [{"t": boom - 1.15, "dur": 2.55, "file": clip, "ss": 0.65}]
    beats.append({"type": "credit", "t0": boom - 1.15, "t1": end, "text": "Video: " + test["credit"], "z": 47})
    cap_words = [{"w": w.text, "s": w.start, "e": w.end, "hot": bool(HOT.search(w.text))} for w in words]
    return {"duration": round(end, 3), "tail": 1.3, "beats": beats, "wipes": wipes, "emoji": ems, "captions": True,
            "captionY": 1560, "words": cap_words, "sfx": sfx, "fx": fx, "broll": broll,
            "music": {"file": music_file("X9Hxv5OMyg4"), "start": 17.8, "gain_db": -9}}
