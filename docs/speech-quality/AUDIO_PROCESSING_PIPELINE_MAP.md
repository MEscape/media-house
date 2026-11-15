# Audio processing pipeline map

Status: observed source wiring, 2026-11-14; proposed changes are in the architecture report.
Paths below are under `src/media_house/modules/`.

## Actual default analysis and editing path

```mermaid
flowchart TD
    A[Original registered asset] --> B[Media Inspection and library cache]
    A --> C[Shared prepared PCM16 mono 16 kHz]
    B --> C
    C --> D[WhisperX: pyannote VAD, ASR, forced alignment]
    C --> E[Praat, RMS, loudness, binary activity, impulses]
    D --> F[Raw transcript derived document]
    F --> G[Fusion: activity-based word snapping]
    E --> G
    G --> H[Word gaps, features, pause and editing signals]
    H --> I[Content, story, alignment and pacing facts]
    I --> J[Editor decisions and retained source pieces]
    J --> K[Linked picture and dialogue placements]
    K --> L[Captions, B-roll, transitions, soundtrack plans]
    L --> M[Compiler and built timeline]
    M --> N[Optional final mix]
    M --> O[Optional Resolve execution and picture render]
    N --> P[Attach baked mix to picture]
    O --> P
    P --> Q[QC and export validation when requested]
    A --> R[Optional Audio Improvement]
    R --> S[Enhanced derived asset recorded in task facts]
```

There is intentionally no observed default edge from the enhanced asset to analysis or dialogue
source selection. `media_pipeline/application/executors.py:801` records `improved_asset_id`;
`:838` sends the original ID to analysis. The heading at `:800` explicitly documents this gap.

The graph combines relevant possible stages. Actual task requests determine whether mixing,
Resolve, rendering and file QC occur. A successful analysis-only run proves none of those stages.

## Entry points and ownership

| Entry | Real orchestration | Outputs and reuse |
| --- | --- | --- |
| Standalone transcription | `audio_intelligence/application/transcribe_audio.py:102` | Prepared audio and raw transcript in Media Library |
| Standalone acoustic analysis | `audio_intelligence/application/analyze_audio.py:145` | Reuses raw transcript/prepared waveform; stores measurements and fused timeline separately |
| Missing analysis requested by another module | `content_intelligence/application/analyze_content.py:381`, `:459`; `audio_visual_alignment/application/resolver.py:243` | Existing contracts can request analysis; inspect cache before running engines |
| Standalone enhancement | `audio_improvement/application/improve_audio.py:174` | Original preserved; derived working/delivery assets and provenance |
| Explicit enhancement then analysis | `tests/integration/audio_improvement/test_pipeline_with_audio_intelligence.py:155` | Integration capability; differs from default pipeline wiring |
| Full production pipeline | `media_pipeline/application/executors.py:697` executor table | Asset tasks and edit-wide tasks, each with explicit dependencies |
| Editorial assembly | Same `:1236`, editor `domain/engine.py:226` | Decisions, trims, exact retained pieces and placements |
| Compilation and build | Same `:1826`, `:1891`; `compile_source.py:22` | Versioned timeline specification/build |
| Mix and Resolve | Same `:2105`, `:2221` | Optional stems/final mix and external timeline |
| Baked delivery | Same `:1960`; `audio_mix_engine/application/attach_mix.py:61` | Separately rendered mix attached to picture, registered as derived media |

## Processing order and precision

1. Resolve source facts through Media Library and inspection contracts. Missing facts permit a
   minimal probe; existing facts must be reused.
2. Select the configured stream and prepare analysis PCM16. This is an analysis representation;
   it is not the precision format of the final mix.
3. Transcribe and measure independently. WhisperX's neural VAD selects recognition chunks;
   application speech activity is independently inferred from RMS and Praat.
4. Fuse: adjust word times using the activity mask, then derive gaps, features and scores.
5. Analyze content/story/pacing. Their contextual verdicts are advisory to the editor.
6. Build retained source pieces. Pause/filler/stumble cuts already change pieces at this point.
7. Assemble linked audio/video placements using one rational timeline cursor.
8. Generate dependent plans from the resulting placements. Captions use retained audio mapping.
9. Compile with edit-version guards. This boundary currently carries placements but not review
   executability, so downstream code cannot reconstruct which trims were only suggestions.
10. Render audio in float working space and picture through the requested backend. Resolve's
    raw clip operations do not apply the planned dialogue fades/ducking.
11. Attach the baked mix when requested. Duration agreement is necessary, but insufficient for
    local lip sync, preserved speech or artifact-free joins.
12. Validate actual files. Structural checks and loudness/silence readings do not replace listening.

## Caches and invalidation

`media_library/domain/values.py:363` fingerprints source, operation, version and canonical config
using SHA-256. `media_library/application/derived_assets.py:27` is the existing derived-media
registration path. `derived_documents.py:91` loads shared documents and rejects missing/unreadable
cached files. Do not introduce a second media or analysis store.

Separate prepared-audio, transcript, measurement and interpretation caches allow changing
interpretation without rerunning expensive transcription. Preserve this separation. Current
WhisperX identity does not explicitly fingerprint VAD settings/model revisions; snapping defaults
are also outside `AnalysisConfig.min_silence`. Those omissions require a future identity audit.

## Error and review paths

No audio and unsupported inputs are explicit outcomes. Default unavailable forced alignment fails
rather than silently promoting estimates. Optional diarization and other unavailable stages must
retain their status. Infrastructure adapters wrap external errors; cancellation propagates.
Enhancement rolls back individual stages on measured regression, but final delivery checks can
fail as warnings while output is still registered. QC can mark failed measurements skipped.

Review-needed trims are added after pieces encode the removal
(`editing_intelligence/domain/assemble.py:746`). The issue at `domain/engine.py:879` is a
recommendation, not a preservation gate. Final-export authorization exists independently; it
does not restore semantics discarded at compilation. This gap is the first proposed repair.
