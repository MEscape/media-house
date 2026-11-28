# Brief Planning redesign

## Correct entry from project state — 2026-11-21

Home and Projects invalidate their cached next step when refreshing. If a brief was saved
elsewhere, continuing now waits for the fresh projection instead of reopening the old empty
brief step. Enter/double-click while an overview loads retains the actual chosen project;
leaving the catalogue cancels that navigation intent. Cancelled loading gives a retry instruction.
The saved brief and downstream production contracts remain unchanged.

## Deeper workflow corrections — 2026-11-20

A saved brief now opens a manual Script editor even before generated content exists. Its
placeholder demonstrates the existing scene/ANMOD format. Writing or pasting a script and
saving it uses the same production workflow and downstream planning as generated scripts;
AI generation is not a prerequisite.

Importing another brief replaces the document in one native undo block. Ctrl+Z restores the
previous idea, while the optional creative direction remains intact. Import feedback explains
this recovery. Facts/Technology fields freeze during background operations so rejected busy
saves cannot silently erase edits. Material picker and folder drop share one readiness/draft
guard; the drop target explains why import is unavailable.

Saved changes and live script edits invalidate older lint results. If the project operation is
still running, the latest report request is queued and applied afterward. The report follows
the actual preserved editor text, including unsaved text, rather than a delayed older snapshot.
Regression tests exercise manual writing, import undo/redo, disabled inline fields, blocked
folder drops and out-of-order report completion.

## Follow-up implementation — 2026-11-19

The existing three-step native workflow remains: required source idea, optional creative
direction, then review and save. Project settings and source evidence already flow through
the canonical production-project contracts; another questionnaire or storage model would
duplicate them.

Review now provides direct **Videoidee bearbeiten** and **Kreative Richtung bearbeiten**
actions. Either opens its section without clearing the other draft. Export lives in the
saved review region, leaving primary navigation uncluttered. While saving, editing/import
controls are unavailable and the review explicitly says the brief is being saved and
evaluated. Completion opens actual extracted evidence; the next action remains risk review.

Unexpected failure and cancellation now produce local recovery feedback. Drafts remain
visible, and stage guidance no longer disappears on an idle project. No new workflow state
is invented: saved/draft/busy are presentation projections of the existing backend operation.
Existing downstream invalidation, deterministic extraction and optional AI policy still apply.

Implementation: `brief_planning.py`, `brief_to_cut_view.py`, and
`brief_to_cut_viewmodel.py` under `control_center/presentation`. Regression coverage includes
section editing, save feedback, local failure/cancellation, draft retention and downstream gates.

## Actual data and integration

Brief Planning belongs to `control_center`'s production workspace. The authoritative production
owner is `production_project.application.contracts.ProductionWorkflow`. Project creation requires
a title. Brief extraction requires nonempty source text; ideas are optional. Client, content
profile, production year and sponsorship already belong to project settings and are reused.

The extracted model includes constraints, facts, deadlines, required elements and open questions,
with source references. It does not contain a separate audience/objective/publishing questionnaire.
The new UI therefore does not invent required fields or a parallel schema. Original text stays
verbatim, and optional direction remains in the existing `ideas` field.

## Guided interaction

1. **Video idea or assignment.** A full-width, substantial text editor explains what to write
   and why. Paste text or load/drop an existing supported document. Only this text is required.
2. **Creative direction.** Optional writing space for tone, audience, opening or preferences.
   Users can continue without answering. Optional AI enrichment is disclosed separately and
   remains off by default; existing confidentiality/provider rules still apply.
3. **Review.** See inherited project settings and a readable source/ideas preview before saving.
   Save through the existing extraction workflow. On success, inspect sourced constraints and
   open questions in a separate tab, export brief documents if useful, then continue to risk review.
   Return directly to edit the source; existing text and optional direction remain intact.

There is one primary action in this brief region. After saving, it becomes the next production
step rather than inviting an unnecessary second extraction. Progress counts brief stages, not
completion percentages or estimated backend progress.

## Implementation ownership

| File | Responsibility |
|---|---|
| `control_center/presentation/views/brief_planning.py` | Source/direction/review interaction, labels, focus and draft preview; emits user intent |
| `control_center/presentation/views/brief_to_cut_view.py` | Existing editor composition, sourced evidence rendering, project/draft guard and route intent |
| `control_center/presentation/viewmodels/brief_to_cut_viewmodel.py` | Background commands, successful-save signal and refreshed action projection |
| `control_center/application/production_guidance.py` | Read-only prerequisites derived from saved production evidence |
| `production_project/application/contracts.py` | Public production integration, including the existing evaluation winner rule |

Paths in the table are below `src/media_house/modules/`. The existing SQLite project document,
revision checks, audit trail, fact/slot derivation, stale-artifact tracking and downstream APIs
remain responsible for storage and correctness. No new store or migration was introduced.

## State and recovery

- Missing project: explain creation/opening; keep downstream stages unavailable.
- Empty source: explain the missing required input before submitting work.
- Saving: retain source and ideas, prevent conflicting edits, show true indeterminate activity.
- Failure: show the returned error inline and keep entered content available for correction.
- Success: show saved review and source evidence; do not infer that open questions or risks are resolved.
- Local changes: preserve drafts across unrelated updates and cached navigation. Prevent operations
  that would silently consume older saved source/script until the local changes are saved.
- Project switch: reject switching when drafts would be lost; retain the current editor and explain.
- Window close/Ctrl+Q: require an explicit Discard or Cancel decision when drafts exist; Cancel keeps the studio and draft open.
- Async opening: apply the requested workflow stage only after the requested project has loaded.
- Background completion: recompute availability rather than enabling every button.
- Export: a successful gate applies only to the current saved project revision; edits invalidate it.

## Verification

Dedicated tests exercise the real workflow with fake external ports, covering sourced save,
optional direction, backward editing, retained drafts, async routing, busy/error restoration,
gate invalidation and stage prerequisites. Existing full Brief-to-Cut tests remain in use.
Runtime captures cover source, direction, review and subsequent production stages in both themes.
Final counts and remaining platform/external limitations are recorded in
[the refinement summary](UI_UX_REFINEMENT_SUMMARY.md).
