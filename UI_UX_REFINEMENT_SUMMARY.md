# UI/UX refinement summary

## Stress and navigation refinement — 2026-11-21

Twelve further issues were reproduced and fixed. This pass focuses on real state, unusual
content, keyboard operation and recovery rather than another styling change.

- Home/Projects discards stale next-step actions as soon as refresh starts. Activating an item
  waits for its fresh overview, opens the actual chosen project once, and expires when the
  user leaves the page. Cancellation offers a local retry instruction.
- Long project titles and clients fit the list, overview and sidebar. List title/subtitle elide
  independently, while tooltips and accessible names retain complete identities. New-project
  processing freezes all submitted inputs, including optional fields.
- Search Enter restores the destination's remembered usable focus, or its first native tab stop.
  Pages without focusable content return focus to named navigation.
- Jobs distinguishes a rejected application result from a successfully executed callable.
  Safe failure reasons persist after leaving the feature page. The panel follows new work
  while already following the latest task, preserves deliberate older selection, and reveals
  the selected task when reopened after hidden work.
- Media Library restores selection by stable asset ID after refresh/reordering and clears it
  when filtering removes the asset. Lists elide long names; metadata wraps complete unbroken
  identifiers in selectable plain-text documents inside one outer details scroll area.

The component refinements remain native Qt: a style-aware project-context button, a two-line
project delegate, bounded identity labels, and content-sized read-only metadata documents.
Existing tokens, layouts, Media Library storage, feature contracts and backend operations remain.
No module, production data, schema or original media was removed.

### Evidence for this pass

- Broader regression suite: **529 passed**. The focused final project, job, navigation and media
  checks passed **52 tests**, including the new late-navigation and cancellation cases.
- **385 architecture tests passed** in the complete final run.
- Native capture matrix: **420 general captures + 43 stress captures + 19 stress captures at 150%**.
  Final reports contain zero geometry candidates or unexpected window expansion. Both themes
  cover the five specified dimensions; scaled stress uses the minimum and 1440×900.
- Stress data: real persisted project names over 300 characters, a 101-image real imported
  catalogue and valid 247-character Media Library display names. Temporary application/vault
  homes and synthetic images protect existing data.
- The existing architecture guard misclassified `collections` and `pathlib` as third-party
  dependencies after unrelated backend additions. It now uses Python's standard-library list;
  the complete affected boundary suite passed **8 tests**. No backend change was made for this.
- Scoped Ruff, formatting and strict mypy checks cover the modified presentation sources.
  All 115 local documentation links resolve.

Updated [audit](UI_UX_REFINEMENT_AUDIT.md), [research](UI_UX_RESEARCH_AND_DESIGN_PRINCIPLES.md),
[module decisions](PRODUCT_MODULE_SIMPLIFICATION.md), [Brief Planning](BRIEF_PLANNING_REDESIGN.md)
and [screenshots](docs/ui-refinement/README.md) document the implementation and evidence.

Limits remain explicit: offscreen captures exercise real native widgets, not physical-monitor
rendering, OS file pickers, assistive-technology certification or external AI/Resolve engines.
Automated geometry and sampled visual inspection do not prove every possible data or platform state.

## Deeper refinement — 2026-11-20

This pass fixes sixteen reproduced interaction/state problems beyond the previous visual work.

- Manual script entry works immediately after saving a brief. Brief import is undoable, busy
  inline fields cannot lose edits, folder drops obey the same prerequisites as the picker, and
  delayed lint cannot replace the report for current text.
- Failed thumbnail operations preserve undo/redo and source provenance. New generations clear
  obsolete rounds only after success. Stale canvas timers cannot start another render. Explicit
  adjustment disclosure prevents selection from resizing the canvas during a drag.
- Thumbnail feedback and output actions stay visible above scrolling content. Compare opens
  the actual concepts. Completed quality checks clearly distinguish a passed gate from needed
  changes. Fine-tune controls freeze during processing.
- Approved faces become usable immediately. Reaction drafts survive busy states, approval,
  filtering and catalogue refresh; close warns before discarding unsaved details. Preset names
  survive failed saves. Reference readings follow the selected/imported asset and Apply requires
  a matching successful read.
- Asset Library retains partial failure details, ignores stale reads, snapshots submitted inputs,
  prevents duplicate writes, reports cancellation and retains recommendations not actually saved.
- Review feedback belongs to its session, including selected section. Late acknowledgements clear
  only the originally submitted draft; other drafts survive. Failed sends remain recoverable,
  and close guards include drafts in cached sessions.

The [audit](UI_UX_REFINEMENT_AUDIT.md) records causes, files and classifications. The
[screenshot gallery](docs/ui-refinement/README.md) contains current native captures. Existing
media, databases, module contracts, themes and job infrastructure remain in place. Temporary
project/vault homes and synthetic media isolate visual validation from production data.

### Completed validation for the deeper pass

- **385 architecture tests passed.**
- **515 presentation, application, production-project, thumbnail and lifecycle regression tests
  passed** (900 tests across these two non-overlapping suites).
- Final focused thumbnail/review checks passed 47 tests; brief checks passed 28 tests, followed
  by 20 brief-refinement checks after preserving import cursor position.
- Ruff lint, formatting, scoped strict mypy (nine affected source files) and scoped
  `git diff --check` passed.
- **420 full-matrix captures and 96 captures at 150% software scaling** report zero window-size
  mismatches, horizontal page overflow, compressed controls, clipped-label candidates,
  compressed editors or controls extending outside their parent. Representative repaired
  screens were also inspected visually; this does not claim manual review of every pixel.

```powershell
uv run pytest tests/architecture -q
uv run pytest tests/presentation tests/unit/control_center tests/unit/production_project tests/unit/thumbnail_design tests/unit/media_library/test_vault_paths.py tests/integration/test_application_lifecycle.py tests/integration/thumbnail_design -q
uv run python scripts/audit_studio.py --output docs/ui-refinement/deep-after
uv run python scripts/audit_studio.py --quick --scale-factor 1.5 --output docs/ui-refinement/deep-dpi150
```

The full visual matrix covers 1000x680, 1280x720, 1440x900, 1920x1080 and 2560x1440 in both
themes. Reports are linked from the gallery. Physical monitor scaling, assistive technology,
OS file pickers, external AI/ASR/Resolve execution and final real-footage quality remain outside
this validation. Draft retention is within the cached application session, with close warnings
for the editors covered here; no restart autosave system was introduced.

## Follow-up implementation — 2026-11-19

The follow-up prioritizes the actual Thumbnail Studio, feedback and compact-layout regressions
that appeared after the earlier redesign. Python/PySide6, existing production contracts,
processing integrations, cached assets and original media remain in place.

- Thumbnail Studio uses a canvas and one tabbed inspector instead of three competing fixed
  columns. Generation stays beside the inputs; export stays with the result. Empty states explain
  the sequence. Improvement and review tools appear after a design exists; advanced adjustments
  remain in named disclosures. Layer actions appear with selection, and keyboard concept selection
  updates the canvas. Project title and recording context are reused without overwriting drafts.
- Creation checks the required title and available source before starting. Configured automatic
  backgrounds and existing cached plates preserve title-only creation. Background tasks initialize
  honest indeterminate progress and show separate wrapped messages. Errors and cancellation remain
  local; cancellation explains that previously completed assets may already exist.
- Brief review supports direct section editing and a compact secondary toolbar. Saving identifies
  the operation, preserves drafts and prevents editing/import races. Idle projects retain stage
  guidance; unexpected failures and cancellation provide local recovery feedback.
- Asset Library separates the collection and project-folder recommendations into native tabs.
  Search/import actions have space, secondary filters use another row, and selection/loading/empty
  states explain available actions. The existing index and Media Library integration are retained.
- Review and delivery reject stale asynchronous selection results, serialize mutations, preserve
  drafts when browsing during work and invalidate stale export confirmations. Write actions become
  unavailable while processing; recording/session navigation remains available.
- Compact context editors, review previews and the live job control now fit their actual parents.
  Default vault location expansion is deferred until requested, so an explicitly isolated desktop
  can start without an OS user profile. The normal existing vault location is unchanged.
- Workspaces was already hidden; its database, contracts and CLI remain. No schema or production
  data was removed. The processing reference now includes Opportunity Engine's existing additional
  contract dependencies.

The [audit](UI_UX_REFINEMENT_AUDIT.md), [research](UI_UX_RESEARCH_AND_DESIGN_PRINCIPLES.md),
[module decisions](PRODUCT_MODULE_SIMPLIFICATION.md), and
[Brief architecture](BRIEF_PLANNING_REDESIGN.md) contain the rationale and implementation files.
The [current screenshot gallery](docs/ui-refinement/README.md) links the native captures and
machine-readable geometry reports. All new behavior uses the existing component roles, spacing
scale, slate/teal themes, native focus states and job runner; no web stack or dependency was added.

### Validation boundaries

The native audit exercises real temporary project storage, brief extraction, deterministic script
and material planning, missing-requirement gates, expected failures, navigation during import,
local thumbnail rendering and measured thumbnail review. Regression tests also cover delayed
review responses, duplicate submission, preserved drafts and the existing downstream backend
contracts. The synthetic thumbnail fixture proves UI integration, not visual model quality.

External AI/ASR/Resolve execution, final real-footage output quality, physical multi-monitor DPI,
native file pickers, screen-reader behavior and real-user comprehension are not certified here.
Shorts and specialist modules retain the existing desktop-flow limitations recorded below.

## Earlier refinement record — 2026-11-13–14

Implementation: 2026-11-13–14. Native Python/PySide6 Widgets; existing backend and production data preserved.

## Delivered behavior

- Brief Planning is a guided source, optional direction and saved-review experience. It reuses
  project settings, retains original text and source references, saves through the production
  workflow, and leads directly into risk review. No questionnaire schema or parallel storage.
- Available actions now reflect saved prerequisites, current selections and local drafts.
  Background completion no longer enables every button. A successful package check is invalidated
  by project updates; the authoritative backend gate still runs when exporting.
- Project switching applies route intent after async loading and returns empty projects to Brief.
  Cached navigation preserves local drafts; attempted project switches cannot discard them silently.
  Closing or using Ctrl+Q with unsaved work now requires an explicit Discard or Cancel decision.
- Future Story tabs stay hidden until relevant data exists. Script writing and context editing
  retain useful space. Version history, lint findings and trial comparison use native dialogs.
- Rewrite tools use an inline pane when space permits and a native dialog when width/height is
  constrained. Metadata and package findings use separate tabs instead of competing for height.
- Home/Projects adapt their list/detail composition at narrow widths. Future milestones explain
  prerequisites; there is one main next-step action. Essential task buttons size to their labels.
- Example Workspaces is removed from navigation, Settings, menus and shortcuts. Its backend API,
  factories and database remain intact. No database deletion, migration or project rewrite.
- Thumbnail design checks the existing application validation before starting a job. Empty result
  panels stay hidden, previews explain what belongs there, and busy completion restores valid actions.
- Media details have sufficient width; long values wrap. Review without recordings points directly
  to Media Library. Sound search has its own row. Style rules wrap, metadata follows selection,
  and actions require a selected rule.
- Settings pairs tool descriptions with compact Open buttons. A restrained teal/slate palette,
  consistent spacing, plain-text labels and visible native focus states refine both themes.
- The processing reference includes four additional backend modules found during final verification,
  with source-backed limitations and exact contract dependencies. No unsupported execution controls.

## Documents and screenshots

| Deliverable | Location |
|---|---|
| Issue register and disposition | [UI_UX_REFINEMENT_AUDIT.md](UI_UX_REFINEMENT_AUDIT.md) |
| Research, citations and design decisions | [UI_UX_RESEARCH_AND_DESIGN_PRINCIPLES.md](UI_UX_RESEARCH_AND_DESIGN_PRINCIPLES.md) |
| Module and navigation decisions | [PRODUCT_MODULE_SIMPLIFICATION.md](PRODUCT_MODULE_SIMPLIFICATION.md) |
| Brief architecture and interaction | [BRIEF_PLANNING_REDESIGN.md](BRIEF_PLANNING_REDESIGN.md) |
| Screenshot gallery and reproduction | [docs/ui-refinement/README.md](docs/ui-refinement/README.md) |
| Baseline native captures | [before](docs/ui-refinement/before/) |
| Final native captures and layout manifest | [after](docs/ui-refinement/after/) |
| 150% software-DPI route checks | [dpi-150](docs/ui-refinement/dpi-150/) |

## Validation

The runtime harness starts the actual `DesktopSession` against isolated temporary SQLite homes.
It does not replace widgets with mockups. It captures both themes at 1000×680, 1280×720,
1440×900, 1920×1080 and 2560×1440, recording requested and actual dimensions. It covers major
routes, all production stages, Story tabs, each brief stage, evidence review, advanced controls,
creation dialogs, missing requirements, actual asynchronous operation start, expected failure,
navigation during an actual image import, and populated asset details.

Final geometry evidence: **341 normal-DPI captures**, **59 captures at 150% software DPI**, and
**eight close/recovery captures**. All three manifests report zero size mismatches, ordinary
horizontal overflow, compressed primary controls/editors, clipped-label candidates or controls
extending beyond their parent. The baseline contains 183 captures. The final matrix was repeatedly
regenerated after defects were found; the linked manifests identify the current results.

Final gates passed: **385 architecture tests** and **267 affected regression tests** (**652 total**).
Ruff lint passed; formatting checks passed for 70 files; strict mypy passed for 67 scoped files.
`git diff --check` passed for the implementation scope. All local documentation/screenshot links resolve.

```powershell
uv run pytest tests/architecture -q
uv run pytest tests/presentation tests/unit/control_center tests/unit/production_project tests/integration/test_application_lifecycle.py -q
```

The regression set includes the real project-owner workflows with fake external ports, async
project routing, draft retention, close cancellation/discard decisions, context comparison,
export invalidation, media/thumbnail controls, desktop startup and Workspace data preservation.
The actual close-dialog capture run also verified that Cancel leaves the window and draft intact.

Measured light-theme text contrast: body 14.63:1, muted text 5.45:1, primary label 6.41:1,
success 5.13:1, warning 4.77:1 and error 4.95:1. Corresponding dark-theme pairs are 13.84:1,
7.35:1, 9.03:1, 7.38:1, 7.75:1 and 6.36:1. These token checks do not constitute a full
accessibility certification.

## User journeys and practical limits

| Journey | Evidence and boundary |
|---|---|
| New video | Real brief save/extraction, concept/script generation, scenes and material planning exercised through existing workflow/fake external ports; runtime captures show those saved results |
| Existing project | Real catalogue, saved overview and async routing; project picker reset regression tested |
| Missing requirements | Authoritative gate reports blockers; UI keeps export unavailable; resolving requirements remains covered by existing production workflow tests |
| Background work | Real brief checks and image import, progress start, navigation during import, returned failure and condition-aware completion; cancellation remains the existing jobs mechanism |
| Navigation | Cached views, current-project return, project-switch draft guard and keyboard search preserved; selection/draft regressions tested |

External Resolve, ASR/AI engines, rendered-media quality and complete real-footage production were
not certified by these UI checks. Shorts and several specialist engines still have backend APIs
without a complete desktop creation flow; no fake controls were added. Themes still follow the
existing session/startup configuration behavior. Unsaved editor drafts survive cached navigation,
not application restart; closing warns before discarding them. Offscreen screenshots cannot certify
screen-reader output, native file pickers, physical multi-monitor scaling or real-user comprehension;
those require platform/user
validation. Geometry checks complement representative manual screenshot review; they are not a
claim that every pixel was manually inspected.

No production data or original media was modified. The starting checkout already contained
substantial backend and redesign work; this pass preserves it. Module inventory assertions and
the static processing reference were synchronized with the actual modules discovered in the
repository rather than weakening their completeness checks.
