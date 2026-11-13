# Iteration log: planning loop on the gold plan (script-derived timeline)

Metric: recall over 219 scored gold items (sound and compliance rows are not scored). strict = same catalog type
in the scene; mined = candidate existed; soft = same layer family. Changes one at a time where possible.

| # | change | strict | mined | soft | placed | lost F1/F3/F4 |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | first measurement | 28.2 % | 59.1 % | 48.6 % | 279 | 44 / 16 / 47 |
| 1 | optional scene S13 counted once present (SpokenTruth bug) | 31.8 | 63.6 | 52.7 | 282 | 34 / 17 / 47 |
| 2 | stage-direction signals, flagship/delivery/composition/condition/winner cues, edit-move spacing per component, paper-content signals, event cap 2 | 39.7 | 67.6 | 60.7 | 348 | 25 / 21 / 37 |
| 3 | generic signals only where the brief fit lists the scene, extension rows x0.85, one item per word and layer | 41.6 | 66.2 | 62.6 | 261 | 25 / 21 / 30 |
| 4 | register the extra detectors (they were never called: found by reading why "no signal" persisted) | 44.3 | 73.1 | 65.3 | 288 | 10 / 28 / 35 |
| 5 | dedupe persistent twins, stateful passes weigh more (explicit priority), OCR and screen events become capabilities, "eins" is a number | 43.4 | 73.1 | 64.4 | 287 | 10 / 26 / 39 |

Density (value floor sweep, kept 0.55): 0.0 -> 348 placed, strict 39.7; 0.55 -> 306, 37.9; 0.60 -> 269, 35.6; 0.65 -> 210, 30.1.
Longest voiced stretch without a visual change: 28 s (first measure, silences counted) -> 2.5 s.
SpokenTruth on the 24 real takes found two defects the synthetic data hid (words of absent scenes counted as omissions,
a word aligned against a number crashed a conflict); both fixed and tested.
