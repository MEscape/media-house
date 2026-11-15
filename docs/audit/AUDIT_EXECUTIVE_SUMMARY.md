# Audit executive summary (state 2026-11-15)

## What was asked

Audit the whole production system, and measure every improvement by producing a video from one fixed folder
(`Downloads\aldi-feuerwerk-assets`), with Media House doing all the work.

## What is done

1. **Benchmark folder prepared.** Re-shelved into the convention the pipeline reads (map: `00_kontext/RESTRUCTURE_MAP.csv`).
2. **Baseline E0 produced and measured.** `C:\Users\L14\mh-aldi-out\v0\ALDI_baseline_v0.mp4`. Details: `EXPERIMENT_RESULTS.md`,
   `COST_AND_PERFORMANCE_BASELINE.md`, `FINAL_VIDEO_QUALITY_ASSESSMENT.md`.
3. **Two of seven specialist investigations delivered usable evidence** (editorial; finishing). `parts/`.
4. **Backlog with a recommended order of experiments.** `IMPROVEMENT_BACKLOG.md`.

## What the baseline shows

The pipeline runs end to end without a failure (2 h 57 min machine time, 0 API cost) and reports "OK".
The video it delivers is not usable:

- 14:17 long; the script and the run asked for at most 9:30.
- Three passages show another creator's video full screen, with his voice.
- No cold open: the first minute is a plain talking head. The label close-up, ruler, stamps and counter do not exist.
- 24 graphics in 14 minutes. None is one of the devices the script is built on.
- Most supplied stills (60+) are never used, and the run does not say so.
- Dark, ungraded picture; end screen is two words on black.
- Quality control found nothing that blocks export.

Technically the file is sound: 1080p, 29.97 fps, -14.0 LUFS, -1.4 dBTP.

## Why (confirmed in code)

1. The script is used as a list of spoken sentences. Its design (intent, directions, which file in which scene, credits,
   thumbnail) is parsed away before any stage sees it.
2. The edit trims a take; it does not assemble the script. Retakes are only seen within 30 seconds, the last one always wins,
   unscripted talk stays, and a target length is a wish, not a limit.
3. Pictures are placed by matching words of file names against spoken words.
4. The graphics the newer engine can draw were built for the previous project and carry its words in code.
5. No gate looks at the finished file against what the owner asked for.

## What is good

- One command produces a real, loudness-correct, frame-correct file through Resolve. The plumbing holds.
- Storage, caching and plan documents are in place; every stage reports what it did.
- Number formatting, overlay limits, licence gating of music, the forbidden-transition list exist as real code.
- Earlier measuring tools (`scripts/layer5`) work on any video and gave this baseline its numbers.

## What cannot be measured yet

Human rating of the video (nobody watched or listened), on-screen numbers against the script, cost per accepted video,
rework rate, run-to-run variation.

## What is not done, and why

The session hit the account's usage limit three times. Seven specialists at once used the whole allowance before any could
write its file; two at a time worked. Of the 31 documents asked for, these exist:
`EXPERIMENT_RESULTS`, `COST_AND_PERFORMANCE_BASELINE`, `FINAL_VIDEO_QUALITY_ASSESSMENT`, `IMPROVEMENT_BACKLOG`,
`OPEN_QUESTIONS`, `AUDIT_EXECUTIVE_SUMMARY`, plus `INVESTIGATION_REGISTER` and two `parts/` reports.
Not written: system inventory, pipeline map, dependency map, database map, AI model inventory, implementation status,
the four format documents, specialist audits (consolidated), cross-module analysis, quality gates, hand-off contracts,
failure strategy, technology decisions, algorithm comparison, database and search strategy, model selection, research,
model comparison, production techniques, dataset plan, metrics, benchmark plan.
Their specialists are briefed (`INVESTIGATION_REGISTER.md`) and can be resumed one at a time.

## Recommended next step

Approve experiment E1 (small: keep foreign clips out of the story, stop flash covers, report ignored files), then E2
(assemble from the script, hit the length). Both are described in the backlog. In parallel the owner rates E0 with the
checklist so the human half of the baseline exists.
