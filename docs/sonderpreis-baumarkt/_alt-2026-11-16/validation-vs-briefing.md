# Sonderpreis Baumarkt Feuerwerk 2026/27: Prüfung gegen das Briefing

Stand: 16.11.2026. Projekt in der App: „Sonderpreis Baumarkt Feuerwerk 2026-27“ (Profil Prospekt-Show / erzählt und witzig / lang, bestätigt).
Dateien hier: `briefing.md` (vollständiges Briefing, ersetzt den Entwurf), `transcript.md` (Skript mit eingesetzten Zahlen), `story-plan.md`, `youtube-description.md`.
Die Prüfung läuft mit `scratch/pyroteam-tools/check_sonderpreis_rules.py` (unabhängig von der App-Prüfung): 33 von 33 Punkten bestanden.

## Was fertig ist
- **Briefing:** 51 Artikel der Händlerseite (Preis, UVP, Schuss, Kaliber, Kategorie, CE-Nummer, Artikel-Nr.), Vorjahresvergleich, Rechen-Hooks, Titel- und Shorts-Ideen, 20 Muss-Regeln, 12 offene Punkte, jede Angabe mit Quellenstufe A (direkt gelesen), B (Dritte) oder C (Forum, nicht neu geprüft).
- **Story-Plan:** 14 Szenen, drei offene Fragen im Einstieg (Neu? Doppelte Batterie? Jubiläumsbox), Auflösung in S03, S08 und S13.
- **Transcript:** 14 Szenen, etwa 9,7 Minuten reine Sprechzeit mit leeren Urteilsfeldern, Craft-Score 78 („ship“), keine Blocker. Alle 34 Pflichtartikel werden genannt; jede Zahl kommt aus der Faktentabelle.
- **Urteile:** 33 Felder `{URTEIL_…}` plus `{ZAEHLER}` und `{FAVORIT}`. Die Urteile gibt nur der Creator ab (Briefing, Regel 3). Der Planner hat keine erfunden. Mit seinen Urteilen wird das Video länger (Ziel 10 bis 13 Minuten).
- YouTube-Titel (3 Optionen), Beschreibung mit Quelle und Preisliste „inkl. MwSt.“, Kapitel, Tags, Material-Plan (8 Posten), Risiko-Check (1 Warnung), Kontext.

## Die Prüfung im Einzelnen (alles bestanden)
Alle `{{fact:…}}`-Schlüssel existieren; alle 34 Pflichtartikel genannt; „inkl. MwSt.“ gesagt und nirgends „netto“; Quelle „Händlerseite“ mit Datum 16.11. eingeblendet; „Preise können im Markt abweichen“ gesagt; kein „laut Prospekt“; Prospekt-Status (noch nicht gefunden) genannt; Sicherheit und Recht (Erwachsene ab 18, Verkauf 29. bis 31.12., Abbrennen nur 31.12./1.1., Abstand, Schutzbrille, feste Aufstellung, Verbotszonen); keine Fake-Superlative (nur aus der Tabelle: Zorro teuerster Schuss, Greater Lion höchster Preis); PyroPhoenix nur als „laut PyroPhoenix“; China nicht erwähnt; kein „neu im Sortiment“; kein „du sparst“; UVP nur als „der Händler nennt“; Sondermärkte nur als Vorjahr und Frage; keine Inhaltsangabe der Jubiläumsbox; Doppelnennung mit CE-Nummer; Vorjahresvergleich 11 / 6 / 4; Preis je Schuss immer mit Kaliber; keine Böller-in-der-Hand-Gags; keine Werbung und keine Codes.

## Was du entscheiden oder liefern musst
1. **Urteile:** Kaufen / Egal / Liegenlassen je Artikel, Zähler und Favorit. Ohne Eintrag entfallen die Sätze, das Skript steht dann aber nur aus Zahlen und Händlertext.
2. **Prospekt:** Am 16.11. nicht auffindbar (nur zwei Wochen-Prospekte ohne Feuerwerk). Das Video sagt „Händlerseite“. Sobald es erscheint: alle Preise gegen das Prospekt prüfen.
3. **Unabhängigkeit:** Die Zeile „Dieses Video ist unabhängig: keine Kooperation, keine Gratisware“ ist gesperrt (`[CONDITIONAL]`), bis du bestätigst, dass das stimmt. Das Projekt ist in der App auf „nicht gesponsert“ gestellt.
4. **Sondermärkte und Vorbestellung 2026/27:** Nicht belegt. Das Forum war nur mit HTTP 403 erreichbar; die Angaben stammen aus dem Entwurf (Vorjahr). Bitte im Browser lesen und ergänzen.
5. **Weitere Videos zu 2026/27:** Nur PyroPhoenix liegt als Transkript vor. Für weitere Creator konnten keine Untertitel geladen werden (der Download wurde nicht freigegeben). Gefundene Titel stehen im Briefing, Punkt 4 der offenen Punkte.
6. **Preise im Markt:** Die Händlerseite sagt bei allen 51 Artikeln „nur im Markt“. Mindestens fünf Preise vor Ort mit der Seite vergleichen; die Szene S02 sagt schon, dass sie abweichen können.
7. **All-in Pyro / All Inclusive:** Gleiche CE-Nummer, 4,96 € Unterschied. Im Markt prüfen, ob beide liegen. S08 sagt „laut CE-Nummer“ und markiert es mit `[VERIFY]`.
8. **Kategorie F2:** Bei 11 Artikeln steht F2 nur im Kürzel der CE-Nummer. Das Skript sagt „F2“ nur allgemein im Sicherheitshinweis.
9. **Jubiläumsbox:** Inhalt unbekannt (steht nicht auf der Seite). Laut PyroPhoenix per CE-Nummern auf einer Webseite einsehbar (Link in seiner Videobeschreibung); nicht von uns geprüft.
10. **Outro-Spruch:** Das Skript sagt „Abonniert, liket und bis zum nächsten Mal“. Die App-Beschreibung hängt aus deinem Stilprofil „… schwarzpulver inhalieren“ an. Entscheide, ob die Beschreibung ihn behält (siehe Briefing, Regel 5: keine Gefährdungs-Gags).
11. **Material:** Kein Footage verknüpft; das ist der einzige Blocker der Freigabe-Schranke.
12. **Angepinnter Kommentar:** Die App hat dafür kein Feld; der Entwurf steht in `youtube-description.md`.

## Wo das Briefing den Entwurf korrigiert
„Blizzard Snow“ ist Blizzard Storm (128 Schuss, 49,95 €); „Leuchtkugelbatterie 6,99 €“ ist Fingerspitzengefühl (100 Schuss, 11 mm); „Blinker/Crackling-Batterie“ ist Supergeil; Zorro kostet 1,28 € je Schuss; All-in Pyro und All Inclusive sind per CE-Nummer derselbe Artikel (Unterschied 4,96 €, nicht „5 €“); das Sortiment ist **nicht** „zum großen Teil das vom Vorjahr“: belegt ist nur, dass 21 von 22 Artikeln des Vorjahres-Bestellformulars wieder da sind.

## Änderungen am Code (für diese Prüfung nötig)
- `plan_video_from_brief.py`: Daten mit `price_basis: gross` bleiben Endkundenpreise (mit UVP als eigener Fakt), statt durch 1,19 geteilt und „netto“ genannt zu werden.
- `catalogue.py`: Der Name des Preisfakts hing fest an „Preis netto“. Jetzt entscheidet das Briefing: sagt es häufiger „inkl. MwSt.“ oder „brutto“ als „netto“, heißt er „Preis inkl. MwSt.“ (sonst bleibt „Preis netto“). Test ergänzt.
- `metadata.py`: Die Preisliste der Beschreibung nennt „Preise inkl. MwSt.“. Test ergänzt.
- Nicht geändert, aber aufgefallen: Der Briefing-Leser hält zitierte Wendungen in Anführungszeichen („im Vorjahr hieß es“, „Das 1,99-€-Ding“) für Pflichtzeilen und setzt Projekte mit Kunden-Namen standardmäßig auf „gesponsert“ (verlangt dann einen Tracking-Link). Beides habe ich in diesem Projekt von Hand korrigiert; der Leser selbst bleibt unverändert.
- Alle Unit-Tests bestehen (5178 passed; ein GPU-Test in `video_intelligence` ausgenommen, der in dieser Umgebung an `torch.cuda` scheitert und nichts mit diesen Änderungen zu tun hat), ruff und mypy für `production_project` sind sauber; die Architekturtests habe ich nicht laufen lassen.
