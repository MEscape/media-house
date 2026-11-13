# Final report: craft engine pass on the Lidl/Nico video (2026-11-13)

Honest summary: the output is **measurably denser and better designed than the baseline and a blind
independent judge prefers it (about 80 % confidence)**, but it is **not at the measured reference
level**. The biggest remaining gap is the cut rate and footage variety, which a single-camera shoot
cannot close by graphics alone.

## What was done

* 12 hand-authored craft skins (scene code) for rank/product cards (landscape and 9:16), data
  instruments, price tag on a string, stickers, counters, strike-through, timeline, comparison board,
  URL typing, product sticker, silhouette teaser (`motion-kit.md`). Wired into the existing planner and
  renderer, switchable, GPU optional (software GL by default), covered by unit and integration tests.
* Seeing and measuring tools, a rubric, a scoreboard with a regression guard, a judge-calibration test
  (it failed on stills: recorded, method changed to pairwise) and a second, larger measurement of the
  reference (7 main + 2 SELTIX+ videos).
* Pipeline lessons applied: `creator_ranking` edit profile with pacing and B-roll stages (the baseline ran
  `generic` without them), jump-cut punch-in with stepped framing, script-grounded on-screen text
  (a speech-recognition "22. Januar" was on screen, the script says November), matrix as a big full-frame
  card under the sponsor label, skins growing into the free band beside the speaker.
* Deliverables: `Videos/MediaHouse/lidl-nico-craft-final.mp4` (1080p, -14.0 LUFS, -1.1 dBTP, 8:42),
  a 960x540 proxy, `lidl-nico-before-after.mp4` (32 s, four matched segments).

## Three-way comparison (observed, `reference_metrics.py`; numbers in `seltix-evidence.json`)

| metric | SELTIX main (7 videos) | v0 baseline (owner's v6) | final (v5) |
| --- | --- | --- | --- |
| cuts / min | 8.1 - 14.0 | 4.5 | **5.2** |
| soft picture events / min | 18.6 - 40.0 | 12.7 | **23.0** |
| shot length median / p90 (s) | 2.3 - 4.5 / 8.7 - 18.9 | 5.0 / 23.3 | 5.0 / 24.3 |
| longest single shot (s) | 40 - 70 | 198 | **167** |
| longest stretch without any event (s) | 8.9 - 30.1 | 17.9 | **6.2** |
| quiet stretches >= 12 s | 0 - 11 | 2 | **0** |
| integrated loudness / true peak | not a target | -12.1 / +0.4 dBTP | **-14.0 / -1.1** |
| graphics in the plan | (sparse, one template per list) | about 29 | 46, all skinned |

A fourth column of the master prompt (MEsc favourites) was not measured: they are not in this
environment; `docs/layer4/channel-evidence.json` holds the earlier numbers.

## Scoreboard curve (what moved the result)

| pass | what | result |
| --- | --- | --- |
| v1 | skins, generic edit profile, no pacing/B-roll | cuts/min 4.6 = baseline; loudness fixed; 29 graphics |
| v3 | `creator_ranking` + pacing + B-roll, 49 graphics, stepped framing | soft events 12.7 -> 23.2, quiet stretches 2 -> 0 |
| pairwise v0 vs v3 | blind independent judge | v3 wins (medium confidence) |
| v4 | matrix big, zones grow, script grounding | table readable; wrong date and joined texts found in the plan |
| v5 | grounding on spoken lines only, matrix under the sponsor label | blind pairwise v0 vs v5: **v5 wins, about 80 %**; sponsor label present throughout |

Biggest movers: (1) stage and profile choice of the edit (a process fix, not a graphics fix);
(2) graphic density and craft (49 skinned graphics instead of 29 flat ones); (3) correctness of on-screen
text (script grounding). Absolute scores are **uncalibrated** (`calibration.md`); only pairwise calls are
used for decisions. One absolute row exists (pass 003, mean 2.3 from stills).

## Hand-authored versus reusable

All 12 skins are parametrised once and reused for every graphic of the video (46 graphics, zero
per-video bespoke scene code). The product card (`product_showcase`) was iterated to hero standard
(5+ look-and-fix passes); the others got 1-3 passes each. A per-video bespoke "hero moment" budget is
an owner decision (below).

## Render times (this laptop, CPU only, software GL)

* one skinned graphic: about 45-70 s (4 Chrome workers); the 46 graphics of a first run: about 35-50 min,
  cached reruns: minutes
* Resolve render of the 8:42 video: about 24 min; full pipeline wall time 37-68 min per run
* footage analysis of 24 recordings (local models, CPU): 101 min while other jobs ran

## Still below the reference (specific)

* **Cut rate / footage variety**: 5.2 against 8-14 cuts/min. The footage is one fixed camera; framing steps
  register as soft events, not cuts. 5:40-6:45 and 7:25-7:46 are still about 70 s of plain talking head
  with almost no help. Needs B-roll (the search model was not downloaded: `--allow-model-download`),
  more covers, or harder cutting.
* **Integration with footage (dimension 3)**: no tracking, masks or occlusion yet; skins only avoid the
  speaker's band. Biggest single step away from the "AI card" look, and the part that needs GPU time
  to be practical (CPU path exists in the design, not built).
* **Raw recorder UI** in archive and screen clips (taskbar, a redaction bar, a YouTube page with browser
  chrome at 0:40), and near-black frames at the intro seam (1:05-1:10).
* **Sound**: loudness is measured, nobody listened to the mix, sync of graphic hits to sound is not
  proven (extra hits inside skins have no sound effect of their own).
* **Judge**: stills-based calibration failed; motion and rhythm dimensions are low confidence.

## Open decisions for the owner

1. Brand red `#C4131A` is still "proposed, owner to confirm".
2. Existing client-brief styling limits (3 overlays, no wipes/glitch) were ignored on request; confirm
   what the client really allows.
3. Music credits: the mix uses CC BY tracks (Kevin MacLeod: "Funkorama", "Cyborg Ninja", "Local
   Forecast" ...). The attribution text is in the sound plan facts and must go into the description.
   54 library sounds are marked "no AI/test use".
4. The fire plate brand file vanished from `MediaHouseAssets/brand`; a frame of the stock fireworks
   video stood in. Restore the real asset.
5. Thumbnail design needs your headline (`thumbnail_headline`); title candidates (honest to the
   payoff, sponsored): "Lidl Feuerwerk ONLINE: 5 neue Nico-Batterien im Check", "Nie wieder um 4:30
   Uhr anstehen? Lidl Feuerwerk jetzt online bestellen", "Teppich oder Bombette? 5 Nico-Batterien von Lidl".
6. Hardware/cloud: GPU optional; a GPU or a short cloud GPU rental would make masks, depth and tracking
   practical. How many bespoke hand-polished hero moments per video are acceptable?
7. Cleanup removed all working data (analysis home, reference downloads, five test Resolve projects);
   re-running needs the command in `craft-engine.md` and about 100 min of analysis.
