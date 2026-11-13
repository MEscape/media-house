# Loss funnel (prompt v3 section 3)

What was measured, and what could not be.

## A. The current pipeline's graphics plan against the gold plan (real run, no render)

Run: analysis of the 24 Lidl recordings (CPU, 1 h), then `pacing, broll, edit_plan, layer4 --no-render` with the
`creator_ranking` edit profile (the best known configuration). The graphics plan has **46 graphics**: chart 9,
text_panel 8, product_sticker 7, rank_card 5, spec_card 5, price_tag 4, deadline_chip 2, url_card 2, and one each of
sponsor_label, title, comparison_matrix, cta. Scored by `scripts/opportunity/baseline_funnel.py` on the 149 gold items
of type graphic/combined (each pipeline kind counts for every catalog type it could realise: generous):

| | strict | soft |
| --- | --- | --- |
| current pipeline | 11.4 % | 22.1 % |
| Opportunity Engine (script-derived timeline) | 43.6 % | 54.4 % |

The two numbers are not from the same timeline (real edit vs a script-derived one) and the gold plan is partly the
catalog's own Use rows (decision D6). The old pipeline has no candidate list, so the loss **stage** inside it cannot be
named; it is "no candidate was ever created" for 116 of the 132 lost items by construction. The two stages the owner
asked about are therefore answered only for the new planner (section B).

## B. Planning-stage funnel of the Opportunity Engine (219 scored gold items, script-derived timeline)

| stage | final loop | first measurement |
| --- | --- | --- |
| F1 no signal (the content was not understood) | 10 | 44 |
| F2 signal but no candidate | 3 | 1 |
| F3 no component, asset or capability | 26 | 16 |
| F4 selection (layer full, spacing, value floor) | 39 | 47 |
| F7 gates (compliance, fit, numbers) | 0 | 5 |

Top causes now: (1) **F3**: 26 gold items need `depth` (2.5D rig: parallax, video wall, carousel, tunnel, two-lane, DoF,
z-space), `tracking` (callouts, tracked tags, circles) or `matte` (text behind the speaker, cut-out, split): see
`gap_report.md`; the single biggest unlock is an L0 2.5D camera rig (11 catalog types). (2) **F4**: simultaneous items
compete for 2 event slots and 2 accent slots; the value floor drops 13 more. (3) F1: still unmodelled cues (inner thought,
loading gag, key phrases). F0 (speech truth): see C.

## C. Speech truth on the 24 real takes (`scripts/opportunity/real_truth.py`)

* Each talking take covers one or two script scenes (S01...S17 are spread over the takes); 6 files contain no speech.
* The takes differ from the script a lot: per take 0-10 number conflicts and 20-40 divergences, e.g. `7e7c396c...`
  (Pure Impact): the creator said "1 Kilogramm", "110 Sekunden" outside the script sentence and skipped "187 Schuss"
  (`divergence_report_S07_take.md`). So H-A (planning reads the script, not the take) is **confirmed as a risk**:
  graphics grounded in the script would show numbers he did not say. The pipeline's `script_grounding.py` still repairs
  figure text *toward the script*; v3 wants conflicts raised, not repaired (see final report, open items).
* Word timing is forced alignment (word level), so H-J (sentence-level timing) is **not** the problem for takes.

## D. Hypotheses (3.3)

| | verdict | evidence |
| --- | --- | --- |
| H-A no speech truth | partly: words are timed, but nothing compares them with the script or the ledger | C |
| H-B per-sentence rules, no whole-video reasoning | confirmed (module audit; recall 11 % vs 44 % with the whole-timeline pass) | A, B |
| H-C B-roll and graphics decided apart | confirmed by structure, not measured | module-audit.md |
| H-D shallow asset knowledge | not measured (no asset graph built) | - |
| H-E screen recording = ordinary B-roll | confirmed on the real capture: first 3.5 s are the OBS window, taskbar and tab strip inside the frame, page starts at 3.5 s | `screen_recording_intelligence/README.md` |
| H-F caps drop good items | confirmed for the new planner (F4 39 items); for the old one the per-segment caps exist in code | B |
| H-G no generation catalog | confirmed: 12 skins, 30 kinds; build and capability gaps listed | gap_report.md |
| H-H single pass | confirmed; the idle pass now bounds silent stretches at 2.5 s | iteration-log.md |
| H-I model quality | NOT answered: no GPU, no stronger model run, no ablation | model-registry.json |
| H-J time resolution | rejected for takes (word level) | C |
| H-K only generic card templates | confirmed: the planner knows about 30 kinds, mostly cards and tags | A |
| H-L comic tokens on information graphics | confirmed: 5 of 5 comic skins fail the style gate, 3 clean twins pass | style_gate tests |
