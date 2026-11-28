# UI/UX refinement audit

## Stress and navigation audit — 2026-11-21

This pass started with 96 fresh native captures in `docs/ui-refinement/edge-before`.
It then exercised persisted project titles exceeding 300 characters, unbroken names, a real
101-image catalogue, delayed project overviews, cancellation, and keyboard route changes.
The stress harness respects the Media Library's 255-character display-name limit; it uses
247-character asset names. Temporary SQLite/vault homes preserve production data.

| ID | Severity | Component | Problem / user impact | Root cause | Implemented solution | Relevant files | Type |
|---|---|---|---|---|---|---|---|
| E01 | P1 | Home / Projects | Refresh leaves an old production step actionable | Cached overview remains valid during catalogue loading | Invalidate overview and obsolete requests immediately | `control_center/presentation/viewmodels/project_workspace_viewmodel.py` | Behavioral |
| E02 | P1 | Project activation | Enter/double-click during loading does nothing; activated item can differ from current selection | Activation ignores the item and requires an already loaded overview | Queue the actual activated identity; open once its matching fresh overview arrives | same; `views/project_workspace_view.py` | Behavioral |
| E03 | P1 | Project activation | A delayed activation can steal navigation back from another page | Deferred intent survives hiding its page | Clear pending activation on hide, selection change, error and cancellation | project workspace view | Behavioral |
| E04 | P1 | Project identities | Long title/client creates 3156px horizontal overflow and clips list text | Unbounded labels; fixed row height with wrapping | Width-aware overview/sidebar elision; independently elide both list lines; full tooltips and accessible identity | project workspace view; `presentation/application_window/navigation.py` | Structural / visual |
| E05 | P2 | New project | Optional fields remain editable while captured creation values are processing | Only title and buttons freeze | Freeze every submitted field; preserve values and existing dismissal guard | project workspace view | Behavioral |
| E06 | P1 | Project recovery | Cancelled catalogue/overview/create work gives no local recovery guidance | Missing cancellation callbacks | Report cancellation with the appropriate retry instruction; reject obsolete cancellation responses | project workspace viewmodel | Behavioral |
| E07 | P1 | Background Jobs | A rejected `Result` is labelled succeeded | Scheduler completion is mistaken for application success | Project `Err` as failed in the job model; retain original scheduler/callback contracts | `presentation/models/job_list_model.py` | Behavioral |
| E08 | P1 | Background Jobs | Failure reason disappears after leaving the feature page | Job row stores state without safe error information | Retain safe user message; bounded row copy and full tooltip; generic fallback for unknown objects | same | Behavioral |
| E09 | P1 | Background Jobs | Panel keeps showing the first old task while new work fails | Selection only initializes once | Follow newly appended work when already following the latest; preserve deliberate older selection | `presentation/components/jobs_panel.py` | Behavioral |
| E10 | P2 | Page search | Enter moves focus to an unnamed stacked widget | Focus targets the container rather than usable content | Restore destination's last usable focus or first native tab stop; fall back to named navigation | navigation | Behavioral / accessibility |
| E11 | P2 | Media Library | Refresh loses selected asset even when it still exists | Model reset invalidates indices | Restore by asset identity after reset; clear details if the asset leaves results | `media_library/presentation/views/media_library_view.py` | Behavioral |
| E12 | P1 | Media Library | Long asset names require horizontal scrolling and clip in metadata | List allocates natural text width; QLabel cannot break unbroken identifiers | Native list elision with full tooltip; selectable, plain, wrapping text documents sized inside one outer details scroll region | media library view; `models/media_asset_list_model.py` | Structural / accessibility |

E01–E12 are implemented. Stress captures cover both themes at 1000×680, 1280×720,
1440×900, 1920×1080 and 2560×1440. Regression coverage includes reordered media, filtered-out
selection, delayed actual-item activation, leaving the page during activation, cancellation,
safe job reasons and keyboard focus restoration. Validation results are recorded in the final summary.

## Deeper interaction audit — 2026-11-20

This pass investigated real state transitions, asynchronous failures, imports and unsaved work.
The starting native capture is `docs/ui-refinement/deep-before`; current evidence is in
`deep-after`. Delayed callbacks and expected, unexpected and cancelled jobs exercise recovery
paths that clean screenshots alone cannot establish. Every issue below was reproduced before
its responsible layer was changed. Existing unrelated backend work is preserved.

| ID | Severity | Component | Reproduced problem / impact | Root cause | Implemented solution | Main files | Type |
|---|---|---|---|---|---|---|---|
| D01 | P1 | Story / Script | A saved brief cannot lead into manual script writing | Empty Script tab hidden | Keep manual editor available after brief save, with a concrete input example | `brief_to_cut_view.py` | Behavioral |
| D02 | P1 | Brief import | Import replaces an unsaved idea and clears undo | Direct `setPlainText` replacement | One undoable document edit; preserve creative direction and explain Ctrl+Z | same | Behavioral |
| D03 | P1 | Facts / Technology | Typing during processing silently loses field edits | Busy operation rejects save but table remains editable | Disable inline editing during jobs | same | Behavioral |
| D04 | P1 | Material import | Dropping a folder bypasses disabled import prerequisites | Picker and drop use different handlers | Shared draft/readiness guard and disabled invalid drop target | same | Behavioral |
| D05 | P1 | Script feedback | Older lint can replace the report for the saved script | Saved updates do not invalidate delayed responses | Invalidate by serial/project; queue report for the current preserved editor text | `brief_to_cut_viewmodel.py`; view | Behavioral |
| D06 | P1 | Thumbnail recovery | Failed render/undo destroys redo history; failed new idea changes output provenance | History and title/video committed before success | Commit history and source context only after success; serialize design jobs; clear obsolete rounds on successful new generation | `studio_viewmodel.py` | Behavioral |
| D07 | P1 | Canvas | Debounced gestures submit after another job starts; selection changes geometry during dragging | Timer survives disabling; action rows appear during gestures | Stop stale timers; guard disabled gestures; keep adjustment tools in an explicit disclosure | `layer_canvas.py`; `studio_view.py` | Behavioral / structural |
| D08 | P1 | Reaction approval | Approved face remains unavailable to thumbnail creation | Row changes are not propagated to Create catalogue | Refresh shared catalogue after reaction updates | `contributor.py` | Behavioral |
| D09 | P1 | Reaction details | Busy/approval/refresh overwrite an unsaved name | Widgets repopulated on busy and row refresh | Retain per-reaction in-memory drafts; save only meaningful changes; guard close | `studio_view.py`; contributor | Behavioral |
| D10 | P1 | Reference styles | Selected B can apply cached A; new imported reference is not selected | Reading not tied to selection; import precedes catalogue refresh | Invalidate mismatched reading; select/read imported ID after refresh; enable Apply only for a valid reading | studio view / viewmodel | Behavioral |
| D11 | P1 | Presets | Failed save clears carefully entered preset name | Input cleared on submission | Clear only on matching successful acknowledgement | same | Behavioral |
| D12 | P1 | Asset Library | Partial import errors disappear; stale searches overwrite current results | Refresh clears mutation errors; callbacks lack request guards | Preserve failure details; guard generations, immutable submissions and duplicate writes; retain unconsumed ticks; report cancellation | `asset_vault_viewmodel.py` | Behavioral |
| D13 | P1 | Review feedback | Draft from session A appears in B and can be sent to the wrong review | Shared editor has no draft ownership | Scope text/section by session; acknowledge original submission even after navigation; preserve other drafts and guard close | review view / viewmodel; contributor | Behavioral |
| D14 | P1 | Thumbnail feedback | Error/progress and comparison are below the fold; completed gate failure sounds unfinished | Feedback lives inside scrolling content; ambiguous gate copy | Pin feedback and output actions; add Compare action; distinguish completed quality checks from needed changes | `studio_view.py` | Structural / visual |
| D15 | P1 | Fine-tune | New text entered during rendering is overwritten on completion | Detailed controls stay editable while inputs claim preservation | Freeze Fine-tune and review options during work | same | Behavioral |
| D16 | P2 | Compact processing feedback | Operation text clips its second line during the first busy frame | Competing spacer and label stretches allocate half the row | Give busy text the available row width and activate its layout after updates | `brief_to_cut_view.py` | Structural |

All D01–D16 fixes are implemented. Regression tests cover their failure mechanisms and native
geometry; the final summary records completed gates and practical limits. No claim is made that
an untested future backend, operating-system integration or arbitrary external failure is defect-free.

Final proof: 385 architecture and 515 regression tests passed. The full native matrix contains
420 captures; the 150% scaling matrix contains 96. Both final reports contain zero geometry
findings. New manual-writing captures assert their actual route before saving the image.
Earlier iterations caught an incorrect cached-project setup and an operation-label stretch
defect; both were corrected and the complete matrix was regenerated.

## Follow-up audit — 2026-11-19

Fresh running native UI: `docs/ui-refinement/round2-before`, 63 captures using isolated
SQLite homes. The previous clean report predates the new Thumbnail Studio and Asset Library.

| ID | Severity | Screen | Problem / impact | Root cause | Solution | Files | Type |
|---|---|---|---|---|---|---|---|
| U20 | P0 | Thumbnail Studio | Canvas, layer controls and inspector clip at 1000×680; labels compress even at 1440×900 | Two fixed 340px sidebars, 480px canvas minimum, eight actions in one row | Two-pane workspace, tabbed inspector, grouped actions | `control_center/presentation/views/studio_view.py` | Structural |
| U21 | P1 | Thumbnail empty state | Disabled refinement/review tools obscure where to start | Result controls visible before results exist | Explain creation sequence; reveal result tools when a design exists | same | Behavioral / visual |
| U22 | P1 | Thumbnail feedback | Operation starts without local name; long progress text clips | Progress initialized only by worker events and drawn inside bar | Immediate indeterminate bar and separate wrapped operation/error/cancel feedback | same; `viewmodels/studio_viewmodel.py` | Behavioral |
| U23 | P0 | Asset Library | Import and save-selected labels compress at minimum size | Crowded filter/action row and competing split panels | Separate rows; collection/recommendation tabs | `media_library/presentation/views/asset_vault_view.py` | Structural |
| U24 | P1 | Project workflow | Guidance disappears on idle projects; unexpected errors lack local recovery | Visibility excludes normal idle state; no local error/cancel callback | Visible concise stage guidance and contextual failure/cancel messages | `control_center/presentation/views/brief_to_cut_view.py`; `viewmodels/brief_to_cut_viewmodel.py` | Behavioral |
| U25 | P1 | Review & delivery | Fast navigation may show stale session; repeated writes remain possible | No async selection guards; busy disables only refresh | Reject stale responses and prevent duplicate mutations | `control_center/presentation/viewmodels/review_viewmodel.py`; `views/review_view.py` | Behavioral |
| U26 | P1 | Brief review | Editing optional direction requires going back through earlier steps; export crowds footer | No section-level edit controls | Direct section edits, clear busy/saved/draft feedback, separate export | `control_center/presentation/views/brief_planning.py` | Behavioral / structural |
| U27 | P2 | Reactions | Empty detail controls imply content exists; generation available without photos | Incomplete empty/busy state | Helpful import/filter states, selection-aware details and mutation controls | `control_center/presentation/views/studio_view.py` | Behavioral |
| U28 | P1 | Compact Brief review / Context | Review preview and context editor extend below their parent at 1000×680 | New review actions and persistent guidance increase vertical minimums | Combine secondary review actions, remove duplicate review copy, adapt context editor minimum | `brief_planning.py`; `brief_to_cut_view.py` | Structural |
| U29 | P2 | Live job control | Active-job count changes label faster than the status bar reallocates its width | Dynamic label retains previous allocation during first busy frame | Size activity control to current label immediately | `presentation/application_window/main_window.py` | Structural |
| U30 | P1 | Isolated desktop startup | Explicit application home cannot start without an OS profile | New vault adapter resolves `Path.home()` at module import | Defer default-home expansion until an unconfigured vault is requested; preserve normal location | `media_library/infrastructure/vault_store.py` | Architectural |
| U31 | P2 | Processing reference | Opportunity Engine dependency list differs from actual backend imports | Recent backend integrations were not reflected in the static reference | Declare the existing Content Intelligence and Motion Graphics contract dependencies | `control_center/application/catalogue.py` | Structural |

Retain existing project workflow, native shell and shared tokens. Workspaces is already
hidden; preserve its database and CLI compatibility. External engine quality is outside UI proof.

Date: 2026-11-13. Scope: the existing native Qt desktop and its real production workflow.

## Evidence and method

Launched `uv run python scripts/preview_studio.py` against a temporary application home.
Inspected actual QWidget captures of Home, Projects, project editor, Media Library,
Thumbnail, Review and Settings in light/dark themes and the compact Home capture.
These are running application captures, not mockups. The Qt offscreen platform avoids
touching production data; it does not certify physical-monitor scaling or OS dialogs.
Additional route, workflow, dialog and size captures use `scripts/audit_studio.py`.
Baseline evidence is in `docs/ui-refinement/before`; final evidence belongs in `after`.
The checkout already contains substantial redesign/backend changes; these are preserved.

## Issue register

The final disposition below records implementation and verification, including practical limits.
Paths below are relative to `src/media_house/` unless stated otherwise.

| ID | Priority | Screen | Problem and user impact | Root cause | Solution | Files | Kind |
|---|---|---|---|---|---|---|---|
| U01 | P0 | Project editor | Job completion enables unavailable actions; users can apply invalid operations | Blanket button enable loop ignores prerequisites | Render availability from saved workflow state after every job | modules/control_center/presentation/views/brief_to_cut_view.py; application workflow projection | Behavioral |
| U02 | P0 | Finalization | Tracking input and four long actions occupy one row; compact widths cannot accommodate them | Fixed horizontal composition | Separate field, primary check action and secondary actions | same view, `_final_page` | Structural |
| U03 | P1 | Brief Planning | Source and empty extracted tree each consume half the page; writing fields are cramped | Simultaneous input and output surfaces | Guided source, optional creative direction, review; preserve original text | same view, `_brief_page`; new focused brief component | Structural |
| U04 | P1 | Workflow | Next and all downstream controls appear before prerequisites exist | No shared UI state projection | Visible guidance, contextual primary actions and prerequisite explanations | modules/control_center/application; presentation viewmodel/view | Behavioral |
| U05 | P1 | Project editor | Five production stages and six Story tabs compete for attention | Equal prominence regardless of saved evidence | Keep orientation, progressively reveal context and explain locked stages | brief_to_cut_view.py | Structural |
| U06 | P1 | Navigation | Home, Projects, Project workspace and Example workspaces blur global/project concepts | Demonstration module exposed as product functionality | Remove demonstration UI registration; retain storage/contracts | modules/workspace/module.py; presentation navigation | Architectural |
| U07 | P1 | Drafts | Saving/reviewing a brief has no distinct completion view; generic warning on project change | Source and extraction mixed | Review saved source evidence; explicit return to edit; retain in-memory drafts | brief component; brief_to_cut_view.py | Behavioral |
| U08 | P1 | Thumbnail | Large blank preview and feed visible before any result; primary action available without headline/reaction | Result layout and controls ignore empty state | Meaningful preview prompt, hide absent result details, prerequisite-aware action | modules/control_center/presentation/views/thumbnail_view.py | Behavioral/visual |
| U09 | P1 | Compact layouts | List/detail and rewrite splits compete with primary editor; broad toolbars force width | Minimum hints and fixed orientation | Responsive split orientation, wrapped forms and action rows | project_workspace_view.py; brief_to_cut_view.py; thumbnail_view.py | Structural |
| U10 | P1 | Review | Empty state says select a session when no media/session exists | Empty message disconnected from catalogue | Explain import prerequisite and provide navigation | modules/control_center/presentation/views/review_view.py | Behavioral |
| U11 | P2 | Settings | Long full-width tool buttons float far from descriptions; excessive vertical spacing | Each description is separate row in card | Paired description/action rows with clear grouping | presentation/dialogs/preferences_view.py | Visual/structural |
| U12 | P2 | Project overview | Every downstream milestone has an equally available Open action | Milestone state lacks prerequisite availability | One next step; keep completed stages revisitable; explain future stages | application/project_workspace.py; project_workspace_view.py | Behavioral |
| U13 | P2 | Production naming | KI-Analyse implies AI is required despite deterministic risk analysis | Historical copy | Name the task Risk review; preserve existing German production copy consistently | modules/control_center/presentation/strings.py | Visual/behavioral |
| U14 | P2 | Components | Important source text can be treated as rich text; data rows resize to arbitrarily long content | QLabel AutoText and ResizeToContents | Plain text labels, word-wrapped details, bounded structured columns | presentation/components/studio.py; control_center/presentation/widgets.py | Behavioral/structural |
| U15 | P2 | Visual identity | Repeated blue cards and full-width buttons lack production focus | Same treatment for navigation, work, metadata | Editorial headings, restrained studio accent, quiet secondary controls, purposeful surfaces | presentation/resources/styles/base.qss; styling/theme.py | Visual |
| U16 | P2 | Keyboard | Stage changes do not identify/focus main task; shortcuts access hidden advanced pages | Focus and shortcut assignment are incidental | Explicit source focus, visible focus, shortcuts tied to normal destinations | brief component; navigation.py; base.qss | Behavioral |
| U17 | P3 | Feedback | Empty issue panels and stale status messages add visual noise | Containers remain visible without content | Hide empty secondary panels; show operation name with true indeterminate progress | thumbnail_view.py; brief_to_cut_view.py | Visual/behavioral |
| U18 | P1 | Style review | A long rule expands the first column beyond the window and hides status/metadata | Unbounded ResizeToContents for prose | Wrapped rule/status list; selected-rule metadata below; selection-aware actions | modules/control_center/presentation/views/style_review_view.py | Structural/behavioral |
| U19 | P1 | Sound Library | Search becomes too narrow among six controls | Single crowded filter row | Separate full search/action row from filter choices | modules/control_center/presentation/views/sound_library_view.py | Structural |

## Screen coverage and constraints

Home/Projects already use the canonical project catalogue and an evidence-based checklist.
Media Library already has search, paging, actionable empty state and persistent asset details.
Retain these strengths. Recording instructions, scenes, assets, editing trials and package export
are parts of the production editor, not independent top-level modules. Review authorizes delivery
through its existing workflow. Shorts and many processing engines currently have backend APIs
without desktop entry points. Do not present non-existent execution controls as complete.

Validation must distinguish a saved brief from approved claims, generated script from verified
facts, and a built timeline from delivery authorization. The existing gate remains authoritative.
Real model/Resolve/media operations require installed external capabilities and suitable files.

## Verification ledger

Final review: 2026-11-14. Baseline: 183 captures. Final matrix: 341 captures across both themes
and five window sizes. Additional software-DPI checks: 59 captures at device pixel ratio 1.5.
Close/recovery checks: eight captures, including both actual unsaved-changes dialogs. Every
current manifest records zero requested/actual size mismatches, compressed primary controls,
ordinary page horizontal scrollbars, clipped-label candidates, compressed-editor candidates,
and controls extending beyond their parent. Representative screens and dialogs were manually
inspected; the full geometry matrix was checked programmatically. Structured data views may
still scroll intentionally. This is not a claim of physical-display or screen-reader certification.

| ID | Disposition | Verification |
|---|---|---|
| U01 | Fixed | Read-only prerequisite projection, selection/draft updates, busy/error regression tests |
| U02 | Fixed | Field/action rows and separate metadata/check tabs; compact finalization and failure captures |
| U03 | Fixed | Three guided brief stages; substantial source/review space at supported minimum |
| U04 | Fixed | Stage explanations, current-state primary actions and final-gate invalidation tests |
| U05 | Fixed | Future Story tabs hidden until data exists; specialist controls in native dialogs |
| U06 | Fixed | Workspace UI registration removed; application contracts/database retained and lifecycle tested |
| U07 | Fixed | Saved review, direct edit, retained drafts, project-switch guard and Cancel/Discard close guard; Ctrl+Q uses guarded window close |
| U08 | Fixed | Existing validation preflight, meaningful empty preview, no empty variants/feed panels; thumbnail tests |
| U09 | Fixed | Responsive list/detail and rewrite layouts; all requested sizes and software-DPI checks |
| U10 | Fixed | Missing-recording explanation and Media Library action; review tests and captures |
| U11 | Fixed | Paired tool descriptions/actions; both theme Settings captures |
| U12 | Fixed | Prerequisite-aware milestone availability, including empty-project Package regression |
| U13 | Fixed | Task named Risiken; no claim that deterministic risk processing requires AI |
| U14 | Fixed for ordinary content | Plain-text labels, bounded evidence columns, wrapped style prose and asset details; tables retain intentional structured-data scrolling |
| U15 | Implemented | Shared slate/teal themes, refined typography and spacing; measured text-pair contrast above 4.5:1 |
| U16 | Implemented; platform checks remain | Source focus, label buddies, native focus borders, normal-destination shortcuts, draft-aware close; no screen-reader certification |
| U17 | Implemented | Empty secondary panels hidden, true indeterminate activity and actual success/failure feedback; no decorative motion added |
| U18 | Fixed | Wrapped rule/status columns, selected metadata and selection-aware actions; runtime style-review capture |
| U19 | Fixed | Full search/action row separated from secondary filters; minimum-size Sound Library captures |

Final gates: 385 architecture tests and 267 affected regression tests passed; Ruff lint/format
and strict mypy passed. Full command results are recorded in [the summary](UI_UX_REFINEMENT_SUMMARY.md). External engine,
real-footage, Shorts-desktop and physical-platform limitations remain explicit there. No production
data was opened by the audit harness, and no database structures or original assets were deleted.
