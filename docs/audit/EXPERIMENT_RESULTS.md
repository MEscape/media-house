# Experiment results

## E0: baseline v0 (current pipeline, ALDI benchmark), 2026-11-14

**Hypothesis:** none. This is the reference every later change is compared with.

**Input:** `C:\Users\L14\Downloads\aldi-feuerwerk-assets` after re-shelving (`00_kontext/RESTRUCTURE_MAP.csv`).
Nothing from outside the folder except Media House's own sound library and channel avatar (`Documents\MediaHouseAssets`).

**Tree:** branch `opportunity-engine/foundation` at `dc88179` plus the uncommitted work in the tree. Machine: Ryzen 7 PRO 5850U,
16 threads, 31 GB RAM, no CUDA, DaVinci Resolve Studio 21.1.0.14.

**Commands** (home `C:\Users\L14\mh-aldi-home`, outputs `C:\Users\L14\mh-aldi-out`):

```text
import_sound_library.py --home H
import_brand_assets.py --home H --asset wolf_mascot=...\MediaHouseAssets\brand\avatar.jpg --cutout wolf_mascot
run_pipeline.py --home H --input 01_cam --input 04_arc --language de --cpu-only            (analysis)
run_pipeline.py --home H --project --input 01_cam --input 04_arc --script 00_kontext\aldi-transcript.md
  --product-images 03_pck --language de --cpu-only --format-profile ranking --edit-profile creator_ranking
  --pacing-profile top_10_ranking --broll-profile top_10_ranking --edit-target 570
  --config cfg.json {"pacing_strategy":"high_energy","jump_cut_zoom":1.12,"cut_punch":0.07}
  --brand-asset wolf_mascot=a6dbc299... --opportunities --graphics-feel clean
  --stages pacing,broll,edit_plan,layer4,timeline_build,audio_mix,resolve_execute,deliver,quality_control
  --resolve-project ALDI_Baseline_v0 --resolve-allow-switch --resolve-render youtube --mix-delivery youtube
```

**Output:** `C:\Users\L14\mh-aldi-out\v0\ALDI_baseline_v0.mp4` (copy of the delivered asset), logs `v0\run.log`, `v0\report.json`,
`v0\auto_brief.json`, measurements and contact sheets in `v0\measure\`.

### Measured (tools: ffprobe, `scripts/layer5/reference_metrics.py`, run reports)

| Measure | Baseline v0 | Target | Source of target |
| --- | --- | --- | --- |
| Length | **14:17** (857.2 s) | 7:30 core, 9:30 max | script |
| Run asked for | `--edit-target 570` (9:30) | | the target was missed by 287 s, no warning |
| Picture | 1920x1080, 29.97 fps, H.264 High, bt709 limited | | |
| File | 3.19 GB, 29.8 Mbit/s | | |
| Loudness | -14.0 LUFS, -1.4 dBTP, LRA 2.3 LU | -14 / -1 | YouTube delivery profile |
| Hard cuts per minute (scene score > 0.35) | 2.2 | | detector cannot see a jump cut in the same framing |
| Soft picture events per minute | 22.1 | 10-14 "cut events" | owner checklist (not the same unit; see limits) |
| Median shot | 4.5 s; longest 184 s | | |
| Longest stretch with no picture event | 21.5 s (end card); 15.0 s at 3:41 | no idle | owner checklist |
| Graphics drawn | 24 in 14.3 min (1.7 per min) | every number, date, price | context |
| Graphic in the first 60 s | none seen (sheet every 2.5 s) | ruler gag in the first 5 s | owner checklist |
| Cover shots placed by the brief | 7, four of them 0.5-0.8 s long | | `auto_brief.json` |
| B-roll recommendations | 0 (17 assets searched, 90.8 s) | | report |
| Sound | 10 music cues (4 tracks), 6 effects, 59 declined | | report |
| Captions | 0 (off for `ranking`) | none burned in | script |
| Thumbnails | 0 (skipped: no headline given) | 2 concepts in the script | script |
| Transitions carried out | 1 of 5 planned (4 slides dropped) | | run.log |
| Retake/false-start cuts found | 16, plus 2 "unfilled slot" cuts | | run.log |
| QC verdict | 0 blocking, 2 high, 70 medium; ran BEFORE the render | | report |

Time and cost: see `COST_AND_PERFORMANCE_BASELINE.md`. Machine time 2 h 57 min, API cost 0.

### Seen on the contact sheets (`v0/measure/sheet_*.jpg`; not watched at speed, not listened to)

1. 0:00-1:00: plain wide talking head. No label close-up, no ruler, no stamp, no title. The cold open of the script does not exist.
2. Title card appears at about 2:10.
3. **2:50-3:55, 7:10-7:55, 11:30-11:45: another creator's video plays full screen as the main picture** (his face, his voice,
   his fireworks). These are the reference effect clips shelved in `04_arc`; the script conform took their speech as script
   scenes (`effekt_hornito: S04, S07, S17`, `effekt_goldfinger: S05, S07, S13` ...).
4. Long stretches of the same wide shot with no visible graphic (for example 8:00-11:20 on a 10 s grid).
5. The picture is dark and flat (GoPro, window behind the speaker); no visible grade or reframing to the speaker.
6. End screen: two words on black ("Abonnieren", "Weiter schauen"), no plate, no pictures (fire_plate not bound).

### Owner's checklist (from `pipeline-context.md`), scored by the orchestrator from the evidence above

Scores are a first reading from sheets and logs, by an AI, not by the owner. They are here to be corrected.

| Item | Score 1-5 | Why |
| --- | --- | --- |
| Hook: 80-metre gag with ruler in the first 5 s | 1 | no label, no ruler, no graphic in the first minute |
| Script fidelity: wording and order, nothing invented | 2 | 14:17 for a 9:30 script; third-party speech inside the video; order not checked line by line |
| Numbers correct | not scored | no check of on-screen numbers against the script was run |
| Motion graphics: readable, fitting, not overloaded | 2 | 24 cards, none of the script's devices (counter, stamps, evidence sheet, ruler) |
| Rhythm: 10-14 events/min, no idle, first proof by 0:55 | 2 | events exist as slow zooms; no proof graphic by 0:55 |
| Asset mapping: right picture in the right scene, sources shown | 1 | wrong placements listed in `auto_brief.json`; most stills unused; no source credit exists |
| Rules: only ALDI/Weco/Nico, [PRÜFEN] not spoken, Pyroland marked | 1 | other creators and their branding on screen; [PRÜFEN] is not a gate in code |

### Limits of this experiment

- One run. Variability was not measured (the pipeline is meant to be deterministic; not verified here).
- `--opportunities` was set; the log shows no trace of Opportunity Engine output. Whether it added anything is not verified.
- The reference clips in `04_arc` were shelved there by the orchestrator. Without them point 3 would not occur, but the
  defect is real: any input clip with speech can be cut into the story.
- "Soft events" count zoom movement; they are not cuts. The owner's "cut events" need a definition both sides accept.
- Nobody has watched or listened to the video. A human rating by the owner is the missing half of this baseline.
