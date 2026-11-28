"""spb-data.json -> planner shop-data.json (price_basis gross)."""
import json, re
d = json.load(open("spb-data.json", encoding="utf-8"))
f = lambda s: float(s.replace(".", "").replace(",", ".")) if s else None
def first_int(s, unit):
    m = re.search(rf"(\d+)\s*{unit}", s or ""); return int(m.group(1)) if m else None
def grams(s):
    m = re.search(r"([\d.]+(?:,\d+)?)\s*(?:g|gr)\b", s or "")
    return round(float(m.group(1).replace(".", "").replace(",", "."))) if m else None
SHOTS = {"Gewitter Gigant": 25, "All-in Pyro": 48, "Wunderbar": None}
def shots(a):
    t = a["title"] + " " + a["tech"].get("Lieferumfang", "") + " " + a["description"][:300]
    m = re.search(r"(\d+)[- ]Schuss|mit (\d+) Schuss|(\d+) Schüsse|(\d+) Schuss", t)
    return int(next(g for g in m.groups() if g)) if m else None
out = []
for a in d["articles"]:
    t = a["tech"]
    cat = t.get("Kategorie", "")
    ce = t.get("CE-Registriernummer", "")
    if not cat:
        m = re.search(r"-(F[12])[-–−]", ce.replace("−", "-").replace("–", "-"))
        cat = f"Kategorie {m.group(1)} laut CE-Nummer" if m else ""
    else:
        cat = "Kategorie " + cat
    h = re.search(r"(\d+)\s*m\b", t.get("Effekthöhe", "").replace("ca. ", "").split("-")[-1]) if t.get("Effekthöhe") else None
    out.append({
        "name": re.sub(r"\s+", " ", a["title"]), "qty": 1, "url": a["url"],
        "gross": f(a["price"]), "uvp": f(a["uvp"]), "net": None,
        "attributes": {"Brenndauer": t.get("Brenndauer", "")},
        "technical": t, "effects_text": a["description"][:600], "intro": "",
        "shots": shots(a), "caliber_mm": first_int(t.get("Kaliber"), "mm"),
        "burn_seconds": first_int(t.get("Brenndauer"), "Sekunde"),
        "category": cat, "nem_g": grams(t.get("NEM") or t.get("NEM pro Konsumenten-Einheit")),
        "height_m": int(h.group(1)) if h else None, "launch": "", "effects": "", "maker": "", "title": a["title"], "image": "",
    })
json.dump({"fetched_at": d["fetched_at"], "source": d["source"], "price_basis": "gross", "vat": 1.19,
           "articles": out, "unmatched": [], "incomplete": []}, open("shop-data.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(out), sum(1 for o in out if o["shots"]), "with shots;", sum(1 for o in out if o["category"]), "with category")
