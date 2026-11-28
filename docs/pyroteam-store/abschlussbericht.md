# Abschlussbericht: VFX-Ausbau und Pyroteam-Store-Video (17.11.2026)

Ehrlich und in Zahlen. Was gebaut ist, was es gemessen hat, was nicht fertig ist.

## 1. Was neu ist (Codebase)

| Bereich | Neu | Wo |
| --- | --- | --- |
| VFX-Katalog | 16 Overlay-Elemente als Daten (Name, Kategorie, Beschreibung DE/EN, Intents, visuelles Gewicht, Stil, Dauer, Default-Spec, Sound, Lizenz, Qualität) | `catalog/vfx_elements.json` |
| Overlay-Effekte | 14 prozedurale, transparente Overlay-Parts: Geldregen (beidseitig bedruckte Scheine, 3 Tiefen, 3D-Tumble), Münzregen, Konfetti-Kanonen, Funken (Burst/Fontäne), Feuerwerksbomben (Päonie/Weide/Crackling mit Himmelsabdunklung), Druckwelle am Boden, Blitz, Farbrauch, Lens Flare, Spotlight, Markierungspfeil, Reaktionszeichen (? ! €), Speedlines, Glanzsterne. Deterministisch, echte Alpha, Gesicht bleibt frei | `motion_graphics_engine/…/skins/sc_fx_*.js`, `fx_kit.js`, `scene_parts_catalog/fx.py` |
| Neue Bühne `overlay` | Overlay über dem Bild, kein Fullscreen-Card, keine Plate, kein Fokus-Blur, eigene Planner-Spur | `scene_part_model.Stage.OVERLAY`, `edit_plan_compiler` `OVERLAY_ZONE` |
| Kontextanalyse + semantische Suche + Entscheidung | Sätze → Intents aus Bedeutung (multilingual MiniLM gegen Prototyp-Sätze) UND Hinweisen (Wortstämme, Betrag relativ zu allen Beträgen des Videos, „!“, „?“); Katalog-Abfrage inkl. Ähnlichkeit zur Element-Beschreibung; 8 Kriterien (Relevanz, Dramaturgie, Bildbelegung, Wiederholung, Ablenkung, Timing, Stil, Machbarkeit); Budget pro Stil; Sicherheits-/Rechtssätze sperren Effekte; jede Entscheidung und Ablehnung mit Begründung im Log | `vfx_engine/domain/fx_select.py`, `application/plan_fx.py`, `media_pipeline/application/fx_inputs.py` |
| Sound zu Effekten | 8 neue SFX-Regeln (Kasse, Münzen, Jubel, Funken, Feuerwerk, Einschlag, Zap, Glanz) | `music_and_sound_design/domain/profile.py` |
| Green-Screen-Keying | Key-Farbe aus dem Bildrand gemessen, `chromakey` + `despill`, ProRes 4444 Alpha, Matte-Urteil | `vfx_engine/domain/keying.py`, `infrastructure/ffmpeg_keyer.py` |
| Shop-Recording lesen | Seitenbesuche, private Seiten, fremde Fenster, Warenkorbzeilen (geprüft), Summenverlauf mit Erklärung (Code −5 %, +1 Artikel, Mehrdeutigkeit benannt) | `screen_recording_intelligence/domain/shop.py`, `application/read_shop.py`; Skripte `extract_shop_capture.py`, `extract_shop_pictures.py`, `shop_facts_table.py` |
| Walkthrough v2 | Screen-Recording zeigt nie Sperrspannen (private Seiten, fremde Fenster), deckt nur Zeilen ab, die die Seite zeigt, läuft über alle Takes, ignoriert Allerweltswörter | `media_pipeline/domain/auto_brief.py`, `scratch/run_pipeline.py` (`screen_skip`) |
| Grafik-Fehlerquellen | Rang-Karten nur bei Rankings; Stat ohne Zahl verworfen; Vergleichs-Charts nur bei Vergleichssprache; kurze Produktnamen mit Hörfehler („Aion“→Aeon) gefunden, 4-Buchstaben-Namen streng | `opportunity_engine/domain/scenes.py`, `beats.py` |
| Messung | Technische Scorecard (Format, CFR, LUFS, True Peak, Clipping, Schwarz, Freeze, Stille, Rhythmus) + Bewertungsrubrik | `scripts/video_scorecard.py`, `docs/vfx/quality-rubric.md` |

Tests: 1257 grün in den berührten Suites inkl. Architektur und Keying-Integration (neu u. a.: 13 FX-Auswahl, 3 Keying, 9 Shop, 2 Namensabgleich, 1 Beat, 3 Szenen, 4 Walkthrough).

## 2. Wie das Video entstand

Siehe `production.md` (Befehle) und `iterations.md` (jede Iteration mit Befund und Fix).
Kein Frame wurde außerhalb der Pipeline bearbeitet: Schnitt, Grafiken, Overlays, Sound, Mix,
Resolve-Aufbau und Render liefen über `scratch/run_pipeline.py`.

## 3. Ergebnis

**Finales Video: `~/mh-pyro-out/FINAL_pyroteam_store_v4.mp4`** (10:12, 1080p29,97, Resolve-Render
+ Pipeline-Mix). Iterationen (Details `iterations.md`): v1, v2 (vor Resolve gestoppt), v3, v4.

| Messung (`video_scorecard.py`) | v1 | v3 | **v4 (final)** | Ziel |
| --- | --- | --- | --- | --- |
| Länge | 10:12 | 10:12 | 10:12 | – |
| Auflösung / Bildrate | 1920×1080 / 29,97 CFR | gleich | gleich | 1080p, CFR |
| Lautheit integriert | −14,0 LUFS | −14,0 LUFS | −14,1 LUFS | −14 ± 1 |
| True Peak / Sample Peak | −1,1 dBTP / −1,4 dBFS | gleich | −1,4 dBTP / −1,4 dBFS | ≤ −1 dBTP, kein Clipping |
| Schwarz außerhalb Intro | 0 | 0 | 0 | 0 |
| Harte Schnitte / min | 2,8 | 6,1 | 6,1 | mehr Bildwechsel |
| Bildereignisse / min | 22,0 | 21,1 | 21,4 | SELTIX-Band 18–40 |
| Stille ≥ 1,2 s | 4 (4:49–5:13) | 4 | **0** | 0 |

Bewertung (Rubrik `docs/vfx/quality-rubric.md`, 1–10, mit Beleg; subjektiv, vom Agenten):

| Kategorie | v1 | v3 | Beleg v3 |
| --- | --- | --- | --- |
| Hook | 6 | 6 | Frage „Reichen 500 €?“ + Geldregen in Sekunde 0; danach 30 s Talking-Head bis zur Shop-URL |
| Storytelling | 5 | 6 | roter Faden Frage → Artikel → Abrechnung → Antwort (487,02 €) klar; Schluss ohne Bebilderung |
| Pacing | 4 | 6 | Produktseiten im Takt der Rede; Laptop-Strecken 4:51–5:21, 7:30–7:51 bleiben zäh |
| VFX | 6 | 7 | 11 passende Overlays, keine Dopplung; Feuerwerk vor heller Wand wirkt dünn |
| Motion Graphics | 4 | 6 | keine Fehlkarten mehr; „Warenkorb 109,35 €“ irreführend (v4 behoben) |
| Produktdarstellung | 5 | 7 | 27/28 Produktseiten + Packshots mit Namen; Bilder aus 720p-Recording weich |
| Audio | 7 | 7 | −14 LUFS, Musik unter Sprache, SFX passend; nicht im Studio abgehört |
| Bildqualität | 5 | 5 | warme, weiche GoPro-Raumaufnahme, kein Weißabgleich (Platz) |
| Konsistenz | 6 | 7 | ein Grafikstil (clean), ein Overlay-Stil |
| YouTube-Tauglichkeit | 4 | 6 | informativ, aber 10 min mit langen Lese-Pausen |

v4 gegenüber v3: keine irreführenden Warenkorb-Karten, keine Stille mehr, Lauf komplett ohne
Remote-KI; dafür fehlen die semantischen Karten des Router-LLM (z. B. „0,80 € pro Schuss“) und
die Abrechnung am Ende ist Talking-Head.

Datenschutz: v1 zeigte am Ende die Konto-Seite des Shops und das Code-Editor-Fenster; seit v3
nie mehr (21 Sperrspannen, frameweise geprüft).

## 4. Wichtige Hinweise für den Owner

* **Remote-KI:** `.env` im Repo enthält API-Keys; der `AiRouter` schickt Text-Snippets an
  OpenRouter, sobald Keys da sind, auch ohne `--allow-remote-ai`. Bitte entscheiden, ob das so
  bleiben soll (Pyroteam ist kein NDA-Projekt; für Lidl/ALDI relevant).
* **Preise:** Video folgt dem Recording (brutto) und der Aussage (487,02 € mit Code). Endstand im
  Warenkorb 503,12 € (zweite Medusa). Titel/Beschreibung entsprechend anpassen (`youtube-description.md`
  ist veraltet: netto-Preise, Candy Mountain).
* **Logo:** aus dem Recording rekonstruiert (Shop blockt Skripte per Cloudflare). Originaldatei anfragen.
* **Produktbilder:** aus dem 1280×720-Recording (~300 px), 3× hochskaliert: für Seiten-Packshots ok,
  für Vollbild weich. Shop-Bilder (`--fetch-pages`) sobald der Shop erreichbar ist.
* **Green-Screen-Material:** bewusst nichts von YouTube geladen (Lizenzlage); Keyer + Vault stehen bereit.

## 5. Offen

* Masking/Mosaik-Teaser (z. B. Summe im Hook verpixeln, später enthüllen) auf echtem Material.
* Datei-basierte Overlays (gekeyte Clips) auf der Timeline platzieren.
* Dead Air in der Laptop-Strecke (Pausenregel des Owners schützt sie) — nur überdeckt, nicht geschnitten.
* Video-Improvement (Weißabgleich der warmen Raumaufnahme) nicht im Lauf: kostet ~30–45 GB
  Zwischendateien bei 31 GB freiem Platz.
