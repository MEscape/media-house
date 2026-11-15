# Redesign summary

This delivery replaces the module-oriented desktop shell with a project-centric studio and
migrates the existing working desktop tools onto a shared visual system. It preserves the
processing backend and explicitly documents capabilities that still have no desktop workflow.

## What changed

- Added Home and Projects backed by the existing production project store. Projects can be
  searched, created, opened and continued at the next relevant workflow step.
- Added a project overview with saved milestones, missing requirements, meaningful outdated
  artifact warnings and real compliance blockers. It does not invent a production percentage,
  risk-review completion, render completion or exported-video state.
- Replaced the detachable flat navigation list with a fixed, grouped sidebar, destination
  search, keyboard access and an advanced-tools disclosure. Pages remain lazy and retain state.
- Added shared current-project identity and a direct route back to the active editor. Project
  switches preserve the existing unsaved-draft guard.
- Added title-first project creation with optional project details and Ctrl+N/File access.
- Simplified Brief to Cut: optional project creation, contextual scene rewriting and direct
  routing into the existing steps and production-context tab. Existing script versions, diffs,
  slot editing, risk decisions, ingestion, metadata, gates and package export remain connected.
  Project details and lint use disclosures to protect writing space. The project picker follows
  the project actually opened, including opens from the catalogue.
- Rebuilt Media Library browsing with server-side search, media-type filters, pagination,
  saved-metadata inspection, honest empty/loading/error states and retry. Queries reuse library
  DTOs and never re-probe media for display.
- Added Settings for session appearance, contributed integration/tool access, shortcuts and
  non-secret application details. Startup configuration remains owned by the settings loader.
- Unified light/dark/system styling, native palettes and fonts, spacing, tables, buttons, cards,
  headers, disclosures, focus states and semantic feedback. Removed the wizard-specific palette.
- Preserved real Thumbnail, Sound Library, Review, Resolve, style-rule and processing-reference
  tools. Known project recordings can be used explicitly without losing standalone operation.
  Thumbnail product images and advanced treatments are disclosed on demand; Design and Export
  stay outside the scrollable form. Collapsing options preserves their values.
- Kept the example Workspaces registry under advanced tools with an accurate label. It is not
  a production-project catalogue or a folder manager.
- Consolidated specialist menu actions under Tools. Removed competing global F5 shortcuts.
- Improved background work visibility with active counts, operation messages, full selected-job
  status, empty-state guidance and honest cancellation feedback. Kept one shared monitor.
- Added confirmation before irreversible style-rule deletion.
- Deferred production-workflow resolution so first-use style initialization runs inside a job.
- Separated project creation from background catalogue loading. Ctrl+N can create while the
  catalogue loads; duplicate submissions and accidental closure during creation are guarded.

## Why the architecture changed

The existing project aggregate already owns the brief, script, scenes, material, context variants,
timeline anchor and metadata. The old shell hid that model inside one wizard and presented
technical catalogues at the same navigation level. A new read-only application projection and
shared presentation context expose the existing model without creating another database or
moving business rules into widgets.

View contributions gained optional navigation metadata. The shell still does not name or import
feature modules. Qt dispatch, scheduler, error boundary, logging, settings precedence and owner
contracts remain the integration seams. No dependencies, database migrations or asset caches
were added. Unrelated backend edits already present in the worktree were preserved.

## Navigation

| Area | Destinations |
|---|---|
| Workspace | Home, Projects, Project workspace |
| Create | Media Library, Thumbnail, Sound Library |
| Finish | Review & delivery |
| Tools | Settings; advanced Resolve connection, learned style, processing reference, example workspaces |

The production workflow remains the actual five-step path: brief, risk decisions, story/scenes,
material/recording preparation and final production package. Story context trials still call the
existing editing pipeline. The processing reference is clearly identified as reference material.

## Reused functionality and automation

ProductionWorkflow performs project writes, generation, risk decisions, planning, ingestion,
context trials and export gates. MediaLibrary performs asset import/search and owns metadata,
results and provenance. ThumbnailStudio and ReviewWorkspace retain their existing owner calls.
UiJobRunner and UiDispatcher retain safe background execution and UI-thread delivery.

Overview guidance is derived from stored project data. Creation defaults to the general content
profile and current year. Project identity is reused across navigation; known recording anchors
can prefill creative/review tools. More associations require explicit stored evidence, not filename
guessing. No new approval is inferred, and no cached processing result is recalculated by a view.

## Verification

The original desktop baseline passed 69 presentation tests before source edits. New tests cover
project persistence, truthful readiness, stale/missing artifacts, lazy service resolution,
title validation, dialog lifetime, the create/continue journey, draft-safe project switching,
media queries and pagination, metadata, errors/retry, stale async callbacks, navigation and real
job progress messages. The existing project and workspace suites remain part of regression runs.

Architecture analysis now caches immutable import summaries by exact source content. Every scan
still enumerates and reads files; changed content is reparsed. Four tests prove that same-size
edits, additions, deletions, mapping mutation and new syntax errors remain visible. This removes
repeated AST parsing from hundreds of checks without weakening their rules.

Completed verification:

| Check | Result |
|---|---|
| Full architecture suite, including cache-invalidation tests | 374 passed |
| Broad architecture/presentation/project regression checkpoint | 630 passed |
| Final editor, creation-race, picker, job and desktop checks | 32 passed |
| Final full presentation, control-center, production-project, workspace and general dependency-rule run | 315 passed |
| Strict mypy over changed UI, supporting code and tests | 86 files passed |
| Ruff lint and format checks | Passed; 86 files already formatted |
| Isolated real SQLite desktop preview | All 12 routes visited; 15 light/dark/compact captures generated |

The final run includes the original 60-second subprocess launch deadline. Startup failures now
print their real message instead of waiting on a headless modal dialog, and deadline failures
include a worker/import stack dump. These diagnostics do not turn a failed startup into success.
Unit tests use existing fake ports and codec round trips; the preview uses real SQLite and
production use cases in a temporary home.

The preview script launches the real application in a temporary home and captures real widgets
in light/dark themes. It visits all desktop routes without touching production data or invoking
external rendering. See `screenshots/` and `DESIGN_SYSTEM.md` for the visual verification scope.

## Remaining limitations and continuation

This is an implemented redesign of the existing desktop experience, not a claim that every one
of the 40 backend modules has a dedicated new screen. The capability inventory remains the
authority for the broader backlog:

1. Dedicated production execution, managed Shorts outputs and final render/delivery execution
   still need integrated desktop workflows over the existing backend contracts. The current
   context trial, package exporter and export authorization retain their narrower meanings.
2. Native camera, microphone and screen capture are not implemented in the discovered product.
   The material workflow provides real recording requirements and guides for external tools.
3. General settings-file editing and persistent UI theme preferences were not added. Appearance
   is explicitly session-scoped; validated startup settings keep their existing precedence.
4. Some model, generation and rendering adapters are unavailable or require external tools.
   No UI redesign can certify those integrations without the actual installations and media.
5. Empty risk scans have no persisted completion marker. The checklist therefore does not claim
   that an empty risk list proves completed human review.
6. Several original feature pages retain mixed English/German product copy. A deliberate UI
   localization pass and decomposition of the large original wizard remain useful follow-up work.
7. Native accessibility tools, multiple displays/high-DPI environments and real Resolve/render
   operations need manual validation. Offscreen smoke tests are not substitutes for those checks.

Transient tests during concurrent source edits observed stale imports and intermittent cold-start
timeouts. Fresh verification runs are authoritative. An instrumented cold launch completed
correctly; its slowdown occurred in existing module/native-library imports. The final serial
regression passed the original launch deadline. Cold-start behavior under heavy concurrent load
still merits a separate performance audit. No test deadline was increased.

`IMPLEMENTATION_PLAN.md` records completed work and the remaining product slices for continuation.
