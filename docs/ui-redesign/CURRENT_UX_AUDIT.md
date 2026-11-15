# Current UX audit

Audit date: 2026-11-13. This document records the desktop implementation before the redesign. Findings come from source inspection, including signal connections and view-model calls. They are not claims of visual or real-device testing. Later redesign work should record its completion separately rather than rewriting this baseline as if the original problems never existed.

## Product reality

The current desktop exposes nine feature pages when both optional production contributors are configured. Most processing modules have application contracts and pipeline executors but do not own screens. The desktop is substantially smaller than the processing backend.

The actual central production object is `production_project.Project`, exposed by `ProductionWorkflow`. The separate `workspace` feature creates named example records and checks their consistency. It does not manage folders. A workspace is not a production project. Renaming workspace records to projects would misrepresent the data model.

The strongest existing production experience is Brief to Cut. It already supports a meaningful sequence: brief extraction, risk review, concept and script development, material planning and ingestion, context trials, metadata, compliance checks, and package export. Preserve this integration rather than substituting disconnected decorative screens.

## Entry points and preservation inventory

Paths in this table are relative to `src/media_house/`.

| Entry point | Real actions and data | Important distinction and migration boundary |
| --- | --- | --- |
| Workspace, `modules/workspace/presentation/contributor.py::contribute` | Create named example workspace records; refresh list; run cancellable consistency verification. `WorkspaceView` forwards to `WorkspaceViewModel`. | These are example records, not managed folders or production projects. Preserve verification and its real progress. |
| Media Library, `modules/media_library/presentation/contributor.py::contribute` | Import one local file; list media; menu refresh. `MediaLibraryView._on_import_clicked` delegates import to its view model. | The library list shows display names and a tooltip containing role and added time. It does not currently expose the backend's groups, derived documents, relations, metadata editing, or thumbnails. |
| Pipeline Overview, `modules/control_center/presentation/contributor.py::contribute` | Browse layers, module status, limitations, dependencies, and validation notes. `PipelineView` renders `PipelineViewModel.layers`. | This is a static capability catalogue, not a run dashboard, scheduler, progress monitor, or pipeline launch action. The catalogue explicitly records synthetic validation and unverified Resolve behavior. |
| DaVinci Resolve | Test connection; inspect installation, current project, version, edition, and capability states. `ResolveView.test_button` calls `ResolveViewModel.test_connection`. The Control Center menu duplicates that test. | Testing changes no Resolve project. The page cannot build, synchronize, render, or export a timeline. Keep the connection and capability truthfulness. |
| Brief to Cut, optional contributor | Create/open production project; five workflow steps; sub-tabs and persistent rewrite panel. `BriefToCutView` delegates to `BriefToCutViewModel`, then `ProductionWorkflow`. | The only production-project selector currently lives here. Other feature pages do not consume its selected project. |
| Dein Stil, optional contributor | Review learned rules; approve, reject, lock/unlock, delete, reload. `StyleReviewView` uses `StyleReviewViewModel`. | These actions operate on real style-memory rules. Delete currently has no confirmation or undo in the view. |
| Sound Library | Search and filter existing sounds; inspect clearance and attribution; import a JSON manifest. `SoundLibraryView` and `SoundLibraryViewModel` use `SoundLibraryService`. | No audio playback control exists. Commercial clearance affects planner eligibility and must stay visible. |
| Review | Select recording anchor and stored review session; inspect readiness, sections, proposals, approvals, history; add feedback; lock/unlock sections; decide proposals; authorize export. `ReviewView` delegates to `ReviewViewModel` and `ReviewWorkspace`. | `ReviewWorkspace.authorize_export` records authorization only. It does not render or write a final video. |
| Thumbnail | Choose source recording, headlines, reaction picture, products, logo, device treatment, badge, plate; import images; suggest reaction frames; design variations; preview full/feed sizes; export selected asset. `ThumbnailView` uses `ThumbnailViewModel` and `ThumbnailStudio`. | This is a working visual workflow. Preserve generated-asset identity, validation issues, explicit export selection, and preview behavior. |
| Core menus | Quit, About, light/dark/system theme. `presentation/core_ui.py::CoreUiContributor.contribute`. | Theme changes apply in memory through `ThemeManager`; there is no general settings form here. |
| Background Jobs dock | Show submitted/started/completed job states; cancel selected active job through `UiJobRunner.cancel`. | This is the shared real job monitor. Cancellation is cooperative; a cancel request is not proof that an external process has stopped. |

## Brief to Cut interaction inventory

`modules/control_center/presentation/views/brief_to_cut_view.py` builds a five-step `QStackedWidget` in its constructor. Its current controls are real integrations, not placeholders:

1. `_header`: project selector; new title, client, format, current year, sponsorship checkbox; create action.
2. `_brief_page`: briefing text, document picker and document drop support, ideas text, optional model enrichment, extraction, extracted model tree, briefing-document export.
3. `_risk_page`: risk scan, select a finding, replace or consciously retain, optionally remember a client decision. Retention prompts for a reason.
4. `_story_page`: concept brainstorming and choice; script generation; Script tab with editor, saved versions, restore, explicit save, live lint and estimated length; Facts and Technology tab with editable slots; scene-plan table; asset-recommendations table; Context tab.
5. `_dock`: scene selection, rewrite instruction, quick prompts, proposal request, before/after diff, apply/discard. It currently occupies a persistent side panel beside every step.
6. `_context_tab`: create minimal/normal/rich context, edit and save variants, choose input files for a pipeline test run, show measured results, choose context winner.
7. `_material_page`: build material plan, choose/drop folder, inspect required slots and recording instructions, inspect imported classifications and flags, mark an open flag approved/blurred/replaced.
8. `_final_page`: enter tracking link, build metadata, attach built timeline, check compliance gate, export production package to chosen directory.

`_go` changes step only; Next does not perform extraction or any other backend action and does not validate readiness. Users can browse all steps even with no project. Backend errors then explain missing prerequisites. `_set_busy` disables operation buttons but leaves step navigation available. Operations run asynchronously and use an honest indeterminate activity bar.

## Highest-impact findings

### 1. Navigation communicates implementation structure rather than work

Evidence: `presentation/application_window/navigation.py::ViewNavigator` appends every contributed title to a flat `QListWidget`; it selects the first contribution on startup. `MainWindow` gives that list a detachable dock. The list has no groups, search, meaningful hierarchy, project identity, or next-action overview. Menu ordering is stable, but contributor registration order determines page ordering.

Impact: a person sees Workspace, a media list, and technical catalogue/status pages at the same level as their main creative workflow. Pipeline Overview invites an expectation of production control that the static screen cannot satisfy.

Recommendation: retain contribution IDs and lazy page factories while adding goal-based navigation metadata. Put active production projects first, media together, review and delivery together, and technical reference material in a secondary tools area. Keep the example workspace registry distinct from production project management.

### 2. Project context is local and repeatedly reconstructed

Evidence: `BriefToCutViewModel._project_id` stores the selected production project. `ReviewView` independently selects a library anchor and review session. `ThumbnailView` independently selects a video from a global catalogue. None of those selections is automatically linked in the existing shell.

Impact: users repeatedly identify the same work and can operate on an unrelated recording without noticing. There is no persistent shell identity for the production project.

Recommendation: derive shared presentation context from the selected production project and its stored timeline anchor. Use explicit contract-backed mappings. Offer selection overrides for standalone review and thumbnails. Never assume a library asset belongs to a project because its name looks similar.

### 3. The main production page shows too many concerns at once

Evidence: `BriefToCutView.__init__`, `_header`, `_story_page`, `_dock`, and `_context_tab` combine project creation, project selection, five workflow steps, six story sub-tabs, three context variants, and a permanent rewrite panel. `_dock` reserves at least 280 pixels on every step, including briefing, material import, and final delivery.

Impact: the editor loses useful width and unrelated rewrite controls compete with the current task. New-project fields remain visible while continuing an existing project. At smaller desktop sizes, these competing rows reduce usable content space.

Recommendation: keep project selection and current identity visible; disclose new-project creation in a dedicated form. Show rewriting in script context, with a reversible toggle. Move context evaluation into clearly identified advanced production controls. Retain every existing operation and draft-preservation guard.

### 4. Workflow steps lack a reliable next-action cue

Evidence: `_go` updates selected step and Back/Next bounds. It does not inspect project readiness. `_show_project` displays counts and dirty artifacts, but no prioritized next step. `_final_page` presents metadata, timeline import, validation, and export as equally weighted operations.

Impact: users must know prerequisites and discover missing work by provoking errors. A completed script, missing material, stale metadata, and blocked export are not organized into one actionable view.

Recommendation: add a read-only application-level overview projection from existing project facts and gate reports. It should describe the first unmet prerequisite and link directly to its current workflow. Distinguish draft/stale/ready states. Do not fabricate completion percentages or automatically approve human review gates.

### 5. Production, review authorization, package export, and rendering are separate concepts

Evidence: `ReviewWorkspace` states that authorization exports nothing. `BriefToCutView._export` calls `ProductionWorkflow.export_package`; the final-step implementation packages production artifacts. `bootstrap/variant_runner.py` runs pipeline trials without rendering. `PipelineView` only displays catalogue data.

Impact: a redesign that labels any of these existing actions “Render video” would promise behavior it does not perform. There is no general desktop pipeline-run or render-queue screen in the current contributor inventory.

Recommendation: use precise action labels: “Export production package,” “Authorize final export,” and “Run production.” Implement actual production/render controls through existing contracts if added. Show unavailable dependencies and preflight results before any consequential execution.

### 6. Media discovery is weaker than the backend

Evidence: `MediaLibraryView` contains import, error label, and a list. `MediaAssetListModel.data` only returns display name and a role/date tooltip. No search, kind filter, selection inspector, preview, empty-state explanation, project/scene usage, or derived-output browsing exists on this page.

Impact: after ingestion, assets are hard to identify and relationships to a scene or derived product are hidden. Asset information is richer on the specialized thumbnail page than in the global library.

Recommendation: begin with searchable asset names, kind filters, a selected-asset metadata panel, and a real empty-state import action. Fetch preview data through the library service in background jobs. Show project/scene links only where associations exist in stored data.

### 7. Visual consistency exists structurally but not completely

Evidence: `presentation/styling/theme.py` already centralizes light/dark semantic colors. `control_center/presentation/widgets.py` provides shared labels, headers, status chips, tables, and fill helpers. Conversely, `presentation/resources/styles/base.qss` hardcodes purple colors only for `QWidget#briefToCut`; shared primary buttons elsewhere use theme accent. Workspace and Media Library do not use the same page-header structure as Control Center. Table rows default to 24 pixels.

Impact: the main wizard feels like a different product; page hierarchy and density vary. Alert labels use the accent token instead of the existing danger token. Border-heavy panels, trees, tabs, tables, and inputs give equal visual emphasis to most surfaces.

Recommendation: extend the existing native design system rather than introducing another styling dependency. Define shared typography, spacing, semantic feedback, surface hierarchy, focus states, and button roles. Remove feature-specific accent overrides through one coherent theme. Keep status text alongside color.

### 8. Global shortcuts conflict

Evidence: `workspace/presentation/contributor.py` and `media_library/presentation/contributor.py` both contribute `F5`. `presentation/application_window/menus.py::build_menus` assigns each shortcut to a window-owned `QAction` without page-context routing.

Impact: both refresh actions share the default shortcut context, creating ambiguity. A shortcut can also target an unrelated feature page.

Recommendation: route refresh to the active page, or constrain shortcut contexts explicitly. Preserve action IDs and menu access. Add a regression test with both contributors present, not only each contributor in isolation.

### 9. Feedback lacks a unified model

Evidence: Brief to Cut shows expected errors in its muted `_banner`; Sound Library, Review, Resolve, and Thumbnail use alert labels. Workspace and Media Library have error labels but no initial loading or empty-state explanation. Successful operations usually use transient `StatusReporter` messages. `JobListModel._on_progress` displays numeric counts while discarding `JobProgress.message`.

Impact: outcomes can disappear quickly or appear in different places. An empty list can mean no data, loading, or failure. A long task's useful operation message is absent from the shared job list even though the producer supplied it.

Recommendation: use consistent inline feedback and per-page empty/loading/failure states. Keep actionable failure text until a retry succeeds. Show supplied job messages and true counts. Indeterminate activity is correct when no measurable total exists.

### 10. Destructive and expert actions need stronger context

Evidence: `StyleReviewView._delete` directly calls view-model deletion with no confirmation or undo. All style action buttons remain visible even without selected rule. Material flag actions inspect the first open flag of the selected entry and otherwise silently return. Review correctly disables unsupported actions and asks confirmation before recording export authorization.

Impact: style rules can be removed accidentally; controls sometimes appear available but do nothing. A user may not know which open flag is being resolved when an asset has several flags.

Recommendation: put advanced rule actions in selection context, confirm irreversible deletion, and preserve effortless reversible actions. Name the selected material flag and resolution. Retain review's version/config-specific authorization boundary.

## Existing strengths to preserve

- `UiJobRunner.submit` requires the UI thread; worker callbacks return through `UiDispatcher`. UI refreshes are not intended to run media processing on the Qt thread.
- `UiJobRunner._finish` always invokes `on_finished` in `finally`, restoring busy state after success, failure, or cancellation.
- All contributed pages are instantiated lazily and retained by stable ID. Revisiting navigation does not rebuild editing widgets.
- Brief to Cut guards unsaved script and other drafts before project changes, regeneration, pipeline trials, and package export. `_show_project` preserves local edits when unrelated results arrive.
- Script lint is debounced by a 500 ms single-shot timer; view-model serial and project checks suppress stale report results.
- Model enrichment is an explicit opt-in. A redesign must not silently send briefing material to a provider.
- Directory drops intentionally reject single files rather than importing a whole parent directory.
- Review contains human decisions, locks, version-aware authorization, and a readiness confirmation. Raw internal hashes can move into details, but identity checks must remain intact.
- Thumbnail design stores real variants and exposes rendering issues; export depends on a valid asset ID.
- Sound clearance, attribution, and planner eligibility are already explicit. A media-card redesign must preserve those distinctions.
- `show_error_dialog` uses a non-blocking `QMessageBox.open`, a user message, reference ID, and optional technical details.
- Window geometry and dock state persist through `WindowStateStore`. The theme already supports light, dark, and system selection.
- Existing presentation tests cover real workflow orchestration with fakes, worker delivery, cancellation, draft handling, thumbnail export, and review authorization. Preserve behavior even when structural widget assertions need updating.

## Capability gaps versus interface gaps

| Area | Finding | Classification |
| --- | --- | --- |
| Recording | Production requirements include recording instructions and `ProductionWorkflow.recording_guide`. No camera, microphone, or screen-capture widget/service entry point was found in the desktop paths inspected. Imported recordings are heavily supported. | Recording preparation is implemented; a native capture experience is missing functionality, not merely a hidden button. |
| Shorts | The pipeline's public API exposes output settings and short-iteration helpers; the contributor inventory contains no dedicated Shorts screen. | Existing processing capabilities are backend entry points. A dedicated desktop workflow requires real wiring, not a placeholder. |
| Rendering and Resolve transfer | Processing/render contracts exist elsewhere; current Resolve UI only inspects and current Review UI only authorizes. | Primarily missing desktop integration, subject to real adapter capability and runtime availability. |
| Facts and approvals | `ProductionWorkflow.set_fact`, `verify_fact`, `approve`, `set_block`, and `override` exist. The current wizard only exposes slot editing and risk/material decisions. | Existing application operations lack obvious UI entry points. Do not imply a fact was verified just because displayed. |
| Audit and guide documents | `ProductionWorkflow.audit`, `brief_documents`, and `recording_guide` are callable. The wizard exports brief documents and packages but does not expose all those query results independently. | Discoverability and projection gaps. |
| Media metadata, groups, derived output and relations | The current Media Library view exposes only import/list. | Missing presentation over existing storage capabilities; reuse Media Library rather than creating a new asset store. |
| Settings | Theme is available in View menu. Provider paths, processing defaults, and other configuration are loaded by bootstrap; no general settings screen is contributed. | Configuration presentation gap. Never display secret values by default. |
| Pipeline status | Static catalogue reflects documented capabilities and validation, not current tasks. The shared jobs dock monitors submitted jobs. | Information architecture problem plus missing task-level production view. |

## Safe automation opportunities

1. Reuse selected project's stored title, client, year, sponsorship, tracking link, context winner, timeline anchor, and manifest when preparing actions. Keep trustworthy overrides.
2. Derive a next-action overview from actual brief/script/material/context/metadata state and stale artifact flags. Display unmet prerequisites rather than generating synthetic progress.
3. Suggest selected project recordings for review and thumbnail selection using exact stored IDs. Do not silently select a different project's asset.
4. Reuse generated material requirements and existing ingestion classifications. Offer explicit review for ambiguous or flagged associations.
5. Use existing library metadata and derived previews. Do not re-probe media when stored inspection data already exists.
6. Reuse recommended context after the existing evaluation rules select it. Preserve explicit model enrichment, human approval, and export authorization.
7. Offer “prepare for export” as an application workflow only when it can safely compose existing metadata/readiness operations. It must stop at unresolved compliance and authorization decisions.
8. Filter and search already-loaded sound and media rows locally; schedule actual I/O and image preparation as jobs.

## Implementation and regression risks

The redesign should preserve public contracts, repository ports, contributor IDs, worker dispatch, original-file safety, and existing cache semantics. Presentation must not import other modules' internals. Shared UI components belong in the root presentation package; feature screens must consume application DTOs/contracts.

Project data currently includes rich domain-shaped objects exposed through the contract, and the existing wizard contains many `Any` annotations. Avoid propagating that coupling into new shared widgets. Introduce application projections where needed rather than moving business decisions into UI code.

Tests such as `tests/presentation/test_shell.py` assert that the central widget is the stack and identify navigation through the first `QListWidget`. Those structural assertions will need deliberate revision if the shell changes. Keep equivalent assertions for lazy creation, callback invocation, status delivery, and persistence. `tests/presentation/test_brief_to_cut_ui.py` covers script, material, context, and unsaved drafts; those behaviors matter more than retaining a particular arrangement.

Recommended first acceptance path: create/open production project, extract real fixture brief, resolve a risk, choose a concept, generate/edit/save a script, inspect scene requirements, ingest fixture material, run a context trial through the existing port, check readiness, and export the existing production package. Independently exercise media import, workspace verification/cancellation, thumbnail design/export, sound manifest import, style decisions, review authorization, and unavailable Resolve status.

This audit does not certify live Resolve transfer/rendering, real hardware capture, or full AI/model execution. Their status must be verified by targeted integration tests and documented honestly.
