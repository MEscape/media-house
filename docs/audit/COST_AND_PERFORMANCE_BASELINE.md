# Cost and performance baseline (E0, ALDI benchmark, 2026-11-14)

All numbers are from `mh-aldi-out/analysis/run.log` and `mh-aldi-out/v0/run.log`. One run each. CPU only.
During the first 70 minutes of the analysis another pipeline run used the same machine, so analysis times are an upper bound.

## Money

| Item | Cost |
| --- | --- |
| Hosted AI / API calls | 0 (everything ran locally; no remote engine was enabled) |
| Licences | DaVinci Resolve Studio (owned); music CC BY 4.0 (credit needed) |
| Electricity, hardware wear | not measured |
| Human time | not measured (nobody reviewed the output) |

There is no cost accounting in the run report: no token counts, no per-stage cost field. For a local run that is fine;
it must exist before any paid model is switched on.

## Machine time for one finished video (32.6 min take, 13 clips, 14.3 min output)

| Step | Wall time | Share |
| --- | --- | --- |
| Sound library import and measurement (once per home) | 7 min 45 s | |
| Brand picture import and cut-out | 53 s | |
| Analysis run (inspect, audio, video, content, alignment, story, pacing) | 99 min 9 s | 56 % |
| Production run (plan, graphics, mix, Resolve, deliver) | 69 min 55 s | 39 % |
| **Total** | **about 2 h 57 min** | |

### Analysis run, per chapter file (GX011992, 8:52 of footage)

| Task | Seconds | Note |
| --- | --- | --- |
| inspect | 1169 | 19 min to inspect one 4 GB file; cause not yet known (hash? full decode?) |
| audio_analysis (transcription, speech events) | 1512 | 2.8x real time on CPU |
| video_analysis | 1718 | 3.2x real time; "faces: not_available" (model not downloaded) |
| content, alignment, story, pacing | under 2 each | |

The library copied the four chapter files into the home: 15 GB of duplicate footage on the same drive.

### Production run

| Task | Seconds | Note |
| --- | --- | --- |
| Product cut-outs (19 pictures) | about 250 | about 14 s each, one after the other, before the task graph starts |
| broll | 91 | 0 recommendations: time with no result |
| edit_plan | 44 | |
| graphics | 865 | 24 graphics, 20-81 s each, one browser start per graphic |
| captions, transitions, vfx, sound_design | 25 + 45 + 24 + 27 | |
| audio_mix | 488 | |
| resolve_execute (build + render) | 2445 | 58 % of the production run; 1200 operations, 230 unsupported |
| deliver (mux mix under picture) | 150 | |
| quality_control | 1.5 | reads the built timeline, not the rendered file |

## Where time is wasted (measured, cause partly open)

1. Resolve build and render: 41 min for 14 min of video.
2. Inspection: 19 min per 4 GB file.
3. Graphics: 35 s per card on average, strictly serial.
4. A re-run after any planner change repeats 2-4 in full unless the cache holds. Earlier sessions lost runs to stale caches.
5. The video is 50 % longer than asked: about a third of the render, mix and upload time is spent on material that should be cut.

## Not measurable yet

- Cost per accepted asset or accepted video: no acceptance record exists.
- Rework rate: no history of failed or repeated runs is kept in a form that can be counted.
- Human correction time in Resolve.
- Per-stage CPU and memory use.
