# Iteration log

| date | pass | what | evidence |
| --- | --- | --- | --- |
| 2026-11-13 | P0 | branch `layer5/craft-engine`; baseline v0 = v6; seeing tools `sheet`/`strip`; gap audit C1-C5 confirmed from frames | `gap-audit.md` |
| 2026-11-13 | P2 | craft skins (8 + matrix board) through the production composer; previews by filmstrip; idle motion measured by `motion_probe.py` (sticker alive hold 33 % -> raised) | `motion-kit.md`, `sk/*` strips (scratch) |
| 2026-11-13 | P0/P1 | judge calibration: reference 2.85 vs v0 2.40 on stills = NOT calibrated; rubric/method adjusted (pairwise, event windows, template consistency) | `calibration.md` |
| 2026-11-13 | P1 | second SELTIX pass: 7 main + 2 plus; cut rate 8-14/min vs v0 4.5, shot median 2.3-4.5 s vs 5.0, longest shot <= 70 s vs 198 s; footage + one consistent card template, not graphic density | `seltix-evidence.json`, `seltix-discovery.md` |
| 2026-11-13 | P2 | compiler `cut_punch` (every second jump-cut clip framed tighter, varying 0.8-1.2x, default off) + COMPILER_VERSION 12; wired to run_pipeline config | tests in `test_focus_and_moves.py` (uncommitted: shares files with earlier uncommitted work) |
