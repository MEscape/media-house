import json, re
from fractions import Fraction

d = json.load(open("spb-data.json", encoding="utf-8"))
arts = d["articles"]
# 2025 order form (Bestellformular, letzter Abgabetermin 20.12.2025) – prices incl. VAT
f25 = {"Greater Lion": "99,95", "Blizzard Storm": "49,95", "Wave Maker": "12,95", "All-in Pyro": "27,95",
       "Steppenwolf": "33,33", "King Rocker": "9,99", "Downforce": "19,95", "Fingerspitzengefühl": "7,99",
       "Strammer Max": "5,99", "Tiroler": "1,99", "Supergeil": "2,99", "Gewitter Gigant": "8,99",
       "MILF": "8,99", "Wolkenkratzer": "14,95", "Römisches Licht": "2,99", "Thunder Kong": "4,99",
       "Orc": "1,99", "Petrol Rockets": "16,95", "Drachenboot": "14,95", "Pyro Party": "6,99",
       "Amalfi Colors": "20,00", "Wunderbar": "20,00"}
num = lambda s: Fraction(s.replace(",", "."))
def shots(a):
    t = a["title"] + " " + a["tech"].get("Lieferumfang", "")
    m = re.search(r"(\d+)[- ]Schuss|mit (\d+) Schuss|Schuss[^\d]*(\d+)", t)
    return int(next(g for g in m.groups() if g)) if m else None
def key25(title):
    for k in f25:
        if k.lower() in title.lower(): return k
rows = []
for a in arts:
    s = shots(a); p = num(a["price"]); k = key25(a["title"])
    rows.append((a, s, p, k))
print("## Vergleich 2025/26 (Bestellformular) -> 2026/27 (Shop, Stand", d["fetched_at"][:10] + ")")
up = down = same = 0
for a, s, p, k in rows:
    if k:
        o = num(f25[k]); diff = p - o
        up += diff > 0; down += diff < 0; same += diff == 0
        print(f"{k:<20} {f25[k]:>6} -> {a['price']:>6}  {float(diff):+.2f}")
print("up", up, "down", down, "same", same)
print("\nPro Schuss (nur Batterien mit Schusszahl):")
for a, s, p, k in sorted([r for r in rows if r[1]], key=lambda r: r[2] / r[1]):
    print(f"{float(p/s):.3f} €/Schuss  {a['title'][:42]:<42} {s:>4} Schuss {a['price']} €")
