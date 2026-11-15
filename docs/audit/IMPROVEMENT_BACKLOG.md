# Improvement backlog (state 2026-11-15, after baseline E0)

Ranked by expected effect on the finished ALDI video, then by cost saved. Every item is measured against E0
(`EXPERIMENT_RESULTS.md`) on the same folder. Nothing here is implemented. Production code is untouched.

Evidence keys: **E0** = baseline run and sheets; **L3** = `parts/L3_editorial_story.md` (question number);
**L4** = `parts/L4_finishing.md`; **BASE** = `_AGENT_BRIEF.md`. Status words follow the audit's finding format.

## A. The video is wrong (fix first)

| ID | Problem | Evidence | Proposed change | Size | Status | Proof on the benchmark |
| --- | --- | --- | --- | --- | --- | --- |
| B-01 | Other creators' clips are cut into the story as if they were the presenter | E0 sheets 2:50-3:55, 7:10-7:55, 11:30; L3 Q1.2 (`conform.py`: one line at Dice 0.3 places a file) | Only camera-role recordings can be story. Archive/background clips are cover only, muted by default | S | Confirmed | no foreign speaker in the picture or sound |
| B-02 | 14:17 instead of at most 9:30. The take is trimmed, not assembled from the script | E0; L3 Q1 (retake window 3 lines / 30 s, "last take wins", ad-libs kept, `[OPTIONAL]` never dropped, order not enforced, per-file only) | Script-led assembly: align the whole take (all chapters as one) to the script in order, choose one take per sentence by a score, drop the rest; a length gate that fails the run when the target is missed | L | Confirmed (cause: partly hypothesis) | length 7:30-9:30; each script sentence once |
| B-03 | The script's design is thrown away: intent lines, stage directions, the scene-to-file table, credit texts, title and thumbnail block are not read | L3 Q2 (table) | Parse the asset table and directions into a per-scene visual plan (files, credit, device) that Layer 4 must honour | M | Confirmed | S01 shows the label close-up; each scene shows its listed files |
| B-04 | The heart of the video has no graphic: counter with state (0-5), verdict stamps on a picture, evidence sheet (label vs model with data rows), ruler or magnifier on a still, source credit | L3 Q6, L4 Q1 (tables) | New graphic kinds in the clean look, fed from the fact table column "Vorbild und Stempel" and the asset table | L | Confirmed | owner checklist "Motion Graphics" and "Hook" |
| B-05 | A single still cannot reach the screen (label, shelf photos, news screenshots: 60+ files unused, and the run does not say so). No movement on stills | L3 Q5, L4 Q1; `auto_brief.py:661,773` | Stills as cover shots with slow push-in/pan and a credit chip; list unused stills in the run output | M | Confirmed | stills used per scene; "unused" list is complete |
| B-06 | Wrong facts on screen: "NUR BIS 31.12." for a sale period; card labels "BATTERIE n" / "NR. n" by alphabet; last year's price can be drawn as price; "ca." removed; values over 12 characters dropped | L3 Q5, L4 Q3 | Take card text only from the script's table with its hedges; remove fixed Lidl-era words; check units | M | Confirmed in code, on-screen result not yet read frame by frame | every on-screen number equals the script |
| B-07 | Cover clips placed by a file-name word ("effekt" = "Effekt..."), 0.5-0.8 s flashes, a gallery over the greeting | E0 `auto_brief.json`; L3 Q5 | Minimum cover length, ignore prefix words shared by a series, place by scene from B-03 | S | Confirmed | no cover under 1.5 s; placements match the table |
| B-08 | A filled verdict line may be cut as "unfilled slot"; `{SLOT: text}` and `[PRÜFEN_VOR_VERÖFFENTLICHUNG]` are not understood | L3 Q1 (two cuts at match 0.5; parser regex) | Recognise both forms; `[PRÜFEN]` becomes a flagged gate the owner confirms | S | Hypothesis (cut text not yet read) | the two cut lines are read; flagged sentences listed in the report |
| B-09 | Dark, flat picture; speaker small in a wide GoPro frame; face model missing; no grade | E0 sheets; analysis log "faces: not_available" | Investigate first (Layer 1-2 audit not done): source profile, improvement stage, face-aware reframing | M | Needs investigation | before/after frames, owner's eye |
| B-10 | End screen is two words on black; intro, outro, plate, background footage are not Media House assets | E0 sheet 14:00; BASE-007 | A channel brand kit inside Media House, bound once | S | Confirmed | end screen with plate and pictures |
| B-11 | Quality control passes this video: 0 blocking findings. It runs before the render and checks none of the owner's points | E0 report; L4 section 0 | Gates on the rendered file: length against target, hook present, foreign speaker, numbers against script, events per minute | M | Confirmed | E0 would fail the gate |
| B-12 | Four of five planned transitions are dropped ("slide" cannot be built) | E0 log; L4 Q6 | Build slide in the timeline model or plan only what can be built | S | Confirmed | planned = carried out |
| B-13 | GoPro chapter files of one take are four recordings; a sentence across a file boundary is split | BASE-004; L3 Q1 | Treat chapters as one recording (virtual join in the library) | M | Confirmed in code; effect in E0 not yet located | no cut inside a sentence at 8:52, 17:45, 26:37 of the take |
| B-14 | Music from three genres in one video, bed 24 LU under speech, 6 effects in 14 minutes; no sound for stamp or scratch | L4 Q7 | Needs a listening pass before any change | ? | Needs investigation | owner listens |
| B-15 | No thumbnail: the script's thumbnail block is not read; the layout has no stamp, counter or ruler | L4 Q8 | Read headline from the script; later add elements | S / M | Confirmed | thumbnails A and B exist |

## B. Cost and time

| ID | Problem | Evidence | Proposed change | Status |
| --- | --- | --- | --- | --- |
| C-01 | Resolve build and render: 41 min of a 70 min run | E0 | A fast ffmpeg preview render for iteration; Resolve only for the final. Compare picture equality first | Experiment proposed |
| C-02 | Inspect: 19 min per 4 GB file | E0 analysis log | Find what it does (hash, decode) | Needs investigation |
| C-03 | Graphics: 35 s per card, serial, one browser per card, every frame drawn | L4 Q2 | One browser for all cards, parallel cards, hold frames once | Experiment proposed |
| C-04 | B-roll stage: 91 s, zero results | E0 | Needs shot facts and stills in its pool, or skip it when it cannot work | Confirmed |
| C-05 | Library copies 15 GB of originals | E0 (home size) | Reference in place for large originals | Needs investigation |
| C-06 | Two runs can drive one Resolve; nothing locks it | BASE-008 | A lock file per Resolve instance | Confirmed |

## C. Input contract (cheap, prevents silent loss)

| ID | Problem | Evidence |
| --- | --- | --- |
| I-01 | A project prefix in file names kills product matching | BASE-001 |
| I-02 | Folders without a role suffix and files in the root are ignored without a word | BASE-002 |
| I-03 | SVG logos are dropped | BASE-003 |
| I-04 | Trailing digits in a file name become a year caption | BASE-005 |
| I-05 | Every still in a `_gfx` folder is a brand logo | BASE-006 |
| I-06 | The Opportunity Engine carries Lidl words in code ("Warenkorb", "direkt von Lidl", "maximal ... pro") | L3 Q6 |

One change answers I-01 to I-05: an import report that lists every file, its role, what it matched, and what was ignored and why.

## Recommended order of experiments

1. **E1 (small, removes the worst errors):** B-01, B-07, import report (I-01..05). Expect: no foreign speaker, no flash covers.
2. **E2 (largest effect on length and fidelity):** B-02 with B-13 and B-08. Expect: 7:30-9:30, each sentence once.
3. **E3:** B-03 + B-05 (asset table drives stills with credit). Expect: the script's pictures in the script's scenes.
4. **E4:** B-04 (stamp, counter, evidence sheet, ruler) + B-06. Expect: the video's own idea on screen, numbers exact.
5. **E5:** B-09 picture, B-10 brand kit, B-14 sound after the owner has watched and listened.
6. **E6:** C-01, C-03 to shorten each iteration (can run beside E2-E4).
7. B-11 gates grow with each experiment: every fixed fault gets a check that would have failed E0.

Each experiment: one branch, one change set, same command as E0, same measurements, owner's 1-5 checklist. Accept, revise or revert.

## Added 2026-11-15 from the Layer 1-2 audit (`parts/L1-L2_foundation_analysis.md`, findings L12-001..012)

| ID | Problem | Evidence | Proposed change | Size | Status |
| --- | --- | --- | --- | --- | --- |
| B-16 | `--language de` was given but transcription ran with language auto-detect per file | `analysis/run.log`: "No language specified, language will be detected for each audio file"; L12-005 | Carry the pin to the engine; add project vocabulary (product names from the script's tables) | S | Confirmed |
| B-09 (cause found, part 1) | "faces: not_available" is a missing package (`mediapipe`), not a missing model; `--allow-model-download` would not help. All 17 assets ran `partial`; nothing checks before the run | `analysis/run.log:109`; L12-004 | Preflight that names missing packages before a 99-minute run; install the `vision` extra | S | Confirmed |
| B-09 (cause found, part 2) | The camera picture reaches delivery untouched by design: audio improvement, video improvement and reframing are off unless asked; improved files are used only with `--timeline-derivatives prefer_improved`; auto grade off | `v0/run.log:1179-1189`; L12-003 | Experiment: one chapter through `video_improvement`, time and before/after frames; then decide the default for camera footage | M | Experiment proposed |
| B-02 (evidence added) | No take table exists; quality signals stored by Layer 2 (word confidence, audio events, picture quality) are never read when a take is chosen | L12-001 | Take-table experiment: align the joined transcript of the four chapters to S01-S24 with `spoken_truth/domain/align.py`; report takes per sentence and the length a scored choice would give | M | Experiment proposed |
| B-13 (design added) | Each chapter gets its own transcription, speaker baseline, content analysis and story (3, 2, 2, 3 sections) | L12-002 | Join the audio of a chaptered take for analysis; map times back to file and offset | M | Confirmed |
| C-02 (answered) | Inspect decodes the whole file (`ffmpeg ... -f null -`) by default depth FULL: about 71 CPU-minutes on the take, found nothing. Other modules already use the probe depth | `media_inspection/infrastructure/ffprobe_prober.py:210-244`; L12-006 | Probe depth in the pipeline; full decode only on request or before export | S | Confirmed |
| C-07 | Video analysis: 103 CPU-minutes on the take, result `shots=1` per chapter; several outputs have no reader | L12-007 | Run only analysers that have a reader for the format; sample a single-shot take | M | Confirmed in code |
| C-08 | Lanes assume a GPU: transcription sits in the GPU lane (1 slot), full-decode inspect in the light lane (4 slots) on a CPU-only machine | L12-012 | Lane plan by detected hardware | S | Hypothesis (from timings) |
| B-17 | Three different filler-word lists; one treats "also, ja, genau, halt, eben" as filler | L12-010 | One list, reviewed for German | S | Confirmed in code; effect on E0 not read |

Change to the order of experiments: B-16, the mediapipe preflight and C-02 are small and belong in **E1**.
The take-table experiment is the first step of **E2** and needs no production change (read-only script on stored transcripts).
