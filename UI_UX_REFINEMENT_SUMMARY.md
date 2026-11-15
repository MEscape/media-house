# UI/UX refinement summary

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
