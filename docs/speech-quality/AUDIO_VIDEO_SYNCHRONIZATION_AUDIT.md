# Audio/video synchronization audit

Finding: the editor links picture and speech and ripples them together. Later quantization,
optional mix routing, stale dependent plans and incomplete review history remain material risks.
Global stream duration checks do not establish local lip sync.

## What moves together today

`editing_intelligence/domain/assemble.py:848` creates audio/video placements from the same retained
pieces and rational cursor. Reciprocal links and identical source ranges keep normal linked
speech cuts together. Cover footage uses the edited cursor plus source offsets
(`editing_intelligence/domain/coverage.py:489`); cover sound is muted at `:300`.

`media_pipeline/application/compile_source.py:22` transfers exact source/timeline bounds, links,
fades and frame counts. Compiler validation checks linked source-to-timeline offsets
(`edit_plan_compiler/domain/validation.py:169`) and dependent edit IDs/versions (`:82`). A link
offset becomes critical only above one timeline frame. Tighter audio correctness requires more
than that existing structural tolerance.

All source paths in this report are under `src/media_house/modules/`.

## Dependent media

| Component | Existing behavior | Remaining proof required |
| --- | --- | --- |
| Corresponding picture | Shared pieces and cursor ripple with dialogue | Rendered source mapping and backend rounding at every join |
| B-roll | Placement derived from edited pieces; can span narration joins | Preserve visual event/story anchors; review coverage after any accepted change |
| Captions | `caption_engine/domain/hearing.py:68` maps words through retained audio spans; clipped words flagged | Regenerate after edits; ensure every accepted retained word maps once and sidecars match final render |
| Subtitles | Compiler `domain/engine.py:661` copies SRT/VTT from caption plan | No stale sidecar reuse after a cut or boundary adjustment |
| Music and SFX | Plans use edited view; timeline automation carries ducking/fades | Musical phrase continuity, hit timing and soundtrack rebuild after duration changes |
| Transitions | Plan compiled against edited boundaries and source handles | Actual renderer support, safe handles, no unintended duration change |
| Scene/story duration | Shared edited layout defines section positions | A dramatic pause cut can alter story even when all clocks agree |
| Manual Resolve edits | Synchronization/reconciliation and review state exist | Preserve manual work; review conflicts instead of full rebuild by default |

`media_pipeline/application/layer4_inputs.py:687` uses sound placements for captions and avoids
double-captioning linked picture/sound. The task graph generates Layer 4 plans before compilation
(`media_pipeline/domain/plan.py:47`). These existing dependency/version checks should be extended,
not replaced by separate pause-edit storage.

## Clock and format risks

Inspection carries packet timings, timebases and stream offsets. Analysis preparation uses the
selected stream's known origin when available, with fallback probing only for missing facts.
`audio_intelligence/application/prior_inspection.py:16` and Audio Improvement's equivalent clamp
negative relative offsets to zero. This behavior needs explicit negative-origin/priming fixtures;
the clamp is not evidence that all real clocks align.

Editor ranges avoid fixed source-frame indices for VFR. Resolve `_file_fps` nevertheless uses
nominal frame rate without checking the variable-rate flag (`resolve_adapter/application/views.py:163`).
Compiler VFR status is a warning at `edit_plan_compiler/domain/validation.py:300`. Nominal fps
cannot reconstruct arbitrary source PTS. Require proven conform mapping or flag execution
unsupported for an unverified VFR trim.

Half-up versus half-even rounding and independent mixer start/length rounding can move boundaries
by one unit at exact ties. Frame quantization of raw Resolve audio loses subframe positions
(`resolve_adapter/application/views.py:219`). Sample-accurate baked audio can avoid that raw audio
placement loss, provided its source-to-picture mapping is correct.

Enhancement assumes a fixed 25 ms afftdn latency correction (`audio_improvement/infrastructure/ffmpeg_stages.py:90`).
Measure the installed filter and decoded output on impulses and speech before relying on that
assumption across versions. Encoder delay, padding, resampling and source stream offsets require
separate accounting. Source originals must remain available and unchanged.

## Resolve, mixing and final validation

Resolve scripting uses `startFrame`, `endFrame`, `recordFrame`, then links items
(`resolve_adapter/infrastructure/scripting.py:450`, `:493`). Translation reports fade/ducking
requests NOT_APPLIED and assigns them to Audio Mix (`domain/translate.py:346`). Delivering only
the raw Resolve render can therefore differ from delivering picture with the baked mix.

`media_pipeline/application/executors.py:1960` attaches a separately rendered mix. Attachment
rejects picture/mix duration disagreement above .1 s (`audio_mix_engine/application/attach_mix.py:61`).
Equal durations can still conceal local shifts, duplicated or missing speech, and wrong clips.

QC uses .1 s stream-sync and .15 s duration tolerances
(`quality_control/domain/profile.py:37`). `domain/checks_render.py:182` checks global stream
offset/duration. Export validation also inspects file timing. Neither is a local audiovisual
speech-alignment detector. The historical graphics/transient script explicitly permits chance
matches and cannot establish lip sync.

## Proposed invariants and validation matrix

An accepted edit must produce one authoritative retained-source map used by picture, dialogue,
captions, overlays and soundtrack anchors. Deleted source intervals must have no surviving
speech caption; retained meaningful words must occur once per declared retained occurrence.
Intentional cold-open or recap reuse must be explicit. Invalidate all dependent plans
when approval or boundaries change. Stable IDs and versions bind review to the exact source and
timeline, not merely a filename.

Verify actual final files at the first join, every risky join, scene boundaries and late timeline
positions. Include visible plosive onsets or other known audiovisual events where material exists.
Measure global origin and local offsets separately. Preserve intentional J/L cuts as declared
offsets rather than falsely reporting them as defects.

| Test dimension | Required cases | Current status |
| --- | --- | --- |
| Timebase | 25, 30, 30000/1001 fps; 44.1/48/96 kHz; mixed rates | Synthetic bookkeeping tests exist; full reference render matrix not executed |
| Source clocks | Positive/negative origins, VFR, packet gaps, encoder priming | Inspection facts exist; per-cut end-to-end proof missing |
| Editing | Repeated trims, J/L cuts, B-roll crossing joins, manual changes | Domain tests exist; no new listening/sync approval |
| Delivery | Raw Resolve versus baked mix; captions and music | Different capabilities observed; final media comparison pending |
| Reversibility | Reject/adjust/restore cut and all dependent tracks/plans | Existing revision rollback does not fully restore transitions/tracks/specification |

No production timeline or Resolve project was opened or modified for this audit. Existing final
video files were located, but their audio and complete visual synchronization were not listened
to or approved by a human during this investigation.
