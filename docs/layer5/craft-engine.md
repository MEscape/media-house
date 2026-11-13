# Craft engine (layer 5 quality programme): what exists and how to use it

Goal: raise the visual and editorial quality of produced videos, not by more templates but by
(1) hand-authored scene code for every graphic, (2) a measured reference, (3) a look-render-judge loop.
Works with or without a GPU (software GL is the default render path; a GPU is only an option).

## Pieces

| Piece | Where | What it does |
| --- | --- | --- |
| Craft skins | `motion_graphics_engine/domain/skins.py`, `infrastructure/skins/*.js`, `skin_composer.py` | 12 hand-authored scene-code skins draw what the planner decided (see `motion-kit.md`). Switch: profile `craft.skins`. |
| Seeing tools | `scripts/layer5/see.py`, `board.py`, `skin_preview.py`, `motion_probe.py` | contact sheet, filmstrip, frames at times, reference boards, one-skin previews, motion metrics (overshoot, alive hold, static intervals) |
| Reference metrics | `scripts/layer5/reference_metrics.py`, `compare.py` | the same model-free numbers for any video (cuts/min, shot lengths, events, quiet stretches, loudness) |
| Scoreboard | `scripts/layer5/scoreboard.py` + `scoreboard.csv/json` | one row per pass; refuses a pass that lowers the mean or a dimension by more than 0.2 |
| Rubric + calibration | `rubric.md`, `calibration.md` | 10 dimensions with anchors; calibration verdict (NOT calibrated on stills; method adjusted) |
| Script grounding | `media_pipeline/application/script_grounding.py` | on-screen figure text is checked against the owner's spoken script: misheard words repaired ("22. Januar" -> "22. November"), numbers the script never says withheld |
| Jump-cut punch-in | `edit_plan_compiler/domain/punch.py` (`cut_punch`) | alternating tighter framing at cuts and every 2.4-3.6 s inside a take (stepped keys, no clip split); config `cut_punch` |
| Docs | `gap-audit.md`, `decisions.md`, `iteration-log.md`, `seltix-discovery.md`, `seltix-evidence.json` | evidence, decisions, measurements |

## Run it (Lidl example)

```text
uv run python scratch/import_sound_library.py --home H
uv run python scratch/import_brand_assets.py --home H --asset wolf_mascot=avatar.jpg --cutout wolf_mascot --asset fire_plate=plate.png
uv run python scratch/run_pipeline.py --home H --project --input 01_cam --input 02_scr --input 04_arc \
  --script 00_kontext/transcript.md --product-images 03_pck --language de --sponsored \
  --format-profile ranking --edit-profile creator_ranking --pacing-profile top_10_ranking \
  --broll-profile top_10_ranking --edit-target 450 --config cfg.json \
  --brand-asset wolf_mascot=ID --brand-asset fire_plate=ID \
  --stages pacing,broll,edit_plan,layer4,timeline_build,audio_mix,resolve_execute,deliver,quality_control \
  --resolve-project NAME --resolve-allow-switch --resolve-render youtube --mix-delivery youtube
```

`cfg.json`: `{"pacing_strategy": "high_energy", "jump_cut_zoom": 1.12, "cut_punch": 0.07}`.
Lessons that cost runs: the edit profile `generic` and a missing `pacing`/`broll` stage gave the
same cut rate as the baseline; Resolve needs `--resolve-allow-switch` when another project is open;
a `--script` makes figure text script-grounded.

## Look, then judge

```text
uv run python scripts/layer5/see.py sheet VIDEO sheet.jpg --start 0 --end 200 --every 5
uv run python scripts/layer5/see.py strip VIDEO strip.jpg --start 24 --seconds 1.6 --every-frames 3
uv run python scripts/layer5/skin_preview.py SKIN params.json OUT --bg frame.png --image cutout.png
uv run python scripts/layer5/motion_probe.py graphic.mov
uv run python scripts/layer5/scoreboard.py add --pass 005 --scope whole --scores ... --metric ...
```

An independent reviewer (a separate agent that did not write the code) judges sheets pairwise (A vs B)
and lists the 10 worst moments; absolute scores are recorded but marked uncalibrated.

## Known limits (honest)

* Skins do not track or occlude footage (no masks/depth/tracking yet); they respect the planner's
  zone and grow only into the free side band beside the speaker.
* Extra hits inside a skin have no sound effect of their own (the sound vocabulary stays small).
* Hard-cut rate is unchanged (4.9/min against 8-14 for the reference): the footage is one camera,
  and a 7 % framing step is a soft event, not a cut. Closing this needs more footage (B-roll search
  needs the vision/search model: `--allow-model-download`, not run here) or a decision to cut harder.
* Judge calibration on stills failed (`calibration.md`); decisions use pairwise judgements.
* Archive clips still show the recorder's own UI for about a second.
