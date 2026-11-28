"""Read every article of sonderpreis-baumarkt.de/angebote/feuerwerk-1 (tiles + product pages)."""

import html
import json
import re
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

BASE = "https://www.sonderpreis-baumarkt.de"
GRID = BASE + "/on/demandware.store/Sites-SPB-DE-Site/de_DE/Search-UpdateGrid?cgid=Kat_1235_Feuerwerk&start={}&sz=100"
FIELDS = ("CE-Registriernummer", "Kaliber", "NEM", "Effekthöhe", "Effektbreite", "Brenndauer",
          "Gefahrengutklasse", "Kategorie", "Lieferumfang", "Artikel Nr.", "Länge aufgebaut",
          "Hersteller", "Marke", "Schussanzahl", "Anzahl Schuss")


def get(url: str) -> str:
    time.sleep(1.0)
    r = subprocess.run(["curl", "-sL", "-m", "45", "-A", "Mozilla/5.0", url],  # noqa: S607
                       capture_output=True, check=False)
    return r.stdout.decode("utf-8", "replace")


def clean(frag: str) -> str:
    frag = re.sub(r"<script.*?</script>|<style.*?</style>", "", frag, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", frag))).strip()


def tiles() -> list[dict[str, str | None]]:
    rows: list[dict[str, str | None]] = []
    seen: set[str] = set()
    pages = [get(BASE + "/angebote/feuerwerk-1"), get(GRID.format(12))]
    for page in pages:
        page = re.sub(r"<script.*?</script>", "", page, flags=re.S)
        for part in re.split(r'(?=<div class="product"\s)', page)[1:]:
            u = re.search(r'href="(/angebote/feuerwerk-1/[^"]+\.html)"', part)
            if not u or u.group(1) in seen:
                continue
            seen.add(u.group(1))
            txt = clean(part[:6000])
            pr = re.search(r"UVP ([\d,]+) € auf ([\d,]+) €", txt)
            rows.append({"url": BASE + u.group(1), "uvp": pr.group(1) if pr else None,
                         "price": pr.group(2) if pr else None,
                         "avail": "nur im Markt" if "nur im Markt" in txt else None})
    return rows


def read(row: dict[str, str | None]) -> dict[str, object]:
    page = get(str(row["url"]))
    title = re.search(r"<title[^>]*>([^<|]*)", page)
    txt = clean(page)
    a = txt.find("Beschreibung Bewertungen Versandkosten")
    section = txt[a : a + 6000] if a >= 0 else txt
    stop = re.search(r"Weitere Links|Mehr von |Leider gibt es für diesen Artikel", section)
    section = section[: stop.start()] if stop else section
    tech: dict[str, str] = {}
    keys = "|".join(re.escape(f) for f in (*FIELDS, "NEM pro Konsumenten-Einheit"))
    for m in re.finditer(rf"({keys}):\s*(.*?)(?=\s(?:{keys}):|$)", section):
        tech.setdefault(m.group(1), m.group(2).strip())
    desc = ""
    d = re.search(r"Beschreibung Bewertungen Versandkosten (.*?)(?: Technische Daten:| Lieferumfang:|$)", section)
    if d:
        desc = d.group(1)[:1500]
    online = "online nicht bestellbar" in txt
    return {**row, "title": clean(title.group(1)) if title else "", "tech": tech,
            "description": desc, "text": section[:4000], "online_orderable": not online,
            "category_text": tech.get("Kategorie", "")}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    out = Path(sys.argv[1])
    rows = tiles()
    data = []
    for r in rows:
        d = read(r)
        data.append(d)
        t = d["tech"]
        print(f"{d['price']:>6} {str(d['title'])[:48]:<48} {t.get('Kategorie','?')[:12]:<12} "  # type: ignore[union-attr]
              f"{t.get('Kaliber','-'):<8} {t.get('Lieferumfang','')[:40]}")  # type: ignore[union-attr]
    out.write_text(json.dumps({"fetched_at": datetime.now(UTC).isoformat(timespec="seconds"),
                               "source": BASE + "/angebote/feuerwerk-1", "articles": data},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(data), "->", out)


if __name__ == "__main__":
    main()
