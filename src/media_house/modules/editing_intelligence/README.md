# Editing Intelligence

Turns a validated **story plan** and the stored analyses of its recordings into one **edit plan**: what to
keep, cut, shorten, reorder and cover, as exact source ranges placed on a backend-neutral timeline. It
**decides and explains; it never edits media, builds a tool-specific timeline or names a backend**. A later
stage compiles the plan.

```
media_inspection  audio_intelligence  video_intelligence  content_intelligence  audio_visual_alignment
        \                 |                  |                    |                     /
         +----------------+------ stored results (read) ----------+---------------------+
                                             |
story_architecture ----> editing_intelligence ----> edit plan ----> (later: compiler, timeline, backends)
```

## Public API (`application/contracts.py` is the only importable file)

```python
planner = container.resolve(EditPlanner)  # blocking: run as a job
result = planner.execute(
    PlanEditCommand(
        (asset_id,), EditConfig(profile="talking_head", target=TargetDuration(high=90.0))
    ),
    ctx,
)
plan = result.value.plan  # EditPlan (typed, immutable); result.value.created is False on a reuse

for clip in plan.track(TrackKind.VIDEO):  # main picture layer; layer 1 holds cover footage
    clip.source, clip.timeline_start, clip.timeline_duration
for d in plan.decisions_for(Action.CUT):  # why, how strongly, how safely
    d.rationale, d.signals, d.executability, d.evidence
plan.issues, plan.checks, plan.constraints  # what to review, what could not be checked

EditCatalog.latest(asset_id, profile="talking_head")  # newest stored plan, nothing recomputed
EditCatalog.history(asset_id)  # every plan ever made, newest first
```

`PlanEditCommand(asset_ids, config, story_format, story_plan, acquire, project_id, overrides, carry_overrides,
use_audio, use_video, use_alignment, content_analyses, audio_timelines, video_analyses, alignments)`.
Results the caller already holds are used as given; everything else is READ from its owner's catalog.

## What it reads, and what it never does

| Input | How obtained | If absent |
| --- | --- | --- |
| Story plan | supplied, else newest stored for the recordings (`StoryCatalog`); `Acquire.REQUEST` asks `StoryPlanner` | `Err(MissingStoryPlan)`; never a silent fallback |
| Content analysis (sentences, scores, dependencies) | supplied, else `ContentCatalog` | the story's beats become coarse units; every decision is a suggestion |
| Audio timeline (words, pauses, events, emphasis) | supplied, else `AudioCatalog` | no pause/filler trims; cut points rest on sentence times, flagged |
| Video analysis (shots, continuity, usability) | supplied, else `VideoCatalog` | no cover footage qualifies; continuity is `None` |
| Alignment (speaker visibility) | supplied, else `AlignmentCatalog` | visibility unknown, noted |
| Inspection (duration, frame rate, VFR, streams) | stored only (`InspectionCatalog.find`, never probes) | no frames offered; ranges unchecked against the end |

The story plan is validated (`story_architecture.validate_plan`) before use; an invalid one is
`Err(InvalidStoryInput)`. It transcribes, analyses, aligns, probes and renders nothing (an architecture test
forbids the owners' analysers and `ProcessRunner`).

## Time conventions (`domain/timing.py`)

* **Source time** is exact seconds on the recording's container timeline (the alignment's common clock): a
  float from upstream becomes the nearest fraction with a denominator up to a million, stored as `Rational`.
* **Frames** are *derived*: `floor`/`ceil(seconds * fps)` on a constant, known frame rate. For variable or unknown
  rate no frame is offered. **Samples** are `round(seconds * sample_rate)`.
* Ranges are half-open `[start, end)`.
* `Precision` says where a time comes from: `frame_exact` (a shot boundary), `word_aligned`, `segment_aligned`,
  `sentence_span`, `estimated`. Only a shot boundary is frame-exact; nothing else claims frame accuracy.
* **Timeline time** is exact seconds from the start of the edit; timeline frames (at `plan.timebase`, the most
  common constant rate of the recordings, else an assumed 30 fps that says so) are rounded.

## The plan (`domain/model.py`, schema version 1)

`EditPlan`: ids and version/`supersedes`, `story` ref, `profile`, `timebase`, `sources`, `decisions`, `placements`
(clips on tracks/layers), `audio_bridges`, `coverage`, `effect_requests`, `constraints`, `issues`, `checks`,
`structural_proposals`, `pacing_notes`, `duration`, `confidence`, `inputs`, `stages`, `provenance`, `warnings`,
`limitations`, `overrides`.

* **Decision** = action (`keep cut shorten extend reorder emphasize cover reaction preserve_audio bridge_audio
  request_effect`), source range, section/beat, separate **signals**, `executability`, rationale, evidence refs.
* **Signals** are distinct and never merged: `keep`, `cut`, `shorten`, `reorder`, `cover_need`,
  `cut_point_confidence`, `continuity_risk`, `narrative_risk`, `engagement`. Each is strength of evidence in
  [0, 1] (not a probability) or `None` with a reason. **Missing is never zero.**
* **Executability**: `executable` only when meaning and boundary safety are established (a filler sentence, a recorded
  copy of kept material, a confirmed silence trim on forced-aligned words, specific cover footage with a
  non-negating passage). Any removal of content is `needs_review`; `unresolved` means evidence is missing.
* **Placements** are clips with separate source and timeline time; picture and sound of a run are linked clips with
  the same range and place. Cover footage sits on layer 1; a cutaway spanning a cut in the speech is an explicit
  `AudioBridge` (J/L). Overlap on one layer without a bridge is a validation error.
* **Requests** for later stages (`EffectRequest`: transition, graphic, music cue, reframe) state intent and timing,
  bounded per minute; nothing is designed here.
* **Validation** (`domain/validation.py`): errors (invalid range, unknown reference, order violated, essential or its
  qualification dropped, overlap/gap, inconsistent duration, unsupported concept) make the plan invalid and it is
  never stored; warnings, recommendations and unresolved items are kept. `checks` lists what was verified and what
  could not be (`not_checked`: black frames without video analysis, silence at joins, rendered sync).

## How the plan is made (`domain/engine.py`, pure)

1. **Units** (`units.py`): sentences in story order, with section, beat function, spoken extent. **Hard constraints**
   (key information and qualifications, context a section needs, question/answer, premise/payoff, the profile's
   protected functions) make a sentence unremovable.
2. **Judgement** (`judge.py`): a sentence is proposed for removal only if unprotected, `cut` reaches the profile
   threshold and beats `keep` by a margin; filler, greeting, repeats that add nothing, a repeat the story marks,
   content removal score, false starts. Dependencies are then restored (`requires_context`, depended-on segments,
   qualifiers); an essential section is never empty. A person's overrides are applied here.
3. **Target length** (`tighten.py`): optional/repeat passages by lowest `keep`, then (proposal; applied only with
   `allow_structural`) an unneeded supporting section. Essential material is never removed to meet a target; a miss is
   reported (`unmet_constraints` for a hard target, a warning for a soft one).
4. **Assembly** (`assemble.py`, `cutpoints.py`): runs of adjacent kept sentences; silence over the profile limit and
   isolated fillers are trimmed (kept: pauses before emphasised words or payoffs, gaps with laughter or breath); cut
   points sit in the silence, never inside a word, on a shot boundary or frame when one fits, with confidence and
   alternatives; a section change splits a run with no cut.
5. **Cover** (`coverage.py`): the story's visual opportunities; candidates must exist in the video analysis, not be
   the shot on screen, be usable, show no speaking face, be long enough; a passage that negates or doubts what it
   names (or a weak association) makes it a suggestion. **Continuity** (`continuity.py`): measured between neighbouring
   shots, heuristic inside one shot, `None` elsewhere. **Effects** (`effects.py`) and **pacing** (`pacing.py`): the baseline section notes, replaced by the ranked
   recommendations of the stored pacing analysis when there is one (see "Pacing input").
6. **Cold open**: the story's recommended opening plays first when it is not the natural start.

## Profiles (`domain/profile.py`)

`generic`, `top_n`, `product_introduction`, `review`, `unboxing`, `talking_head`, `tutorial`, `interview`, `podcast`,
`documentary`, `short`, `montage`. A profile is data: pause limits, filler/repeat policy, protected story functions,
cover appetite, effects budget, whether jump cuts are part of the style. It never switches off a hard constraint.
`keep_unconfirmed_gaps` (on in `top_n`, `unboxing`, `review`, `product_introduction`) keeps a long gap between
words that is NOT confirmed silence: a loud gap is footage (a firework test between two comments). Silent gaps are
still shortened.
Default: the profile named like the story's format, else `generic`. Pass your own `EditingProfile` for one run.
`TargetDuration(low, high, mode)`: `soft` (preference) or `hard` (constraint); without one, the story's target is a
soft preference.

**Pause classes.** A shortened pause is classed (named in the trim's reason and in a `profile_rule` evidence
whose `detail` is the class): inside a sentence (`pause_keep`), sentence boundary (`sentence_keep`), after a question
(`question_keep`), before a reveal (`reveal_keep`: emphasis, payoff/turning point, a meaningful pause, and a figure
where the profile sets it) and a sentence boundary with a breath (the breath is cut; one that starts closer than
`min_tail` to the word stays, plus 40 ms, at most 350 ms). At least `min_tail` stays after a word and `min_lead`
before one (the word-timing guard is the floor). Unset classes use `pause_keep` split evenly, so only
`creator_ranking` (0.10 / 0.15 / 0.25 / 0.35 s, 60 / 40 ms) behaves differently.

**Lexical guards.** A doubled intensifier ("very very"), a repeat with emphasis or pitch movement, an answer word
("ja", "genau", "okay": the whole sentence, or opening one after a question), an emphasised filler sentence and a
restated figure whose digits the transcript does not confirm are `needs_review`, never cut unreviewed. A filler is
executable only when its own time was measured (per-word provenance). `EditConfig.conform_cuts` (the script
conform's abandoned takes): an exact retake is cut automatically (`script conform retake`), a possible one is a
proposal; neither is restored as context.

## Manual overrides, cache, history

`ManualOverride(decision_id, KEEP|CUT, note)` (decision ids are `dec:<asset index>:<unit id>`) replaces the automatic
decision, is marked `origin=manual`, and is **carried through replans** of the same recordings and profile unless the
caller replaces it or sets `carry_overrides=False`. If a manual decision removes something the story needs, the
validation warns; it does not overrule the person. `SHORTEN` keeps the sentence and authorizes its trims, even in a
protected pause; `KEEP` keeps the sentence and the pause before it whole (no trim).

**Protected and proposed removals.** Heard laughter, speech the transcript missed and a person's `KEEP` are never
cut into. A pause before an emphasis or payoff keeps a short beat (the chosen style, no approval needed). A removal
that is `needs_review` (a trim, or a whole-sentence cut) is a **proposal**: `Trim.applied=False`, or the sentence kept
with `Decision.proposal=cut`; the placements keep playing it. It runs when a person's `ReviewApproval` approves (or
adjusts) it, keyed by `Trim.key` / `Decision.review_key` (recording, exact range, kind) and fingerprinted with
`Provenance.inputs_fingerprint` (a verdict on changed evidence is ignored and reported), or when
`EditConfig.accept_review_trims` accepts every proposal (`review="accepted by run policy"`). `EditReviewer`
(`ReviewEdit`) records approve / reject / adjust / restore by replanning; verdicts are carried like overrides.
The plan stores how it was asked for (`EditPlan.request`: the whole `EditConfig`, story format, recordings and input
switches), so the review queue's command replans exactly that request and a verdict changes only its removal. A plan
stored before requests were recorded replans with its profile and story format only; `ReviewQueue.inexact` says so.

The plan is a derived Media Library document of the first recording (`document_type: edit_plan`). Its fingerprint
covers the story (id, version and every fact the editor reads), the identity of every analysis used, the whole
configuration and profile, the overrides, any advisor and the editor/schema/vocabulary versions; time, job and device
are not in it. A hit returns with no work. Any other key makes a **new** plan with `plan_version` and `supersedes`;
earlier plans are never changed. Bump `EDITOR_VERSION` when a rule or threshold changes. Decisions are computed per
sentence, so changing one override changes only that decision and its neighbours' boundaries.

## Pipeline

Opt-in task `edit_plan` (`--stages edit_plan`, `--edit-profile`, `--edit-target`, `--edit-target-hard` in
`scratch/run_pipeline.py`): light lane, **needs `story`**, wants alignment, video analysis and inspection, runs on
the in-memory upstream results with `Acquire.STORED`. It is not in the default stages: it is a decision that only
means something with a chosen profile and target, so a default run does not store a plan nobody asked for. `partial`
when a hard constraint is not met. The pipeline is per asset, so it plans the edit of one recording's story; a story
of several recordings is planned through `EditPlanner` directly (`story_plan=` with several source assets).

## Pacing input (`pacing_intelligence`)

The editor reads the stored pacing analysis for the story's anchor recording through `PacingCatalog` (or receives one in
`PlanEditCommand.pacing`; `use_pacing=False` ignores it). It is evidence, never an order: `application/views.pacing_facts`
reduces it to `PacingFacts` (pause verdicts with the length to keep, ranked advice, sections to tighten). An analysis of
another recording is ignored and recorded as such. The facts' identity is part of the cache key, so a changed analysis
makes a new plan version, and the input is recorded as `InputRecord(kind="pacing_analysis")`.

* A pause the analysis calls *meaningful* is kept, with a note saying why.
* A pause it calls *dead air* or *long* is tightened to the length it proposes, below the profile's own limit; the editor's
  checks still apply (a pause before a payoff is never trimmed) and the trim is `needs_review` unless the editor confirms
  the silence itself.
* A reveal it wants held is extended where the recording has room (decision `extend`).
* Sections it wants tightened are proposed for cutting first when a target length must be met.
* The remaining advice is passed on as ranked `PacingNote`s (`level="pacing"`, at most 25); the baseline section notes are
  then skipped. Stage `pacing` is `ok`, or `not_available` with the baseline in force.

## B-roll input (`broll_intelligence`)

The editor reads the stored B-roll analysis for the story's recordings through `BrollCatalog` (or receives one in
`PlanEditCommand.broll`; `use_broll=False` ignores it; an analysis of other recordings is ignored and recorded).
`application/views.broll_facts` reduces it to `BrollFacts` (its identity is part of the cache key; input record
`broll_analysis`, stage `broll`):

* For a story visual with candidates, they come FIRST (best first) and the alignment's same-recording shots stay as
  fallbacks. A candidate B-roll found to satisfy the need has grade `broll_direct` (can be `executable`); an illustrative
  one is `broll_illustrative` (always `needs_review`, with B-roll's caution on the cover). Every candidate is still
  validated against the video analysis like any other.
* Footage of OTHER recordings is loaded as cover evidence (video analysis of the version that was analysed, attributed
  to the original asset), judged, placed on layer 1 and named in `plan.sources`. It never joins the story: timebase,
  units and cuts use the story's recordings only.
* The suggested part of the shot (`hint_start`/`hint_end`, estimated) is honoured as far as the shot, its settling head
  and the cover length allow. When the story gives a section as a visual's source, the statement B-roll found inside it
  narrows the covered passage.
* Satisfied B-roll places the story did not name become `PacingNote(level="broll")` (at most 15); they are not placed.
* `shot already on screen` is now judged only against shots of the passage's OWN recording (it previously compared the
  times of any recording, which refused all other-recording cover).

## Framing input (`reframing_intelligence`)

`reframing_intelligence` recommends a crop per SHOT for one target format; the edit places RANGES of recordings. The editor reads
the stored analysis (`ReframingCatalog`, `PlanEditCommand.reframing_target` picks the format, or `PlanEditCommand.reframing`, or
the pipeline payload; `use_reframing=False` ignores it). `application/views.framing_facts` reduces it to `FramingFacts` (per shot:
strategy, feasibility, executable, and for the shots it could not serve well why, with the first alternative it named; its identity
is part of the cache key; input record `framing_analysis`, stage `framing_analysis`). `domain/framing.py`:

* Every picture clip gets a `FramingRef` per recommendation its source range overlaps (id, analysis id, target, strategy,
  feasibility, executable, the part of the range it covers, in source seconds). The crop and keyframes are NOT copied: a timeline
  stage fetches them by id from the analysis (the one place they are stored).
* A clip whose range no crop serves (`unreframeable`/`fill_treatment`/impossible), a soft crop (`low_quality`) or an uncertain one
  (missing evidence) becomes an editing issue (`IssueKind.FRAMING`, warning / unresolved) and a `PacingNote(level="framing")`
  (at most 15). Nothing is applied: the editor keeps the clip it chose and says what the framing recommendations make of it.
* Sound clips carry no framing. A range the analysis does not cover carries none.

## Continuity input (`continuity_intelligence`)

`continuity_intelligence` judges the cuts of a PROPOSED edit, so it runs after a plan exists (opt-in `continuity` task)
and the editor reads its stored result on its NEXT planning, through `ContinuityCatalog` (or
`PlanEditCommand.continuity`; `use_continuity=False` ignores it). `application/views.continuity_facts` reduces it to
`ContinuityFacts` (a verdict per judged cut, notes for surfaced findings; its identity is part of the cache key; input
record `continuity_analysis`, stage `continuity_analysis`):

* A cut the analysis judged gets its risk as a MEASURED `continuity_risk` signal (reason: the analysis' finding), which
  replaces the baseline guess for that cut. A cut it could not judge, or never saw, keeps the baseline. Cuts are matched
  by source place (recording, where the outgoing clip leaves, where the incoming one resumes).
* A cut whose risk reaches the profile's review level gets an editing issue (`IssueKind.CONTINUITY`).
* Surfaced findings with their best repair become `PacingNote(level="continuity")` (at most 15). Nothing is applied: a
  repair belongs to the editor's own checks or to a person.
* A finding a person rejected is not a risk; one the analysis rates probably deliberate is information, not a note.

`EDITOR_VERSION` is 4.

## A Short that tells one story (`domain/narrative.py`, `ExcerptMode.NARRATIVE`)

A Short is only as good as the places where two pieces meet. `condensed` picks the strongest sentences of
every item, which can leave price tags without their products. `narrative` (the default for a Short) works
on whole thoughts and on the junctions between them:

* **Thoughts and blocks** (rules): sentences that cannot be heard apart (a pointing sentence, a fragment, a
  bridge such as "Weiter geht's", a name with what is said about it and its price) form one thought; neighbouring
  thoughts about one thing form a block. A figure or a pointer without its noun *needs* the thought that names it.
* **A skeleton**: hook, one context thought, the information, the payoff, the call to action (the thought that
  says the code itself). Each part keeps to its share of the length.
* **Junctions**: every pair of neighbours is judged as it is heard (a bridge, the same name or topic, source order;
  a dangling pointer, a fragment opening, a bridge whose promise is not kept, a topic jump). A hard problem is
  repaired (the missing thought is added or the dependent thought leaves); the rest is reported as plan notes
  (`level=narrative`) with the reason, so a person sees why two pieces sit together.
* **The advisor** (`Hooks.narrative`, wired to `LlmNarrativeAdvisor` on the `REASONING_EDITORIAL` tier): sees the
  numbered sentences and returns a PRIORITY plan (hook, payoff, call to action, context, highlights, as ranges
  `s012-s015`), never seconds. The editor takes ranges from the top while they fit, opens a range that starts on a
  pointer or a fragment backwards, cuts a range that does not fit down to its essence (lines with a figure, a code
  or a name), and plays the result in story order.
* **The reviewer** (`Hooks.narrative_review`): reads the finished Short as a script, under each range the sentences
  that came right before it in the long video. It answers per range `ok`, `extend_back N` or `drop` and scores the
  Short 1-10 (hook, relevance, coherence, relationships, transitions, context, speech, progression, pacing). The
  editor applies what the room allows, gives freed room to the advisor's next ranges and reviews once more.
* Without an advisor (or when it answers nothing usable) the rules choose; without enough speech the cut falls
  back to `condensed`, then to the contiguous stretch. Proxy scores of the chosen thoughts (`NarrativeScore`) are
  facts-based and only meant to compare two cuts; the reviewer's scores are the model's opinion and are labelled so.

Unverified: the advisor and the reviewer were run on one real project (the Pyroteam Store haul) and on a
generated sentence list, with `claude-haiku-5.5` and `claude-sonnet-5.5`; no second kind of video.

## Future modules (not built)

The editor still has optional `Advisors` (`CoverageAdvisor.rank`, `ContinuityAdvisor.assess`; the narrative advisor above is the one that is wired with the others in `module.py`); an
answer is validated like any other candidate, an advisor's identity is part of the cache key, and `None` means no
opinion. No advisor is wired, no package reserves a name, and a plan without them is complete. (The former
`PacingAdvisor` was replaced by the pacing input above. `continuity_intelligence` is not wired as the `ContinuityAdvisor`:
it judges a finished proposal, so it is read as stored evidence instead.) Music and sound design, transitions, graphics, style, the compiler, the
timeline builder, the Resolve adapter, quality control and revision are other stages: the editor only *requests*
effects and states intent. A future revision stage can consume findings by passing `ManualOverride`s and a changed
configuration; nothing here compares a plan with a rendered result.

## Known limitations (unverified behaviour)

* Validated on synthetic recordings and hand-built analyses plus real Content Intelligence, Story Architecture and
  Media Library code. **No real footage, real speech/vision model or real long recording has been tested**; edit quality
  on real material is unmeasured.
* Story-based content removal remains a suggestion. The contextual speech advisor below can authorize validated
  repairs; its accuracy has not been measured on labelled real recordings. Local filler/greeting/negation cues
  still cover English and German. Semantic proposals use the recording's language without a phrase list.
* Cut-point confidence and every threshold are design-choice heuristics; they have not been calibrated on real speech.
* The editor's own continuity is shot-level; subject jumps within one shot are a heuristic. Identity, eyelines, direction
  and sound at the cut are judged only by `continuity_intelligence` (see its README) and reach the editor on a second
  pass, because the analysis judges a plan and cannot be an input of that same plan.
* Cover footage comes from the shots the alignment ranked and, when a stored B-roll analysis exists, from its candidates
  (any recording of the library). Without one, other recordings' shots are not searched. Beat/music synchronisation is requested, not computed (no music analysis exists; the pacing analysis only has an
  envelope-rhythm baseline).
* The estimated length is the sum of clips; no timeline has been compiled to confirm it.
* Planning 3 000 synthetic sentences takes about 1 s; its stored document is about 7.6 MB and reads back in about 1 s.

## Testing

```
uv run pytest tests/unit/editing_intelligence tests/unit/media_pipeline tests/architecture/test_editing_intelligence_boundaries.py
uv run pytest tests/integration/editing_intelligence   # real Media Library; needs FFmpeg
uv run mypy
```

`tests/support/edit_fakes.py` builds recordings (`talk`), video analysis (`with_video`) and stories (`story`) from a
description of sentences and gaps. No test needs a model or a network.

## Adding things

* **A profile:** add a `_profile(...)` entry in `profile.py` (its `problems()` must be empty).
* **A rule or threshold:** change it in the owning step and bump `EDITOR_VERSION`.
* **An enum member or plan field:** `values.py` / `model.py`, bump `VOCABULARY_VERSION` or `SCHEMA_VERSION`.

## Contextual speech editing audit and implementation (2026-12-01)

The audit followed preparation, transcription, forced alignment, acoustic extraction, fusion, stored analyses,
editing, compilation, timeline construction, and Resolve placement. Existing WhisperX alignment, Praat voicing,
RMS measurements, optional diarization, inspection timing, background jobs, and Media Library documents remain
the owners of those capabilities. Transcription and measurements already join before fusion. No new dependency,
AI transport, media cache, renderer, or storage system was introduced.

| Observed mechanism | Root correction |
| --- | --- |
| A single global noise floor marks elevated background as speech for the rest of a recording. | Track local background in bounded blocks, excluding voiced frames and nearby consonants. Limit adaptation and protect quieter voices. |
| Snapping a word stops at the first internal silent interval and discards later spoken material. | Trim trailing inactivity only; retain speech on both sides of an internal pause. |
| Global forced-alignment status hides individual interpolated words and speaker changes. | Preserve per-word timing and speaker identity through editing facts; validate each affected word. |
| Near-pure long pauses hide brief untranscribed speech behind an average silence ratio. | Inspect acoustic runs independently of the average ratio, including runs of 200 ms. |
| Looking away can shorten a word without evidence that speech stopped. | Require measured silence; gaze alone cannot truncate speech. |
| German rejection markers and shared tokens cannot recognize fully reworded corrections or rejected introductions. | Add a contextual semantic advisor using stable word IDs, preceding context, and lookahead. Lexical repair/repetition rules remain review suggestions. |
| Review-only trims still split the playback timeline. | Record suggestions separately and apply only executable trims. Preserve manually kept words and successful replacements. |
| A baseline redundancy decision can drop the successful correction before trimming. | Protect independently validated replacement words before story judging and duration tightening. |
| Fallback AI results can permanently occupy a successful-plan cache key. | Store incomplete semantic plans separately; retry while preserving prior documents. |
| A fallback transcript can occupy the preferred transcription engine's cache key. | Include engine identity and store actual fallback results separately. Prepared audio remains reusable. |
| Half-frame rounding differs between editing, compilation, construction, and Resolve placement. | Use the same half-up convention, including compiler sections and validation. |
| Independently rounded source audio can be one frame shorter than the linked picture slot. | Match normal-speed audio to the timeline slot; preserve explicit retiming. |

### Semantic service and safety boundary

`Advisors.speech` is wired to `LlmSpeechAdvisor` through the existing `TaskTextGenerator` and
`REASONING_EDITORIAL` route. Existing configured models, schema failover, budgets, request caching, and Media Library
provenance are reused. The actual job cancellation token reaches the request. Disabled or unavailable AI keeps
speech and reports `speech_semantics` as unavailable; incomplete contextual analysis never supplies partial cuts.

Each request owns 160 central words with up to 80 words of context on each side. Ownership prevents duplicate
proposals at window boundaries. Full adjacent-statement context is intentional: a correction need not contain a
recognizable phrase or an acoustic pause. Empty, single-word, and unaligned recordings skip semantic requests.
Repeated requests reuse the existing router cache. Repairs whose complete evidence does not fit the contextual
window remain a limitation; no claim of unlimited whole-recording understanding is made.

The response passes a strict Pydantic schema and reference validation inside the router before caching. The
current shared transport requests JSON objects; provider-native JSON Schema enforcement is not added. The domain
independently checks confidence, chronological timestamps, per-word alignment, speaker continuity, conflicting
proposals, retained replacements, manual keeps, and safe frame boundaries. Incorrect statements and failed takes
require an explicit rejection plus subsequent replacement references. Changes of opinion, quotations, intentional
repetitions, and another speaker disagreeing are not sufficient evidence for deletion. Unknown or unsafe spans
remain untouched. A gap without a safe frame boundary produces a suggestion.

`Trim` now records classification, semantic confidence, validation, replacement word IDs, padding, source range,
and evidence. Existing source-range conventions and linked picture/audio placements are preserved. Each measured
pause also receives a `PauseAssessment` with classification, confidence, actual keep/shorten action, and reason.
Contextually protected natural, thinking, or intentional pauses stay intact. Untranscribed speech is retained;
only safe silence around it may be shortened.

### Configuration and JEV assessment

The existing `EditingProfile` still controls `pause_max`, `pause_keep`, `pause_confirm`, `lead_in`, `tail_out`,
`min_auto_confidence`, and `cut_fillers`. New controls are `semantic_analysis` (default true),
`semantic_confidence` (0.92), `detect_self_corrections`, `detect_failed_takes`, and `remove_repetitions`.
They participate in the existing profile fingerprint. Custom profiles are passed through `EditConfig(profile=...)`;
the existing desktop profile selection is preserved. Individual new switches are currently configuration/API
controls, not new desktop widgets.

JEV was evaluated against the repository's existing
[model assessment](../../../../docs/model-selection/JEV_AND_HIGH_VALUE_MODEL_ASSESSMENT.md).
Its typed decisions API exists in the benchmark harness, not in the production text generator. `jg` is unrelated
code-search tooling. Existing fact-check measurements are not evidence of correction/retake accuracy. The audit
does not promote JEV to automatic cutting without labelled editorial evaluations. The configured editorial chat
route already supplies explanatory structured proposals, caching, and fallback, so it remains the production seam.

### Measured validation and remaining limits

The generated-media integration tests render the actual plan's linked source ranges using an FFmpeg test harness
and inspect streams, individual word tones, video markers, and duration. Production delivery remains the existing
Resolve backend. These results validate cut execution and timing; they do not measure a remote model's ability
to understand real speech.

| Deterministic fixture | Previous behavior | Verified behavior |
| --- | --- | --- |
| Background changes from -70 dB to -45 dB without speech | 20 seconds of false speech | 0 seconds of false speech |
| Quiet/loud voiced-speaker fixture | Global threshold cannot adapt locally | 100% fixture speech recall; 0% noise false positives |
| Word spanning two speech runs `[0, .4]` and `[.9, 1.3]` | Word truncated to `[0, .46]` | Full `[0, 1.3]` word retained |
| Render with six synthetic spoken-word tones and a long internal pause | 3.2-second longest silence | 0.4-second longest silence; all six words retained |
| Same generated render, audio/video markers | Source timing supplied independently | Maximum marker error 20 ms at 25 fps, within one frame |
| Rejected 49-Euro take followed by a 39-Euro correction | Initial take remains without a semantic decision | Actual rendered plan retains only the proposed corrected take |

Transcript fixtures cover the five requested examples, multiple retakes, the smallest stumble span, deliberate
repetition, explicit corrections, missing/interpolated/overlapping timestamps, multiple speakers, low confidence,
invalid model JSON, stale IDs, conflict resolution, contextual windows, cancellation, and cache recovery.
Model proposals in these fixtures are doubles, explicitly not a model-accuracy benchmark.

Real-world speech precision/recall, semantic false-positive rates, semantic latency/cost, and subjective editing
quality still need labelled recordings and actual configured-model runs. No new denoiser or neural VAD was added
without such evidence. Acoustic voicing/RMS fusion can still confuse music or unusual noise. Diarization is reused
when present, not inferred when missing. Exact VFR frame placement still requires a frame/timestamp map or CFR
conform; Resolve's nominal-FPS fallback does not establish exact VFR cuts. Final delivery rendering, applied audio
fades/mixes, and lip synchronization on real footage require an installed Resolve and real-media validation.

Reproduce the relevant checks with:

```powershell
uv run pytest tests/unit/editing_intelligence tests/unit/audio_intelligence tests/unit/edit_plan_compiler tests/unit/timeline_builder tests/unit/resolve_adapter tests/architecture
uv run pytest tests/integration/audio_intelligence tests/integration/editing_intelligence tests/integration/test_render_and_export_validation.py
uv run mypy --strict src/media_house/modules/editing_intelligence
```

On hosts that block the `pytest` launcher or cannot rebuild the editable package, the installed environment can
run `uv --cache-dir .cache/uv run --no-sync python -m pytest` with the same test paths. No TLS verification is disabled.
