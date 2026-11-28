# Pyroteam-Store Bestell-Video: Prüfung gegen das Briefing

Stand: 16.11.2026. Projekt in der App: „Pyroteam-Store Bestell-Video“ (Profil Bestellung/Haul, erzählt und witzig, lang, bestätigt).
Dateien hier: `transcript.md` (Skript mit eingesetzten Zahlen), `story-plan.md`, `youtube-description.md`.
Die Prüfung läuft mit `scratch/pyroteam-tools/check_brief_rules.py` (unabhängig von der App-Prüfung): 33 von 37 Punkten bestanden. Die 4 offenen Punkte sind unten, drei davon liegen in den Daten, nicht im Skript.

## Was fertig ist
- 29 Artikel, 37 Packungen, alle Preise (netto), Schusszahlen, Kaliber, Brenndauer, Effekttexte aus den Shop-Produktseiten (`scripts/fetch_shop_data.py`, Stand 16.11.). Die Netto-Preise sind Shop-Brutto geteilt durch 1,19. Bei Candy Mountain (84,00 €) und Superböller (62,98 €) stimmen sie genau mit dem Briefing überein.
- Story-Plan (15 Szenen) und Transcript (ca. 9 min Sprechzeit, Craft-Score 89, keine Blocker). Alle 29 Artikel werden genannt, alle Zahlen kommen aus der Faktentabelle.
- Pflichtregeln eingebaut: Shop und URL genannt und eingeblendet, Code 5MESCYT gesprochen, eingeblendet, in der Beschreibung (Kommentar-Entwurf in `youtube-description.md`), „netto“ bei jedem Nettobetrag, Platz für „Werbung“, Sicherheit und Recht in S15 (Erwachsene, Verkauf 29.–31.12., Abbrennen nur 31.12./1.1., Abstand, Schutzbrille, feste Aufstellung, keine Verbotszonen), kein „unter 500 €“, kein Superlativ, keine Böller-in-der-Hand-Gags, nichts zu „WELCOME“.
- Materialplan (12 Posten), Risiko-Check, Kontext und YouTube-Metadaten sind erzeugt.

## Was du entscheiden oder prüfen musst
1. **Briefing-Widerspruch bei der Restsumme:** 505,75 € minus 500,00 € Guthaben sind 5,75 €, im Briefing steht 5,73 €. Das Skript sagt „laut Warenkorb 5,73 €“ mit `[VERIFY]`. Gegen die Bestellbestätigung prüfen.
2. **Shop-Preise haben sich seit dem Warenkorb bewegt:** Heute ergibt der Shop 455,08 € netto, der Warenkorb vom 15.11. 447,35 €. Mindestens die vier Albert-Minis kosten heute 3,78 € netto statt ca. 3,32 € (Briefing). Alle Einzelpreise außer Candy Mountain, Superböller und den Minis sind Shop-Preise von heute und im Skript mit `[VERIFY]` markiert. Vor dem Dreh mit der Bestellbestätigung abgleichen. Die Summe 447,35 € minus 22,37 € ergibt die 424,98 € des Briefings, also stimmen die 5 % des Codes 5MESCYT.
3. **Kategorien:** Das Briefing sagt „nur F2“. Der Shop führt Superböller 2 Tiger Bomb, Honey Badger und Tape Match als P1 und die Rauchbombe Pink als T1 (Smaragd ohne Angabe). Das Skript sagt deshalb nicht „F2“. Vor der Veröffentlichung klären, ob diese Artikel zur Aussage „nur Silvesterfeuerwerk F2“ passen.
4. **Werbung:** Die App-Beschreibung setzt „WERBUNG: … in Zusammenarbeit mit Pyroteam-Store“ automatisch. Ob es eine Kooperation ist oder das 500-€-Guthaben vom Shop kommt, ist im Briefing offen. Der Satz „deshalb ist dieses Video Werbung“ in S02 ist darum gesperrt (`[CONDITIONAL]`) bis du entscheidest.
5. **Outro-Spruch:** „Abonnieren, liken und Schwarzpulver inhalieren“ stammt aus deinem Stilprofil. Das Briefing verbietet Gefährdungs-Gags mit Böllern; ich habe den Spruch nur zurückgesetzt, damit Skript und Beschreibung zusammenpassen. Streiche ihn, falls Pyroteam ihn nicht will.
6. **Teil 2 (Abholung, Unboxing):** Der Teaser in S15 ist gesperrt, bis die Serienlogik bestätigt ist. Offen im Briefing: gewünschte Länge, 500 € oder 505,75 € im Titel (das Skript nennt beides ehrlich: „fast“, 505,75 € inklusive Steuern).
7. **Tape Match 15 m:** Die Shopseite hat keine Beschreibung (P1, NEM ca. 60 g). Das Skript nennt ihn nur als Zubehör. Die Funktion vor dem Dreh klären.
8. **Rauchbombe Pink:** Brenndauer im Shop-Attribut 45 s, im Text „rund 60 Sekunden“. Das Skript nennt keine Dauer.
9. **Lücken in den Shop-Daten (Technik-Felder):** Kein Effekttext im Shop für Nebula, Cosmic Chicken, Pyrodrohne und Tape Match; Kaliber fehlt bei den Böllern und einigen Effekt-Artikeln. Diese Felder bleiben leer, Sätze dazu entfallen.
10. **Angepinnter Kommentar:** Die App hat dafür kein Feld; der Entwurf steht in `youtube-description.md`.
11. **Material:** Die Prüfung der Freigabe-Schranke zeigt nur noch „kein geprüftes Material“, weil noch kein Footage verknüpft ist.

## Änderungen am Code (für diese Prüfung nötig)
- `scripts/fetch_shop_data.py` (neu): liest Produktseiten des Shops (Preis, Schuss, Kaliber, NEM, Brenndauer, Effekttext, Kategorie).
- `scripts/plan_video_from_brief.py`: neuer Schalter `--shop-data` setzt diese Daten als Fakten mit Quelle (unverifiziert) und füllt die Technik-Felder.
- `facts.py`: eine vom Schreiber wiederholte Einheit („Schuss Schuss“, „20 mm Millimetern“) wird nicht doppelt gesprochen (Test ergänzt); die Summe heißt jetzt „Summe der Einzelpreise (jeder Artikel einmal)“.
- `brief_parser.py`: Rabattcode und Shop-Domain werden als Pflichtzeilen gelesen (Test ergänzt), `metadata.py`: Preisliste nennt „Preise netto“.
