# False-positive and false-negative analysis

Status: code-supported failure mechanisms and synthetic characterization. No reference accuracy
rate, real damaged-speech percentage or audible-artifact count has been measured.

## Keep detection and editing errors separate

A speech detector false negative marks actual speech as nonspeech. A removal false positive
removes something the reviewer says must remain. Correctly detected silence can still be a harmful
removal if the silence is emotional or structurally meaningful. Conversely, detected speech may
correctly be removed as an approved retake. Report both tasks separately.

| Mechanism | Error mode | Evidence and certainty | Required falsification/evaluation |
| --- | --- | --- | --- |
| Long meaningful pause shortened | Editorial false removal | **Observed policy**: `editing_intelligence/domain/assemble.py:382`; test explicitly expects shortening | Human-marked protected pauses across styles; full protected interval must remain unless separately approved |
| Unconfirmed gap already split out | Unreviewed material omitted from proposal | **Observed**: `assemble.py:427`, `:746`; compiler source omits executability | Assert unapproved candidate leaves accepted timeline unchanged through compile/build |
| Quiet unvoiced consonant below energy margin | Speech false negative and potential boundary damage | **Risk** from `acoustic_extractor.py:347`, `snap.py:27`; constructed feature probe illustrates margin behavior | Annotated /s/, /f/, /h/, breathy/whispered onsets/tails at varying gain/noise |
| Global noise floor under changing conditions | Both false speech and false silence | **Risk** from whole-file p10/p95 versus local recording changes | Same phrase before/after real level/noise change; compare local-floor challenger |
| Music, hum or temporary sound marked active | Speech false positive; unwanted pause missed | **Risk** from energy/pitch logic | Speech-with-music, hum-only and scene ambience labels; preserve intentional sound |
| Aligner stretches word across pause | Unwanted pause missed | Historical issue documented; snapping added | Verbatim timing/unaligned-word ground truth; compare raw and refined times |
| Snapping ends word at internal inactive run | Possible speech false negative / removed word tail | **Risk**, not measured damage | Listen to annotated low-energy internal phonemes; retain boundary uncertainty |
| ASR omits speech | Candidate gap actually contains meaningful content | Editor protects sufficiently measured untranscribed speech, but relies on same mask | OOV words, quiet interjections, numbers and overlapping voices with independent listening |
| ASR hallucinates words in noise | Unwanted gap missed or false repeat inferred | Model limitation; no measured reference incidence | Verbatim noise/speech annotations and provider agreement analysis |
| Filler response such as “ja” or “mhm” | Meaningful agreement/affect removed | **Observed lexicon**, intent-dependent risk | Conversational turn labels; retain response unless reviewer approves |
| Doubled word or stutter rule | Intentional emphasis or characteristic speech removed | **Observed heuristic**, not intent classifier | Paired examples with same words and different delivery intent |
| Restated-number activity inference | First meaningful number discarded without verifying second utterance | **Observed mechanism** at `assemble.py:593` | Human word-level comparison of both attempts; no automatic removal based on activity alone |
| Breath ignored as pause protection | Necessary breathing or natural delivery lost | **Observed policy**, default detector absent | Human respiratory/phrase annotations and before/after listening |
| Peak-gated flat-top clipping | Prior clipping missed after attenuation below .5 peak | **Observed threshold mechanism** in `quality_metrics.py:173` | Same clipped waveform at multiple gains; localization and listening |
| Fades without overlap | Level dip or missing room tone | **Observed rendering mechanism**, artifact remains unmeasured | Join waveform/room-tone metrics plus blind context listening |
| Frame conversion / VFR nominal-fps assumption | Boundary or local sync error | **Observed conversion**, real impact unmeasured | Actual decoded PTS and rendered local speech/video landmarks |
| Optional mix not used | Expected fades/restoration absent in delivery | **Observed routing/capability risk** | Trace final media lineage and compare raw versus baked delivery |
| Opportunity coverage excludes ≥1.5 s word gaps or assumes a gag from .9–<1.6 s | Misleading coverage denominator or unwanted creative interpretation | **Observed planning heuristic** in `opportunity_engine/domain/plan.py:49` and `domain/signals.py:506` | Score accepted timeline time and declared intent; a proposed creative signal is not an acoustic label |

Source paths in the table are under `src/media_house/modules/`.

## Synthetic characterization

The reproducible script `scripts/speech_quality/characterize_current.py` calls existing production
functions and existing hand-built editing fixtures. It does not implement a replacement algorithm.
Its generic two-sentence cases distinguish:

- A short meaningful pause that stays intact.
- A 2.5-second meaningful pause that current policy shortens.
- A gap with silence ratio .3 that produces review-required trims and multiple audio placements.
- Constant feature-level energy with/without voiced evidence and a quiet unvoiced tail below the
  current energy margin.

These cases demonstrate mechanisms, not category prevalence, real speech damage or useful editing
accuracy. The fake sentences use known synthetic word extents. They contain no real phonemes,
breathing, waveform joins or emotional performance. Do not convert their outcomes into reference
precision/recall or claim a perceptual improvement.

## How to measure real errors

Use an adjudicated set containing removable and protected intervals from the same recordings.
Retain uncertainty ranges around each speech boundary. Match candidate events one-to-one with
reference removable events and separately measure overlap with protected speech and intentional
silence. Report per-category and per-speaker errors, with sample counts and confidence intervals.

For each false removal, inspect original sound, transcript provenance, raw/refined boundaries,
decision rule, final retained map and rendered join. Attribute errors to detection, intent,
boundary, mapping, backend or approval enforcement; one candidate can have several causes.
Do not improve a low-risk metric by hiding abstentions or excluding difficult source categories.

## Experimental priority

False removal has higher cost than missed cleanup. Initial automation remains disabled for
context-sensitive, protected, disputed and uncalibrated cases. Report coverage as well as precision:
a system preserving everything avoids removals but performs no accepted cleanup. Calibrate any
future high-confidence threshold on held-out takes, not the same examples used to tune rules.
