# Pyronord reference Shorts: what they do, and the plan for the two matching Shorts

Studied 2026-11-30 (downloaded for private study only, not reused): `3K9jKZyMYgg` ("Lautester Singleshot
Deutschland | Gaoo Hammer F2", 26 s, 1080x1920, 24 fps) and `fCI85TZlyWE` ("F1 Jugendfeuerwerk bei Aldi Süd 2026",
18 s, 1080x1920, 60 fps). Measured: 13 scene cuts in 26 s and 4 in 18 s by pixel difference, but the picture changes
about every 0.5-1.5 s inside those, because most changes are animated graphics on one background. Loudness -16.9 and
-18.6 LUFS.

## What the reference does

* **No speaker on screen.** Voice-over only. The whole picture is graphics on one crumpled-paper background.
* **One visual per spoken fact**, swapped within about 1-1.5 s: date calendar flip, brochure page with an "ALDI SÜD"
  sticker popping on, product cut-out with a glow, price in a glow colour (green), a short serif label above the
  product ("Pyro Kiste"), spec text under it ("30-mm-Kaliber", "25 g NEM"), a rank order (Platz 3, 2, 1).
* **Gag cutaways** (reaction meme, game character with an explosion, country map, a form with a red cross) on the
  hook and on "no licence needed".
* **Real footage only as proof**: the product being fired, daylight then night, at the end of the Laut Short.
* **Call to action as a question** with two small icons ("Welchen Artikel würdet ihr euch holen?").

## The two recordings (voice and picture)

Your two files are talking-head recordings (grey hoodie, blue fog backdrop, 1920x1080 HEVC, 52 s and 87 s). The script
is the same story as the reference, in your own words. Local Whisper (large-v3-turbo) heard:

* `f1-feuerwerk-aldi-short`: 3.3 s "Ab dem 3. Dezember gibt es bei Aldi Süd endlich wieder Jugendfeuerwerk";
  12.5 s "diese drei Artikel solltet ihr euch genauer ansehen"; 19.6 s Platz 3 Pyro Superstars 8,99 €; 26.1 s Platz 2
  Pyrokiste 4,99 € ("hat letztes Jahr richtig abgeliefert", 33.3 s); 37.9 s dicke Brummer 1,99 €; 42.8 s question
  to the viewers. 52 s long; Whisper's "Vielen Dank" at 50-80 s is a ghost after the speech.
* `lautester-single-shot-short`: 1.1 s "lauteste Singleshot in Deutschland, du brauchst dafür nicht mal einen Schein";
  19.4 s Gaohammer is an F2 article, sold and fired from age 18 at New Year; 46.2 s four 30 mm tubes, 25 g NEM filled
  with titanium salute; 61.2 s four-pack about 16 euro, "so klingt der Gaohammer-Shot". 87 s: the last ~13 s are the
  shot itself, if it is on the recording (not yet checked beyond the sheet).
* Both are 52 s and 87 s, the reference is 18 s and 26 s: the cut must remove the pauses (gaps of 5-7 s between
  sentences in the F1 file) and keep only the sentences above.

## Plan per Short (graphics that exist or are made, kit in `MediaHouseAssets`)

| Beat (spoken) | Picture | Kit |
| --- | --- | --- |
| hook line | speaker, punch-in | caption, `impact_flash`, emoji 🤯 |
| date / "ab 3. Dezember" | calendar flip | generated card |
| brochure | page with Aldi Süd sticker | **needs the brochure page + Aldi logo** |
| Platz 3, 2, 1 | packshot + glow + price + label | **needs Aldi packshots** (Pyro Superstars, Pyro Kiste, Dicke Brummer XXL) |
| "ab 18, kein Schein" | form with red cross | `alarm_pulse` |
| specs 30 mm, 25 g NEM | spec card | generated card |
| the shot | real footage or `fireworks`/`fire_explosion` stock | `broll/` |
| question | icons, caption | emoji pack |

## Not done, and why

Rendering needs DaVinci Resolve running with scripting enabled (it was not running), and the Aldi pictures are not in
the library (only Nico, Weco and Lidl packshots). The memes in the reference (reaction meme, game character, A38 form)
are other people's images: use own cards or emoji instead.
