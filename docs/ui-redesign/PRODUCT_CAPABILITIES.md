# Product capabilities: discovery baseline

Discovery date: 2026-11-13. This inventory describes the source at discovery time, before the UI redesign. It does not certify external hardware, models, Resolve, or real-footage quality. Existing local backend edits were inspected as part of the current source and were not reverted.

## Evidence and status conventions

The implementation evidence is `src/media_house/bootstrap/modules.py`, each module's `module.py`, `application/contracts.py`, owning use cases, and the presentation contributors. The bootstrap installs 40 feature modules plus the composition-root `VariantRunnerModule`. The static Control Center catalogue is useful context, but it is not the authority on current implementation or external availability.

In the sections below, **implemented** means that concrete code and a registered implementation exist. It does not mean that every required tool, model, credential, or external application is installed. **Backend only** means that a public application API exists without a desktop action for that operation. **Partial** identifies a concrete missing adapter or a narrower implementation than the feature name might suggest. Read-only `latest`, `history`, `load`, and equivalent catalogue operations reuse stored results rather than regenerating them.

All source paths are relative to the repository root. A path ending in `application/contracts.py` is the supported integration surface; nearby application files identify its implementation. Application callers should not bypass those contracts to reach another module's internals.

## Current desktop entry points

The feature contributors are:

- `src/media_house/modules/workspace/presentation/contributor.py`.
- `src/media_house/modules/media_library/presentation/contributor.py`.
- `src/media_house/modules/control_center/presentation/contributor.py`.

Control Center contributes Pipeline Overview, DaVinci Resolve, Brief-to-cut, Style Review, Sound Library, Review, and Thumbnail pages. Pipeline Overview is a module/dependency catalogue; it is not an execution monitor. The Media Library page exposes import and refresh. Most capabilities below are wider than their current desktop entry points.

The main `media-house` command launches Qt, checks startup with `--check`, or reports its version. It is not a general pipeline CLI. Developer scripts are separate callers. The many `--stages` examples in module comments refer to those pipeline scripts, not arguments accepted by `bootstrap/cli.py`.

## 1. Media collection and technical preparation

### Media Library (`media_library`)

**Purpose:** Keep originals, derived files, documents, previews, organization, and processing provenance in one asset system.

| Feature | Inputs and outputs | Implementation and current access |
|---|---|---|
| Import and deduplicate media | A local file, optional name, groups, tags, source information, and metadata produce a stable asset DTO and an import result. Checksums identify existing content. | Implemented in `application/import_media.py` and `application/ingest.py`; the Media Library page exposes single-file import. |
| Search and retrieve assets | A `MediaQuery`, stable IDs, or a checksum produces paginated asset DTOs; `local_path` resolves a current readable path. | Implemented in `application/queries.py`; the current page lists assets but does not expose the full query surface. |
| Organize assets | Names, favorites, archive/restore operations, metadata patches, and tags update existing library assets. | Implemented in `application/manage_assets.py`; backend only for these mutations. |
| Manage groups | A group name, parent, description, and asset IDs produce groups and membership changes. | Implemented in `application/groups.py`; backend only. Groups are available for project/scene associations without adding a second media store. |
| Store and find derivatives | A source ID, operation, version, config, and output file produce a derived asset with a fingerprint. Identical results are reused. | Implemented in `application/derived_assets.py`; all processing modules use this path. |
| Preview thumbnails | An asset ID and size produce or retrieve a preview asset. | Implemented in `application/thumbnails.py` with FFmpeg; generation is blocking and belongs in a job. The current library page has no preview browser. |
| Delete media | An asset ID and derivative policy produce a deletion summary and remove unreferenced stored files. | Implemented in `application/delete_media.py`; backend only. This operation needs a clear destructive-action interaction. |
| Store typed documents | A document specification and source asset produce versioned JSON-derived assets and reusable typed reads. | Implemented in `application/derived_documents.py`; used throughout analysis, editorial, and delivery modules. |

**Dependencies/integration:** `module.py` wires SQLite repositories, local managed storage, file/image/ffprobe inspectors, and thumbnail generation. Files and the library database live under the configured application data directory. `application/contracts.py` is the common asset API for every processing domain.

**Automation opportunity:** Reuse existing asset IDs, metadata, group memberships, derivative fingerprints, and thumbnails in project screens. Batch import and search need presentation work; they do not require a replacement library.

### Media Inspection (`media_inspection`)

**Features:** Inspect audio/video container properties, streams, exact timing, color information, timecode, integrity, and technical findings. Read an already stored inspection through `InspectionCatalog.find`. Read related-media facts/candidates through `MediaRelations`.

**Inputs/outputs:** `InspectMediaCommand(source_asset_id, config)` produces an `InspectionResult` and stored `MediaInspection`. A source ID can also produce a related-media result without changing media.

**Locations:** `application/contracts.py`, `application/inspect_media.py`, `application/related_media.py`, `infrastructure/ffprobe_prober.py` under `src/media_house/modules/media_inspection`.

**Dependencies/status/UI:** Implemented against Media Library and the process runner; scheduled by the pipeline's `inspect` task. There is no dedicated desktop inspection action. Consumers can look up existing facts and fall back to necessary acquisition when absent. Inspection is not creative analysis or enhancement.

**Automation opportunity:** Surface stored findings and source geometry in context. Never re-probe from a widget when inspection already exists.

### Proxy Manager (`proxy_manager`)

**Features:** Ensure a valid proxy for a source/profile, inspect its served condition, retrieve provenance, remove a served proxy, and prune unused artifacts with a dry-run option. Generation validates the result and keeps the last good proxy during replacement.

**Inputs/outputs:** `EnsureProxyCommand`, a profile, and a source ID produce `ProxyDto` and a derived asset. Maintenance produces removal/pruning reports. Callers retain source IDs because proxy IDs can change.

**Locations:** `application/contracts.py`, `application/ensure_proxy.py`, `application/lookup.py`, `application/maintain_proxies.py`, and `module.py` under `src/media_house/modules/proxy_manager`.

**Dependencies/status/UI:** Implemented with Media Library, optional stored inspections, FFmpeg, disk/scratch ports, and a SQLite coordination store. The pipeline can run `proxy`; no desktop maintenance UI exists. Generation is software-encoder based; the module does not supply a general production priority/retry system.

**Automation opportunity:** Select an existing matching proxy for playback/analysis and expose repair only when its condition requires attention.

### Asset Relationships (`asset_relationships`)

**Features:** Read recorded lineage and proposed claims; propose, confirm, or reject a relationship; reconcile stale claims; and run named relationship detectors under resumable budgets.

**Inputs/outputs:** Asset IDs plus evidence produce relationship DTOs and decisions. Detection consumes stored inspection facts and produces claims, never automatic confirmation. Reconciliation produces a stored run outcome.

**Locations:** `application/contracts.py`, `application/detect_relationships.py`, `application/reconciliation.py`, `domain/detection.py`, and `module.py` under `src/media_house/modules/asset_relationships`.

**Dependencies/status/UI:** Implemented for `wall_clock_overlap` and `production_tag_takes`, with Media Library, Inspection, and Proxy provenance. Exact duplicate/proxy/derivative lineage is projected from owners' facts. Audio fingerprints, semantic similarity, and timecode-based matching are not implemented detectors. There is no relationship desktop UI or autonomous background sweep; the pipeline task is opt-in.

**Automation opportunity:** Suggest supported relationships with their evidence, then retain human decisions. Do not guess scene assignments from unsupported similarity.

## 2. Audio and picture improvement

### Audio Improvement (`audio_improvement`)

**Features:** Analyze and condition an audio/video source, repair supported clipping, reduce noise/reverb, apply restrained EQ/dynamics/de-essing, master loudness, and mix a voice asset with a music asset. Profiles include YouTube, social video, podcast, cinematic, ambience-preserving, and custom overrides.

**Inputs/outputs:** `ImproveAudioCommand(source_asset_id, profile, overrides)` produces a derived improved asset and provenance. `MixAudioCommand(voice_asset_id, music_asset_id, ...)` produces a mastered mix result. Originals are preserved.

**Locations:** `application/contracts.py`, `application/improve_audio.py`, `application/mix_audio.py`, `domain/profiles.py`, and `module.py` under `src/media_house/modules/audio_improvement`.

**Dependencies/status/UI:** Implemented with Media Library, stored Inspection, FFmpeg, acoustic quality analysis, and spectral dereverb. The pipeline exposes improvement as an opt-in task. No dedicated desktop controls exist. Severe clipping is not fully recoverable; multichannel handling is narrower than a full multichannel mastering suite.

**Automation opportunity:** Use the source profile and measured need to avoid needless conditioning. Reuse existing improved assets and processing provenance.

### Video Improvement (`video_improvement`)

**Features:** Resolve source/processing profiles, analyze picture quality, perform restrained exposure/white-balance/color/denoise/sharpen operations, verify output timing/metadata, and derive explicit calibration overrides from reference clips.

**Inputs/outputs:** A source asset, processing/source profiles, and validated overrides produce a `VideoImprovementResult` with a derivative and provenance. When nothing needs correction, `changed` is false and the source can be returned. Reference asset IDs produce a calibration result.

**Locations:** `application/contracts.py`, `application/improve_video.py`, `domain/profiles.py`, `domain/source.py`, `infrastructure/color_science.py`, and `module.py` under `src/media_house/modules/video_improvement`.

**Dependencies/status/UI:** Implemented with Library, stored Inspection, FFmpeg, scene analysis, and LUT baking. Profiles include natural, studio, outdoor, social, night-preserve, and custom. No calibration or improvement page exists; the pipeline task is opt-in. Static clip corrections do not provide stabilization, lens/rolling-shutter repair, or arbitrary HDR processing.

**Automation opportunity:** Honor known source profiles and inspection color/timing data, preserve good footage, and show applied operations rather than exposing every numeric override initially.

## 3. Understanding recorded material

### Audio Intelligence (`audio_intelligence`)

**Features:** Transcribe audio/video, align word timings, produce acoustic measurements and speech/editing signals, optionally assign speaker labels, and retrieve stored synchronized timelines.

**Inputs/outputs:** `TranscribeAudioCommand` produces typed transcripts and library assets. `AnalyzeAudioCommand` produces an `AudioIntelligenceTimeline` with words, pitch/energy/rate, pauses, events, moments, and generic editing evidence.

**Locations:** `application/contracts.py`, `application/transcribe_audio.py`, `application/analyze_audio.py`, and `module.py` under `src/media_house/modules/audio_intelligence`.

**Dependencies/status/UI:** Implemented with Library, optional Inspection, FFmpeg preparation, WhisperX, Praat acoustic extraction, and configurable Pyannote diarization. Module construction can replace local transcription with a Groq/OpenAI-compatible adapter; that path uploads audio and needs configured credentials. The installed module list uses the default constructor. Model availability, language alignment support, and diarization configuration affect results. Desktop access is indirect through workflows; no standalone transcript editor is present here.

**Automation opportunity:** Reuse a stored transcript/acoustic timeline for scene conformance, captions, story, and editorial work. Do not run speech recognition again for a second screen.

### Video Intelligence (`video_intelligence`)

**Features:** Detect shots and motion, measure image quality and saliency/geometry, optionally detect objects/faces/body/text/appearance/semantic embeddings, describe frames with a vision-language model, track subjects, retrieve stored analyses, and build reusable library-wide shot indexes.

**Inputs/outputs:** `AnalyzeVideoCommand` addresses one asset version and produces `VideoAnalysis`, reusable signal documents, and library assets. `ShotIndexCatalog.shot_index` produces a small searchable derived index from stored analysis. `VisualTextEncoder` creates text vectors in the matching CLIP embedding space.

**Locations:** `application/contracts.py`, `application/analyze_video.py`, `application/shot_index.py`, and `module.py` under `src/media_house/modules/video_intelligence`.

**Dependencies/status/UI:** Classical NumPy/SciPy analyzers are implemented. Torchvision, MediaPipe, RapidOCR, CLIP, and VLM analyzers have concrete lazy adapters but report `not_available` when their libraries or models are absent. Missing optional analyzers do not become fabricated detections. Inspection supplies technical source facts. Model download permission is explicit in pipeline settings and off by default. No dedicated picture-analysis desktop page exists.

**Automation opportunity:** Populate previews, reaction suggestions, crop recommendations, and B-roll search from one stored analysis/index. Keep confidence and unavailable evidence visible when relevant.

### Content Intelligence (`content_intelligence`)

**Features:** Identify topics, statements, relations, importance/redundancy, and visual/text opportunities; optionally refine with embeddings and a language model. Expose shared text-encoding and text-generation contracts. Read exact stored analyses.

**Inputs/outputs:** A recording or supplied transcript plus `ContentConfig` produces `ContentAnalysis`; text encoder/generator requests produce vectors or grounded text with engine identities for caching.

**Locations:** `application/contracts.py`, `application/analyze_content.py`, `application/encoding.py`, `application/generation.py`, and `module.py` under `src/media_house/modules/content_intelligence`.

**Dependencies/status/UI:** Implemented using Library, Audio, and optional Video contracts. Local Transformers engines and routed loopback/hosted language-model adapters exist. Local model files and provider credentials determine availability; ordinary analysis does not silently download models. Without embeddings, heuristic word overlap remains available. Results are advisory evidence, not approved editorial decisions. Desktop exposure is indirect.

**Automation opportunity:** Show suggested story/visual tasks while preserving evidence, source text, and human overrides.

### Audio-Visual Alignment (`audio_visual_alignment`)

**Features:** Relate existing audio, video, and content evidence on a common clock; associate shots/passages; record sound/movement coincidences, uncertainty, and synchronization facts.

**Inputs/outputs:** `AlignCommand` with stored or permitted-to-request analyses produces an `AlignmentDocument` and a reusable derived asset. The catalogue reads stored alignment without recomputing.

**Locations:** `application/contracts.py`, `application/align.py`, `application/resolver.py`, and `module.py` under `src/media_house/modules/audio_visual_alignment`.

**Dependencies/status/UI:** Implemented against Audio, Video, Content, Inspection, and Library contracts. It relates evidence; it does not decide edits or modify media. Speaker evidence depends on diarization and available face/mouth measurements. The pipeline schedules alignment; there is no dedicated desktop action.

**Automation opportunity:** Reuse clock and passage/shot relationships in scene and review views, avoiding manual repeated synchronization.

## 4. Story and editorial planning

### Story Architecture (`story_architecture`)

**Features:** Plan one coherent story from one or more recordings; select opening, section order, priorities, essentials, risks, and visual opportunities; retain traceability and plan history; optionally use a model for wording/refinement.

**Inputs/outputs:** `PlanStoryCommand` consumes stored/supplied content and optional alignment/relationships, a format, context, and project identity. It produces a validated `StoryPlan`, not cut media.

**Locations:** `application/contracts.py`, `application/plan_story.py`, and `module.py` under `src/media_house/modules/story_architecture`.

**Dependencies/status/UI:** Implemented with Content, Alignment, Relationships, and Library contracts. Optional model unavailability is recorded. Story quality depends on upstream evidence. There is no dedicated visual story editor; production workflows and pipeline callers consume the backend.

**Automation opportunity:** Suggest sections and the next missing material from stored analyses; keep writing-focused screens free of low-level analyzer choices.

### Pacing Intelligence (`pacing_intelligence`)

**Features:** Assess speech/picture rhythm at word, pause, passage, shot, section, and whole-video scales; distinguish dead air from useful pauses; recommend timing changes and compare proposed/target runtime.

**Inputs/outputs:** `AnalyzePacingCommand` over recordings, optional story, and stored analyses produces `PacingAnalysis` with evidence, confidence, benefits, trade-offs, and safety information.

**Locations:** `application/contracts.py`, `application/analyze_pacing.py`, and `module.py` under `src/media_house/modules/pacing_intelligence`.

**Dependencies/status/UI:** Implemented with Audio, Content, Video, Alignment, Inspection, Story, and Library reads. It changes no media and supplies recommendations for Editing Intelligence. Included in default pipeline analysis; backend only in the desktop.

**Automation opportunity:** Summarize useful recommendations and their consequences instead of asking users to tune silence thresholds upfront.

### B-roll Intelligence (`broll_intelligence`)

**Features:** Search the entire library's stored shot indexes for footage supporting story passages; distinguish evidence-supporting from illustrative matches; rank candidates and report genuine coverage gaps.

**Inputs/outputs:** `AnalyzeBrollCommand`, story/content evidence, optional context, and shot indexes produce `BrollAnalysis` with candidate source ranges, fit evidence, and missing coverage.

**Locations:** `application/contracts.py`, `application/analyze_broll.py`, and `module.py` under `src/media_house/modules/broll_intelligence`.

**Dependencies/status/UI:** Implemented using Library, Video/CLIP text, Content text, Story, Audio, Alignment, Pacing, and Relationships contracts. It does not analyze new candidate footage or force a match when evidence is absent. The pipeline task is opt-in. No candidate-review desktop screen exists.

**Automation opportunity:** Present a small ranked shortlist per missing scene asset and allow explicit selection; reuse indexes rather than reparsing/reanalyzing media.

### Continuity Intelligence (`continuity_intelligence`)

**Features:** Judge proposed cuts for jumps, look/light/direction/eyeline/action/identity/sound/chronology issues; estimate deliberate differences; recommend repairs and expose risk for a cut.

**Inputs/outputs:** `AnalyzeContinuityCommand` with a proposed sequence and stored evidence produces `ContinuityAnalysis`. It evaluates an edit proposal, not arbitrary uncut footage.

**Locations:** `application/contracts.py`, `application/analyze_continuity.py`, and `module.py` under `src/media_house/modules/continuity_intelligence`.

**Dependencies/status/UI:** Implemented with Library, Audio, Video, Alignment, B-roll, and Relationships. Pipeline continuity runs after an edit; a later edit run can reuse its assessment. Alternate-take search is not a general implemented repair solver. No dedicated desktop issue view exists for this analysis.

**Automation opportunity:** Surface only actionable risks in review and retain unknown evidence as unknown rather than silently approving it.

### Reframing Intelligence (`reframing_intelligence`)

**Features:** Recommend static/moving crop windows for 9:16, 16:9, 1:1, or custom output; respect safe areas and keep-out regions; record alternative strategies, feasibility, executable keyframes, and human segment decisions.

**Inputs/outputs:** `AnalyzeReframingCommand(asset_ids, target, config, decisions, ...)` consumes stored subject tracks and optional story/alignment/continuity/inspection. It produces `ReframingAnalysis`; it does not render a crop.

**Locations:** `application/contracts.py`, `application/analyze_reframing.py`, `domain/geometry.py`, and `module.py` under `src/media_house/modules/reframing_intelligence`.

**Dependencies/status/UI:** Implemented against Library, Video, Alignment, Story, Continuity, and Inspection. Missing tracks or infeasible geometry remain explicit findings. The pipeline task is opt-in for a chosen target. No visual crop editor is currently exposed.

**Automation opportunity:** Derive target format once, show the recommended framing, and ask only about infeasible/ambiguous shots.

### Editing Intelligence (`editing_intelligence`)

**Features:** Decide keep/cut/shorten/reorder/cover operations, source trims, audio bridges, placements, target duration, and excerpt selection. Preserve human overrides across replanning and expose decision rationale, unresolved constraints, and history.

**Inputs/outputs:** `PlanEditCommand` takes a story, recordings, profile/target, optional supplied/stored analyses, and overrides. It produces a backend-neutral `EditPlan` of exact source ranges and timeline placements. `EditCatalog` reads versions.

**Locations:** `application/contracts.py`, `application/plan_edit.py`, `domain/profile.py`, `domain/highlight.py`, and `module.py` under `src/media_house/modules/editing_intelligence`.

**Dependencies/status/UI:** Implemented using Story and optional Audio, Video, Content, Inspection, Alignment, Pacing, B-roll, Continuity, and Reframing. Optional advisor hooks exist, but no new external advisor should be assumed installed. Editing plans are not a Qt timeline editor or finished render. The task is explicitly requested rather than part of default analysis. Desktop exposure is indirect.

**Automation opportunity:** Offer a recommended cut with understandable reasons and preserve manual decisions, rather than exposing the whole edit configuration on first use.

### Style Memory (`style_memory`)

**Features:** Record preference events, distill/review rules, approve/reject/edit/lock/delete rules, provide task-specific guidance and fingerprints, maintain profile versions, store annotated exemplars/reference cards, translate reference styles, and transfer the memory as strict JSON.

**Inputs/outputs:** Guidance queries produce scoped rules/exemplars and an applied-guidance fingerprint. Preference events produce history; review actions change explicit rule status. Internal profile/exemplar/reference/transfer services produce versioned profile or library records and JSON documents.

**Locations:** `application/contracts.py`, `application/guide.py`, `application/memory.py`, `application/library.py`, and `module.py` under `src/media_house/modules/style_memory`.

**Dependencies/status/UI:** Implemented in an existing SQLite style store without a model or media I/O. Public contracts currently expose `StyleGuidance`, `PreferenceRecorder`, and `StyleReview`. Internal profile/exemplar/reference/transfer services are registered but not exported as cross-module contracts and have no desktop entry. Style Review exposes the rule-review subset. Cold-start profile seeding occurs on the first guidance request.

**Automation opportunity:** Reuse approved guidance during script generation, show learned suggestions for approval, and never let learned rules override a brief constraint. Additional management UI requires a proper public contract rather than importing internals.

## 5. Visual identity and production assets

### Visual Style Engine (`visual_style_engine`)

**Features:** Resolve the channel identity, colors/fonts/type scale, output layout zones, graphic/caption/motion language, logos, and format profiles; pin resolved versions; find styles affected by identity changes; validate consumers' usage and fonts.

**Inputs/outputs:** `ResolveStyleCommand` and project/output context produce immutable `ResolvedStyle` and a stored style reference. Catalogue reads and validation produce version/drift/QC results.

**Locations:** `application/contracts.py`, `application/resolve_style.py`, `domain/identity.py`, `infrastructure/font_files.py`, and `module.py` under `src/media_house/modules/visual_style_engine`.

**Dependencies/status/UI:** Implemented with Library and packaged font files. Identity is channel-specific, not a general visual brand editor. Pinning means a later identity revision is not silently applied to old work. The pipeline resolves one format for downstream consumers. No standalone identity-settings page exists.

**Automation opportunity:** Derive all production defaults from the same resolved format; keep this media identity distinct from the desktop application's UI theme.

### Visual Asset Generation (`visual_asset_generation`)

**Features:** Remove image backgrounds and prepare standardized/glowing cutouts, extract exact video frames, select existing images for concepts/coverage gaps, prepare requested picture sets, composite/export/measure results, and expose a policy-gated image generation operation.

**Inputs/outputs:** `AdjustImageCommand`, `GrabFrameCommand`, `SelectImagesCommand`, and `PrepareVisualAssetsCommand` produce derived PNG/frame/image-set assets with reuse. `GenerateImageCommand` checks policy and adapter availability.

**Locations:** `application/contracts.py`, `application/adjust_image.py`, `application/grab_frame.py`, `application/select_images.py`, `application/prepare_visual_assets.py`, `application/generate_image.py`, and `module.py` under `src/media_house/modules/visual_asset_generation`.

**Dependencies/status/UI:** Cutouts/frame extraction/compositing are implemented with Pillow, rembg, FFmpeg, Library, optional Inspection, Visual Style, and B-roll. The registered `UnavailableImageGenerator` means new AI image generation is **not available** in the default installation. Still-image semantic embedding is also not an implemented selection contract; selection uses existing library metadata. Thumbnail workflows expose some preparation indirectly; there is no full asset preparation page.

**Automation opportunity:** Favor existing project/library images, prepare derivatives once, and present a missing-image request when generation is unavailable.

### Thumbnail Design (`thumbnail_design`)

**Features:** Compose A/B/C thumbnail variants from a human-authored brief, reaction image, products, logo, and optional device/plate/badge details; suggest reaction frames from stored video analyses; maintain a tagged reaction collection; export an upload-ready 1280×720 JPEG.

**Inputs/outputs:** `DesignThumbnailsCommand` produces `DesignedThumbnails` and library derivatives. Reaction operations produce candidates or tagged image assets. `ThumbnailExporter` writes a selected asset to a destination.

**Locations:** `application/contracts.py`, `application/design_thumbnails.py`, `application/reactions.py`, `application/export.py`, `infrastructure/pillow_renderer.py`, and `module.py` under `src/media_house/modules/thumbnail_design`.

**Dependencies/status/UI:** Implemented with Library, Visual Asset preparation, Visual Style, and Video analysis. The Thumbnail page (`control_center/application/thumbnail_studio.py`) loads assets/reactions, suggests reactions, designs variants, and exports. A pipeline thumbnail-design stage also exists. This is deterministic composition, not proof of a connected generative image service.

**Automation opportunity:** Preselect the current project's source/reaction/products and reuse prior variants; preserve the author's headline rather than inventing one silently.

### Motion Graphics Engine (`motion_graphics_engine`)

**Features:** Validate bounded graphic orders, lay out and animate channel presets, plan brand bookends/section/product/fact graphics, render generic/caption/transition requests, validate outputs, and retrieve stored plans.

**Inputs/outputs:** Typed `GraphicOrder`/`GraphicRequest`, timing, output size/fps, and resolved style produce a `GraphicsPlan` and per-request derived ProRes 4444 MOV assets with alpha, animation events, and QC.

**Locations:** `application/contracts.py`, `application/plan_graphics.py`, `application/render_graphics.py`, `domain/layout.py`, `infrastructure/hyperframes.py`, and `module.py` under `src/media_house/modules/motion_graphics_engine`.

**Dependencies/status/UI:** Planner/layout/compiler code and a concrete HyperFrames backend exist. Rendering needs the pinned runtime installed by `scripts/setup_hyperframes.py`; otherwise it reports `not_available`. Library, Visual Style/font metrics, and Visual Asset preparation are dependencies. No dedicated graphics editor is exposed; pipeline and caption/transition modules call the backend.

**Automation opportunity:** Fill bounded preset slots from actual script/content facts and let presets own typography/layout/motion. Do not ask users to position every element manually.

### Caption Engine (`caption_engine`)

**Features:** Decide caption mode, select spoken text, segment/timestamp/place captions, apply emphasis/emoji/animation requests, avoid graphic duplication, export subtitle text, and optionally render via Motion Graphics.

**Inputs/outputs:** `PlanCaptionsCommand` with speech/timeline/style/config produces a `CaptionPlan`, caption groups, rendered assets when available, and closed-caption text. History and stored loads are supported.

**Locations:** `application/contracts.py`, `application/plan_captions.py`, `application/render.py`, `domain/selection.py`, and `module.py` under `src/media_house/modules/caption_engine`.

**Dependencies/status/UI:** Implemented using stored Audio, Content, Video, Reframing, Inspection, Library, and Visual Style. It never transcribes again. Rendering inherits HyperFrames availability. No caption editing desktop screen exists.

**Automation opportunity:** Select a format-appropriate caption mode and place captions around known subjects and graphics, with an override for intentional omissions.

### Transition Engine (`transition_engine`)

**Features:** Plan a restrained transition per boundary, enforce style budgets and source handles, choose fallbacks, preserve J/L audio bridges, plan speech-safe crossfades, and optionally render graphic overlays.

**Inputs/outputs:** `PlanTransitionsCommand` consumes a proposed sequence, style, profile, and stored evidence. It produces `TransitionPlan`, boundary events, audio-transition intent, and overlay assets when rendered.

**Locations:** `application/contracts.py`, `application/plan_transitions.py`, and `module.py` under `src/media_house/modules/transition_engine`.

**Dependencies/status/UI:** Implemented with Library, Visual Style, Motion Graphics, Inspection, Continuity, Pacing, Audio, and Video. It does not process audio itself. Hard cuts remain an available default; rendered overlays depend on HyperFrames. No transition page exists.

**Automation opportunity:** Default to restrained cuts and show specialized transition controls only for the selected boundary.

### VFX Engine (`vfx_engine`)

**Features:** Plan and render bounded punch-ins, slow motion/freezes/reverse with exact time maps, tracked privacy blur/mosaic, supported looks, and supported footage effects/composites. Report explicit unsupported treatments and render QC.

**Inputs/outputs:** `PlanVfxCommand` with shots, requests, style, profile, and optional rendering produces `VfxPlan` and derived ProRes 422 HQ 10-bit clips.

**Locations:** `application/contracts.py`, `application/plan_vfx.py`, `domain/engine.py`, `infrastructure/ffmpeg_renderer.py`, `infrastructure/unavailable.py`, and `module.py` under `src/media_house/modules/vfx_engine`.

**Dependencies/status/UI:** FFmpeg effects are implemented. The registered `UnavailableSubjectMatter` and `UnavailableInpainter` mean video matting, subject isolation/background replacement, and object removal are unavailable. Plane-based screen replacement and a lens-flare element library are also absent. Privacy concealment is not misrepresented as removal. Uses Library, stored Audio/Video/Alignment/Inspection/Reframing, and Visual Style. No VFX page exists.

**Automation opportunity:** Apply supported, profile-bounded effects only where evidence warrants them; offer an honest alternative when a requested treatment lacks an adapter.

## 6. Sound design and final audio

### Music and Sound Design (`music_and_sound_design`)

**Features:** Import a manifest of owned music/effects, measure/cache sound properties, search/filter the sound library, plan licensed music/effects/silence/sync/ducking/crossfades/credits, report missing assets, and render a float32 48 kHz sound-design stem.

**Inputs/outputs:** `ImportSoundLibraryCommand(manifest_path)` produces imported assets and an import report. `PlanSoundDesignCommand` consumes a soundtrack timeline and produces `SoundDesignPlan`. `RenderSoundStemCommand` produces a WAV stem without final mastering.

**Locations:** `application/contracts.py`, `application/import_library.py`, `application/plan_sound_design.py`, `application/render_stem.py`, and `module.py` under `src/media_house/modules/music_and_sound_design`.

**Dependencies/status/UI:** Concrete manifest/FFmpeg/measurer/stem adapters exist. Uses Library, optional Audio/Pacing/Story, and existing owned audio; it does not download or generate music. Vocal presence has no installed classifier and remains unavailable. The Sound Library page imports manifests, searches, and filters licensing/selectability; full timeline planning is pipeline/backend access.

**Automation opportunity:** Choose only eligible existing sounds and show missing/licensing issues. Populate credits automatically from stored attribution.

### Audio Mix Engine (`audio_mix_engine`)

**Features:** Create a versioned mix specification from a built timeline, render per-bus stems and the final mix, measure/correct loudness and peaks, validate results, apply overrides, and attach the final mix under a rendered picture with video copied.

**Inputs/outputs:** `CreateSpecCommand` produces `AudioMixSpecification`; `RenderMixCommand` produces stem/mix assets and `MixResult`; `AttachMixCommand` produces a verified picture-with-mix asset.

**Locations:** `application/contracts.py`, `application/create_spec.py`, `application/render_mix.py`, `application/attach_mix.py`, `infrastructure/ffmpeg_backend.py`, and `module.py` under `src/media_house/modules/audio_mix_engine`.

**Dependencies/status/UI:** Implemented with Built Timeline and Library contracts plus FFmpeg. Independent of Resolve. Sound selection belongs upstream; recording repair belongs to Audio Improvement. The `audio_mix` and `deliver` pipeline tasks use it. No dedicated mix console is implemented in the desktop.

**Automation opportunity:** Derive bus roles and delivery loudness from timeline/profile, reuse a matching mix, and expose override controls only where the review calls for them.

## 7. Timeline construction and external editing

### Edit Plan Compiler (`edit_plan_compiler`)

**Features:** Compile edit/story-format intent and stored creative plans into a single timeline specification; resolve safe technical details deterministically; preserve/report creative contradictions; block unsafe dependencies; include exact frames/tracks/effects/crops/audio and provenance.

**Inputs/outputs:** `CompileTimelineCommand` with `TimelineSource`, style, and optional creative plans produces a validated `TimelineSpecification` document. No editing application is named in that specification.

**Locations:** `application/contracts.py`, `application/compile_timeline.py`, and `module.py` under `src/media_house/modules/edit_plan_compiler`.

**Dependencies/status/UI:** Implemented with Library, Inspection, Visual Style, Graphics, Captions, Transitions, VFX, Sound Design, and Reframing contracts. Supplied failed/undelivered stages block rather than silently disappear. The pipeline `timeline` task calls it; no desktop compiler screen exists.

**Automation opportunity:** Present a concise readiness summary of blocking findings and the owner of each fix, rather than asking users to assemble technical track specifications.

### Timeline Builder (`timeline_builder`)

**Features:** Build application-independent tracks/clips/sources/processing chains/transitions/mix instructions/markers/sections/groups, retain stable identities, rebuild incrementally, record human edits as new versions, and read timeline history.

**Inputs/outputs:** `BuildTimelineCommand` consumes the compiled specification and produces `BuiltTimeline`. `RecordEditsCommand` records edits as another version. Catalogue methods read an exact build.

**Locations:** `application/contracts.py`, `application/build_timeline.py`, `application/record_edits.py`, and `module.py` under `src/media_house/modules/timeline_builder`.

**Dependencies/status/UI:** Implemented with Compiler, Library, and Proxy contracts. It builds a document, not a graphical Qt timeline editor. Conflict policies preserve/report human changes rather than silently replacing them. The pipeline `timeline_build` stage calls it; no native timeline editor currently exists.

**Automation opportunity:** Rebuild only changed units, retain source/proxy resolution through owners, and surface conflicts before changing a person's work.

### DaVinci Resolve Adapter (`resolve_adapter`)

**Features:** Inspect installation/connection/capabilities; carry a built timeline into Resolve; preserve or reconcile manual edits according to explicit policy; read back and verify; synchronize external edits into a new internal version; render and check output; expose stored bindings/reports and audio layouts.

**Inputs/outputs:** `ExecuteTimelineCommand` produces an execution result/report/binding. `SyncCommand` produces a synchronization result. `RenderCommand` produces a render result. Inspector returns a connection/capability snapshot.

**Locations:** `application/contracts.py`, `application/execute_timeline.py`, `application/sync_from_resolve.py`, `application/render_timeline.py`, `infrastructure/install.py`, `infrastructure/scripting.py`, and `module.py` under `src/media_house/modules/resolve_adapter`.

**Dependencies/status/UI:** Concrete scripting/install/meter adapters exist and only this module sees Resolve objects. Actual execution requires a compatible installed/running Resolve with scripting access. Unsupported backend operations remain reported limitations, not simulated success. Uses Built Timeline, Library, Inspection, and Proxy. The DaVinci Resolve page tests connection/capabilities; send/sync/render actions are not exposed there. Pipeline `resolve_execute` is explicit and reports unavailability honestly.

**Automation opportunity:** Show connection status where an editing/render action needs it, prefill the known project/binding, and retain existing reconciliation policies.

## 8. Review, revision, rendering, and delivery

### Review Orchestrator (`review_orchestrator`)

**Features:** Open/find review sessions; bind exact timeline versions; transition/cancel sessions; attach reports; add/resolve feedback; approve/reject proposals/final decisions; lock/unlock sections; record checkpoints; authorize/verify/retry export; record validation/manual review/delivery readiness; retain audit history.

**Inputs/outputs:** Commands contain a session/anchor, actor, exact `TimelineRef`, and operation-specific content. They produce updated `ReviewSession` state or a typed refusal. Catalogue reads produce sessions/audit entries.

**Locations:** `application/contracts.py`, `application/orchestrator.py`, `infrastructure/sqlite_store.py`, and `module.py` under `src/media_house/modules/review_orchestrator`.

**Dependencies/status/UI:** Implemented with Built Timeline and a dedicated existing SQLite review store. A human decision remains tied to the version reviewed; timeline changes invalidate stale authorization. The Review page can inspect existing sessions, add feedback, lock/unlock sections, decide proposals, and request export authorization. It does not expose every state transition or open a new session.

**Automation opportunity:** Derive next allowed action from actual state, invalidate stale review context, and retain one owner for approvals/checkpoints instead of duplicating that state in UI settings.

### Quality Control (`quality_control`)

**Features:** Check structure, picture, sound, captions/graphics, edit intent, and upstream-plan agreement; optionally measure an actual preview; compare reports to identify fixed, persistent, and new findings.

**Inputs/outputs:** `AnalyzeQualityCommand` addresses a built timeline and optional preview asset. It produces a version-bound `QualityReport` with severity, evidence, and export-blocking issues.

**Locations:** `application/contracts.py`, `application/analyze_quality.py`, `domain/checks_*.py`, and `module.py` under `src/media_house/modules/quality_control`.

**Dependencies/status/UI:** Implemented with Library, Built Timeline, Inspection, Mix, Compiler, Resolve, Review, Story, and Continuity reads. It changes/approves nothing. Checks needing absent preview/evidence remain unperformed or uncertain. The pipeline can request quality control; the desktop Review page consumes stored review context but does not run the entire quality workflow.

**Automation opportunity:** Run appropriate checks after a real build/render and show a prioritized actionable issue list without treating automatic checks as human approval.

### Revision Engine (`revision_engine`)

**Features:** Convert QC findings and human feedback into proposals; approve/reject proposals; synchronize human Resolve changes; verify version/locks/checkpoints; execute supported approved changes through owner contracts; revalidate and compare results; plan checkpoint restoration as a revision.

**Inputs/outputs:** `PlanRevisionCommand`, `DecideRevisionCommand`, `ExecuteRevisionCommand`, and `PlanRollbackCommand` produce stored `RevisionPlan` documents, decisions/execution records, new versions, and validation outcomes.

**Locations:** `application/contracts.py`, `application/plan_revisions.py`, `application/execute_revision.py`, `application/executors.py`, `infrastructure/resolve_sync.py`, and `module.py` under `src/media_house/modules/revision_engine`.

**Dependencies/status/UI:** Concrete planning/decision/execution/rollback services exist. Executors cover their registered owners; this is not a universal natural-language video editor. Uses Review, QC, Built Timeline, Mix, Resolve, and Library. Review UI exposes existing proposal decisions, but not the complete plan/execute/rollback loop.

**Automation opportunity:** Offer bounded proposals with scope and approval needs, then show verified results. A proposal is not fixed until its owning issue is gone on the new report.

### Final Polish (`final_polish`)

**Features:** Inspect the opening/ending, overall transitions, placeholders, leftover/unfinished elements, final picture/sound, and whether accepted/rejected/locked/manual review decisions were respected.

**Inputs/outputs:** `PolishCommand(review_session_id, ...)` produces a version-bound `FinalPolishReport`, readiness status, remaining issues, and a final-review package.

**Locations:** `application/contracts.py`, `application/polish_final.py`, `domain/checks.py`, and `module.py` under `src/media_house/modules/final_polish`.

**Dependencies/status/UI:** Implemented using existing Review, QC, Revision, Mix, Built Timeline, and Library results. It neither edits nor approves the video. This service has no standalone desktop action.

**Automation opportunity:** Reuse measured evidence and present the few unresolved final-review decisions, preserving the distinction between assessed and human-approved.

### Render Manager (`render_manager`)

**Features:** Plan/execute/retry review or final renders, inspect/control jobs, enqueue/hold/release/withdraw pending work, run the next queued item, resolve versioned render profiles/config hashes, verify finished files, and retain every attempt report.

**Inputs/outputs:** `RenderRequest` plus an exact timeline/profile and, for final work, valid authorization produce a `PlannedRender` and `RenderOutcome`. Queue operations produce `RenderStatus`; catalogues return render reports.

**Locations:** `application/contracts.py`, `application/render.py`, `application/queue.py`, `application/profiles.py`, `infrastructure/resolve_backend.py`, and `module.py` under `src/media_house/modules/render_manager`.

**Dependencies/status/UI:** Implemented with a Resolve backend, Library, Built Timeline, Inspection, Review, disk checks, and FFmpeg cutting. Public pause/resume methods must be interpreted with the backend's actual support/result; their existence does not prove a running Resolve job can pause. There is no render-queue desktop page. The UI's generic Background Jobs dock is a different execution layer.

**Automation opportunity:** Resolve a valid output profile from project format and show actual attempt/progress/verification states. Do not fabricate percentages when the backend only supplies state.

### Export Validation (`export_validation`)

**Features:** Independently inspect and fully decode the actual exported file, measure black frames/silence/loudness/peaks, compare sampled pictures to approved review, verify profile and timeline identity, and report unchecked requirements and fix ownership.

**Inputs/outputs:** `ValidateExportCommand` with output asset, approved timeline/review, and delivery profile produces `ExportValidationReport` and PASS, WARNING, FAIL, or MANUAL_REVIEW_REQUIRED.

**Locations:** `application/contracts.py`, `application/validate.py`, `domain/rules.py`, and `module.py` under `src/media_house/modules/export_validation`.

**Dependencies/status/UI:** Implemented with Library, Inspection, Mix, Render, Review, and Built Timeline evidence. It changes no file and advances no review by itself. Pixel-level editorial quality/text-safe-area judgement is not certified merely by technical validation. No direct desktop validator action exists.

**Automation opportunity:** Run validation on the real output and route failures to their owner. Preserve manual review when the required evidence cannot be checked automatically.

### Resolve Export (`resolve_export`)

**Features:** Present final-review readiness; approve/reject exact final versions; record justified allowed overrides; authorize a specific output/config; execute/retry/cancel export; settle manual validation; approve and copy a delivery; read export history.

**Inputs/outputs:** A session, human actor, exact timeline, profile, and authorization produce an `ExportResult`/`ExportReport`, validated output asset, and local delivery. No upload or publication is implemented by this module.

**Locations:** `application/contracts.py`, `application/approvals.py`, `application/run_export.py`, `infrastructure/delivery_store.py`, and `module.py` under `src/media_house/modules/resolve_export`.

**Dependencies/status/UI:** Implemented with Review, Built Timeline, Library, Mix, QC, Polish, Resolve, Render Manager, and Export Validation. Automated checks alone do not authorize export; stale versions revoke authorization. The current Review page reads readiness and authorizes after a confirmation. It does not call `FinalExporter.execute` or complete delivery.

**Automation opportunity:** Prefill profile/context, show exact output and unresolved blockers in one review step, then preserve the backend's human authorization boundary through execution and delivery.

## 9. Shared production orchestration and Shorts

### Media Pipeline (`media_pipeline`)

**Features:** Import files or resolve existing assets; plan a dependency graph; imply required stages; detect inapplicable media tasks; execute across bounded light/CPU/GPU lanes; reuse matching results; report task states/failures/cancellation; deduplicate in-flight work; optionally make multiple recordings one project; and plan a graph without executing it.

**Inputs/outputs:** `RunPipelineCommand(paths, asset_ids, stages, settings, project, dry_run, ...)` produces `PipelineReport`, per-asset/task reports, graph levels, lane capacities, timing, and actual outcome/facts. A dry run skips task execution but can import/resolve inputs; it is not a promise of zero file activity.

**Locations:** `application/contracts.py`, `application/run_pipeline.py`, `application/executors.py`, `application/runner.py`, `application/tasks.py`, `domain/plan.py`, and `domain/values.py` under `src/media_house/modules/media_pipeline`.

**Dependencies/status/UI:** Implemented as orchestration over owners' public contracts with no second result store. The default task set is inspection, preview thumbnail, audio/video/content analysis, alignment, story, and pacing. Proxy/improvement, editorial decisions, creative rendering, timeline build, Resolve execution, mix, quality, and delivery are explicit choices. The current Pipeline Overview desktop page does not execute this graph. Developer scripts and the composition-root variant runner are existing callers.

**Graph details:** Every nonempty asset plan includes inspection. `needs` requires an upstream delivered result; `wants` waits when that stage participates and uses evidence opportunistically. Inputs that cannot support a task are reported as unavailable/inapplicable. Result statuses distinguish `succeeded`, `reused`, `partial`, `failed`, disabled/dependency/unavailable skips, and `cancelled`. A partial owner result is not automatically a failed graph, so presentation must show its findings.

**Multi-recording production:** Per-asset inspection/analysis runs for members. Story, edit, creative plans, and timeline run once on the anchor and wait for members' stored analyses. The pipeline's `project=True` is a run composition mode; it should not be confused with a full project catalogue or duplicate project database.

**Automatic brief:** `application/auto_brief.py` reads numbered project-folder roles, script headings/title, stored transcripts, inspections, and video analyses. It fills missing graphic/cover/screen/background/intro/outro/style/blur/VFX choices through `apply_auto_brief`. Explicit human brief keys win. It imports supported folder assets but does not analyze them again. `AutoBriefer` exists as a public construction surface rather than a separately registered pipeline service.

**Delivery stage:** `deliver` requires Resolve execution and audio mix, renders the picture through Resolve, attaches the final mix, and stores the output. This pipeline preview/delivery stage is separate from the guarded human-approved `resolve_export` lifecycle. Product labels must not imply that one is the other's approved final export.

**Automation opportunity:** Build a guided production action around a small goal/profile/stage set, use the owner's graph planning, show the implied work and honest status, and retain advanced settings only for overrides.

### Short-form operations

**Implemented capabilities:** `StageSettings.output_format` and resolved format profiles support portrait outputs; `edit_excerpt` and `edit_excerpt_mode` select contiguous or condensed highlights. Reframing provides portrait crop recommendations. Captions, graphics, sound, timeline construction, and mix adapt to output format. `application/short_review.py` measures delivered portrait outputs, `domain/short_gate.py` judges them, and `application/short_iterate.py:next_attempt` proposes bounded setting changes.

**Inputs/outputs:** Existing source recordings/story/edit, target format, excerpt duration/mode, and a real delivered file produce a short edit/output and quality-gate facts/findings. The gate checks duration/story completeness, visible change/letterboxing, sound relationships, caption/emoji coverage, loudness, and peaks against local policy thresholds. Those thresholds are application policy, not a claim about current platform upload limits.

**Status/UI/limitations:** The processing pieces are implemented and reuse the same pipeline. There is no dedicated Shorts desktop workspace, first-class source-video/Short management UI, or general automatic iteration controller implied merely by the presence of `next_attempt`. The helper adjusts supported knobs only and returns `None` when no bounded improvement remains; remedies without a knob still need a person. A persistent list of several Short outputs must be grounded in existing project/library contracts, not fabricated cards.

**Automation opportunity:** Start from the current project's known recordings and format, recommend an excerpt strategy, show derived-output lineage, and retain the actual gate report rather than a decorative quality score.

## 10. Scope boundaries established by source discovery

- No camera, microphone, or screen-capture service, device-selection port, or live recording worker was found among the installed modules. Existing recording workflows concern requirements, imported recordings, takes, and processing; they do not establish native capture. A redesign must not expose nonfunctional Record buttons.
- There is no native frame-accurate Qt video editor or playback engine among the presented widgets. Backend timeline documents and Resolve execution are real capabilities; a decorative timeline is not an implemented editor.
- There is no YouTube upload/publishing connector in the installed delivery modules. Delivery is local file preparation/copying with independent validation.
- There is no default working AI still-image generator, video matting model, or inpainting model. Concrete unavailable adapters must remain visible as availability constraints.
- The current product has many backend-only APIs. Preserving desktop functionality means retaining every existing action, while wider backend exposure should be added through supported contracts with real tests.
- The static catalogue's validation labels and README limits are historical context. This discovery does not relabel real-model/real-Resolve workflows as verified without running them.

## 11. Overlapping operations and integration rules

1. Library preview thumbnails and YouTube thumbnail design are different outputs. The former supports browsing; the latter produces upload artwork.
2. Audio Improvement's voice-plus-music operation and Audio Mix Engine's multibus timeline mix serve different scopes. A UI should use the timeline mixer for production soundtrack delivery.
3. Video Improvement and Resolve auto-grade are distinct correction paths. Project defaults should state which owns a correction and avoid stacking accidental duplicate treatment.
4. Story Architecture plans recorded material; production-project script generation plans what to record. Their roles should remain clear in a project workspace.
5. Pipeline delivery and controlled final export have different approval semantics. Reusing one label for both would mislead the user.
6. Background Jobs and Render Manager queues are distinct lifecycles. The UI can unify their presentation, but must retain actual owner states and cancellation capabilities.
7. Style Memory governs learned creative preferences. Visual Style Engine governs channel media identity. The UI design system governs desktop widget appearance. These three systems must not be merged accidentally.
8. Processing outputs and their provenance already live in Media Library. New screens should reuse those assets/documents rather than introduce another media cache or project blob store.

## 12. Discovery follow-through

The production-project, workspace, and Control Center flow details are maintained alongside the architecture and UX audit by the primary discovery pass. This inventory records the processing, creative, review, and delivery capabilities behind those surfaces. Implementation work must update screen access and verification claims as features migrate; this baseline intentionally records the original entry points.

## 13. Production planning and desktop orchestration

### Production Project (`production_project`)

**Purpose:** Own the persisted production project from brief through story, recording requirements,
material reconciliation and production-package preparation. This is the supported central product
object, distinct from the example workspace registry or an imported recording.

All paths below are under `src/media_house/modules/production_project/`. The UI consumes the
`ProductionWorkflow` contract in `application/contracts.py`; `module.py` wires its concrete service.

| Feature | Inputs | Outputs | Implementation and desktop entry |
|---|---|---|---|
| Create, list, open projects | Title, optional client, format profile, year, sponsorship and privacy settings; project ID | Versioned project, summaries, append-only audit | `application/projects.py`, `application/workflow.py`, `infrastructure/sqlite_store.py`; Brief to Cut header. Implemented. |
| Read and extract brief | Text/document, ideas, references, optional allowed model use | Structured brief, constraints, facts, open questions, generation record | `application/brief_step.py`; briefing step. Deterministic extraction remains available without a model. Document-format/OCR limitations depend on the reader. |
| Review claim risk | Extracted brief, risk selection, decision and reason | Risks and explicitly recorded replacements/retentions; optional client preference | `application/brief_step.py`; risk step. Implemented; human decisions are not automatic approvals. |
| Export briefing documents | Existing project, target folder and formats | Brief documents as DOCX/PDF | `application/brief_step.py`, `infrastructure/documents.py`; briefing export action. Implemented. |
| Brainstorm and choose concept | Project facts, rituals, learned guidance, concept selection | Concepts and selected concept with rationale | `application/story_step.py`; story step. Implemented with deterministic fallback. |
| Generate, edit and restore script | Project/concept, canonical script text or stored version | New restorable script version, parsed scenes and dirty dependencies | `application/story_step.py`, `domain/project.py`; script tab. Implemented. |
| Propose scene rewrite | Scene ID, instruction, existing script, cancellation | Before/after proposal; explicit application creates a script version | `application/story_step.py`; brainstorm panel. Proposal and application remain separate. |
| Facts, slots and approvals | Fact/slot key and value, source/quote, named approval or override reason | Updated project, evidence and manual decisions | `application/story_step.py`; facts/technology tab and use-case contract. Some source-verification, approval and override operations have no dedicated desktop control. |
| Lint and plan scenes | Saved or draft script, project rules | Findings, estimated spoken duration, scenes | `application/views.py`, `application/story_step.py`; script lint and scene-plan tab. Implemented. |
| Plan material | Project script, scene needs and brief constraints | Ordered requirements, target folders/names, timing and recording checklists | `application/material_step.py`; material step and asset-recommendations tab. Implemented. |
| Ingest and reconcile material | Existing folder and JobContext | Classified manifest, slots, coverage, flags, ignored/unassigned files | `application/material_step.py`, `infrastructure/evidence.py`; folder picker/drop zone. Reuses library inspection, transcripts and video evidence; preserves originals as links/copies. |
| Settle asset flags | Manifest file, flag kind, resolution and note | Explicitly approved, replaced or marked treatment decision | `application/material_step.py`; material action row. A recorded blur decision is not proof that pixels were blurred. |
| Recording guide | Existing project and requirements | Structured recording document | `application/material_step.py`; included in exported package. Native recording is not implemented. |
| Context variants and trials | Project data, minimal/normal/rich variant, paths, format, run scope | Editable context variants, real pipeline trial, measurements and selection | `application/context_step.py`, `bootstrap/variant_runner.py`; story Context tab. Desktop trial currently supplies default long-form format. Backend supports format input, but there is no standalone Shorts workspace. |
| Metadata and timeline facts | Project, tracking link, stored timeline anchor | YouTube titles/description/tags, chapters, factual timeline checks | `application/final_step.py`, `infrastructure/timeline_source.py`; final step. Reads built timeline rather than reconstructing it. |
| Compliance and project-package export | Current project, gate, folder and JobContext | Honest blocking findings or exported production package | `application/final_step.py`; final step. This does not render or publish a video. |

**Dependencies:** MediaLibrary, InspectionCatalog, AudioCatalog, VideoCatalog, StyleGuidance,
PreferenceRecorder, TextGenerator, BuiltTimelineCatalog and the composition-provided VariantRunner.
The project store is `production_project.db`; media and analysis remain in their owners' storage.

**Automation potential:** Read the real aggregate for next-action guidance, existing scene counts,
material coverage and stale artifacts. Reuse title, profile, timeline anchor and manifest paths in
related workflows. Preserve draft guards, privacy settings, explicit risk decisions and export gates.

### Control Center (`control_center`)

**Purpose/status:** Implemented desktop orchestration without its own database. `module.py`
resolves owners through contracts. `application/resolve_status.py`, `sound_library.py`,
`review_workspace.py` and `thumbnail_studio.py` adapt real services into view state.
`application/catalogue.py` is a static educational catalogue; it does not execute production.

**Inputs/outputs/UI:** Seven contributed pages accept form selections and emit real owner calls,
DTOs, generated thumbnail assets, review records or status messages. See `CURRENT_UX_AUDIT.md`
for the complete action list. Menu connection testing overlaps the Resolve page action. There
is only one Background Jobs monitor; the module correctly reuses the shell job runner.

**Automation potential:** Introduce one production-project catalogue and shared presentation
context; preselect a known timeline anchor in independent creative/review screens. Do not infer
project associations for unrelated assets or combine render authorization with execution.

### Workspace (`workspace`)

**Purpose/status:** Implemented example record-management module. It creates a named workspace,
lists stored workspace DTOs and checks record consistency using a cancellable background operation.
`application/create_workspace.py`, `application/list_workspaces.py` and
`application/verify_workspaces.py` own the calls; `presentation/contributor.py` exposes the page and refresh/verify
menus. The persistence adapter is `infrastructure/sqlite_workspace_repository.py`.

**Inputs/outputs/dependencies:** A name produces a persisted workspace DTO; list
and verification produce rows and genuine job progress. Uses repository, clock and event ports.
It does not manage folders, create a Production Project or assign video assets. Keep it accessible
as an example utility under advanced navigation rather than relabeling these records as video projects.

**Automation potential:** Retain record validation and cancellation. Resolve the duplicate global
F5 binding with Media Library refresh; users should not have to understand QAction ambiguity.
