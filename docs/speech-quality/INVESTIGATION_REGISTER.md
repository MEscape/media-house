# Speech-quality investigation register

Central register for the silence/speech/recording-quality initiative. Each specialist
investigation has an ID; findings link to backlog items in
[AUDIO_EDITING_IMPROVEMENT_BACKLOG.md](AUDIO_EDITING_IMPROVEMENT_BACKLOG.md).
Paths are under `src/media_house/modules/`. No client text appears here (NDA).

## Round 1 — 2026-11-14 (Priorities 1–5)

Produced the 13 reports in this folder, backlog A01–A17, synthetic characterization
(`evidence/`), and a private review-candidate manifest outside the repository
(`%LOCALAPPDATA%\media-house-audits\speech-quality-20261114\`). Zero human labels.

## Round 2 — 2026-11-16 (delta, read-only)

| ID | Specialist | Question | Result | Backlog |
| --- | --- | --- | --- | --- |
| I-201 | Drift auditor | Are round-1 citations and A01/A02 still true on `main` 1266889 + dirty tree? | All cited behavior unchanged; core speech/cut files untouched since 22385e4. Line drift ±1 only, except `executors.py` (improve 803, analyze 839) and `from_words.py` (92–93). Dirty tree touches no speech timing. | A01, A02 confirmed |
| I-202 | Drift auditor | New timing-affecting code since round 1? | `editing_intelligence/domain/wishes.py:293` `_kept_span` makes covers follow retained pieces, which still include NEEDS_REVIEW trims. `media_pipeline/domain/auto_brief.py:938` walkthrough steps now span the following pause, which the editor may trim (step/narration sync unchecked). `EDITOR_VERSION` 18 to 21. | A02, A09, A16 |
| I-203 | Patch reviewer | Is the 2026-11-14 draft `speech-preservation.patch` reusable? | Does not apply: CRLF patch vs LF files (4 files), real conflict only `EDITOR_VERSION`. Defects: breath counted as reaction (out of scope), unconditional protection with no authorization path, payoff owner check moved to right word, note spam on every short gap, review-only cuts still suppress later cuts, NEEDS_REVIEW sentence CUTs still removed from placements then block compile, version gate `<` blocks after any later bump, no per-trim approve/reject/stale. Verdict: partial reuse. | A01, A02 |
| I-204 | Pacing-policy specialist | How do A01 and the owner's "fast edit, no gaps" requirement coexist? | Shortening of "meaningful" pauses at `assemble.py:382-403` is deliberate (comment: presenter reading the next line). The owner's style choice is the "explicit decision" A01 allows. Proposed per-class kept-gap targets with protected classes. | A01 (revised), A18–A21 |
| I-205 | Pacing-policy specialist | Bugs in current pause trimming? | `assemble.py:407` sets `keep = advised.keep`; pacing `speech.py:384` gives LONG pauses `max(keep_pause, natural_pause)` = 0.8 s under `top_10_ranking` (only `dead_air` overridden, `pacing_intelligence/domain/profile.py:127-139`). Under `creator_ranking` (`pause_keep` 0.12) a ~1 s pause keeps 0.8 s while a 0.7 s pause keeps 0.12 s. Verified by orchestrator. | A18 |
| I-206 | Pacing-policy specialist | Does the automatic path pick the fast style? | No. `edit_profile` comes only from `StageSettings.edit_profile` (`media_pipeline/application/executors.py:382`), set by hand in `scratch/run_pipeline.py`. `AUTO_KEYS` (`media_pipeline/domain/auto_brief.py:44-55`) lacks it, so ranking videos get `top_n` (keep 0.5 s). No brochure profile. | A19 |
| I-207 | Pacing-policy specialist | How are slips/retakes removed? | Editor transcript rules (`_stumble`, `_filler_cut`, `_restated_cuts`); script conform retakes (`production_project/domain/conform.py:307-353`) become manual CUT overrides with no review; `spoken_truth` retakes unused by the editor. | A04, A20 |

## Round 2 implementation and dataset (2026-11-16)

| ID | Work | Result |
| --- | --- | --- |
| I-208 | A18 + A19 in worktree branch `worktree-agent-a713bdc1d6c4beeab` (uncommitted) | `assemble.py` `_pause_cut`: `keep = min(keep, advised.keep)`. `EDITOR_VERSION` 22. Auto brief `ranking` default sets `edit_profile="creator_ranking"` (in `AUTO_KEYS`, logged in decisions; a hand setting wins). Chose the auto-brief route over remapping `top_n`, because `creator_ranking` also changes cover, effects and unconfirmed-gap behavior. 539 unit tests pass; 2 new regression tests. |
| I-209 | Private label set | 21 unlabelled clips (about 126 s) in `%LOCALAPPDATA%\media-house-audits\speech-labels-20261116\`; categories are detector guesses only. Weak coverage: pause before a number, retake, filler, laughter. |

Known risk (I-208): under `creator_ranking`, a loud gap without confirmed silence gets a
NEEDS_REVIEW trim instead of staying whole. Because of A02, the render applies it anyway.

## Round 3 — implementation of the whole backlog (2026-11-16)

The owner approved fixing and implementing all remaining items. Base `speech-quality/integration`
(`0024e49`, A18+A19). Each specialist worked in its own worktree; the orchestrator merged and
re-tested after every merge. Status per item: [backlog](AUDIO_EDITING_IMPROVEMENT_BACKLOG.md).

| ID | Specialist | Branch | Items | Notes |
| --- | --- | --- | --- | --- |
| I-301 | Edit-decision safety | `sq/w1a` | A01, A02 | Also fixed missed speech between sentences being dropped |
| I-302 | Word timing and provenance | `sq/w1b` | A05, A15 | Transcript schema 2; analysis version 3 |
| I-303 | Timeline precision and joins | `sq/w1c` | A06, A08 | One rounding rule; VFR gate; join policy and rendered-join check |
| I-304 | Restoration delivery | `sq/w1d` | A07, A14 | Enhanced dialogue reaches the mix; binding gate; measured latency |
| I-305 | Detection research and evaluation | `sq/w1e` | A10–A13 | Silero 6.2.3 installed into the main venv (torch unchanged) |
| I-306 | Speech-aware cutting | `sq/w2a` | A20, A04, A21 | Ranking run policy `accept_review_trims=True` |
| I-307 | Review workflow and UI | `sq/w2b` | A09 | Fixed non-durable restore |
| I-308 | Synchronization verification | `sq/w2c` | A16 | Offset test was stale: snapping by design |
| I-309 | Mix integration | `sq/w2d` | A08 follow-ups | Room tone wired; two stale mix tests corrected |
| I-310 | Review integrity | `sq/w3a` | A02/A09/A21 follow-ups | Exact replan request; typed retakes; preview cleanup |
| I-311 | Mix sync correctness | `sq/w3b` | Mixer offset bug, A16 wiring | Late-starting audio was shifted in the mix |

`EDITOR_VERSION` 23 after integration (all stored edit plans rebuild once).

## Owner decisions (2026-11-16)

1. Pause policy: **tight + protected** (A01 revised). Pause classes shorten to short targets;
   laughter, speech the transcript missed and explicit holds stay whole.
2. First implementation slice: **A18 + A19 approved**, isolated worktree. Later the same day the
   owner approved fixing and implementing all remaining items (round 3).
3. Labels (A03): owner will label a small private clip set (about 20 clips) prepared outside
   the repository.
