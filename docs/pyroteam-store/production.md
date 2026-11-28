# Pyroteam-Store Bestellvideo: Produktion (reproduzierbar)

Stand 17.11.2026. Alles hier läuft über die Pipeline und ihre Skripte; am Video selbst wurde nichts
von Hand geschnitten oder nachbearbeitet.

## 1. Material und Projektordner

Projektordner `~/Downloads/pyroteam-store` (Konvention `00_kontext … 06_gfx`, Originale unverändert):

| Ordner | Inhalt | Herkunft |
| --- | --- | --- |
| `01_cam` | `pyroteam_GX012002/GX022002/GX032002.MP4` (eine Aufnahme in 3 GoPro-Kapiteln, 532+532+138 s), `pyroteam_GX012003.MP4` (431 s, zweiter Teil) | `D:\DCIM\100GOPRO` (Hardlinks auf die Media-Library-Kopie) |
| `02_scr` | `pyroteam_warenkorb_screenrecording.mp4` (1280x720, 21 min, ohne Ton) | `C:\Users\L14\Videos\2026-11-16 20-20-30.mp4` |
| `03_pck` | Produktbilder, aus dem Screen Recording geschnitten (`extract_shop_pictures.py`) | Screen Recording |
| `06_gfx` | `pyroteam-store-logo.png` (helle Schrift, für dunkle Flächen), `-hell.png` (Original), Kanal-Intro/-Outro `mesc_intro.mov`, `mesc_outro.mov` | Logo aus 48 gemittelten Recording-Frames (s. 4.), Intro/Outro aus dem Lidl-Projekt (Kanal-eigen) |
| `00_kontext` | `pyroteam-transcript.md` (Skript + generierte Faktentabelle), `shop-capture.json` | `docs/pyroteam-store/transcript.md` + Screen Recording |

## 2. Was wahr ist (Rangfolge laut Auftrag)

1. **Preise und Artikel: Screen Recording.** `scripts/extract_shop_capture.py` (Modul
   `screen_recording_intelligence.ReadShopCapture`) liest den Warenkorb: 28 Artikel, Stückpreis x
   Menge = Zeilensumme für jede Zeile, Summe aller Zeilen = Zwischensumme 512,65 € (Selbstprüfung
   bestanden). Preise sind **brutto** (der Shop zeigt sie so, der Sprecher nennt sie so).
2. **Aussagen: Talking-Video** (WhisperX large-v3, lokal). Abweichungen vom Skript: Bruttopreise statt
   netto, King of Bling 100 (79,95 €) statt Candy Mountain als Finale, Code mit Rabatt 487,02 €
   („genau gesagt“), „36 Artikel, 29 verschiedene“, Teil-2-Hinweis gesprochen.
3. **Skript** nur zur Ordnung (Szenen) und für Texte, die gesagt wurden.

Widersprüche, die das Video NICHT auflöst (für den Owner):

* Warenkorb-Endstand 503,12 € (mit Code): nach dem Einlösen kam ein Artikel zu 16,95 € dazu.
  Die Arithmetik passt auf Medusa oder Orchid (gleicher Preis); der Sprecher sagt „Medusa dann
  auch zweimal eingeladen“ → Medusa x2 (`shop_facts_table.py --resolve`). Gesagt wird im Video
  487,02 € (Stand beim Einlösen); die Grafik zeigt nur, was gesagt wird.
* „29 verschiedene Artikel“: der Warenkorb hat 28. Die Zahl wird darum nicht als Grafik gezeigt.
* Der Code wird in GX012002 akustisch unscharf gesprochen („5MESKYOUTUBE“ im Transkript); in
  GX012003 und im Recording (getippt) eindeutig **5MESCYT**.
* Kein 500-€-Guthaben im Warenkorb sichtbar; die „Werbung“-Kennzeichnung bleibt (Rabattcode des
  Kanals = Werbung); der gesperrte Satz „deshalb ist dieses Video Werbung“ bleibt gesperrt.

## 3. Schritte (Befehle)

```text
H=C:\Users\L14\mh-pyro-home     (eigene Pipeline-Home, nichts von anderen Projekten)
uv run python scratch/import_sound_library.py --home H
uv run python scratch/run_pipeline.py --home H --input 01_cam --input 02_scr --language de --cpu-only --no-vault   (Analyse)
uv run python scripts/extract_shop_capture.py 02_scr/...mp4 --domain pyroteam-store.de --project P --home H --url-step 4
uv run python scripts/extract_shop_pictures.py --project P
uv run python scripts/shop_facts_table.py --capture P/00_kontext/shop-capture.json --shop-data scratch/pyroteam-shop/shop-data.json --resolve "...Medusa...=..." --out P/00_kontext/fakten.md
(Skript = docs/pyroteam-store/transcript.md mit entsperrtem Teil-2-Satz + fakten.md)
(finaler Lauf v4: aus einem Ordner OHNE .env, Keys entfernt, Router deterministisch)
cd <ordner ohne .env>; env -u MEDIA_HOUSE_SECRET_GEMINI_API_KEY -u MEDIA_HOUSE_SECRET_GROQ_API_KEY -u MEDIA_HOUSE_SECRET_OPENROUTER_API_KEY MEDIA_HOUSE_AI__POLICY_MODE=deterministic uv run --project <repo> python <repo>/scratch/run_pipeline.py --home H --project --input 01_cam --input 02_scr --script P/00_kontext/pyroteam-transcript.md
   --product-images P/03_pck --language de --cpu-only --format-profile ranking --edit-profile creator_ranking
   --opportunities --graphics-feel clean --sponsored --config cfg.json
   --stages pacing,broll,edit_plan,layer4,timeline_build,audio_mix,resolve_execute,deliver,quality_control
   --resolve-project "MH Pyroteam Store" --resolve-policy update_managed_elements --resolve-render youtube --mix-delivery youtube
cfg.json: {"fx_style": "creator_fun", "jump_cut_zoom": 1.12, "cut_punch": 0.07, "pacing_strategy": "high_energy"}
uv run python scripts/video_scorecard.py <delivered.mp4> --md ... --out ...
```

**Remote-KI:** `scratch/run_pipeline.py` liest `.env` aus dem Arbeitsverzeichnis (Repo-Root); dort
liegen API-Keys (Gemini, Groq, OpenRouter). Der `AiRouter` nutzt sie für Text-Aufgaben auch ohne
`--allow-remote-ai` (nur Bild-Uploads sind gesperrt). In diesen Läufen gingen kurze
Transkript-Schnipsel (je ~130 Tokens) an OpenRouter (Qwen 2.5 72B) für die Content-Verfeinerung,
die Schnitt-Beratung und die semantischen Grafik-Beats; Gemini und Groq antworteten mit Fehlern.
v1–v3 liefen so; **v4 (final) lief ohne jede Remote-KI** (Befehl oben). Ob die Router-Beats
per Remote-KI künftig erlaubt sind, entscheidet der Owner (s. Abschlussbericht).

## 4. Logo

Die offizielle Website (und ihre Bilddateien) liefert seit 17.11. nur eine Cloudflare-Challenge an
Skripte (HTTP 403); die Browser-Erweiterung war nicht verbunden; eine Websuche fand keine
Logo-Datei. Das Logo stammt deshalb aus dem Screen Recording (Shop-Header): 48 identische Frames
gemittelt (weniger Kompressionsrauschen), 4x hochskaliert, Hintergrund per Flood-Fill, Signet als
Scheibe gefittet. Echt (kein Nachbau), aber nicht vektor-scharf: **eine Originaldatei vom Shop
anfragen.**
