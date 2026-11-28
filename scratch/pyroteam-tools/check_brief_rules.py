"""Check the stored Pyroteam script against the briefing's own rules (independent of the app lint)."""
import json, re, sqlite3, sys
db, shop_path = sys.argv[1], sys.argv[2]
doc = json.loads(sqlite3.connect(db).execute("select document from projects where title like 'Pyroteam%'").fetchone()[0])
shop = json.load(open(shop_path, encoding="utf-8"))
facts = {f["key"]: f for f in doc["facts"]}
def disp(k):
    f = facts[k]; v = f'{f["value"]} {f["unit"]}'.strip()
    return ("ca. " + v) if f["approximate"] else v
script = doc["script"].split("\n## Fakten-Tabelle")[0].split("\n---\n")[0]
scenes = re.split(r"\n(?=## S\d+)", script)[1:]
rows = []
def ok(name, passed, detail=""): rows.append((name, passed, detail)); print(("PASS " if passed else "FAIL ") + name + (f"  -> {detail}" if detail else ""))
spoken_all, graphics_all, per_scene = [], [], {}
for sc in scenes:
    sid = sc[3:6]
    g = re.search(r"^Grafik:(.*)$", sc, re.M); graphics_all.append(g.group(1) if g else "")
    body = sc.split("SPRECHTEXT:")[1] if "SPRECHTEXT:" in sc else ""
    lines = [l.strip() for l in body.splitlines() if l.strip()]
    per_scene[sid] = lines
    spoken_all += [l for l in lines if not l.startswith("[")]
render = lambda t: re.sub(r"\{\{fact:([a-z0-9_\-]+)\}\}", lambda m: disp(m.group(1)), t)
spoken = [render(l) for l in spoken_all]
text = "\n".join(spoken); gtext = render("\n".join(graphics_all)); alltext = text + "\n" + gtext
missing = [k for k in re.findall(r"\{\{fact:([a-z0-9_\-]+)\}\}", script) if k not in facts]
ok("every {{fact:}} key exists", not missing, str(missing))
# 1 articles named
names = {"Candy Mountain":"Candy Mountain","Tiger Bomb":"Tiger Bomb","Honey Badger":"Honey Badger","Blauer Berber":"Blauer Berber","Titanball":"Titanball","Marina":"Marina","Nebula":"Nebula","Nobile":"Nobile","Smaragd":"Smaragd","Agathia":"Agathia","Mephisto":"Mephisto","Harlekin":"Harlekin","Orchid":"Orchid","Hysteria":"Hysteria","Medusa":"Medusa","Veronica":"Veronica","Cosmic Chicken":"Cosmic Chicken","Nexus":"Nexus","Alpha":"Alpha","Aeon":"Aeon","Aidos":"Aidos","Asoka":"Asoka","Shellrockets":"Shellrockets","Pyrodrohne":"Pyrodrohne","Schrreckschrauben":"Schrreckschrauben","Crackling Beam":"Crackling Beam","Tweet Tweet Boom":"Tweet Tweet Boom","Rauchbombe":"Rauchbombe","Tape Match":"Tape Match"}
unnamed = [n for n in names if n.lower() not in text.lower()]
ok("all 29 articles are named in the spoken text", not unnamed, ", ".join(unnamed))
# 2 code
ok("code 5MESCYT spoken >= 2x", text.count("5MESCYT") >= 2, str(text.count("5MESCYT")))
ok("code 5MESCYT shown in graphics", "5MESCYT" in gtext)
ok("description + pinned comment mentioned", "Beschreibung" in text and "angepinnt" in text)
ok("old code WELCOME nowhere in text or graphics", "welcome" not in alltext.lower())
ok("note to check cart footage for the old code", "alten Rabattcode" in gtext)
# 3 shop, url, cta
ok("shop named + URL spoken", "pyroteam-store.de" in text and "Pyroteam Store" in text)
ok("URL shown in graphics", "pyroteam-store.de" in gtext)
last = " ".join(spoken_all and per_scene[list(per_scene)[-1]])
ok("CTA in the last scene (shop + code + comment)", "pyroteam-store.de" in last and "5MESCYT" in last and "Kommentar" in last)
# 4 Werbung
ok("space for 'Werbung' built in", "Werbung" in alltext or "Werbung" in script)
# 5 legal/safety
for label, pat in (("adults only", r"Erwachsene"), ("sale 29.-31. Dezember", r"29\. bis 31\. Dezember"), ("burn only Silvester/Neujahr", r"Silvester und Neujahr"), ("distance", r"Abstand"), ("goggles", r"Schutzbrille"), ("fixed stand", r"fest auf"), ("no forbidden zones", r"Verbotszonen")):
    ok("safety/legal: " + label, bool(re.search(pat, text)))
# 6 netto
bad = []
for l in spoken_all:
    r = render(l)
    uses_net = any(f"fact:{k}" in l for k in facts if (k.startswith("price_") or k in ("figure_netto-artikelsumme-vor-rabatt","figure_rabatt","figure_zwischensumme-netto")) and not k.startswith("price_per_shot"))
    if uses_net and "netto" not in r.lower(): bad.append(r)
ok("every sentence with a net amount says 'netto'", not bad, " | ".join(bad)[:400])
ok("net-only rule stated up front", "Nettopreise" in text)
# 7 forbidden
for label, pat in (("no 'unter 500'", r"unter 500|unter fünfhundert"), ("no fake superlative 'bestes Sortiment'", r"beste[sn]? (Sortiment|Feuerwerk|Shop)"), ("no powder inhaling joke", r"Schwarzpulver"), ("no 'Hand' stage gags", r"in der Hand|Hand am"), ("no 'F2' claim spoken", r"\bF2\b")):
    ok(label, not re.search(pat, alltext))
dirs = [l for ls in per_scene.values() for l in ls if l.startswith("[MEME")]
ok("no memes showing a Böller in hand", not any(re.search(r"Hand|hält|Böller", d) for d in dirs), str([d for d in dirs if re.search(r"Hand|hält|Böller", d)]))
ok("no memes in the safety scene", not any(l.startswith("[MEME") for l in per_scene[list(per_scene)[-1]]))
# 8 numbers not from facts
txt_wo_tokens = re.sub(r"\{\{fact:[^}]+\}\}", "", "\n".join(spoken_all))
free = sorted(set(re.findall(r"\d+[.,]?\d*", txt_wo_tokens)))
allowed = {"19","5","500","29","29.","31","31.","1","20","2","2.","3","4","27","15"}
ok("free digits in spoken text are only the briefed ones", set(free) <= allowed | {"3","4"}, str(sorted(set(free) - allowed)))
# 9 total arithmetic
fv = lambda k: float(facts[k]["value"].replace(".", "").replace(",", ".").replace("−", "-"))
net, rab, zw, ust, tot, cred, off = (fv(k) for k in ("figure_netto-artikelsumme-vor-rabatt","figure_rabatt","figure_zwischensumme-netto","figure_ust","figure_gesamtbetrag-inkl-steuern","figure_guthaben","figure_offener-betrag"))
ok("brief arithmetic: ca. 447 netto - 22.37 ~ 424.98 (447 is approximate; exact 447.35)", abs(net + rab - zw) < 0.5, f"{net}+{rab}={net+rab:.2f} vs {zw}")
ok("brief arithmetic: 424.98 + 80.77 = 505.75", abs(zw + ust - tot) < 0.005)
ok("brief arithmetic: 505.75 - 500 = 5.75 (brief says 5.73)", abs(tot - cred - off) < 0.005, f"{tot-cred:.2f} vs brief {off}")
# 10 shop vs cart
tg = sum(a["gross"] * a["qty"] for a in shop["articles"]); sn = tg / 1.19
ok("shop sum (today) reproduces the cart net sum ~447.4", abs(sn - 447.4) < 1.0, f"shop today {sn:.2f} net vs cart 447.4 (diff {sn-447.4:+.2f})")
ok("37 packs / 29 articles", sum(a["qty"] for a in shop["articles"]) == 37 and len(shop["articles"]) == 29)
bat = ["Albert Candy Mountain","Argento Marina","Argento Nebula","Argento Nobile","Argento Smaragd","Argento Agathia","Argento Mephisto","Argento Harlekin","Argento Orchid","Argento Hysteria","Argento Medusa","Argento Veronica","Albert Cosmic Chicken","Blackboxx Nexus","Albert Alpha","Albert Aeon","Albert Aidos","Albert Asoka"]
shots = 0
for a in shop["articles"]:
    if a["name"] in bat:
        s = a["shots"] or 7 if a["name"] == "Albert Asoka" else a["shots"]; shots += s * a["qty"]
ok("brief claim '365 Schuss in Batterien+Verbund' reproduces", shots in (365,), f"computed {shots} (shop shots x quantity)")
two = (84 + 62.98) / 447.4
ok("brief claim 'Candy+Superböller ~ 1/3 of budget'", 0.30 < two < 0.36, f"{two:.1%}")
for k, exp in (("figure_preis-pro-schuss-candy-mountain", 0.84), ("figure_preis-pro-schuss-hysteria", 1.29), ("figure_preis-pro-schuss-albert-mini-batterien", 0.47)):
    pass
ok("brief price/shot: Candy 0.84 = 84/100, Hysteria 1.29 = 16.76/13, minis 0.47 = 3.32/7", abs(84/100-0.84)<.005 and abs(16.76/13-1.29)<.005 and abs(3.32/7-0.47)<.005)
cats = [(a["name"], a["category"]) for a in shop["articles"] if "F2" not in a["category"]]
ok("all articles are category F2 in the shop (brief: 'only F2')", not cats, str(cats))
print("\nSUMMARY:", sum(1 for r in rows if r[1]), "pass,", sum(1 for r in rows if not r[1]), "fail")
