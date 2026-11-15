# UI redesign implementation plan

Started: 2026-11-13. This file is the continuation record for the redesign.

## Acceptance and preservation boundary

Replace the module-oriented desktop with a calm, project-centric Qt studio. Preserve every
existing desktop action and its backend behavior. Reuse ProductionWorkflow, MediaLibrary,
ReviewWorkspace, ThumbnailStudio, UiJobRunner and the contribution registry. Keep all backend
processing, databases, originals, provenance and public contracts intact. No new dependencies,
web frontend, synthetic dashboard metrics or pretend capture/render controls.

## Information architecture

- **Home**: recent real projects, current project, one recommended next action, new project.
- **Projects**: searchable persisted project catalogue, create/open, selected project overview,
  genuine readiness milestones and routes into the existing production workflow.
- **Project workspace**: briefing, risk decisions, story/scenes, material/recording requirements,
  production preparation and final project package. Keep intermediate drafts when navigating.
- **Media**: imported assets with search, metadata and clear import/loading/empty/error states.
- **Creative tools**: Thumbnail Studio and Sound Library, kept as real working feature pages.
- **Review and delivery**: existing review/authorization workflow, with explicit language about
  what is and is not rendered.
- **Settings and advanced tools**: appearance, Resolve connection, learned style rules,
  processing catalogue and the example workspace record utility. Do not erase expert access.

The shell remains module-independent. Navigation metadata belongs to view contributions.
Navigation requests and current-project identity use a presentation-only shared context.
The selected project is not a new persisted business object. Project readiness is derived in
an application facade from existing project data; export eligibility remains the backend gate.

## Design decisions

Use a fixed sidebar with compact groups, persistent project identity, a clear content heading,
searchable destinations and keyboard access. Keep feature pages lazy. Preserve menus and docks;
make the single job monitor available without permanently consuming the main working area.

Use semantic light/dark tokens, system UI font, restrained indigo accent, consistent type roles,
4/8/12/16/24/32 spacing, six-pixel controls and eight-pixel cards. Remove the wizard-specific
purple override. Use shared page headers, surfaces, empty states, disclosures and status chips.
No gradients, ornamental charts or hardcoded per-feature palettes.

Project creation asks for a title first; optional client/profile/year/sponsorship retain backend
defaults and remain editable. The writing experience hides brainstorming until requested.
Complex production configuration stays behind an explicit advanced disclosure. Show actual
steps and data state, never infer that exporting a package means a video was rendered.

## Work sequence

1. [done] Discovery: capabilities inventory, architecture map, UX audit and desktop baseline.
2. [done] Evidence-backed navigation and component contracts.
3. [done] Semantic theme and shared components; previews in both themes.
4. [done] Navigation shell, current-project context and destination search.
5. [done] Real Home/Projects catalogue and project creation/continuation journey, including Ctrl+N.
6. [done] Contextual project creation and scene rewriting; draft-safe project switching.
7. [done] Media Library search, types, pagination, metadata, loading/empty/error/retry states.
8. [done] Existing feature pages share spacing, headings and styling; expert actions remain accessible.
9. [done] Regression, dependency rules, strict typing, lint/format checks and refreshed visual captures.
10. [done] Summary records verification results, limitations and the next product slices.

## Continuation slices beyond the existing desktop migration

These are authorized by the broader product vision but are not falsely represented by the
current context-trial or package-export buttons. Complete each as an independent working slice:

1. Add a guided production run using existing Library assets and MediaPipeline. Preflight actual
   prerequisites, select output intent, retain explicit source profiles, show per-task states,
   support cancellation/retry and link results to their source/project evidence.
2. Connect review to actual final rendering/delivery. Use ReviewSessions and FinalExporter,
   preserve exact-version authorization and manual approvals, and display real render/validation
   state. Do not substitute the less restrictive pipeline delivery path for controlled export.
3. Add a Shorts workspace for standalone and derived outputs using existing owner contracts and
   Library provenance. Support multiple outputs without confusing a source anchor with the
   identity of one specific rendered version.
4. Complete feature-level polish: deliberate UI localization, smaller wizard step widgets,
   richer asynchronous Library previews/usage, and native accessibility/high-DPI verification.
5. Treat native capture and unavailable generation adapters as missing backend functionality,
   not screens that can be completed by relabeling existing actions.

## Verification strategy

- Baseline and final architecture/presentation suites.
- Focused application tests: next-action derivation, no fake readiness, stale/dirty state,
  missing/deleted project handling and preserved service calls.
- Qt tests: lazy navigation, destination search, shared project identity, create/open/continue,
  optional controls, genuine busy/error/empty states and cancellation access.
- Isolated real SQLite desktop launch and project persistence; screenshots at useful window
  sizes in light and dark themes. No tests against user production databases.
- Ruff and strict mypy for changed files. Broaden tests once after focused checks pass.

## Known risks and gaps

Forty modules expose far more backend capability than the nine original desktop pages.
Recording is currently a guide for external tools. Pipeline Overview is a static catalogue.
Review export authorization and final project-package export are distinct from video rendering.
Some adapters require external installations or explicitly report unavailable functionality.
Do not conceal these limits. Detailed backend-to-UI expansion remains tracked per capability.

The initial worktree is dirty with unrelated backend edits. Concurrent backend edits were also
observed during verification. Do not reset, reformat or stage them. Use fresh test processes
after source changes; long-lived imported classes can disagree with newly written resources.
The uv cache requires sandbox approval on this host; baseline execution requested that access.

## Latest completed verification checkpoints

- Desktop baseline: 69 presentation tests passed before UI edits.
- Architecture, including exact-content cache invalidation checks: 374 passed.
- Focused final project/desktop checks: 24 passed, including the original full launch deadline.
- Broad combined regression checkpoint: 630 passed.
- Final post-polish presentation/project/general architecture run: 315 passed. Focused checks
  for the final async and visual fixes: 32 passed.
- Strict mypy: 86 files passed. Ruff lint and format checks passed.
- Preview script uses isolated persisted projects and visits every contributed route. It loads
  installed Windows fonts only for offscreen captures; production font behavior is unchanged.
- Final visual QA fixed a stale project selector, restored writing space, and kept Thumbnail
  actions visible while optional treatments remain collapsed. Startup diagnostics retain the
  original launch deadline. Performance under heavy concurrent host load remains a separate risk.
