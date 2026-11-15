# Improved audio editing architecture

Status: proposed, not implemented. The design reuses the modular monolith, Media Library,
inspection/transcript caches, timeline compiler and existing review/revision system. It introduces
no parallel media database and requires approval before production changes.

## Core decision

Separate **measurement**, **editorial intent**, **candidate review**, **accepted edit compilation**,
and **rendered-result validation**. Today, a review label can describe a trim whose removal is
already baked into placements. The accepted timeline must instead preserve source until that
specific change is authorized and validated.

```mermaid
flowchart TD
    A[Media Library source and inspection facts] --> B[Reusable acoustic and transcript evidence]
    B --> C[Candidate detection with boundary uncertainty]
    D[Source profile, speaker preference, story and protected intent] --> C
    C --> E[Version-bound review candidates]
    E --> F{Authorized and validated?}
    F -->|No or uncertain| G[Preserve original in executable timeline]
    F -->|Yes| H[Accepted edit decision map]
    H --> I[One mapping for picture, dialogue, captions and soundtrack anchors]
    I --> J[Capability-aware compiler and renderer]
    J --> K[Rendered waveform, content, sync and human listening checks]
    K --> L[Accepted derived result with provenance]
    K -->|Failure| M[Restore prior accepted state and invalidate dependent plans]
```

## Responsibilities and permitted dependencies

| Owner | Proposed responsibility | Reuse and boundary |
| --- | --- | --- |
| `media_inspection` | Stream/packet clocks, channels, sample rate, fps/VFR and technical continuity | Existing inspection contract/cache; probe minimally only when missing |
| `audio_intelligence` domain | Immutable evidence semantics, pause features and uncertainty; no I/O or Qt | Pure Python data/math; raw and refined times separately represented |
| `audio_intelligence` infrastructure | Signal/VAD/ASR/alignment adapters and local defect measurements | Reuse prepared waveform; external errors wrapped; explicit model/settings identity |
| `audio_intelligence` application | Cache/reuse evidence and orchestrate adapters through ports | No DB/Qt/infrastructure imports; exports through `application.contracts` |
| `pacing_intelligence` / `spoken_truth` | Context, protected intent, repeated-take/script discrepancies | Advisory evidence through contracts; script cannot replace recorded truth |
| `editing_intelligence` domain | Combine evidence into candidates and accepted retained-source map | Protected intent vetoes automatic shortening; no direct waveform I/O or Qt |
| `review_orchestrator` / `revision_engine` | Versioned authorization, candidate accept/reject/adjust, history and rollback | Extend existing history/permissions; confidence cannot create permission |
| `control_center` presentation | Passive waveform/preview controls and reason display | Viewmodels/application DTOs and Qt signals; no domain imports/business rules |
| `edit_plan_compiler` / `timeline_builder` | Compile only accepted source map; preserve clocks/links/approval provenance | Validate current dependencies; reject unresolved execution requirements |
| `audio_improvement` | Bounded source-aware restoration with verified bypass/rollback | Existing float pipeline and provenance; explicit chosen derived-dialogue routing |
| `audio_mix_engine` | Sample-exact audio assembly, verified handles/fades/room-tone continuity | Derived stems/mix through Media Library, no independent media store |
| `resolve_adapter` / rendering | Capability-aware execution and actual backend reporting | Frame-based limitations explicit; use baked audio where required |
| `quality_control` / `export_validation` | Actual render integrity, content/mapping/artifact and sync checks | Measured, not-checked and failed states distinct; human listening remains explicit |

Cross-module access is restricted to `application.contracts`. Domain remains pure and may use
only permitted imports. Validation of external manifests/config uses pydantic at the boundary;
domain data stays independent of it. Infrastructure implements repository/process/audio ports.
Use Python 3.13 typing, absolute imports and existing `uv`, Ruff and strict mypy tooling.

## Evidence and candidate model

Keep raw transcript, provider/alignment provenance, refined word times and uncertainty intervals.
An enum called ALIGNED is insufficient: record `provider_word`, `forced_alignment`, `interpolated`,
`segment_estimate` and any subsequent acoustic refinement separately. Record missing or disputed
words without claiming silence.

A candidate contains exact source interval and sample indices; duration; physical and intent
classes; confidence/calibration identity; reason and expected impact; prior/following word IDs;
detector measurements; protected spans; selected action and allowable boundary windows; affected
picture and dependent elements; source/config/model fingerprints; proposal version; approval and
validation state. Candidate ID must remain stable for identical evidence/config and change when
source/boundaries/intent materially change.

Store versioned documents/derived assets through existing Media Library contracts. Use existing
review audit entries for decisions; no new SQLite schema is assumed for the first slice. If a
later compatible document change needs a schema migration, propose it separately with rollback.

## Proposed decision rules

1. Explicit user/source-profile preferences and protected story/intent spans take precedence over
   generic duration/lexical cleanup. Intentional silence and necessary breathing are preserved.
2. A missing transcript word is not evidence that no one spoke. Union uncertain speech and aligned
   word guards conservatively. Detector disagreement routes to review.
3. Physical silence only generates a candidate. Removal needs reviewed editorial value and safe
   boundaries; long duration alone cannot authorize it.
4. Stuttering, repetition, fillers, breaths and quiet ambience are preserved unless an applicable
   user preference and contextual review authorize the specific modification.
5. ASR/script discrepancy flags possible error or ad-lib. Never rewrite, synthesize or replace
   meaningful recorded speech automatically. Retain originals and alternative takes.
6. High-confidence low-risk automation is possible only under an existing current automation grant,
   experimentally calibrated policy and successful technical validation. Until calibration exists,
   context-sensitive removal remains review-only. No new numeric cutoff is declared safe here.
7. Rejection, stale evidence, changed boundaries or unknown required checks preserve the accepted
   original and invalidate dependent execution artifacts. A proposal can be rendered as a labeled
   preview, but must never silently become the accepted timeline.

## Review workflow

Reuse current proposal/history interfaces and add a dedicated speech candidate view. The application
supplies waveform levels, immutable context references, source/timeline mapping and reasons. Passive
Qt widgets show classification, uncertainty and exact boundaries. A reviewer can audition original
context, proposed join and level-matched processed context; accept, reject, adjust, restore, and
compare A/B. Retain enough context to hear phrase rhythm, not merely the gap itself.

Playback and waveform extraction belong behind application ports with infrastructure adapters.
Check installed playback capabilities first; PySide6 Essentials does not itself justify assuming
every optional Qt media backend exists. A missing player/decoder must be an explicit unavailable
state. Do not install another Qt package or silently use external playback without the required
approval. The current `NoPreview` default must not be presented as an auditioned result.

Boundary adjustment creates a new candidate version and invalidates the previous approval. Batch
approval must state the included class/risk and preserve exclusions. Record active correction time
without counting passive waiting as editing effort. Source restoration must recover dependent
captions, music, transitions, track state and timeline specification, not merely clip spans.

## Precision and restoration

Use half-open intervals and one endpoint quantization policy. Derive sample lengths from rounded
endpoints; avoid repeated float conversions. Map VFR picture by decoded PTS or an existing verified
conform map. Preserve intentional J/L offsets explicitly. Render/sample-test encoder priming,
denoiser latency and resampling under the actual installed versions.

For joins, constrain refinement to verified nonspeech handles outside protected boundary margins.
Check every retained channel. Zero crossing/slope and spectral evidence refine a safe window;
they do not decide semantic safety. Real crossfades require available overlapping handles and
declared duration accounting. Where room tone is required, use approved source-derived ambience
with provenance; never loop a recognizable word/breath or invent missing meaningful speech.

Enhancement should be selected explicitly per source/profile. Reuse inspection, process float32
working audio, skip already good material, bound stages and verify duration/content. Route the
chosen derived audio into dialogue by explicit lineage/clock mapping rather than merely recording
its ID in task facts. Required final validation failure must not become a publishable pass.

## Caching, determinism and failure policy

Fingerprint source content, selected stream/channel, clock/conform map, source profile, preparation,
all detector/model/checkpoint versions, settings, word refinement, intent/policy version and accepted
decision history. Keep measurement caches independent of editorial decisions. Changing a review
decision recompiles dependent plans without retranscribing unchanged source.

Missing prior inspection permits the minimum fallback probe; missing model evidence permits a
conservative deterministic/review path, not a fabricated probability. Model/runtime failures and
unknown checks remain visible. Cancellation must leave the previous accepted state intact. Do not
claim untested GPU/provider runs are bit-identical merely because temperature is zero.

## First slice and stop condition

After reference baseline evaluation and controlled comparison, the first approved patch should
enforce full protected-pause preservation and fail-closed approval
at the candidate/accepted-plan boundary. Reuse existing contracts; avoid changing detectors,
restoration, dependencies, schemas or production prompts. Stop once cross-contract regression tests
prove unapproved candidates cannot alter executable media, existing paths remain compatible, and
architecture/affected checks pass. Broader optimization then depends on real labels and listening.
