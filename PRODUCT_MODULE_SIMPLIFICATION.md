# Product module simplification

## Navigation behavior refinement — 2026-11-21

The retained Home/Projects pair now uses fresh overviews before enabling next-step navigation.
Keyboard activation waits for its chosen project's real state and expires when the user leaves.
Search returns keyboard focus to the destination's controls. Long identities remain available
through accessible names and full tooltips without expanding the sidebar or project pane.

Background Jobs remains one shared contextual panel, with truthful application failure states
and persistent safe reasons. It follows new tasks only while the user is following the latest
task. Media Library retains its existing query/pagination/storage contract and restores asset
selection by identity. No module, schema, database or production media was removed in this pass.

## Deeper pass — 2026-11-20

No additional module or navigation destination was added. Manual script writing belongs in
the existing project workspace. Thumbnail comparison belongs beside the existing preview.
Reaction metadata and review feedback retain their own in-memory drafts within their current
screens; close guards prevent silent loss. None of this creates another storage system.

The existing asynchronous job runner and native shell remain the owners of progress and
cancellation. Changes repair request ownership, source provenance and failure recovery through
the existing ports. Workspaces remains internal, and existing databases/media are preserved.

## Follow-up decisions — 2026-11-19

The actual module registration was checked again. Workspaces is already absent from
navigation. Its identity/name/date database has no project/media relationships; retain the
internal contracts, CLI and database for compatibility. No schema removal is warranted.

| Area | Decision | User-facing change / dependency |
|---|---|---|
| Home / Projects | Retain | Recent work and full catalogue remain distinct entry points using the same backend |
| Project workspace | Retain within project context | Brief, risk review, Story/Script, scenes, material and package remain one saved workflow |
| Thumbnail Studio | Simplify | Create and Reactions remain; the legacy designer is explicitly Advanced. Inputs and improvements share one tabbed inspector |
| Asset Library | Merge internal screen regions | Collection and project-folder recommendations become tabs, retaining the current index and Media Library operations |
| Media Library / Asset Library | Retain current destinations | Recordings and reusable curated assets have distinct tasks. Full navigation consolidation is deferred; no storage duplication is introduced |
| Review & delivery | Retain | Selection-safe asynchronous results and serialized decisions preserve backend approval semantics |
| Sound Library | Retain | Distinct licensed-audio search task |
| Settings / diagnostics / style / pipeline reference | Retain existing advanced grouping | No new top-level destinations or execution controls |
| Workspaces | Keep internal only | Preserve backend registration and `workspaces.db`; no migration or deletion |

No media-processing module was deleted. Shorts, recording, editing and export capabilities
remain in their existing contracts and project routes. Missing standalone desktop flows are
documented limitations, not replaced with mock controls. Navigation caching and draft guards
remain in place. The thumbnail page now shows current project context and offers explicit
recording rebinding instead of silently changing the selected recording on project switches.

## Decision and dependency evidence

Remove **Example workspaces** from the desktop. Its records consist of a name and creation
timestamp, and its cancellable verification checks future timestamps with a demonstration delay.
It is not a production workspace, folder manager or project catalogue. No production module
consumes `WorkspaceCatalog`. Nothing useful needs to be merged into Projects.

Keep `WorkspaceModule` installed, its public contract, repository factories and `workspaces.db`.
Remove only desktop contribution registration, which removes its sidebar route, Settings link,
menu actions and shortcuts together. Retain legacy component tests and application lifecycle
preservation tests. No schema migration, database deletion or production-data rewrite is needed.

## Navigation architecture

Studio: Home, Projects. Current project: its existing production workspace, accessible after
opening a project and through the persistent current-project button. Create: Media Library,
Thumbnail, Sound Library. Finish: Review & delivery. Tools: Settings, with integration checks,
learned style and processing reference accessible as advanced destinations and through search.

Keep project-specific brief, risk review, story/script, scenes, material, recording instructions,
editing context and package preparation inside the existing project editor. Do not add a global
navigation item for every engine or backend capability. Cached pages preserve local drafts.

Home and Projects deliberately share the catalogue projection: Home is a recent-work entry,
Projects is full search/creation. Their distinct scope does not require separate storage.

## Module disposition

| Modules | Disposition | User value and safe boundary |
|---|---|---|
| `workspace` | Remove desktop entry points; retain backend/data | Demonstration registry, not a second project system |
| `production_project` | Retain; simplify project-context workflow | Owns source brief, saved script, requirements, provenance and package gate |
| `control_center` | Retain; refine composition | Native UI orchestration; no duplicate production storage |
| `media_library` | Retain primary navigation | Canonical originals, derivatives, cached inspection and provenance |
| `media_inspection`, `proxy_manager`, `asset_relationships` | Retain contextual/backend | Reuse inspection and proxies; lineage tools do not need permanent navigation |
| `audio_improvement`, `video_improvement` | Retain contextual/backend | Source-aware conditioning, distinct from semantic analysis |
| `audio_intelligence`, `video_intelligence`, `content_intelligence`, `audio_visual_alignment` | Retain contextual/backend | Distinct analysis contracts; external engine availability varies |
| `story_architecture`, `pacing_intelligence`, `broll_intelligence`, `continuity_intelligence`, `reframing_intelligence`, `editing_intelligence` | Retain backend; group under production intent | Specialized edit evidence and planning; exposing six global pages would add cognitive load |
| `style_memory`, `visual_style_engine` | Retain; learned preferences in Settings/advanced tools | Memory and application of style have different ownership |
| `visual_asset_generation`, `thumbnail_design` | Retain; thumbnail has task-specific UI | Real derived assets, not decorative placeholder previews |
| `motion_graphics_engine`, `caption_engine`, `transition_engine`, `vfx_engine` | Retain contextual/backend | Separate deterministic edit/render responsibilities |
| `music_and_sound_design`, `audio_mix_engine` | Retain; shared sound catalogue UI | Music selection and technical mixing remain separate contracts |
| `edit_plan_compiler`, `timeline_builder`, `resolve_adapter` | Retain backend; integration tools advanced | Compilation, timeline building and external editor I/O are different responsibilities |
| `review_orchestrator`, `quality_control`, `revision_engine`, `final_polish` | Retain; review-context access | Approval, objective checks and revision execution must not be conflated |
| `render_manager`, `export_validation`, `resolve_export` | Retain backend; delivery context | Render scheduling, output checks and external export have distinct lifecycles |
| `media_pipeline` | Retain orchestration; reference advanced | Dependency graph is a reference, not an execution monitor |
| Short-form operations | Retain backend; no fictitious completion UI | Current desktop lacks a complete Shorts creation journey; document rather than mock it |
| `spoken_truth` | Retain contextual/backend | Preserves recognized speech and compares script hypotheses; ASR uncertainty stays explicit |
| `screen_recording_intelligence` | Retain contextual/backend | Screen crop, narration synchronization and privacy-mask planning; planned masks are not rendered clearance |
| `opportunity_engine` | Retain contextual/backend | Evidence-based visual opportunities; components and rendering remain separate responsibilities |
| `style_gate` | Retain contextual/backend | Scene-code style checks; no claim of rendered-frame or reference-model validation |

The existing [capability inventory](docs/ui-redesign/PRODUCT_CAPABILITIES.md) contains per-module
contract, implementation and external-dependency evidence for all 40 installed feature modules.
Four additional on-disk backend modules were found during final verification and added to the
processing reference from their READMEs and exact contract imports. They do not have separate
pipeline task entries. This refinement changes experienced complexity, not processing architecture.

## Migration and regression risks

- Preserve project IDs, revisions, canonical project documents, media references and source evidence.
- Cached views must not silently replace unsaved source/script/context when projects change.
- Keep final gate evaluation at export time even when UI has a previously successful check.
- Remove stale direct preview/navigation references to `workspace.main`.
- Verify bootstrap contributor count and Workspace lifecycle persistence explicitly.
- Backend-only APIs remain available through their existing contracts; this pass does not claim
  all 40 processing engines have newly built desktop workflows.
