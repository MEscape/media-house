# Prospekt-Show (Brochures-Videotyp): Bericht Sonderpreis Baumarkt 2026/27

Stand 23.11.2026. Alles lief über die Pipeline (`scratch/run_pipeline.py`); am Video wurde
nichts von Hand geschnitten oder nachbearbeitet. Läufe: `~/mh-spb-out/v1` (Baseline, alte
Pipeline), `v2` (erste Bühne, intern geprüft), `v3`+ (siehe Abschnitt 9).

## 1. Ergebnis in Kürze

* Neues Modul `brochure_show` (Prospekt-Bühne): PDF lesen, Produkte erkennen, Sprache auf
  Produkte abbilden, Kamera-Keyframes planen, Bühne rendern, QC. Neuer Pipeline-Task
  `brochure_stage`; der Compiler legt die Bühne über die Talking-Clips (Cover-Spur).
* Fehler in der bestehenden Pipeline gefunden und behoben (betraf alle Videotypen):
  `edit_plan` bekam eine *teilweise* Content-Analyse nie zu sehen (sie wird absichtlich nicht
  gespeichert, war aber kein Upstream) → der Editor arbeitete auf Story-Beats und setzte im
  Baseline-Video denselben 2-min-Abschnitt (Powder King bis Outer Space) **zweimal** ein.
  Fix: `edit_plan` WANTS `content_analysis`; Beat-Fallback legt einen Quellbereich nie doppelt
  an (Regressionstest). Effekt: Edit 17:37 → 13:33 min.
* Produktbilder: 296 aus den drei PDFs extrahiert und im Asset-Vault abgelegt, davon 91 als
  Duplikat erkannt (gleiche Batterie in MV- und Sachsen-Prospekt) und wiederverwendet.

## 2. Prospekt-PDFs (Quelle und Validierung)

Die drei PDFs lagen bereits in `quellen/` (vom Inhaber der MV-Märkte im Feuerwerk-Forum
eingestellt, siehe `briefing.md`). Statt eines neuen Downloads wurden sie gegen die Aufnahme
geprüft:

| Prospekt | Seiten | Produkte erkannt | Abgleich mit Aufnahme |
| --- | --- | --- | --- |
| bundesweit KW49 (Auszug „20-Seiter“) | 7 | 16 | alle 16 Artikel in der Aufnahme genannt, Reihenfolge S. 1, 12–15 |
| MV (Dargun, Tessin, Ribnitz-Damgarten) | 32 | 158 | Restposten S. 2–3, Sparpakete S. 4, Highlights, Vorbestellung |
| Sachsen (Hartha, Bischofswerda) | 32 | 134 | Albert-Neon S. 12–13, Nico S. 22, Böller S. 26–27 |

* Preisvalidierung: 39 von 40 Preisen der Briefing-Tabellen stimmen exakt mit der
  PDF-Extraktion überein; die eine Abweichung ist eine Doppelzeile der Tabelle
  („China-Böller A / Superböller 1“), beide Werte stehen so im PDF. Gezeigt wird immer der
  Preis des PDFs, nie ein gesprochener (Beispiel: gesprochen „944 Gramm“, „Neon Knight 174,99“).
* Einschränkungen: Bundes-Prospekt nur als 7-Seiten-Auszug; MV/Sachsen regional, gültig ab
  29.12.2026. Händler-Werbematerial, im Video nur als Prospektbesprechung gezeigt.
* Logo „Sonderpreis Baumarkt“: aus der Titelseite des Bundes-Prospekts (Vektor, 4000 px
  gerendert), kein Nachbau; im Vault als `logo:sonderpreis-baumarkt`.

## 3. Produkterkennung im PDF (`domain/layout.py`)

Textlayer und eingebettete Bilder (PDFium). Name = Zeile mit Fußnotenmarke „(3)“ oder ®/™,
größer als Fließtext; Preis = große Ziffern („19,99“, „280,-“ oder drei Runs); Zuordnung
Name↔Preis↔Bild per optimaler Zuordnung pro Seite. Sichtbare Bildbox aus der Alpha-Maske,
Deko-Bilder (Funkenregen) über den Deckungsgrad aussortiert, Effekt-Vorschaubilder („zum
Video“) über Größe/Form. Varianten gleichen Namens bleiben getrennt („Superböller 1 Tiger Bomb“).

## 4. Freisteller und Media Library

* 205 Produktbilder tragen die Designer-Maske des PDFs → werden unverändert übernommen
  (keine Neu-Segmentierung eines sauberen Freistellers).
* Bilder ohne Maske gehen durch Visual Asset Generation (BiRefNet, Masken-Gate); scheitert das
  Gate, bleibt der Originalausschnitt.
* Jedes Bild kommt in den Vault (`packshot`, Tags `brochure`, `source:…`, `page:…`,
  `dhash:…`, `variant:…`, `article:…`). Wiederverwendung nur bei gleichem Bild (dHash ≤ 6 Bit)
  UND gleicher Artikelnummer oder gleichem Namen; im Zweifel neuer Eintrag.

## 5. Sprache → Prospekt (`domain/mentions.py`)

Fuzzy-Namen (ASR: „Greater Line“, „President Pyro“, „VW Fokila“), Kurzformen, Aliasse,
gesprochene Preise als Bestätigung, „Seite N“, Prospekt-Cues (Region, Märkte). Sprünge in ein
anderes Prospekt oder eine ferne Seite brauchen klaren Treffer oder Preis; Alltagswörter
(„wunderbar“, „Crackling“) zählen nur mit Kontext; Vergleiche („wie bei Powder King“) bewegen
die Bühne nicht. Ergebnis v2: 72 Erwähnungen, alle 16 Bundes-Artikel mit Preisbestätigung.

## 6. Bühne, Navigation, Fokus

Doppelseiten wie gedruckt, Slide beim Seitenwechsel, Kamera mit Smootherstep/Log-Zoom auf
Name+Bild+Preis, Mindesthaltezeit, Host-Layout (große Facecam) bei Talk ohne Produkt,
Fokus-Modus (Prospekt weich, Freisteller steigt aus der Seite, Karte mit PDF-Name/-Preis,
Facecam bleibt scharf). Ein Glow, ein Schatten, ein Radius für alle Ebenen (`domain/look.py`).
Hintergrund: Vault-Plate „Fireworks Close-up Gold“ (CC BY 4.0, JaydenChao / Wikimedia
Commons — **Namensnennung in die Videobeschreibung**), weichgezeichnet, abgedunkelt, Vignette.

## 7. Markt-Footage

Im Ordner `Downloads/sonderpreis` lagen nur Talking-Head-Aufnahmen (7 Clips, Zimmer); **kein
Footage aus dem Markt**. Die Pipeline nutzt Cover-Footage, sobald es im Projekt liegt
(bestehender B-Roll-/Cover-Mechanismus); dieses Video hat keins.

## 8. Offene Punkte / Grenzen

* Facecam gerahmt statt freigestellt: kein Personen-Segmentierungsmodell auf dem Rechner
  (Download wäre eine Owner-Entscheidung).
* Rendern der Bühne auf CPU: ~0,25 s/Frame je Worker (13,5 min Video ≈ 50 min bei Last).
* Gesprochene Fehler bleiben gesprochen (z. B. „944 Gramm NEM“ statt 1 944 g); die Grafik
  zeigt den PDF-Wert.
* Werbekennzeichnung: im Video werden Pyroteam-Store und Rabattcode genannt — Entscheidung
  des Owners (nicht automatisch gekennzeichnet).

## 9. Zyklen

| Lauf | Was neu war | Ergebnis |
| --- | --- | --- |
| v1 (Baseline) | bestehende Pipeline, `brochure_review`, Opportunity-Grafiken | Edit 17:37 mit doppeltem 2-min-Block (Editor-Bug, s. 1.); keine Prospekt-Darstellung; Resolve-Render nicht möglich (fremdes Projekt offen) |
| v2 (intern) | erste Bühne, Editor-Fix, Endscreen fehlte | Bühne 13:33, 72 Erwähnungen, 17 Fokus; Timeline-Build scheiterte an Herkunftsprüfung (Fix im Compiler) |
| v3 | Kartentext passend, Facecam enger/größer, kein Doppel-Fokus, Host/Prospekt-Wechsel bei langem Talk, Endscreen-Regel | **ausgeliefert** `~/mh-spb-out/v3b/final/sonderpreis_prospekt_v3.mp4`, 13:52, −14,0 LUFS / −1,5 dBTP |
| Prüfung 1 | unabhängiger Prüfer (fünf Perspektiven), `~/mh-spb-out/eval/eval_v3.md` | „funktioniert als Show“, ~85 % Treffer, 16/17 Pop-out-Preise korrekt; Mängel: Hook-Suchszene, Vergleichs-Auflösung, China-Böller-Preis, tote Minuten (Bestellformular/Covers), Kurz-Shots, zu wenige Pop-outs |
| v4 | alle Prüfer-Punkte als Systemregeln (s. 10.) | läuft |

## 10. Änderungen aus Prüfung 1 (alle als Regeln, nichts von Hand)

* Über der Bühne nur Vollbild-Szenen, die vergleichen/ranken; UI-Szenen (getippte Suche) nicht.
* Seitentext als Ziel: ein gesprochenes Überschriften-Wort (Nomen/Name, nicht generisch) rahmt
  den gedruckten Block („Bestellformular“, Albert-Seite, VIP-Seite „Stunde“, Pyroland).
* Kurzer Abstecher auf eine andere Doppelseite (< 4,5 s) = Pop-out über der aktuellen Seite
  statt zwei Seitenwechsel; keine Halte-Einstellung kürzer als 2,6 s (außer Seiten-Intro).
* Pop-outs: ab 3,5 s Gesprächsdauer, Abstand 3 s (vorher 5 s / 9 s) → 21 statt 17.
* Varianten gleichen Namens: Preis nahe am gesprochenen gewinnt (China-Böller A 1,89 € statt C 3,- €).
* Angeschnittene PDF-Bilder (am Seitenrand/Clip-Pfad gerade Kante) bekommen kein Pop-out.
* Zwei Produkte aus verschiedenen Prospekten im selben Atemzug (≤ 10 s): ein Doppel-Pop-out
  (Prezident Piro 95,- € neben Greater Lion 99,99 €).
* Wiederholte Nennung nach dem Auszoomen holt die Kamera zurück.
