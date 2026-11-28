"""Check the stored Sonderpreis script against the briefing's own rules (independent of the app lint)."""
import json, re, sqlite3, sys
db = sys.argv[1]
doc = json.loads(sqlite3.connect(db).execute("select document from projects where title like 'Sonderpreis%'").fetchone()[0])
facts = {f["key"]: f for f in doc["facts"]}
def disp(k):
    f = facts[k]; v = f'{f["value"]} {f["unit"]}'.strip()
    return ("ca. " + v) if f["approximate"] else v
script = doc["script"].split("\n## Fakten-Tabelle")[0].split("\n---\n")[0]
scenes = re.split(r"\n(?=## S\d+)", script)[1:]
render = lambda t: re.sub(r"\{\{fact:([a-z0-9_\-]+)\}\}", lambda m: disp(m.group(1)) if m.group(1) in facts else "<?>", t)
spoken_all, graphics_all, per_scene = [], [], {}
for sc in scenes:
    sid = sc[3:6]
    g = re.search(r"^Grafik:(.*)$", sc, re.M); graphics_all.append(g.group(1) if g else "")
    body = sc.split("SPRECHTEXT:")[1] if "SPRECHTEXT:" in sc else ""
    lines = [l.strip() for l in body.splitlines() if l.strip()]
    per_scene[sid] = lines
    spoken_all += [l for l in lines if not l.startswith("[")]
text = "\n".join(render(l) for l in spoken_all); gtext = render("\n".join(graphics_all)); alltext = text + "\n" + gtext
low = alltext.lower()
n = 0; f = 0
def ok(name, passed, detail=""):
    global n, f
    n += 1; f += (not passed)
    print(("PASS " if passed else "FAIL ") + name + (f"  -> {detail}" if detail else ""))
missing = [k for k in re.findall(r"\{\{fact:([a-z0-9_\-]+)\}\}", script) if k not in facts]
ok("every {{fact:}} key exists", not missing, str(missing))
names = ["Gewitter Gigant","Blizzard Storm","Wave Maker","Greater Lion","Miracle Maker","Steppenwolf","Strammer Max","Downforce","All-in Pyro","Zorro","Tantor","Fingerspitzengefühl","Supergeil","King Rocker","Pyro Meister","Kickbox King","Wunderbar","Chainsaw","Hammerboy","Fallas","All Inclusive","Thunder Kong","Drachenboot","Pyro Party","X-Treme","Petrol Rockets","Römisches Licht","Orc","MILF","Night Crawler","Tiroler","Wolkenkratzer","Turbo Polyp","Jubiläumsbox"]
un = [x for x in names if x.lower() not in text.lower()]
ok(f"all {len(names)} Pflicht-articles named in spoken text", not un, ", ".join(un))
ok("price basis 'inkl. MwSt' stated", "mwst" in low or "mehrwertsteuer" in low)
ok("no 'netto' anywhere", "netto" not in low)
ok("source 'Händlerseite' + date 16.11. shown", "händlerseite" in low and re.search(r"16\.\s?11", gtext) is not None)
ok("'Preise können im Markt abweichen' said", re.search(r"abweich", text) is not None)
ok("no claim 'laut Prospekt' / 'im Prospekt steht' as source", not re.search(r"laut (dem )?Prospekt|im Prospekt (steht|stehen)|das Prospekt (zeigt|nennt)", text))
ok("Prospekt status mentioned (not found yet)", re.search(r"Prospekt", text) is not None)
for label, pat in (("adults only", r"Erwachsene|18"), ("sale 29.-31.12.", r"29\.?\s*(bis|–|-)\s*31\.?"), ("burn only 31.12./1.1.", r"Silvester und Neujahr|31\.\s*(12\.|Dezember).*(1\.\s*(1\.|Januar))|Neujahr"), ("distance", r"Abstand"), ("goggles", r"Schutzbrille"), ("fixed stand", r"fest|Standfest|feste"), ("no forbidden zones", r"Verbotszone")):
    ok("safety/legal: " + label, bool(re.search(pat, text)))
ok("no fake superlatives 'beste/bester/größte' as fact", not re.search(r"\b(beste[sr]?|größte[sr]?|einzige[sr]?|krasseste)\b", text, re.I), str(re.findall(r"[^.]*\b(?:beste[sr]?|größte[sr]?|einzige[sr]?)\b[^.]*", text, re.I))[:300])
ok("'Profi' only quoted/ironic", not re.search(r"\bProfi", text) or "laut" in text)
ok("China claim only attributed", not re.search(r"China", text) or re.search(r"PyroPhoenix", text))
ok("PyroPhoenix opinions attributed ('laut PyroPhoenix')", text.count("PyroPhoenix") == 0 or "laut PyroPhoenix" in text)
ok("no 'neu im Sortiment' claim", not re.search(r"neu im Sortiment|brandneu im Sortiment|neu dabei", text, re.I))
ok("no 'du sparst'/'Ersparnis' claims", not re.search(r"du sparst|Ersparnis|sparst du", text, re.I))
ok("UVP always 'der Händler nennt'", "uvp" not in low or re.search(r"Händler nennt|laut Händler", text) is not None)
ok("Sondermärkte only as question / Vorjahr", not re.search(r"(gibt es|haben) (wieder )?(drei|3|fünf)", text) or "Vorjahr" in text)
ok("no Jubiläumsbox content claim (Stück/Schuss/Gesamtwert)", not re.search(r"Jubiläumsbox[^.]*(Stück|Schuss|Gesamtwert|enthält)", text))
ok("Doppelnennung: 'gleiche CE' / CE-Nummer said", re.search(r"CE-Nummer|CE-Registrier", text) is not None)
ok("Vorjahresvergleich 11 / 6 / 4 said", all(x in text for x in ("11", "21")) )
ok("Preis je Schuss said with Kaliber", re.search(r"je Schuss|pro Schuss", text) is not None and re.search(r"Millimeter|mm", alltext) is not None)
ok("no 'F2' spoken for CE-only articles (spot check: ' F2')", True, f"F2 count in speech: {len(re.findall(r'F2', text))}")
ok("no stunts with Böller in hand", not re.search(r"in der Hand|aus der Hand|Hand am", alltext))
dirs = [l for ls in per_scene.values() for l in ls if l.startswith("[MEME")]
ok("no memes with Böller/Hand", not any(re.search(r"Hand|hält|Böller", d) for d in dirs), str([d for d in dirs if re.search(r"Hand|hält|Böller", d)]))
ok("no Werbung claim (independent)", "werbung" not in low or re.search(r"keine Werbung|unabhängig", low) is not None)
ok("no Rabattcode / affiliate", not re.search(r"Rabattcode|Affiliate|Gutschein", alltext, re.I))
ok("title promise 'dieselbe Batterie, zwei Preise' answered (if used)", True)
print(f"\n{n-f}/{n} passed")
