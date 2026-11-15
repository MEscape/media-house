# Current detection algorithm audit

Audit scope: current working tree, 2026-11-14. Source evidence is indexed in the implementation
inventory. No algorithm, prompt, model, dependency or production threshold was changed.

## Separate observations currently called speech or silence

| Path | Definition | Resolution and limitation |
| --- | --- | --- |
| WhisperX ASR VAD | Installed pyannote selects recognition chunks | Default settings inherited from package; chunk selection is not a final cut boundary |
| Application acoustic activity | Global RMS percentile floor with pitch rescue | 20 ms grid, approximately 40 ms RMS window; binary, not calibrated probability |
| Enhancement speech/noise split | Energy above global quiet floor | 50 ms frames; no pitch rescue; global quality metrics |
| Transcript pause | Gap between adjacent recognized words | Can disappear when aligner stretches words or ASR invents text |
| Acoustic SILENCE event | Inactive application-mask run ≥300 ms | May occur even without words; not necessarily unwanted |
| Spoken Truth pause | Word-gap duration bucket | BREATH label starts at 250 ms without actual respiration measurement |
| Opportunity coverage / silence gag | Gaps ≥1.5 s omitted from voiced coverage; gaps .9–<1.6 s can suggest a gag | Timed-word planning heuristics; neither edits media nor establishes intent |
| Mix silence validation | FFmpeg below −60 dB for ≥1 s | Technical mix QC, independent of editorial meaning |
| Timeline/file QC | Below −50 dB for ≥.75 s / ≥1 s respectively | Different intentionality exemptions and measurement availability |

## Activity and boundaries

`audio_intelligence/infrastructure/acoustic_extractor.py:347` estimates p10/p95 over the whole
recording. At contrast ≥6 dB, activity is `(RMS > p10 + 10 dB)` or clearly voiced energy above
`p10 + 3 dB`. Below 6 dB contrast, clearly voiced frames above −60 dBFS are the only activity.
Voicing requires finite F0 and confidence ≥.45. Short enclosed gaps/specks are smoothed.

Advantages: cheap, deterministic, uses existing measurements, handles constant voiced speech
better than energy contrast alone. Risks requiring measurement: quiet unvoiced consonants,
breathy/whispered speech, tonal hum, music, local gain changes and nonstationary noise. Energy
and pitch are correlated evidence; their agreement is not an independent statistical guarantee.

`domain/analysis/snap.py:27` can shorten a forced-aligned word at the first ≥300 ms inactive run,
with 60 ms hangover. It can move a start backward up to 300 ms. Changes below 150 ms are ignored;
fully inactive words are preserved. `fusion.py:75` always calls these defaults. Changing the
configured acoustic-silence minimum does not automatically change snapping's separate minimum.
Adjusted words keep their timing label/confidence; those values do not describe refinement error.

This resolves a documented old failure: a word stretched across a long pause. It can also transfer
activity-mask error into the transcript used for cutting. No phoneme or rendered-speech protection
measurement certifies the adjusted boundary. Preserve raw alignment and refinement provenance.

## ASR and alignment audit

Default configuration uses large-v3, automatic language/device, alignment enabled, batch 16,
30 s chunks and no automatic downloads. Missing alignment fails unless an explicit segment-time
fallback is selected. Word interpolation and character-weighted segment estimates are represented
separately in the builder. Alignment is language/model dependent.

Installed WhisperX source, rather than a remembered upstream default, establishes pyannote VAD
onset .500 and offset .363. Application `load_model` does not pin these or VAD model identity.
Package revision changes can therefore affect segmentation without a dedicated application knob.
The current engine identity uses the package version; immutable model revisions and explicit VAD
settings should join future fingerprinting.

Optional Groq uses remote word timestamps without a forced aligner and reports segment alignment
method. The builder nevertheless assigns `WordTiming.ALIGNED` to every raw word with start/end.
The enum comment describes forced alignment. Consumers must check actual method and per-word
provenance; “has word timestamps” cannot establish sample-accurate or phoneme-safe timing.
No remote calls were performed during this audit.

## Editorial policy is the most urgent failure layer

`editing_intelligence/domain/assemble.py:382` uses:

```python
hold = max(profile.pause_keep, min(_DRAMATIC_HOLD, profile.pause_max))
```

`_DRAMATIC_HOLD` is .6 s. Under generic settings, a meaningful gap longer than .9 s can be
shortened to about .6 s even though pacing explicitly supplied no shorten recommendation.
Profiles with a larger `pause_keep` retain larger beats; .6 s is not a universal cap across all
profiles. The conflict is preservation semantics, not just the numeric value.

Default unconfirmed gaps are not preserved (`keep_unconfirmed_gaps=False`). They produce
NEEDS_REVIEW trims and changed source pieces. Review state is weakened to a recommendation,
then omitted at the compiler boundary. This is a concrete path to unapproved proposed edits;
separate final-export review gates do not reconstruct the lost per-cut approval requirement.

Among detected event kinds, only laughter vetoes pause removal; a comment excludes breath protection.
A breath
event can influence sentence cut-in selection, but there is no default breath classifier. Filler
lists, repeated-token/prefix removal and restated-number heuristics can remove meaningful delivery.
The restated-number rule infers a first attempt from untranscribed activity without verifying the
other utterance's actual words. These need preservation/review controls before more aggressive VAD.

## Restoration and recording-quality audit

The separate quality analyzer measures global speech/noise split, clipping, spectral balance,
hum, sibilance and reverb proxies, plus FFmpeg integrated loudness/true peak. It averages channels
and can hide phase cancellation or channel-specific faults. Flat-top clipping detection requires
peak amplitude ≥.5, so previously clipped and attenuated audio can be missed by construction.

Planning stages are declip, denoise, dereverb, EQ, dynamics and de-ess; clean or insufficient
evidence skips unnecessary processing. Per-stage regression checks and rollback are useful existing
controls. Unknown measurements do not reject a stage. Final LUFS/peak/clipping/duration failures
become warnings before output registration, so output existence is not evidence of a pass.

Default enhancement settings include clipping ratio .0005, severe .01, SNR target 35 dB, hum
prominence 12 dB, RT60 .5 s, dynamics spread 36 dB, de-ess −9 dB, master −14 LUFS/−1 dBTP,
±.5 LU and at most three mastering passes. These are current settings, not approved targets for
every source. An explicit ambience-preserving profile already exists and should be reused.

No measured local classifiers were found for mispronunciation, emotional silence, breath intent,
mouth-click versus consonant, temporary background conversation, or unintelligibility. Existing
events and script comparisons must not be presented as those capabilities.

## Prompts, models and conflicting branches

Content/story models can influence selected speech and narrative context. Production conform,
Spoken Truth divergences, editor false-start rules and pacing all provide overlapping editorial
signals. Script mismatches can reflect ad-libs or ASR errors; they are not sufficient grounds for
audio replacement. No production prompt was changed, and no LLM was used to classify reference audio.

Historical benchmark defaults are not necessarily current runtime defaults. The ASR benchmark
explicitly skips forced alignment and changes CPU thread settings. Its script-WER proxy was
declared unsuitable for ranking the heavily paraphrased footage. Reusing those numbers as silence
accuracy would be invalid.

The optional opportunity path calls Spoken Truth from `opportunity_engine/application/from_words.py:83`.
Its coverage scorer subtracts ≥1.5 s gaps as if the edit had removed them
(`domain/plan.py:49`), and creative signal generation calls .9–<1.6 s gaps a `silence_gag`
(`domain/signals.py:506`). These assumptions must follow accepted edit/intent evidence. They do
not prove a pause was removed or that comedy is intended. No editor caller of Spoken Truth's
exported midpoint `cut_points` was found; the editor uses its separate boundary machinery.

## Evidence-ranked next actions

1. Enforce preservation and per-cut approval before compiling changed pieces. This has direct
   source/test evidence and does not require an expensive model comparison.
2. Establish versioned human labels and listening examples before calibrating confidence.
3. Resolve actual enhanced-source routing, timing origins and renderer capability reporting.
4. Compare local adaptive/hysteretic analysis and neural VAD on the same annotated excerpts.
5. Add localized restoration/defect tools only for demonstrated remaining errors.

Items are proposals. Production implementation requires the explicit approval requested by the user.
