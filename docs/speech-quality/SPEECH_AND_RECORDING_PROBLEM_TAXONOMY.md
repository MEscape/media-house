# Speech and recording problem taxonomy

Purpose: describe evidence before deciding whether anything should be removed. This is a proposed
classification contract, not a claim that classifiers exist or categories occur in the reference.

## Decision classes

| Class | Meaning | Default action |
| --- | --- | --- |
| Definitely unwanted | Reviewer-confirmed unwanted segment, with reproducible evidence and safe boundaries | Propose approved removal or repair; execution still requires current authorization |
| Probably unwanted | Multiple independent signals agree, intent not fully established | Review; confidence is not permission |
| Context-sensitive | Physical event known, editorial value uncertain | Preserve pending contextual review |
| Intentional/protected | User, script direction, emotion, story beat or scene intent protects it | Preserve full protected span |
| Uncertain | Missing timing, disagreement, unsupported language, overlapping speech or low-quality evidence | Preserve and request review |

Absolute silence can be intentional. Clear speech can be an unwanted retake. Therefore acoustic
class, editorial intent and proposed action must be separate fields. A VAD score never directly
means permission to cut. Disability-related disfluency and characteristic delivery are not defects.

## A. Silence and pauses

| Subtype | Evidence to collect | Editorial treatment and current limitation |
| --- | --- | --- |
| Absolute digital silence | Per-channel zero/near-zero runs, packet continuity, neighboring speech | May indicate clean pause or dropout; preserve until intent understood |
| Near silence | RMS/peak with local noise floor and channel details | Quiet speech can fall below a fixed level; no automatic removal |
| Room tone | Stable background spectrum and local ambience before/after | Preserve enough continuity; do not turn natural room sound into repeated digital holes |
| Noisy pause | Non-speech evidence plus temporary/persistent noise | Repair or retain ambience rather than assume entire interval expendable |
| Short / long gap | Duration, uncertainty, speaking rate, preceding/following words | Duration describes a gap; it does not prove unwanted material |
| Hesitation / thinking | Lexical context, speaker intent, delivery | Review; can convey thought, uncertainty or authenticity |
| Sentence ending | Punctuation hypothesis, syntax, prosody, breath | Retain comprehension and natural cadence; punctuation alone is insufficient |
| Paragraph / topic transition | Story section, visual change, scene cues | Preserve structural beat; shorten only with explicit editorial approval |
| Dramatic / emotional | User marking, reveal, reaction, facial/scene evidence | Protect complete interval; current editor's fixed dramatic hold conflicts |
| Reading pause | Script line boundary, retake evidence, listening | Usually a candidate, never inferred solely from duration |
| Recording interruption | Timestamp gap, stopped delivery, resumed scene, file boundaries | Flag technical/editorial issue; do not erase required visual events |
| Between recordings | Asset boundary, clocks, scene requirements | No inference that unrelated clocks are contiguous or should be compressed |

## B. Speech-related candidates

| Subtype | Evidence to collect | Default action |
| --- | --- | --- |
| False start / abandoned sentence | Verbatim words, incomplete syntax, later completion, human intent | Review both attempts; prefer content preservation over lexical shortcut |
| Stumbling / stuttering | Repeated syllables/words, original sound and speaker preference | Preserve by default; never diagnose a disorder or erase style automatically |
| Repeated word | Timed lexical repetition plus prosody | Review: emphasis, quotation and correction can require repetition |
| Repeated sentence / second take | Similar text, differing facts, later continuation and scene mapping | Compare takes; preserve unique meaning and chosen performance |
| Mispronunciation | Listening, pronunciation context and known intended term | Flag only; ASR disagreement cannot establish it |
| Incorrect word / factual slip | Verbatim audio versus script/facts, contradiction provenance | Review; script is a prior, not permission to overwrite recorded meaning |
| Incomplete sentence / abrupt ending | End-of-file energy, missing syntactic completion, clock facts | Flag; repair missing content only through approved rerecording or retained alternative |
| Long hesitation / unintended vocalization | Acoustic event, words and delivery context | Review; do not confuse expressive interjections with junk |
| Filler word | Lexical evidence plus conversational role | Preserve meaningful responses such as “ja”, “right”, “mhm”; speaker policy governs optional cleanup |
| Mouth sound | Short localized spectrum/transient, repeated listening | Candidate for narrow repair; distinguish consonants and intended effects |
| Breath | Inhalation/exhalation evidence, phrase need, speaker preference | Retain necessary breaths; reduce intrusive breath level only after review |
| Unintelligible speech | Listening disagreement, overlapping voices, ASR uncertainty | Review/re-record; confidence score alone is not intelligibility measurement |

Existing script divergence/retake, editor lexical rules and numeric conflict detection cover parts
of this table. They do not provide validated pronunciation, breath or speech-error classification.

## C. Recording defects

| Family and subtypes | Signal evidence | Safe proposed response |
| --- | --- | --- |
| Handling noise, wind, plosives, mechanical knocks | Low-band bursts, envelope, stereo/coincident visual evidence | Local attenuation/filtering with speech protection; review if overlapping words |
| Traffic, background conversations, temporary noises | Local spectral/activity change, speaker separation evidence | Review source role; ambience can be meaningful, voice separation can damage speech |
| Hum, electrical interference | Persistent narrowband energy, harmonic spacing and channel comparison | Narrow deterministic repair when verified; avoid musical/voiced harmonics |
| Room echo / reverberation | Decay evidence, direct-to-reverb context, speech intelligibility | Restrained restoration with bypass comparison; estimates are not ground truth RT60 |
| Clipping / distortion | Flat tops, peak history, nonlinear spectral change, listening | Detect at multiple amplitude scales; approved declipping cannot guarantee original waveform recovery |
| Sudden volume / microphone-quality change | Local speech-normalized levels, spectrum, channel/sensor metadata | Flag boundaries; controlled gain/EQ match with conservative limits |
| Digital dropout, interruption, glitches | Packet continuity plus waveform discontinuity and neighboring phonemes | Mark missing information; short interpolation only when it cannot invent meaningful speech |
| Clicks / pops | Short impulse, discontinuity, spectral spread, speech context | Local repair, guarded against stop consonants and intended effects |
| Excessive sibilance | Band energy relative to voiced speech and perception | Conditional bounded de-essing; preserve consonant intelligibility |
| Inconsistent quality | Segment-level SNR, loudness, spectral and recording provenance | Review by region; avoid one whole-file threshold for changing conditions |

Current enhancement measures global clipping/hum/sibilance/reverb proxies and supports stages.
It does not localize every listed defect. Packet gaps are a separate measurement from waveform
dropouts. Impulse events are not proof of unwanted clicks.

## D. Editing defects

| Defect | Required verification |
| --- | --- |
| Cut word, phoneme, consonant or syllable | Original/processed context, individual boundary provenance, waveform and listening |
| Click or abrupt discontinuity | Per-channel samples at join, local spectrum and level-matched listening |
| Missing breath / unnatural rhythm | Phrase-level A/B, speaker preference and protected-region review |
| Missing room tone / noise-floor jump | Adjacent ambience spectrum, continuity and listening |
| Unnatural gap / repeated audio | Exact retained-source map, sample counts and content comparison |
| Audio/video sync error | Local visible speech/onset checks at joins and late timeline locations, not duration alone |
| Incorrect timeline boundaries / unintended overlaps | Half-open interval invariants, source handles, rational rounding and track overlap policy |
| Broken fade / abrupt transition | Rendered gain envelope, real overlapping handles where intended, actual backend capability |

## Candidate evidence record

Required proposed fields: candidate ID; source asset and immutable fingerprint; stream/channel;
source start/end as exact rational seconds and sample indices; duration; physical classification;
intent class; confidence and calibration version; uncertainty; reason; proposed action
(`preserve`, `shorten`, `remove`, `repair`, `review`); expected impact; preceding/following speech
references; protected spans; whether picture must change; dependent captions/B-roll/music/SFX;
source-to-timeline map version; detector/model/config identities; decision history; reviewer;
approval version; validation status. Missing observations remain unknown, not false.

Automatic surgery is not justified merely by a long pause, a confident recognizer, a repeated token,
a score above a guessed threshold, or the absence of transcript words.
