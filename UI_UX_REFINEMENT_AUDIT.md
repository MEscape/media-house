# UI/UX refinement audit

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
