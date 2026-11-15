# L5-L6 timeline, delivery and review audit

Auditor: timeline-delivery-auditor. Dates: 2026-11-14/15. Read-only audit of the working tree on branch
`opportunity-engine/foundation`. Nothing was run by this auditor (no pipeline, tests, ffmpeg, Resolve).
Measured facts come from the orchestrator's baseline E0 (`docs/audit/EXPERIMENT_RESULTS.md`,
`mh-aldi-out/v0/run.log`, `report.json`, `measure/metrics.json`).

Paths are relative to `src/media_house/modules/` unless they start with another root.
"Seen" = read in code or a log. "Inferred" = concluded from code, not watched running.

This file is written in the order the questions were answered. Sections that say OPEN were not reached.

---

## Q1. Compiler: what is merged, precedence, validation, overlay limits, edit target

### What is merged (seen)

`edit_plan_compiler/domain/engine.py:145-270`, in this order:

1. One unit per edit clip, sorted by timeline start (`engine.py:160-164`). A clip unit carries the picture item,
   its linked sound, the VFX treatment of the clip, its reframing crops and the transition at its boundary
   (`domain/units.py:343-421`, `733-813`).
2. Three whole-timeline units: graphics, captions, soundtrack (`engine.py:165-168`, `domain/global_units.py`).
3. Picture treatments the compiler itself adds: screen windows (`frame_screens`), the camera path and punch-in
   (`camera_arcs`), focus blur under focus graphics, background plates under full-frame cards
   (`engine.py:170-195`; `domain/punch.py`, `domain/focus.py`).
4. Whole-timeline checks (`check_timeline`, `engine.py:211`), then track lanes (`_place`, `engine.py:345-391`),
   then fingerprints and the specification hash.

Inputs handed in by the pipeline (`media_pipeline/application/executors.py:1851-1862`): the edit view, the
resolved style, and the graphics, caption, transition, VFX and sound plans of the run, plus the list of
Layer 4 tasks that were asked for and did not deliver.

### Precedence (seen): there is none

The compiler makes no choice between plans. `domain/validation.py:3-5`: "CREATIVE_CONFLICT (two instructions
contradict; both kept) ... Nothing here changes an item." What actually decides the picture is the fixed
track order, bottom to top (`domain/values.py:63-69`): primary, cover, graphics, captions, effects.

| Collision | What the code does | Evidence |
| --- | --- | --- |
| graphic vs graphic, same zone, same time | both kept, `zone_overlap` (creative conflict), second one gets a new lane above | `validation.py:245-266`, `tracks.py:55-67` |
| graphic vs graphic, different zones | both kept, no finding at all | `validation.py:245-248` (zone must be equal) |
| caption vs caption | both kept, `caption_overlap` warning | `validation.py:234-244` |
| caption vs graphic | no finding unless the zone names are equal; captions sit above graphics | `validation.py:245-248`, `values.py:63-69` |
| transition overlay vs anything | never a finding (`ItemOrigin.TRANSITION not in ...`) ; sits on top | `validation.py:248` |
| camera zoom / punch-in vs graphic | not checked. `camera_arcs` reads only video items; overlays are not an input | `engine.py:181`, `punch.py:66-117` |
| camera zoom vs a reframing crop on the same clip | the clip is left out of the camera path (`r.target != "source"`) | `punch.py:88-92` |
| VFX punch-in vs reframing crop | both kept, `reframe_and_punch_in` conflict | `units.py:598-609` |
| focus blur vs full-frame card or callout zone | no blur (card hides the picture; a callout keeps the speaker sharp) | `focus.py:63-70` |
| full-frame card vs cover footage | the card is placed on the COVER role, so it takes a cover lane; lanes are first-fit by start time | `engine.py:357-365`, `378-379` |
| transition that cannot run (short clip, no handles, overlay not rendered) | hard cut at the same frame; conflict only if the transition was `requested`/`brand`/`overridden`, else `auto_resolved` | `units.py:755-777` |
| locked channel rule broken by an overlay | kept and reported; dropped only with `drop_identity_violations` (default off, not set by the pipeline) | `engine.py:302-327`, `executors.py:1835-1844` |

### Overlay count limit (seen): none

`tracks.py:55-67`: every overlap of a role opens the next lane; only the main picture is single-lane
(`tracks.py:44`). No code in the compiler, the builder or quality control counts how many overlays are on
screen at one time. The benchmark's "max 3 at once" is not enforced and not measured.
`docs/layer5/decisions.md` D9 says the cap was switched off on the owner's word on 2026-11-13.

### What is validated (seen)

CRITICAL findings stop the specification from being stored (`engine.py:224`, `Compiled.critical`):
plan made for another edit, style fingerprint mismatch, a Layer 4 task of the run that failed
(`validation.py:82-125`); overlapping clips on the main picture (`validation.py:141-153`); sound more than one
frame off its linked picture (`validation.py:169-191`); duplicate item ids (`validation.py:373-393`); missing
asset or file, source range past the file, VFX clip too short, rendered overlay missing or too short
(`units.py:172-207`, `439-448`, `475-484`; `global_units.py:86-108`).

Warnings only: gap on the main picture, timeline starts late, bridge (J/L cut) not realised, item past the
timeline end, variable or different source frame rate, font or brand asset missing, graphic or caption not
rendered (`validation.py:128-166`, `194-224`, `270-370`; `global_units.py:66-80`). A graphic that was not
rendered is LEFT OUT with a warning unless `require_rendered_overlays` is on; the pipeline never sets it
(`executors.py:1835-1844`).

Not validated anywhere in the compiler: total length, content of any text, number of overlays, whether a
graphic covers the speaker, whether the hook exists.

### Why `--edit-target 570` is not enforced downstream

See Q1b below (filled after reading the pipeline run and the E0 log).

### Fixed numbers that shape the picture (feeds Q8)

`punch.py:33` face pivot fixed at (0.5, 0.42), not from any face position; `punch.py:36-37` path turn 9 s
landscape / 3.5 s portrait; `punch.py:42-46` reach and length cycles and a 35 % rest zoom; `punch.py:59-63`
punch amplitudes 1.0/0.8/1.2 and a framing step every 2.4/3.3/2.7/3.6 s; `focus.py:24-44` blur kinds, ramps
0.25 s in / 0.2 s out, plate zoom 1.16 "the bottom 14 % of a stock clip, where its uploader's watermark sits".

---

## Pipeline wiring of Layers 5 and 6 (seen)

- Task graph (`media_pipeline/domain/plan.py:268-293`): `timeline` -> `timeline_build` -> {`audio_mix`,
  `quality_control`, `resolve_execute` (wants `audio_mix`)} ; `deliver` needs `resolve_execute` + `audio_mix`.
- **`quality_control` needs only `timeline_build`** (`plan.py:288`). It does not wait for the render or for
  `deliver`, and `deliver` is not an input of it. This is why QC "ran before the render" in E0.
- `quality_control` can end `partial`, never `failed`, on findings (`executors.py:2170-2210`: "a report with
  export-blocking findings is `partial` ... never a failure of the run").
- The task list ends there (`media_pipeline/domain/values.py:9-45`). `revision_engine`, `final_polish`,
  `render_manager`, `export_validation`, `resolve_export`, `review_orchestrator` have no pipeline task. They are
  wired only in the Qt composition root and `control_center` (`bootstrap/modules.py:19-36`,
  `control_center/application/review_workspace.py:3-8`). The CLI run that made E0 never reaches them.
- The delivered file is `deliver` = Resolve picture + mix (`executors.py:1960-2007`); it measures loudness
  only, and runs a picture gate only for portrait Shorts (`executors.py:2009-2021`:
  `built.settings.height <= built.settings.width` returns `None`). **A 16:9 video has no gate on the delivered
  file.**
- Resolve project name: `--resolve-project` if given, else `"MH <display name of the anchor recording>"`
  (`executors.py:2212-2219`, `2239`). Default policy for the pipeline's own project is `regenerate`; for a named
  project `require_conflict_review` (`executors.py:2235-2238`).

(Sections Q4, Q2, Q1b, Q3, Q6, Q7, Q5, Q8, tables and findings follow below as they are answered.)
