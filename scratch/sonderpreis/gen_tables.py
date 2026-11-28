import json, re
d = json.load(open("shop-data.json", encoding="utf-8"))["articles"]
raw = {a["title"]: a for a in json.load(open("spb-data.json", encoding="utf-8"))["articles"]}
OVR = {"Gewitter Gigant": 25, "All-in Pyro": 48}
def eur(x): return f"{x:.2f}".replace(".", ",")
def shots(a):
    for k, v in OVR.items():
        if k in a["name"]: return v
    return a["shots"]
def nr(a): return a["url"].rsplit("-", 1)[-1].replace(".html", "")
def cat(a):
    c = a["category"].replace("Kategorie ", "")
    if not c: return "—"
    return re.sub(r"\s*laut CE-Nummer", "", c) + " (nur CE-Nr.)" if "laut CE" in c else re.sub(r"\s*\(.*", "", c)
G = {"A": [], "B": [], "C": [], "D": [], "E": []}
KEY = {
 "D": ["Jubiläumsbox"],
 "A": ["Gewitter Gigant", "Blizzard", "Wave Maker", "Greater Lion", "Miracle", "Steppenwolf", "Strammer", "Downforce", "All-in Pyro", "Zorro", "Tantor", "Fingerspitzen", "Supergeil", "King Rocker", "Pyro Meister", "Kickbox", "Wunderbar", "Chainsaw", "Hammerboy", "Fallas", "All Inclusive"],
 "B": ["Thunder Kong", "Drachenboot", "Pyro Party", "X-Treme", "Petrol", "Römisches Licht"],
 "C": ["Orc", "MILF", "Night Crawler", "Tiroler", "Wolkenkratzer", "Turbo Polyp"],
}
for a in d:
    g = next((k for k, ws in KEY.items() if any(w in a["name"] for w in ws)), "E")
    G[g].append(a)
def table(rows):
    out = ["| Nr | Artikel (Name im Shop) | Preis inkl. MwSt. | UVP | Schuss | Kaliber | Kategorie | Artikel-Nr. |", "|---|---|---|---|---|---|---|---|"]
    for i, a in enumerate(rows, 1):
        out.append(f"| {i} | {a['name']} | {eur(a['gross'])} € | {eur(a['uvp'])} € | {shots(a) or '—'} | {str(a['caliber_mm'])+' mm' if a['caliber_mm'] else '—'} | {cat(a)} | {nr(a)} |")
    return "\n".join(out)
for k, v in G.items(): print(k, len(v), [a["name"][:22] for a in v][:40])
json.dump({k: table(v) for k, v in G.items()}, open("tables.json", "w", encoding="utf-8"), ensure_ascii=False)
