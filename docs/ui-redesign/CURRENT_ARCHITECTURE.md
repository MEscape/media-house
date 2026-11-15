# Current architecture

Discovery date: 2026-11-13. This describes the source before UI implementation. See
`PRODUCT_CAPABILITIES.md` for the module inventory and `CURRENT_UX_AUDIT.md` for usability findings.

## Runtime and entry points

`pyproject.toml` defines Python >=3.13, uv, PySide6-Essentials, pydantic, SQLite, pytest-qt,
ruff and strict mypy. The console entry is `media_house.bootstrap.cli:main`;
`python -m media_house` also launches it. `--check` exercises headless startup, `--version`
prints the version, and `--home PATH` isolates application data. Do not test against the user's
production data. The development command is `uv run media-house`.

`bootstrap/application.py:Application.start` loads validated settings, configures logging,
validates directories, composes infrastructure and registers modules. `bootstrap/modules.py`
installs 40 feature modules and the composition-only variant runner. Services resolve lazily.
`bootstrap/desktop.py:DesktopSession` registers the UI dispatcher, job runner and status reporter,
creates the theme, collects contributions, creates MainWindow and installs the Qt error boundary.
Shutdown is idempotent; the shutdown stack closes the scheduler and logging.

## Boundaries to preserve

This is a modular monolith with hexagonal boundaries. Domain code is pure Python; application
code orchestrates ports; infrastructure owns I/O; presentation uses application contracts and Qt.
Cross-module access must pass through `application/contracts.py`. Composition roots alone can
wire adapters. Shell code cannot name feature modules. Architecture tests inspect imports and
cycles. No web UI, parallel asset store, database migration or processing rewrite is necessary
for the redesign.

## Existing presentation architecture

`presentation/extension/registry.py` contains immutable action, view and dock descriptors.
Modules contribute via UiContributor. MainWindow renders descriptors; ViewNavigator lazily
constructs pages. Before redesign the central widget is a QStackedWidget and navigation is an
undifferentiated QListWidget in a movable QDockWidget. Menus create QActions from contributions.
WindowStateStore saves geometry and dock layout to the application config directory.

The installed desktop contributes nine pages: Pipeline Overview, DaVinci Resolve, Brief to Cut,
Style Review, Sound Library, Review, Thumbnail Studio, Workspaces and Media Library. Optional
contributor factories explain why isolated contributor tests have fewer pages. Workspaces is an
example record registry, not the production project catalogue or a folder manager. Pipeline Overview is a static diagnostic
catalogue, not a live production monitor.

The real project editor is `modules/control_center/presentation/views/brief_to_cut_view.py`.
It contains five steps (brief, risks, story, material, final), plus story sub-tabs and a persistent
brainstorm panel. BriefToCutViewModel delegates all writes to ProductionWorkflow. Other control
center pages have their own viewmodels and application facades. Media Library has a list model,
viewmodel and a minimal import/list view. Thumbnail Studio includes real generated previews;
the review workspace reads stored review sessions and authorizes exports.

`presentation/styling/theme.py` and `resources/styles/base.qss` already provide centralized
light/dark/system styling. Role and status properties are the existing semantic styling seam.
Control-center helper widgets live in `modules/control_center/presentation/widgets.py`.

## Data ownership and project context

ProductionWorkflow is the public project service. Its implementation composes project, brief,
risk, story, facts, material, context, metadata and export use cases. ProjectSettings and Project
are currently re-exported through that contract. A project holds canonical script text, script
versions, brief facts, concepts, risks and decisions, asset requirements, a material manifest,
evaluation variants, metadata, timeline anchor, generation provenance and dirty artifacts.

`production_project/application/projects.py:ProjectCatalog` uses optimistic revision checks and
retries stale writes. `infrastructure/sqlite_store.py` owns `production_project.db`. The project
catalogue is separate from the example workspace records and their SQLite repository. A project-centric UI is therefore
supported by a real persisted aggregate; inventing a second project model would be harmful.

MediaLibrary remains the owner of media blobs, derived assets, groups, tags, technical metadata
and derived analysis documents. Its SQLite repositories sit behind ports. Production evidence
reads MediaLibrary, InspectionCatalog, AudioCatalog and VideoCatalog; it does not re-run analysis.
The material manifest records original paths, classifications, scene/slot assignments and flags.
Project folders use links/copies and generated documents; originals remain unchanged.

ReviewOrchestrator owns versioned review sessions, approvals, section locks, checkpoints and
audit in `review.db`. RenderManager and ResolveExport own their job/delivery records. A project
can identify its built timeline through `timeline_anchor`, but the old UI does not propagate this
context to global Review and Thumbnail pickers. Unassociated library assets cannot be reliably
assigned to a project merely from their names.

## Important execution paths

1. Create/open project: BriefToCutView intent -> BriefToCutViewModel job -> ProductionWorkflow
   -> ProjectCatalog -> ProjectStore. Returned project signals repopulate the view.
2. Brief/story: read document -> extract structured brief -> review risks -> brainstorm/select
   concept -> generate/edit script -> lint, fill facts/slots, approve gates. Generated artifacts
   carry provenance and edits mark dependent artifacts dirty. Model use respects existing policy.
3. Material: plan requirements -> ingest folder -> read existing evidence -> reconcile scene
   coverage and flags -> recording guide. This guides external recording; no native camera,
   microphone or screen capture implementation was found in the desktop.
4. Production: context variant -> `bootstrap/variant_runner.py` -> MediaPipeline's real dependency
   graph -> inspect/analyze -> editorial plans -> creative plans -> compiled specification ->
   built timeline -> optional Resolve execution/audio mix/delivery, subject to configured tasks.
   See the capability inventory for prerequisites and unavailable adapters.
5. Final project package: build metadata -> attach stored timeline facts -> check compliance gate
   -> export documents, script, context and related project material. This is not a rendered video.
6. Review: select anchor -> stored review session -> inspect reports/feedback/locks/proposals ->
   readiness -> explicit export authorization. Current authorization does not itself render.
7. Thumbnail: choose source/video and images -> construct validated thumbnail brief -> designer
   -> MediaLibrary derived variants -> preview -> exporter. Reuse existing cached outputs.

## Threads, failures and state

ThreadPoolJobScheduler is Qt-free. UiJobRunner.submit enforces the UI thread; work receives a
JobContext with cooperative cancellation and real progress. UiDispatcher marshals callbacks
onto the UI thread. Signals carry job lifecycle to the single shared Background Jobs dock.
Do not perform project queries, probing, rendering or file imports inside widget constructors.

Expected failures are Result/Err values with user messages. Unexpected failures go through
ErrorHandler, structured logs and QtErrorPresenter. Details remain available in the error dialog.
StatusReporter emits transient messages. Existing jobs support cancellation, not guaranteed
immediate interruption. Do not fabricate completion percentages when only activity is known.

## Settings and integration constraints

Settings are immutable pydantic models, layered from defaults, TOML, environment and CLI.
Secrets come from `MEDIA_HOUSE_SECRET_*`. The existing UI can change theme in memory; it does
not provide a settings-file editor. Any preferences UI must distinguish session appearance from
configuration that requires restart. Do not expose secrets in a settings summary.

DaVinci scripting depends on the actual installation, running application, edition and supported
API operations. Connection checks are non-mutating and run as jobs. Model and HyperFrames
availability are machine-specific. Explicit unavailable adapters must stay honest; a redesigned
button cannot turn an unavailable image generator or inpainter into a working feature.

## Baseline and verification

Run `uv run pytest tests/architecture tests/presentation -q` before and after structural changes.
Add focused workflow tests using existing in-memory ports and ImmediateJobScheduler, plus
real SQLite round trips in isolated temporary homes. Run ruff and strict mypy on changed code.
Offscreen Qt smoke tests prove signal/action wiring; screenshots prove layout only. Real Resolve,
capture hardware, licensed model availability and final media quality require separate evidence.

The worktree contained extensive unrelated backend and test edits before this task. Preserve
those edits and report pre-existing failures separately from redesign regressions.
