# Produktionsplan: Sonderpreis Baumarkt Prospekt 2026/27

Stand 18.11.2026. Gehört zu `briefing.md` und `transcript.md`. Prospekt-PDFs liegen in `quellen/`.

## 1. Assets, die produziert werden müssen

### A. Prospektseiten (aus den PDFs rendern, kein Dreh nötig)
Render mit 200 dpi als PNG, danach auf 1080p-Ausschnitt zuschneiden. Eine Einblendung pro Szene; Seitenzahl bleibt sichtbar (unten links), weil das Video Seite für Seite läuft.

| Szene | PDF | Seiten (gedruckt) | Zweck |
|---|---|---|---|
| S01 | alle drei | Titelseiten | Stapel „drei Prospekte“ |
| S03 | BUND | 1, 12, 13 | Powder King bis Thunder King 12 |
| S04 | BUND | 14 | Pyromannschaft |
| S05 | BUND | 15 | Yakuza, Greater Lion |
| S06 | BUND | Vorverkauf-Seite, Bestellformular | Bestellablauf |
| S07 | MV, SN | Titel, SN S. 2–3 | Franchise, Verkaufsstart, Aktion |
| S08 | MV | 2, 3 | Restposten-Kisten, Prezident Piro |
| S09 | MV, SN | MV 1, 9, 12, 18, 22; SN 1 | Unter-20-Euro-Treffer |
| S10 | SN | 12, 13, 22, 26, 27 | Sachsen-Exklusives |
| S11 | MV, beide | MV 1, 4; MV/SN 12, 27 | Sparpakete, Highlights |
| S12 | MV | 6, 8, 14, 15, 16, 20, 28, 29 | Vorbestell-Artikel |

### B. Grafiken (Motion Graphics, Creator-Skin des Kanals)
1. **Zähler „16 gegen 150+“** (S01): zwei große Zahlen, die gegeneinander laufen. Danach Wechsel auf die Karte.
2. **Karte Deutschland mit fünf Markierungen** (S01, S07, S13): Dargun, Tessin, Ribnitz-Damgarten, Hartha, Bischofswerda. Kein Straßenmaterial, nur Punkte und Namen (eigene Zeichnung, keine fremde Kartenquelle).
3. **Termin-Zeitleiste 29.12.** (S07): Sachsen 0:01 VIP / 1:11 alle; MV 4:30 VIP / 5:30 alle. Darunter Bestellschluss 20.12. (fünf Märkte) und 24.12. (Bundes-Prospekt).
4. **Zähler „Cent je Schuss“** (S03 bis S12): wiederkehrendes Element rechts oben. Jeder Artikel zeigt Preis, Schusszahl, Ergebnis (Rechnung sichtbar: 6,99 € / 100 = 7 Ct).
5. **Namensschilder je Artikel** (S03 bis S12): Name, Preis, Schuss, Höhe, Dauer, Prospektseite. Ein Template, aus der Tabelle in `briefing.md` 3.1/3.4 befüllt.
6. **Vergleichstafel Greater Lion gegen Prezident Piro** (S08): Split-Screen, sechs Zeilen (Preis, Schuss, Dauer, NEM, Höhe, Prospekttext). Die Zeilen „144 Schuss“, „90 s“, „1 944 g“ gleichfarbig markieren, die Zeile „Preis“ rot (4,99 €).
7. **Merkzahl „1 944 g“** (S05): Einblendung, wird in S08 wieder aufgegriffen (zweiter Schleifenpunkt).
8. **Rechenzeilen Sparpakete** (S11): 31,95 + 34,95 + 22,95 = 89,85 €, minus 75,- = 14,85 €; 4 × 34,95 = 139,80 €, minus 120,- = 19,80 €.
9. **Rangliste Balken** (S13): horizontale Balken nach Cent je Schuss, Prospektseite am Balkenende.
10. **Endkarte** (S13): Kommentarfrage („Welche Batterie nimmst du mit?“) und Hinweis „Welches Prospekt als Nächstes?“.
11. **Fußzeile Pflichtangaben**: „Preise inkl. MwSt. · Verkauf nur ab 18 · Quelle: Prospekte Sonderpreis Baumarkt 2026/27“. In jeder Preisszene.

### C. Footage (vom Creator, falls vorhanden; sonst Grafik und Prospekt tragen)
- Eigene Zündungen: Fingerspitzengefühl, Wunderbar, All-in Pyro, Game Over, Greater Lion (BUND-Artikel); **nur wenn er sie schon besitzt**, nicht extra kaufen müssen. Sonst entfallen die `{EINDRUCK}`-Sätze.
- Außenaufnahmen eines Sonderpreis-Markts (Schild, Eingang) für S07 und S13. Dreh nur auf öffentlichem Grund, keine Kunden im Bild.
- Falls möglich: Ribnitz-Damgarten oder Hartha am Verkaufstag (Schlange 4:30 / 1:11 Uhr). Wäre das stärkste B-Roll für S07; **nicht planbar vor dem 29.12.** und deshalb nicht Voraussetzung.
- Kameratalk-Szenen: „Blick in die Kamera“ in S01 und Outro (S13).

### D. Memes (sparsam, ironisch, nie mit Böller in der Hand)
S01 Augenbraue / zwei Prospekte; S03 Taschenrechner; S08 zwei fast gleiche Kartons. Kein Meme in S06, S07, S10 (Böller-Satz).

### E. Audio
- Sprecher-Aufnahme nach `transcript.md`; `{EINDRUCK}`-Zeilen weglassen, wenn leer.
- Musik: Kanal-Standard (kein neuer Track nötig); S01 mit Tonwechsel bei „Mit zwei Namen. Und zwei Preisen.“.
- SFX: Zähler-Tick für „Cent je Schuss“, Whoosh für Seitenwechsel, kurzer Stinger bei „1 944 Gramm“ (S05) und bei der Auflösung (S08).

### F. Thumbnails und Titel
Drei Varianten, jeweils mit **einer** Zahl: „16 vs 150“, „5 Märkte“, „2 Namen“. Kein Fotomaterial fremder Creator, keine Händler-Logos in Großformat. Thumbnail Studio des Projekts kann die Pose-Varianten liefern (offene Punkte dort beachten).

## 2. Schnitt-Reihenfolge (empfohlen)
1. Prospektseiten rendern (A).
2. Namensschild-Template + Zähler bauen (B4, B5), mit Tabelle aus dem Briefing füllen.
3. Sprecher-Spur aufnehmen.
4. Schnitt Szene für Szene: je Artikel ein Seitenausschnitt (2 bis 4 s), Namensschild, Zähler.
5. Spezialgrafiken (B1, B2, B3, B6, B7, B9).
6. Pflichtangaben-Fußzeile über alle Preisszenen legen.
7. Prüfen: jede eingeblendete Zahl gegen die Prospektseite (Spalte „Seite“ im Briefing).

## 3. Prüfliste vor Veröffentlichung
- [ ] Preise gegen Prospektseite geprüft, besonders: King of Bling, Push it to the Limit, Corolla Blue, Elegant Night, Dresden/Leipzig (aus Seitenbildern gelesen).
- [ ] Werbekennzeichnung geklärt (Briefing, Offene Punkte 1).
- [ ] Kein Satz zu Yggdrasil, King of Bling, Hüftgold-Status (Widersprüche Forum/Prospekt).
- [ ] Greater Lion / Prezident Piro nur als Forum-Vermutung formuliert.
- [ ] Beschreibung und angepinnter Kommentar enthalten Quelle, Datum, 18+, Verkaufszeitraum.
- [ ] Veröffentlichung vor dem 20.12.2026 (Bestellschluss der fünf Märkte).

## 4. Ehrliche Grenzen dieses Stands
- Es wurde **keine Batterie gesehen oder gehört**; alle Einschätzungen kommen aus Prospektzahlen und -texten.
- Das bundesweite Prospekt lag nur als 7-Seiten-PDF vor (Dateiname „20-Seiter“).
- Preisschilder der Ost-Prospekte wurden aus Seitenbildern gelesen, nicht aus einem Datenfeed.
- Die Aussagen zu VIP-Pässen, Vorbestellung, Betreibern und zur Anzahl vorbestellbarer Artikel stammen vom Inhaber der MV-Märkte im Forum und sind Selbstaussagen.
- Das Skript wurde von Hand geschrieben und nicht durch den Planner erzeugt (siehe Abschlussbericht im Chat).
