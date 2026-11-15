# L1-L2 foundation and analysis layers (analysis-layer-auditor, prefix L12-)

Status of this file: complete for the static audit (2026-11-15); open points are listed in section (g).
Scope: `media_inspection`, `proxy_manager`, `asset_relationships`, `audio_improvement`, `video_improvement`,
`audio_intelligence`, `video_intelligence`, `content_intelligence`, `audio_visual_alignment`, `spoken_truth`,
`screen_recording_intelligence`. Read-only audit; nothing was run. "SAW" = read in code or in the baseline log;
"THINK" = my inference.

## 0. Measured facts from the baseline analysis run (SAW)

Source: `/mnt/c/Users/L14/mh-aldi-out/analysis/report.json` and `run.log` (run of 2026-11-14, CPU only).

- Stages run: `alignment, audio_analysis, content_analysis, inspect, pacing, story, thumbnail, video_analysis`
  (`run.log:73`). This is exactly `DEFAULT_STAGES` (`media_pipeline/application/run_pipeline.py:52-63`).
  No proxy, no audio improvement, no video improvement, no relationships.
- Lane capacity `cpu: 2, gpu: 1, light: 4`; wall 5948.6 s; 108 succeeded, 21 partial, 0 failed.
- Per GoPro chapter (4 GB, 532.5 s of audio = 8:52; chapter 4: 357.5 s):

| Chapter | inspect s | audio_analysis s | video_analysis s | words | transcript warnings |
| --- | --- | --- | --- | --- | --- |
| GX01 | 1169.2 | 1512.2 | 1717.7 | 512 | 22 |
| GX02 | 1170.4 | 906.3 | 1646.4 | not read | not read |
| GX03 | 1171.7 | 708.7 | 1418.7 | not read | not read |
| GX04 (357.5 s) | 767.7 | 1639.8 | 1411.7 | 375 | 14 |

- Transcription: `Loading speech model [model=large-v3 device=cpu compute_type=int8]` (`run.log:133`);
  `No language specified, language will be detected for each audio file` (`run.log:249`): the run did NOT pin German;
  alignment model `VOXPOPULI_ASR_BASE_10K_DE` (`run.log:615`); `alignment=forced_alignment` (`run.log:619`).
  GX04: `audio_seconds=357.5 processing_seconds=1628.2` = 4.6x real time. GX01: `532.5 / 1500.7` = 2.8x real time.
  (Both ran while two video analyses used the CPU lane.)
- Video analysis: `profile=standard@2 analyzers=['shots','quality','motion','saliency','entities','geometry','text','embeddings']`,
  `unavailable={'faces': "the Python package 'mediapipe' is not installed (install the 'vision' extra)"}` (`run.log:109`).
  So faces are missing because of a missing PACKAGE, not a missing model download.
  GX01: decode `frames=15960 dense=15960 samples=7980 seconds=599.5`; entities 421.8 s, text (OCR) 159.6 s, motion 160.6 s,
  geometry 116.1 s, embeddings 145.1 s, quality 55.7 s, saliency 21.0 s, shots 15.7 s. Result: `shots=1` per chapter.
- Models loaded for video: `ssdlite320_mobilenet_v3_large` (`run.log:369`), `rapidocr:ch` (`run.log:404`),
  `openai/clip-vit-base-patch32` (`run.log:422`). RapidOCR logged "The text detection result is empty" 740 times.
- Content analysis ran 0.3-2.5 s per asset and reported `succeeded` (to be explained from code below).
- Inspection: `depth=full seconds=1169.2`, `findings=0`, `verdict=valid` for the GoPro chapters (`run.log:384`).
- Story was planned per chapter file (3, 2, 2, 3 sections): the analysis pass treated every chapter as its own video.

Order in this file (written incrementally, so (b) comes first): 0 measured facts, (b) answers Q1, Q3, Q5, Q4, Q2, Q6, Q7,
(a) module table, (c) hand-off contracts, (d) quality gates, (e) failure and recovery, (f) findings L12-001..012, (g) open points.

## (b) Answers to the questions

Paths below are relative to `src/media_house/modules/` unless they start with `scratch/` or `docs/`.

### Q1. Transcription

**Engine and model (SAW).** WhisperX (faster-whisper / CTranslate2) with model `large-v3`
(`audio_intelligence/domain/values.py:76-77`), `batch_size=16` (`:86`), `chunk_size=30` s (`:93`), forced alignment on
(`:80`), failure policy `ERROR` (`:83`). The pipeline passes only language and device
(`media_pipeline/application/executors.py:841-847`); everything else is the default. On this machine:
`model=large-v3 device=cpu compute_type=int8` (`analysis/run.log:133`).

**The call (SAW).** `model.transcribe(samples, batch_size=..., language=..., chunk_size=...)`
(`audio_intelligence/infrastructure/whisperx_engine.py:99-104`). Nothing else is passed: no `initial_prompt`, no
hotwords, no `asr_options`, no VAD options. WhisperX's built-in pyannote VAD cuts the audio
(`run.log:249` "Performing voice activity detection using Pyannote").

**Input (SAW).** FFmpeg extracts audio stream 0 to 16 kHz MONO 16-bit PCM, no denoise, loudness normalisation off
(`audio_intelligence/domain/values.py:45-48`; `infrastructure/ffmpeg_audio.py:79-98`). The GoPro stereo pair is
down-mixed by `-ac 1`. The extraction is stored once as derived asset `audio_extraction` and reused
(`run.log:114` "Prepared audio reused").

**Language (SAW).** Default `language=None` = auto-detect (`values.py:78-79`); `--language de` pins it
(`scratch/run_pipeline.py:514-518`). The baseline did not pin it (`run.log:249`: "No language specified, language will
be detected for each audio file (increases inference time)"). Detection is per FILE, so each of the 4 chapters and
each of the 13 effect clips is detected separately. The alignment model is chosen from the detected language
(`whisperx_engine.py:221-225`); the baseline loaded `VOXPOPULI_ASR_BASE_10K_DE` (`run.log:615`).
THINK: a short effect clip with music or bangs can be detected as another language and then fails with
`AlignmentUnavailable` (policy `ERROR`) or gets nonsense words. Not seen failing in this run (all 17 succeeded).

**Word timing (SAW).** Local: wav2vec2 forced alignment via `whisperx.align(..., return_char_alignments=False)`
(`whisperx_engine.py:158-165`). Each word keeps the aligner's `score` as `confidence` (`whisperx_engine.py:382`) and a
timing label `aligned` / `interpolated` / `segment_estimate` (`domain/transcript.py:27-32`, `domain/builder.py:124,140`).
Baseline: GX01 512 words with 22 transcript warnings, GX04 375 words with 14 (`run.log:1049, 619`); the warning texts
were not read (they are in the stored transcript document).

**Error propagation: a misheard product name or number (SAW + THINK).**
- The recogniser gets no vocabulary. The script (S01-S24), the product names of `03_pck/` and the fact table are in
  the project folder but never reach `TranscriptionConfig` (no such field; `values.py:67-95`).
- The transcript is the single source for every downstream text: `content_intelligence` reads the words
  (`content_intelligence/application/inputs.py:54`), conform matches script lines to transcript lines by stems
  (`production_project/domain/conform.py:297-300`), captions, pacing and the edit read the same words.
- Two repair points exist, both downstream and both partial:
  1. `media_pipeline/application/script_grounding.py:1-8`: figure text for GRAPHICS is kept if the script contains it,
     repaired to the script's words above similarity 0.78 (`:16`), withheld if it carries a figure the script lacks.
     Used only in `layer4_inputs.py:385` and the opportunity suggester (`:438-498`). It does not correct the transcript.
  2. `spoken_truth` classifies every script/speech difference and every number conflict
     (`spoken_truth/domain/build.py:1-9`), including "likely mis-hearing" from word confidence < 0.5 (`build.py:480-482`).
     It is imported only by `opportunity_engine` (`opportunity_engine/application/plan.py`, `from_words.py`) and scripts.
     There is no `TaskKind` for it (`media_pipeline/domain/values.py:9-44`), so it runs only with `--opportunities`.
- So in the default path a misheard name reaches: the retake test (a misheard word lowers the Dice score, a retake
  can be missed or a wrong one found), the script-to-speech match, captions (verbatim), and the story/topic text.
  Captions flag low confidence (`caption_engine/domain/hearing.py:96`), they do not repair.
- THINK: the cheapest fix is at the source: pass a prompt built from the script's product names and numbers, and
  correct the transcript against the script once (one corrected word list for all consumers) instead of two partial
  repairs at the end.

**Cost on this CPU (MEASURED, with two video analyses running beside it).**

| File | audio s | processing s | x real time |
| --- | --- | --- | --- |
| GX04 | 357.5 | 1628.2 (`run.log:619`) | 4.6 |
| GX01 | 532.5 | 1500.7 (`run.log:1049`) | 2.8 |
| GX02 | 532.5 | 906 task | 1.7 |
| GX03 | ~532 | 709 task | 1.3 |

Sum for the 32.6 min take: 4767 s = 79 min of task time, 2.4x real time. The four ran one after another: the lane is
`GPU` with one slot even on a CPU-only run (`media_pipeline/domain/plan.py:127`; `report.json` `lane_capacity gpu: 1`).
The later files were faster because fewer other jobs competed (THINK; the log shows the video analyses ending).
The acoustic pass (Praat pitch, RMS, loudness) is small beside it (finished 14 s after extraction for GX04,
`run.log:105,115`). ASR took about 21 min and alignment about 2 min for GX04 (`run.log:249` to `:615` to `:619`).
`docs/model_audit/IMPLEMENTATION_REPORT.md` section 4 says `large-v3-turbo` is available (-35 % CPU) but not default,
"until a verbatim reference confirms accuracy". No such reference exists in the tree for German (not found).

**Hosted option (SAW).** `--transcription-engine groq --allow-remote-ai` (`scratch/run_pipeline.py:541-552,1296-1308`).
What leaves the machine: the whole prepared audio of every recording (16 kHz mono), cut into 600 s windows with 10 s
overlap, as FLAC (`audio_intelligence/infrastructure/groq_transcription.py:73-75, 212`), to
`https://api.groq.com/openai/v1` model `whisper-large-v3-turbo` (`:70-71`), temperature 0, word + segment timestamps
(`:243-245`). No picture, no script text. Costs of the hosted path, from the code:
- word times come from Whisper, not a forced aligner: `alignment_method = whisper_segment` (`:184`);
- words carry NO confidence (`:15-17`). The edit then treats cuts differently: `editing_intelligence/domain/assemble.py:662`
  requires `(w.confidence or 0.0) >= 0.7` for all words, which is false for every remote word; `word_level` (`assemble.py:422,435`)
  is derived from the transcript's `alignment_method` (`editing_intelligence/application/views.py:543`; the exact rule was
  not traced), so trims are expected to fall back to segment precision (inferred from code, not seen running). THINK: the hosted path saves ~75 min of CPU
  per video but makes every cut coarser. A local forced alignment over the hosted text (2 min measured) would give
  both; it is not implemented (not found).
- Limits claimed in `docs/overhaul/ai-providers.md:19` (7,200 audio s/hour free tier): 32.6 min = 1956 s fits. Not verified.

### Q3. One long take with many retakes, in 4 chapter files

**Which module finds repeated takes (SAW).** Not a Layer 1-2 module. Two places:
1. `production_project/domain/conform.py:307-345` `retakes()` (Layer 3, the one in the default Brief-to-Cut path).
   Rule: a later line with stem-Dice >= 0.5 within the next 3 lines AND 30 s marks everything from the first attempt up
   to the repeat as rejected (`:310-312, 334-341`). Stems are words cut to 4 letters minus 9 filler stems (`:294-300`).
   "Only the earlier attempt is ever rejected; the last take stands" (`:324`).
2. `spoken_truth/domain/build.py:485-496` `_is_retake()`: an inserted run of >= 3 words whose exact key sequence occurs
   twice within +-8 units (`_RETAKE_MIN_WORDS = 3`, `_RETAKE_WINDOW = 8`, `:44-45`). It only LABELS a divergence as
   `RETAKE`; it picks nothing. Reached only through the Opportunity Engine.

**What ranks takes (SAW).** Nothing. No signal ranks takes; order in time decides (last wins).
`grep confidence|fluency|arousal|emphasis|loudness|quality|stumble conform.py` returns no line. Layer 2 already stores
per word and per segment what a ranking would need, and none of it is read for this decision:
word alignment confidence (`audio_intelligence/domain/transcript.py:49`), speech rate, pauses, pitch/energy scores,
`monotony`, `expressiveness` (`audio_intelligence/README.md`, "Derived acoustic intelligence"), filler and stumble
events (820-1038 audio events per chapter, `run.log:623,1053`), and per-moment picture quality (blur, exposure) from
`video_intelligence`. THINK: this is the largest loss of information between Layer 2 and the edit for this benchmark.

**Why 30 s / 3 lines is too small for this take (THINK from numbers).** 32.6 min were recorded for a 7.5-9.5 min
script: on average every script sentence was recorded 3.4 to 4.3 times in length. A presenter who restarts a whole
scene repeats a sentence minutes later, not within 30 s and 3 lines. Those repeats are invisible to `retakes()`. The
baseline result (14:17 delivered, backlog B-02) is what this predicts. The fix is not a larger window: it is a global
alignment of the whole take to the script (every script sentence gets the list of all its takes), then a choice.

**Chapter-file boundaries (SAW).**
- The four chapter files are four library assets and four analysis runs (`report.json`: 4 x audio/video/content/
  alignment/story/pacing). Nothing joins them (BASE-004). `media_inspection` reads timecode and creation time per
  file, and `asset_relationships` could propose a relation, but that stage is opt-in (not in `DEFAULT_STAGES`,
  `run_pipeline.py:52-63`), "proposes only; a person decides" (`executors.py:948-951`), and its taxonomy/detectors
  contain no chapter or continuation rule (grep `chapter|GoPro|continu|spanned` in `asset_relationships/domain/detection.py`:
  one unrelated hit at `:49`).
- `retakes()` groups lines `by_asset` (`conform.py:326-329`): a first attempt at the end of GX01 and its repeat at the
  start of GX02 are never compared.
- Whisper runs per file: a sentence that crosses 8:52 is two fragments, each with a 30 s window that starts or ends in
  mid-sentence; the VAD has no context across the cut. A word cut by the file boundary is lost or misheard in both
  halves (THINK; the boundary words were not read from the stored transcripts).
- Language is detected per file, the speaker baseline (pitch, loudness, rate) is computed per file
  (`audio_intelligence/domain/analysis/baseline.py`), so "louder than usual" means something different in each chapter.
- Story was planned per chapter in the analysis pass (3, 2, 2, 3 sections: `report.json`).

**Recommendation.** A virtual join in Layer 1 (one logical recording: ordered parts with offsets, one timeline), so that
audio extraction concatenates the four audio streams into ONE prepared WAV (cheap, lossless), ASR runs once, and every
time is mapped back to (file, time). Then a take table per script sentence with a score. See findings L12-001, L12-002.

### Q5. GoPro specifics (adds evidence to backlog B-09)

**Is improvement in the default path? No (SAW, MEASURED).**
- `DEFAULT_STAGES` = inspect, thumbnail, audio_analysis, video_analysis, content_analysis, alignment, story, pacing
  (`media_pipeline/application/run_pipeline.py:52-63`). "The heavy derivatives (proxy, improvement) are opt-in"
  (`:48-49`). `--all` adds them (`scratch/run_pipeline.py:495`).
- The baseline delivery run: `audio_improvement skipped_disabled not requested`, `video_improvement skipped_disabled
  not requested`, `reframing skipped_disabled not requested` for every asset (`v0/run.log:1179-1189` and following),
  and the auto brief set `vfx_overrides: {'punch_in.apply': 'never'}` (`v0/run.log:413`).
- Even when improvement runs, the timeline does not use it: "Improvement stages create new assets nothing downstream
  reads" (`media_pipeline/domain/plan.py:94-95`). Clips point at the improved file only with
  `--timeline-derivatives prefer_improved` (`edit_plan_compiler/domain/values.py:99`,
  `edit_plan_compiler/application/compile_timeline.py:260`; default `original`,
  `media_pipeline/application/executors.py:504-506`).
- `resolve_auto_grade` ("a gentle per-recording colour balance in Resolve") defaults to off (`executors.py:458-459`).
- So the delivered picture of the baseline is the camera original with no grade, no exposure fix, no denoise, no
  crop. This explains "dark and flat, speaker small" without any bug: nothing was asked to change the picture.
  Two flags plus one policy are needed today to get a graded picture; no profile turns them on for a GoPro.

**Source profile (SAW).** `video_improvement/domain/source.py:8-15` decides in this order: explicit name
(`--video-source-profile`), camera metadata, declared colour tags, "untagged HD is Rec.709", generic.
`gopro_hero_9` exists and is matched by firmware prefix `HD9.` (`source.py:148-155`), input Rec.709, default processing
profile `outdoor`. `gopro_flat` (Protune, log base 113) exists but "is not detectable from the file" and must be named
(`source.py:151, 156-162`). Whether the benchmark files carry firmware `HD9.` in the stored inspection was not read.
THINK: the default processing `outdoor` (`video_improvement/domain/profiles.py:50-65`: up to 2 stops of exposure,
highlight roll-off from 0.80) is tuned for daylight. The benchmark is an indoor talking head with a window behind the
speaker (per the orchestrator). A backlit face needs a face-weighted exposure decision; the planner measures the whole
frame (`video_improvement/infrastructure/scene_analyzer.py`; face data is not an input, and faces were unavailable).

**Wide-angle lens (SAW).** No lens handling anywhere in scope. `grep -i "lens|fisheye|lenscorrection|v360"` over
`video_improvement` returns only the profile description text. No distortion correction, no "linear" crop, no
knowledge of the GoPro lens mode (wide / linear / narrow). `reframing_intelligence` (not my scope) is the only module
that could crop in, and it was not requested.

**Colour, yuvj420p full range (SAW).** `video_improvement` handles it correctly when it runs:
`range_name()` returns `pc` when the inspection says so (`video_improvement/infrastructure/ffmpeg_tool.py:54-55`), the
chain is `scale=in_range=...:out_range=pc -> gbrp16le -> lut3d tetrahedral -> scale out_range=tv bt709`
(`ffmpeg_renderer.py:196-200`): 16-bit RGB, one 3D LUT built in float64 (`color_science.py:3`), output tagged
bt709/tv. No 8-bit step. Audio is copied (`ffmpeg_renderer.py:219`). In the default path none of this runs, and the
range decision is left to Resolve. Whether Resolve reads the GoPro full-range flag correctly (a wrong data level
shows as lifted blacks or crushed contrast) could not be checked statically: needs one frame compare, source versus
delivered (section g).

**Audio, stereo AAC from the camera mics (SAW).**
- For analysis: stream 0, down-mixed to mono 16 kHz (Q1). No channel choice: if one GoPro mic is wind-blown or
  covered, the mono mix carries it.
- For delivery: `audio_improvement` (default profile `youtube`, `audio_improvement/domain/profiles.py:27`) has a
  measured, conditional chain: high-pass, `afftdn` denoise with hum notches, de-reverb, de-esser, compressor,
  loudness + limiter (`audio_improvement/infrastructure/ffmpeg_stages.py:85-171`). It is not in the default path and
  the baseline skipped it. The dialogue in the baseline is the raw camera sound, levelled only by the final mix
  (`audio_mix_engine`, not my scope).
- `audio_intelligence` can read a prior improved asset (`audio_intelligence/application/prior_processing.py`), but the
  pipeline analyses the original (`plan.py:94-95`).

**Recommendation.** A camera-role recording should get a default "technical pass" decided from the inspection and
the source profile: correct range/tags, a bounded exposure and white balance fix weighted on the face region, mild
denoise only when measured noise asks for it, and dialogue clean-up. Either render it once (improvement + 
`prefer_improved`) or, cheaper, hand the same measured numbers to Resolve as a CDL/primary correction on the clip
(no re-encode of 15 GB). See finding L12-003.

### Q4. Video analysis: what runs, what is read

**What runs by default (SAW, MEASURED).** Profile `standard` (version 2) with analyzers shots, quality, motion,
saliency (classical, numpy) plus geometry, entities, faces, text, embeddings
(`video_intelligence/domain/profiles.py:673-708`, groups `_CLASSICAL` and `_STANDARD`). `deep` adds body,
appearance and VLM descriptions (`profiles.py:723-734`) and is never chosen by the pipeline unless
`--video-analysis-profile deep`. Sampling: grey frames at up to 6 fps, 480 px wide; RGB samples at 3 fps;
OCR on every 3rd RGB sample (`profiles.py:50-76`).

Models (from the run log):

| Analyzer | Model / tool | Where it comes from | Needs `--allow-model-download`? |
| --- | --- | --- | --- |
| shots, quality, motion, saliency, geometry | numpy on decoded frames | none | no |
| entities | torchvision `ssdlite320_mobilenet_v3_large` (COCO) | file with pinned checksum (`infrastructure/torchvision_detector.py:66-68`) | yes if the file is not on disk; it was on disk in the baseline (`run.log:369`) |
| text | RapidOCR (`rapidocr:ch`), ONNX models ship in the wheel (`pyproject.toml:35`) | wheel | no |
| embeddings | `openai/clip-vit-base-patch32` (`run.log:422`) | Hugging Face cache | not checked how a missing one behaves |
| faces | MediaPipe face detector + landmarker (`infrastructure/mediapipe_engines.py:60-78`) | `.task` files, pinned checksum | yes for the files, AND the package must be installed |

**"faces: not_available" (SAW).** The reason in the log is not a missing model: `unavailable={'faces': "the Python
package 'mediapipe' is not installed (install the 'vision' extra)"}` (`analysis/run.log:109`). `uv.lock:1574-1575` pins
`mediapipe 1.1.0` and `pyproject.toml:37-41` lists it in the `vision` extra together with rapidocr, torchvision and
transformers, which ARE installed. So the environment is out of step with the lock for this one package
(runs use `uv.exe run --no-sync`). `--allow-model-download` alone would not have fixed it. The pipeline reported it
as `partial` with a warning on all 17 assets (`report.json`), and every later stage ran anyway.

**What the missing faces cost (SAW in code, effect inferred).**
- `reframing_intelligence` reads faces, entities, framing, composition (table below): without faces it has only the
  COCO "person" box to place a crop. For a small speaker in a wide GoPro frame a person box is a weak anchor for
  head room and eye line.
- `thumbnail_design` picks "the best moment of this video's recordings (from their stored video analyses)"
  (`media_pipeline/application/executors.py:485-486`) from face data: none.
- `audio_visual_alignment` uses faces for speaker-on-screen evidence (`audio_visual_alignment/domain/speech.py`).
- `video_improvement` has no face input at all (Q5): exposure is decided on the whole frame.

**Cost (MEASURED, GX01, 8:52 of 1080p HEVC, CPU lane with 2 slots).** Total 1717.7 s = 3.2x real time:
decode 599.5 s (15960 frames, 7980 RGB samples), entities 421.8 s, motion 160.6 s, text/OCR 159.6 s,
embeddings 145.1 s, geometry 116.1 s, quality 55.7 s, saliency 21.0 s, shots 15.7 s (`run.log:637-848`).
For the whole take: 6194 s = 103 min of task time. Result per chapter: `shots=1`.

**What the editorial layers read (SAW: attribute reads in the 13 importing modules, counted by grep; generic names
such as `.text`, `.content`, `.quality` over-count).**

| Field of `VideoAnalysis` / `Shot` | Read by | Note |
| --- | --- | --- |
| `tracks` (moving boxes) | reframing, vfx, captions, alignment, production_project | the main time-resolved output |
| `events`, `identities` | alignment, broll, editing, pacing, continuity, vfx | |
| `text` / `overlays` (OCR) | captions, content, production_project, auto brief | burned-in text guard |
| `faces` | reframing, thumbnail, alignment, broll | empty in the baseline |
| `entities` | reframing, vfx, alignment | 422 s per chapter |
| `camera`, `motion` | editing, pacing, transitions, vfx, captions | |
| `framing`, `composition`, `geometry` | reframing, captions, continuity, broll, vfx | |
| `scores` (per shot) | broll, editing, pacing, reframing | one number per SHOT |
| `embeddings` (CLIP) | content_intelligence only (1 read) | only with `--content-uses-video` (off by default); the B-roll shot index inside video_intelligence was not traced |
| `retakes` (visual retake groups) | reframing only (1 read) | groups SHOTS; a single take has 1 shot, so it is empty |
| `lighting` | nobody (0 reads) | computed, never read |
| `crop_safe` | nobody (0 reads) | computed, never read |
| `body` | nobody (0 reads) | only in `deep` |

**The structural problem for this benchmark (THINK).** The analysis is organised per SHOT, and a shot is found by
picture change. A 9-minute locked-off talking head is ONE shot (`shots=1`, measured). Every per-shot observation
(quality, framing, lighting, scores, retake groups) is then one average over nine minutes. The edit needs the opposite:
per SENTENCE or per TAKE picture facts (is the speaker in frame, looking at the lens, holding the product, blurred,
mid-gesture at the cut). 103 minutes of CPU produce almost nothing the editor of this format can use. A talking-head
profile should (a) skip CLIP embeddings and OCR on the camera take, (b) run face/pose on a sparse grid and densely only
around candidate cut points and take boundaries, (c) report per speech segment, not per shot.

**Decode reuse (SAW).** One decode feeds all analyzers ("Video decoded once", `infrastructure/ffmpeg_frames.py`), and
each analyzer's signals are stored as their own derived asset (`video_intelligence.shots`, `.quality`, `.motion`, ...:
`run.log`), so adding the missing faces later re-decodes but does not recompute the other eight. Good design; the
decode itself (600 s) is paid again.

### Q2. Silence, pause, filler and retake detection

**Where it lives today (SAW).** Four layers, each with its own rules:

| Step | Where | Rule (file:line) |
| --- | --- | --- |
| Speech activity per 20 ms frame | `audio_intelligence/infrastructure/acoustic_extractor.py`, settings in `domain/analysis/config.py` | hop 0.02 s (`config.py:42`), activity margin 10 dB over the floor (`:50`), voicing threshold 0.45 (`:46`) |
| VAD inside ASR | WhisperX's pyannote VAD, package defaults | no option passed (`whisperx_engine.py:99-104`); not in the cache identity (speech-quality A15) |
| Word edges | `audio_intelligence/domain/analysis/snap.py:28-36` | a word end moves back to the last speech frame before a silent run >= 0.3 s, hangover 0.06 s, max lead 0.3 s, min change 0.15 s. Reason given in the file: forced alignment stretched "4." from 17.37 s to 29.64 s |
| Pauses and events | `audio_intelligence/domain/analysis/pauses.py`, `config.py:77-99` | min pause 0.15 s, short <= 0.4 s, long >= 0.9 s, min silence 0.3 s, suspect word confidence 0.5 |
| Fillers | `editing_intelligence/domain/speech.py:25-35` (Layer 3) | fixed list of 15 fillers; "pure filler" sentence = up to 4 tokens all from a 33-word list that includes `also, ja, genau, halt, eben, so, okay` (`:58-61`) |
| A second filler list | `spoken_truth/domain/build.py:38` | `aeh, aehm, ah, ahm, hm, hmm, also, halt, ja, na, ne` (different from the list above) |
| A third list | `production_project/domain/conform.py:294` | 9 four-letter filler stems |
| Cut point in a pause | `editing_intelligence/domain/assemble.py:372-436` (Layer 3) | gap over the profile's `pause_max` is trimmed to `pause_keep`; a "meaningful" pause (pacing verdict, emphasis, payoff) is shortened to a hold, "never in full" (`:382-384`); executable only if the silence ratio confirms it, both cut points reach `min_auto_confidence`, and timing is word level (`:426-435`) |
| Retakes | `production_project/domain/conform.py:307-345`; label only in `spoken_truth/domain/build.py:485-496` | see Q3 |

**Known precision problems (cited, not redone).** `docs/speech-quality/` (uncommitted: `git log -- docs/speech-quality`
is empty) lists them; the ones that touch Layer 1-2:
- A05: provider word times (Groq) and interpolated words can pass as if they were forced alignment.
- A11: the activity floor is global (p10/p95 over the whole file) and disagrees between 20 ms and 50 ms frames.
- A13: recording defects (clipping, hum, dropouts) are global proxies, not located in time.
- A15: the VAD, the snap defaults and the model weights are not in the cache fingerprint.
- A07: enhanced dialogue never reaches delivery (confirmed here in Q5).

**Which of that audit's recommendations are in the tree today (SAW).** The backlog itself says: "Entries are
proposals, not completed production fixes" and "The initial audit and this concrete proposal do not grant
implementation permission" (`docs/speech-quality/AUDIO_EDITING_IMPROVEMENT_BACKLOG.md:3-4, 49-50`). Checked against code:

| Backlog item | In the tree? | Evidence |
| --- | --- | --- |
| A01 keep protected pauses whole | No | `assemble.py:382-384` still shortens a meaningful pause to a hold ("kept as a beat, never in full") |
| A02 review candidates separate from executable cuts | Partly, pre-existing | `executable = confirmed and confident and word_level` (`assemble.py:435`); the approval chain was not traced (Layer 3/5) |
| A04 guard lexical cleanup | No | the 33-word phrase list is unchanged (`speech.py:31-35`) |
| A05 timing provenance | Partly, pre-existing | `WordTiming` labels exist (`transcript.py:27-32`); Groq is labelled `whisper_segment`; raw and snapped times are not both kept (`snap.py` replaces the word) |
| A07 enhanced dialogue to delivery | No | Q5 |
| A11 local floor / hysteresis | No | `config.py:50` single margin |
| A12 neural VAD comparison | No | only WhisperX's internal pyannote |
| A13 local defect detection | No | not found |
| A15 fingerprint VAD/snap/model | No | `values.py:112-124` `fingerprint_config` has no VAD or snap entry |
| A03, A10 reference labels and scorer | Not found in the tree | `docs/speech-quality/REFERENCE_AUDIO_EVALUATION_DATASET.md` describes it; no label file found (not searched outside docs) |

So: none of the speech-quality recommendations is implemented; the tree is the audited state.

**Judgement for this benchmark (THINK).** For a scripted take with many retakes, pause trimming is the small lever.
A removed 1 s pause saves 1 s; a missed repeat of a scene costs 30-60 s. The 4:47 of excess length in the baseline
cannot come from pauses alone. Fix take selection first (Q3), then use the pause rules only inside the chosen takes.

### Q6. The "no re-probing" rule: where a file is read or decoded again

**Header probes (SAW): the rule is mostly kept.** Each module has its own ffprobe fallback
(`audio_intelligence/infrastructure/ffmpeg_audio.py:126-127`, `video_improvement/infrastructure/ffmpeg_tool.py:134-139`,
`audio_improvement/infrastructure/ffmpeg_tool.py:113-114`, `proxy_manager/infrastructure/ffmpeg_tool.py:91-92`) behind a
`prior_inspection` / `inspection_facts` reader. In the baseline the stored inspection was used: "Source timing taken
from the stored inspection" (`run.log:104`), "Inspection reused" (`run.log:102`). Exceptions:
- `media_library` probes on import with its own `FfprobeProbe` before the inspection exists (`run.log:17-60`: one
  ffprobe per import). Cheap; the inspection then probes the same headers again.
- `screen_recording_intelligence/infrastructure/ffmpeg_probe.py` never reads an inspection (0 occurrences of
  "inspection" in the module's probe and use case). Not wired into the pipeline, so no effect today.

**Full decodes and full reads (MEASURED): the rule is broken in spirit.** For one 4 GB GoPro chapter in the DEFAULT path:

| # | Who | What | Cost |
| --- | --- | --- | --- |
| 1 | `media_library` import | read all bytes: SHA-256 + copy into the library (`infrastructure/file_inspector.py:121`, `local_storage.py:40`) | 25-33 s per chapter (`run.log:17-26`); 15 GB copied (backlog C-05) |
| 2 | `media_inspection` | `ffprobe -show_entries packet=...` over every packet (`ffprobe_prober.py:142-166`) | part of 1169 s |
| 3 | `media_inspection` | **full decode of every video and audio stream to null** (`ffprobe_prober.py:210-244`, `ffmpeg -i f -map 0:v? -map 0:a? -f null -`) because `InspectionConfig.depth` defaults to `FULL` (`domain/config.py:23`) and the pipeline passes no config (`executors.py:754`) | 1169 s per chapter, 4280 s for the take |
| 4 | `audio_intelligence` | demux + decode audio to 16 kHz WAV | about 9 s (`run.log:105-114`) |
| 5 | `video_intelligence` | second full video decode, sampled (`ffmpeg_frames.py`) | 600-640 s per chapter |
| 6 | thumbnail | one seek | 5-7 s |

Opt-in stages add more: `video_improvement` measures frames with its own `scene_analyzer.py` (it does not read the
quality/exposure signals `video_intelligence` already stored; `video_improvement` imports no
`video_intelligence` contract) and then decodes and re-encodes; `audio_improvement` measures noise and loudness that
`audio_intelligence` (K-weighted loudness) also measured; `proxy_manager` decodes and encodes; Resolve decodes for
the render.

**Why inspect takes 19 minutes (answers backlog C-02; SAW + MEASURED).** It is step 3: a software decode of 8:52 of
1080p HEVC plus audio, only to collect decoder error messages. It found nothing (`findings=0`, `verdict=valid`). It
runs in the LIGHT lane ("short probes and lookups", `media_pipeline/domain/values.py:50`; `plan.py:122`) with 4 slots, so
four full decodes ran at once beside two video analyses and one transcription on 16 threads. Three chapters finished
within 2 s of each other after 1169-1172 s (`run.log:384-394`), the shorter one after 768 s. Every other stage WANTS
the inspection (`plan.py:124-128`), so analysis of the camera files started only after it. Other callers already use
the cheap depth: `export_validation`, `quality_control`, `render_manager` pass `Depth.PROBE`
(`export_validation/application/validate.py:407`, `quality_control/application/measure.py:144`,
`render_manager/application/render.py:683`). The pipeline and `resolve_adapter/application/render_timeline.py:456` do not.

Options: (a) pipeline default `Depth.PROBE`, full decode only on request or when the packet table shows a problem:
saves about 71 min of CPU per benchmark run and 13-20 min of wall time; (b) keep the damage check but take it from
the video analysis decode that happens anyway (one decode, two consumers); (c) at least move it to the CPU lane.

### Q7. Decisions made by a regex, a fixed word list or a hand threshold

Only decisions inside Layer 1-2 (plus the Layer 3 lists that consume them, marked L3). Verdict column: R = rules are
the right tool, N = classic NLP, M = small model, L = LLM.

| # | Decision | Where | Visible effect | Verdict and reason |
| --- | --- | --- | --- | --- |
| 1 | Word edge snapping: silent run 0.3 s, hangover 0.06 s | `audio_intelligence/domain/analysis/snap.py:31-35` | every cut point | R. Signal processing on measured frames; needs labelled boundaries to tune (speech-quality A03), not a model |
| 2 | Speech activity: one global floor + 10 dB | `audio_intelligence/domain/analysis/config.py:50` | pauses, dead air, cut confirmation | R, but local: a floor per window with hysteresis (speech-quality A11). A neural VAD (Silero) is the fallback if labels show misses on soft speech |
| 3 | Pause classes 0.15 / 0.4 / 0.9 s | `config.py:77-79` | pacing advice, trims | R, relative to the speaker's own rate instead of absolute seconds |
| 4 | Suspect word: confidence < 0.5 | `config.py:99`; `spoken_truth/domain/build.py:480-482` | captions flag, mis-hearing label | R as a trigger; the REPAIR should be script-constrained (see 12) |
| 5 | Language choice | Whisper auto-detect per file | wrong aligner or nonsense on effect clips | R: take the language from the project (script language), detect only without a project |
| 6 | Filler words: three different fixed lists | L3 `editing_intelligence/domain/speech.py:25-35`; `spoken_truth/domain/build.py:38`; `content_intelligence/domain/lexicon.py:187-191`; L3 `conform.py:294` | sentences cut as "pure filler" | Lists are fine for "äh/ähm". `also, ja, genau, halt, eben` are content words in German ("Genau." as an answer, "also" as a connector). One shared list for hesitations (R); whether a short sentence is expendable is context: L (cheap, one call per video with the script) or keep it |
| 7 | Retake = same 4-letter stems, Dice >= 0.5, within 3 lines / 30 s | L3 `production_project/domain/conform.py:307-341` | which take is in the video; video length | Wrong tool. N: global sequence alignment of transcript to script (the script is known), then choose per script sentence. `spoken_truth/domain/align.py:159-170` already has an aligner (SequenceMatcher blocks + DP in gaps) and is not used for this |
| 8 | Retake label: exact repeat of >= 3 units within +-8 units | `spoken_truth/domain/build.py:44-45, 485-496` | label only | Same as 7 |
| 9 | Take choice: the last one | L3 `conform.py:324` | which delivery is shown | Needs a SCORE, not a rule: completeness against the script line (N), word confidence, fluency/hesitation events, loudness and pitch stability (all stored), picture facts at that time. Tie or low margin: an L judge over the 2-3 transcripts, or ask the owner |
| 10 | Sentence end: letter + `.!?`, digit + `.` is an ordinal | `media_pipeline/application/script_grounding.py:18-19`; L3 `conform.py:248-250` | line splitting, so retake units | R for now; Whisper's punctuation is the weak input, not the regex |
| 11 | Prices, units, ranks, firework specs (Schuss, Kaliber, Steighöhe), dates | `content_intelligence/domain/commerce.py:63-135`, `figures.py:15-54` | figure cards, counters | R for extraction (numbers are regular). The VALUE must come from the script's fact table when one exists; regex on ASR text is the fallback. Firework-specific spec regexes are format knowledge hard-coded in a general module |
| 12 | Number repair: script passage with character similarity >= 0.78 | `script_grounding.py:16` | text on a graphic | N: token alignment transcript-to-script (as 7) gives the script token for each spoken token; no similarity threshold needed |
| 13 | Retailer names: fixed regex of 12 names | `content_intelligence/domain/commerce.py:137-141` | brand logo / label choice | R, but as DATA of the project or brand kit (the script names the retailer), not code. Same class as backlog I-06 |
| 14 | Named things and product codes: capitalised-run regex, code regex `[A-Z]{1,3}\d{1,4}` | `content_intelligence/domain/references.py:37-59` | topic and reference detection, B-roll matching | M/N: the project knows its product names (file names in `03_pck`, the fact table). A gazetteer from the project beats a capital-letter regex on German text, where every noun is capitalised |
| 15 | Topic segmentation and relations: lexical TF-IDF | `content_intelligence` default `EmbeddingSettings.model=None` (`domain/config.py:91-93`); baseline `similarity=lexical-tfidf-v1` (`run.log:2182`) | story sections (3, 2, 2, 3 per chapter) | With a script: none of this is needed, the script's scenes ARE the structure (map speech to S01-S24). Without a script: M (sentence embeddings; the adapter exists, `infrastructure/transformers_embedder.py`, never switched on by the pipeline) |
| 16 | Discourse cues, key-info cues, stance (negation, hypothetical) by regex | `content_intelligence/domain/lexicon.py:44-175`, `keyinfo.py:29-49`, `stance.py:17-22`, `narrative.py:26-43` | hook/payoff roles, "strong claim" marks, graphics triggers | With a script: read roles from the script. Without: L once per video, cached; regex cues are brittle in spoken German |
| 17 | Shot boundaries, blur, exposure, motion thresholds | `video_intelligence/domain/profiles.py:170-420` | shot list, quality scores | R (classical vision is right and cheap) |
| 18 | Burned-in text vs scene text, lower third: height <= 0.25, <= 12 s | `video_intelligence/domain/profiles.py:386-387`, `domain/text_cues.py` | caption placement, caption suppression | R; already bitten once ("9AX" disabled all captions, `docs/model_audit/IMPLEMENTATION_REPORT.md` section 1) |
| 19 | Camera profile: firmware prefix `HD9.` | `video_improvement/domain/source.py:154` | grade | R |
| 20 | Processing profile from the camera: GoPro -> `outdoor` | `video_improvement/domain/source.py:153` | exposure and roll-off strength | Wrong key. The scene decides (indoor/backlit/night), not the camera: measured histogram + face region (R on measurements) |
| 21 | PII in screen recordings: regexes | `screen_recording_intelligence/domain/pii.py` | blur regions | R + OCR; module not wired, not judged further |
| 22 | Chapter grouping | none | 4 recordings instead of 1 | R: GoPro file name pattern `G[XH]ccnnnn` + equal stream parameters + contiguous creation times/timecode from the stored inspection |

## (a) Module table

Status words: WIRED-DEFAULT (runs in `DEFAULT_STAGES`), WIRED-OPT-IN (a stage exists, off by default), SIDE-PATH
(reached only through another module), UNUSED (registered at start-up, no pipeline caller).

| Module | Status | Started by | Algorithms / models / tools | Stored output | Consumers | Tests |
| --- | --- | --- | --- | --- | --- | --- |
| `media_inspection` | WIRED-DEFAULT | `TaskKind.INSPECT`, joins every run (`plan.py:342-345`) | ffprobe headers + packet table + first-frame side data; ffmpeg full decode at depth FULL (default); 873 lines of rules (`domain/rules.py`): VFR, discontinuity >= 1 s, A/V offset > 0.04 s, bits/pixel < 0.02 | derived asset `media_inspection` (JSON) | every stage via `prior_inspection` readers; export/QC/render with depth PROBE | 10 unit files, 4 touch ffmpeg; `tests/integration/media_inspection` |
| `proxy_manager` | WIRED-OPT-IN (`proxy`, `--all`) | `TaskKind.PROXY` | ffmpeg encode by profile, validation of the result (`domain/validation.py`), own SQLite records (`infrastructure/sqlite_store.py`) | proxy as library asset + records | timeline source table (not traced further) | 13 files |
| `asset_relationships` | WIRED-OPT-IN (`relationships`) | `TaskKind.RELATIONSHIPS` | detectors over STORED inspections (no probing, `executors.py:948`); proposes claims, a person decides; own SQLite | claims, lineage | broll, continuity, story import its contract | 23 files |
| `audio_improvement` | WIRED-OPT-IN | `TaskKind.AUDIO_IMPROVEMENT` | measured conditional chain: high-pass, `afftdn` + hum notch, spectral de-reverb, de-esser, `acompressor`, loudness + limiter; profiles youtube (default), social_video, podcast, cinematic, ambience_preserving | improved audio asset + provenance | timeline only with `prefer_improved`; `audio_intelligence.prior_processing` | 8 files |
| `video_improvement` | WIRED-OPT-IN | `TaskKind.VIDEO_IMPROVEMENT` | source profile (explicit > camera metadata > tags > Rec.709 > generic), scene measurement, plan (exposure, WB, roll-off, saturation, denoise, sharpen), one 3D LUT in float64, ffmpeg 16-bit RGB tetrahedral, x264/x265/ProRes, audio copy | improved video asset + provenance; "footage needed nothing; source kept" possible | timeline only with `prefer_improved` | 9 files |
| `audio_intelligence` | WIRED-DEFAULT | `TaskKind.AUDIO_ANALYSIS` | ffmpeg 16 kHz mono; WhisperX large-v3 int8 + pyannote VAD + wav2vec2 alignment; Praat pitch (parselmouth 0.4.7), RMS, K-weighted loudness, activity; fusion: baseline, rates, pauses, events, emphasis scores; word snapping; optional pyannote diarizer (not used by the pipeline); optional Groq engine | `audio_extraction`, `transcription`, `acoustic_measurements`, `audio_intelligence` | content, alignment, story, pacing, edit, captions, graphics, sound design, vfx | 22 files, 12 touch ffmpeg/wav |
| `video_intelligence` | WIRED-DEFAULT (faces unavailable in the baseline) | `TaskKind.VIDEO_ANALYSIS` | one ffmpeg decode; numpy shots/quality/motion/saliency/geometry; SSDlite320-MobileNetV3 (COCO); RapidOCR; CLIP ViT-B/32; MediaPipe face/pose/hand (package missing); optional VLM descriptions (`deep`) | one derived asset per analyzer (`video_intelligence.<analyzer>`) + the analysis document | alignment, reframing, vfx, captions, edit, pacing, broll, continuity, transitions, thumbnail, auto brief | 19 files |
| `content_intelligence` | WIRED-DEFAULT | `TaskKind.CONTENT_ANALYSIS` | sentence units, segmentation, lexical TF-IDF similarity (default), regex lexicons EN/DE for cues, figures, commerce, references, stance; embedder and LLM adapters exist and are not switched on by the pipeline | content analysis document | story, broll, pacing, captions, alignment | 17 files |
| `audio_visual_alignment` | WIRED-DEFAULT | `TaskKind.ALIGNMENT` | pure domain: clock mapping, speech-on-screen evidence, semantic links, opportunities; 1-5 s per asset | alignment document | story, pacing, broll, edit, reframing, continuity | 11 files |
| `spoken_truth` | SIDE-PATH (only with `--opportunities`) | `opportunity_engine/application/plan.py`, `from_words.py` | script parser (S-scenes, slots, directions, fact table), number folding (German number words), token alignment (difflib blocks + DP), divergence classes, number conflicts | part of the opportunity plan (own storage not traced) | opportunity_engine only | 3 unit files, no media |
| `screen_recording_intelligence` | UNUSED by the pipeline | `scripts/opportunity/probe_screen.py`; registered in `bootstrap/modules.py` | ffmpeg probe, RapidOCR reader, crop/retime/align/PII plans | none traced | none | 2 unit files |

Not found anywhere in scope: chapter joining, lens correction, speaker diarization in the pipeline path, a take table.

## (c) Hand-off contracts out of Layers 1-2

| Consumer | Needs | Gets today | Where information is lost |
| --- | --- | --- | --- |
| Script conform / edit (L3) | for each script sentence: every take (file, start, end), completeness, a quality score, the chosen one and why | one transcript per file, lines split by punctuation; retakes only as "earlier line similar to a later one within 30 s" | all Layer 2 quality signals (word confidence, hesitation events, pitch/energy stability, picture facts) stop at the stored documents; nothing joins them to "a take" |
| Any cross-file logic | one timeline for one recording | 4 assets, 4 clocks, 4 speaker baselines | at import: no recording group |
| Graphics / captions (L4) | exact product names and numbers as written | ASR text; numbers repaired late for graphics only | no script-constrained transcript; `spoken_truth` holds the right answer on a side path |
| Reframing / thumbnails | face box, eyes, head pose over time | person box only (faces missing) | environment drift; no preflight |
| Colour / finishing | source colour facts, a measured correction per recording | facts exist in the inspection; no correction reaches the timeline by default | improvement output is not a default input of the timeline; no face-weighted exposure |
| Edit at cut points | is the picture usable at this instant (blink, blur, hand over face, product in frame) | per-shot averages over a 9-minute shot | shot-based aggregation |
| Story (L3) | the script's scene structure mapped to time | lexical topic segments per chapter (3, 2, 2, 3 sections) | the script is not an input of Layer 2 at all |
| Mix (L5) | cleaned dialogue | camera original | `prefer_improved` off; improvement not requested |
| Everyone | word times with provenance | local: aligned + confidence + snapped (raw time not kept); hosted: no confidence | hosted path (Q1) |

## (d) Quality gates: existing and missing

Existing (SAW):
- Inspection verdict `valid / warning / ...` with findings (`media_inspection/domain/rules.py`); it never blocks: "a failed
  inspection never blocks" (`plan.py:92-93`).
- Transcript validation: findings kept in `metadata.warnings`, "never edits data" (`audio_intelligence/README.md`);
  22 and 14 warnings in the baseline were stored and shown nowhere in the run report (`report.json` task warnings are
  empty for audio_analysis).
- Alignment failure policy `ERROR`: an unsupported language fails loudly (`values.py:83`).
- Analyzer state per analyzer; a missing one makes the task `partial` (`executors.py:874-886`).
- Improvement modules verify their own output (`audio_improvement/domain/verification.py`,
  `video_improvement/domain/verification.py`) and may keep the source ("footage needed nothing").
- Model files: pinned checksum (`video_intelligence/infrastructure/model_files.py:81-93`).
- Tests: unit and integration suites per module (`tests/unit/<module>`, `tests/integration/<module>`), on generated
  media and fakes. `benchmarks/model_audit/asr/bench_asr.py` and `script_wer.py` exist (not read).

Missing (THINK, each tied to a finding):
- No preflight that the environment can do what the run needs (mediapipe) before 100 minutes of analysis.
- No transcript accuracy gate: no WER against the script, no list of script numbers/names not found in the speech
  in the default path (that is exactly `spoken_truth`'s report, unused).
- No coverage gate: "which script sentences have no take / more than one take".
- No picture gate on the camera recording: exposure of the face region, speaker size in frame, backlight.
- No gate that `partial` analysis results must be acknowledged: the delivery run went on with faces missing.
- No test on real media for any module in scope: no German speech reference, no real GoPro file, no retake fixture
  (`tests/fixtures` holds only `brief_to_cut`). The speech-quality reference dataset is described, not built.

## (e) Failure and recovery behaviour

- Dependencies: a stage that only WANTS an upstream result runs without it; one that NEEDS it becomes
  `skipped_dependency` (`media_pipeline/domain/values.py:63-71`; `plan.py:121-295`). Audio analysis failure therefore
  removes content, story, pacing and everything after; video analysis failure removes alignment and reframing only.
- Degradation is explicit and non-blocking: `partial` + warnings (faces), content stages `not_available`
  (`content_intelligence/application/analyze_content.py:453-523`), similarity falls back to lexical and reports it.
- Caching: every result is a derived library asset keyed by source content + operation + version + config
  (`audio_intelligence/README.md` "Reuse"); device and batch size are excluded. A rerun reports `reused`. There is no
  force flag: "Use a fresh `--home` to recompute everything" (`scratch/run_pipeline.py:17-18`). Consequence: a
  transcript made without a pinned language or without vocabulary stays until a config field changes its fingerprint.
- Video analysis stores each analyzer's signals separately, so installing mediapipe later computes only faces (plus
  one more decode).
- Cancellation: Ctrl+C once finishes cleanly (`scratch/run_pipeline.py:14-15`); inference is serialised under one lock
  (`whisperx_engine.py:92`); a cancelled 25-minute transcription is lost (no partial result; inferred from code).
- Timeouts: inspection decode 7200 s, packet read 1800 s (`ffprobe_prober.py:39-40`).
- Hosted ASR: 4 attempts, retry on 429/5xx, gives up when `Retry-After` exceeds 120 s
  (`groq_transcription.py:55-58, 78`); a failed window fails the whole transcript (inferred).
- Missing model: fails fast with the fetch command (`whisperx_engine.py:204-206`), never downloads silently.

## (f) Findings, ranked by expected effect on the finished video

### L12-001  Layer 2 produces no take table; nothing ranks takes
- Category: missing capability / hand-off | Affected modules: audio_intelligence, spoken_truth, (consumer) production_project | Production stages: analysis -> conform -> edit | Formats: every scripted format; strongest for single-take talking head
- Current implementation: retakes are found in Layer 3 by stem-Dice >= 0.5 within 3 lines and 30 s, per file, "the last take stands" (`production_project/domain/conform.py:307-341, 324`). `spoken_truth` only labels an exact repeat within +-8 units (`spoken_truth/domain/build.py:44-45, 485-496`) and is off the default path.
- Evidence: no quality signal is read in `conform.py` (grep for confidence, fluency, loudness, quality: no line). Layer 2 stores word confidence (`audio_intelligence/domain/transcript.py:49`), 820-1038 audio events per chapter (`analysis/run.log:623,1053`), expressiveness/monotony scores, picture quality curves.
- Observed behaviour: baseline delivered 14:17 for a 7:30-9:30 script from a 32.6 min take (orchestrator, backlog B-02). Which repeats survived was not read from the edit plan.
- Quality problem or opportunity: repeated scenes stay in the video; the kept take is the last, not the best.
- Root-cause hypothesis: the retake rule was built for a restart of one sentence, not for a scene repeated minutes later; no module owns "takes".
- Alternatives: simplest: widen the window and compare across files (more false positives, still no ranking) / more advanced: global alignment of the whole take to the script (reuse `spoken_truth/domain/align.py`), emit per script sentence all takes with completeness and a score from stored signals / hybrid: that, plus an LLM or the owner only where the top two takes are within a margin.
- Recommended approach: the hybrid. Make it a Layer 2 result (a stored "take table") so conform, edit and review all read the same thing.
- Expected impact: quality: large (length on target, best delivery kept) / cost: seconds of CPU; optional LLM call per ambiguous sentence / time: no extra analysis, signals exist.
- Complexity: M   Risk: wrong take chosen when the script was changed on purpose while recording (keep ad-lib policy explicit)   Confidence: high that it is the main lever, medium on the scoring weights
- Verification method: on the ALDI take, label by hand for 10 script scenes which take is best; measure coverage (every S01-S24 sentence has >= 1 take), duplicates in the edit (target 0), delivered length within 7:30-9:30, agreement of the chosen take with the hand label.
- Status: Confirmed (code); effect size Experiment proposed. Adds evidence to B-02.

### L12-002  One recording in four chapter files is analysed as four recordings
- Category: input model | Affected modules: media_library (import), media_inspection, asset_relationships, audio_intelligence, video_intelligence | Production stages: import -> all analysis | Formats: every long GoPro/DJI/camera take
- Current implementation: each chapter is its own asset with its own inspect, ASR, baseline, video analysis, content analysis and story (`report.json`: 4 full task sets). No detector knows chapters (`asset_relationships/domain/detection.py`: no chapter rule); relationships are opt-in and proposals only (`executors.py:948-951`). Retakes are grouped `by_asset` (`conform.py:326-329`).
- Evidence: story sections 3, 2, 2, 3 per chapter; language detected per file (`run.log:249`).
- Observed behaviour: a sentence across 8:52 / 17:45 / 26:37 is transcribed as two fragments; a first attempt and its repeat on two sides of a boundary are never compared (inferred from code; the boundary words were not read).
- Quality problem or opportunity: lost or broken sentences at three points; retake detection blind at the boundaries; per-chapter speaker baselines.
- Root-cause hypothesis: the library's unit is the file; there is no "recording" above it.
- Alternatives: simplest: detect chapters by name pattern + inspection facts and concatenate the AUDIO into one prepared WAV for ASR, mapping times back to (file, time) / more advanced: a recording group in the library with an ordered part list and one clock that every module addresses / hybrid: start with the audio join and a shared mapping helper; picture stays per file.
- Recommended approach: the hybrid; it fixes ASR, baselines and retakes without touching 15 GB of video.
- Expected impact: quality: medium (three boundaries, but each can hold a key sentence) / cost: none / time: one ASR run instead of four model warm-ups.
- Complexity: M   Risk: wrong grouping of unrelated files (require equal stream parameters and contiguous timecode)   Confidence: high
- Verification method: transcript words within +-5 s of each chapter boundary compared with listening; no cut inside a sentence at those times in the edit.
- Status: Confirmed in code; effect at the boundaries Needs investigation. Adds a design to B-13.

### L12-003  The camera picture reaches delivery untouched; improvement is off, unconsumed, and keyed to the camera instead of the scene
- Category: default behaviour / colour | Affected modules: video_improvement, audio_improvement, media_pipeline, edit_plan_compiler | Production stages: improvement -> timeline -> render | Formats: all with camera footage; worst for backlit indoor GoPro
- Current implementation: improvement is not in `DEFAULT_STAGES` (`run_pipeline.py:52-63`); its output is used only with `--timeline-derivatives prefer_improved` (`executors.py:504-506`); `resolve_auto_grade` is off (`executors.py:458-459`); GoPro maps to processing profile `outdoor` (`video_improvement/domain/source.py:148-155`); no lens handling (no match for lens/fisheye/lenscorrection/v360); exposure is planned on the whole frame.
- Evidence: `v0/run.log:1179-1189`: `audio_improvement`, `video_improvement`, `reframing` all `skipped_disabled not requested`; `vfx_overrides: {'punch_in.apply': 'never'}` (`v0/run.log:413`).
- Observed behaviour: delivered picture dark and flat, speaker small in a wide frame (orchestrator's assessment, B-09).
- Quality problem or opportunity: the first thing a viewer sees is uncorrected; dialogue is raw camera sound.
- Root-cause hypothesis: improvement was designed as a standalone derivative ("nothing downstream reads them", `plan.py:94-95`) and never became part of the delivery contract.
- Alternatives: simplest: run improvement for camera-role recordings and set `prefer_improved` in the format profile (re-encodes 32 min of video; cost not measured) / more advanced: compute the correction once (measured, face-weighted) and apply it as a clip-level primary correction in Resolve and as a filter in a preview render, no intermediate file / hybrid: audio improvement rendered (cheap), picture correction as parameters.
- Recommended approach: the hybrid, plus a scene-based processing choice (indoor, backlit, night) from measurements instead of camera model.
- Expected impact: quality: large and immediately visible / cost: audio render minutes; picture parameters seconds / time: small.
- Complexity: M   Risk: over-correction ("do not destroy good media"): keep the existing bounded planner and the "needed nothing" outcome   Confidence: medium (the cause of "dark" may also be a range misreading in Resolve, see section g)
- Verification method: same three frames (start, middle, end) from source, improved file and delivered video; luma histogram of the face region; owner's eye.
- Status: Confirmed (wiring); picture effect Experiment proposed. Adds evidence to B-09.

### L12-004  Face analysis silently missing: package not installed, run continues as "partial"
- Category: environment / gate | Affected modules: video_intelligence, reframing_intelligence, thumbnail_design, audio_visual_alignment | Production stages: video analysis -> reframing, thumbnails | Formats: all with a person
- Current implementation: an unavailable analyzer becomes `not_available`; the task is `partial` with a warning (`executors.py:874-886`); downstream stages run.
- Evidence: `unavailable={'faces': "the Python package 'mediapipe' is not installed (install the 'vision' extra)"}` (`analysis/run.log:109`); `uv.lock:1574-1575` pins mediapipe 1.1.0; the other `vision` packages are installed. 21 partial tasks (`report.json`).
- Observed behaviour: no face data for any of the 17 assets; the 100+ minutes of video analysis must be partly repeated (decode + faces) to get it.
- Quality problem or opportunity: no face-aware crop, no reaction picture, no speaker-on-screen evidence.
- Root-cause hypothesis: `uv run --no-sync` with an environment that drifted from the lock; no preflight.
- Alternatives: simplest: sync the environment / more advanced: a preflight that lists every analyzer and model a requested stage needs and stops (or asks) before any long task / hybrid: preflight warns, and a format profile can declare "faces required".
- Recommended approach: preflight + "required capability" per format profile.
- Expected impact: quality: enables B-09's reframing / cost: avoids a wasted 100-minute pass / time: seconds.
- Complexity: S   Risk: low   Confidence: high
- Verification method: rerun video analysis: `faces` computed, others `reused`; reframing output changes.
- Status: Confirmed. Adds the actual cause to B-09.

### L12-005  The recogniser knows nothing about the project; mis-hearings are repaired late, twice, and only partly
- Category: accuracy / hand-off | Affected modules: audio_intelligence, spoken_truth, media_pipeline (script_grounding) | Production stages: transcription -> everything textual | Formats: all scripted formats, product and number heavy ones most
- Current implementation: `model.transcribe(samples, batch_size, language, chunk_size)` only (`whisperx_engine.py:99-104`); language auto-detected per file unless `--language` (`run.log:249`); graphics text is grounded in the script afterwards (`script_grounding.py:16`, similarity 0.78); `spoken_truth` classifies differences but runs only with `--opportunities`.
- Evidence: `TranscriptionConfig` has no prompt or vocabulary field (`audio_intelligence/domain/values.py:67-95`); no `TaskKind` for spoken truth (`media_pipeline/domain/values.py:9-44`).
- Observed behaviour: not measured: no WER or name/number recall exists for the benchmark (22 and 14 transcript warnings were stored, not read).
- Quality problem or opportunity: a misheard product name weakens the script match and the retake test and goes verbatim into captions.
- Root-cause hypothesis: the script entered the system at Layer 3/4, after the analysis layer was finished.
- Alternatives: simplest: pin the language from the project and pass an initial prompt built from the script's product names and numbers / more advanced: after ASR, align transcript to script and store a corrected transcript (script token where the difference is a likely mis-hearing; spoken token where the presenter really deviated), with both kept / hybrid: both; the alignment is the same one L12-001 needs.
- Recommended approach: the hybrid; make `spoken_truth` a default Layer 2 stage whenever a script exists.
- Expected impact: quality: medium to large for names and numbers / cost: none / time: none (language pinning even saves detection time).
- Complexity: S (prompt, language) + M (corrected transcript)   Risk: a prompt can bias Whisper to hallucinate listed names: measure   Confidence: medium
- Verification method: count script product names and numbers found in the transcript before/after; hand-check 2 minutes of audio.
- Status: Confirmed (code); size Needs investigation.

### L12-006  Inspection decodes every file completely by default: 19 min per chapter, in the "light" lane
- Category: cost / scheduling | Affected modules: media_inspection, media_pipeline | Production stages: first stage of every run | Formats: all; scales with footage length
- Current implementation: `InspectionConfig.depth = Depth.FULL` (`media_inspection/domain/config.py:23`); FULL runs `ffmpeg -i f -map 0:v? -map 0:a? -f null -` (`infrastructure/ffprobe_prober.py:133-134, 210-244`); the pipeline passes no config (`executors.py:754`); lane LIGHT, 4 slots (`plan.py:122`).
- Evidence: `Inspection created [... findings=0 depth=full seconds=1169.2]` (`run.log:384`), 1170.4, 1171.7, 767.7 s for the four chapters; sum 4279 s.
- Observed behaviour: 71 min of CPU to find nothing; analysis of the camera files waits for it (they WANT the inspection); four decodes at once slow the ASR and video analysis running beside them.
- Quality problem or opportunity: none for the video; pure cost and wall time (13-20 min at the start of every fresh run).
- Root-cause hypothesis: FULL was chosen as a safe default when files were short clips.
- Alternatives: simplest: pipeline passes `Depth.PROBE` (as export_validation, quality_control and render_manager already do) / more advanced: take decoder errors from the video-analysis decode that runs anyway / hybrid: PROBE by default, FULL when the packet table shows gaps or on request, in the CPU lane.
- Recommended approach: the hybrid.
- Expected impact: quality: none / cost: -71 min CPU per benchmark run / time: about -15 min wall.
- Complexity: S   Risk: a damaged file is found later (by the video analysis decode or the render) instead of first   Confidence: high
- Verification method: rerun inspect on one chapter with PROBE: seconds, same facts except `decode_checked`.
- Status: Confirmed. Answers C-02.

### L12-007  Video analysis is shot-based: 103 CPU-minutes give one shot per chapter and per-shot averages
- Category: fit of method to format / cost | Affected modules: video_intelligence and its consumers | Production stages: video analysis -> edit, reframing | Formats: talking head, single take
- Current implementation: profile `standard` runs 8 analyzers on every sampled frame (`video_intelligence/domain/profiles.py:673-708`); observations and scores are per shot (`domain/result.py:71-99`).
- Evidence: `shots=1` for each chapter; GX01 1717.7 s: decode 599.5, entities 421.8, motion 160.6, OCR 159.6, CLIP 145.1 (`run.log:637-848`); `lighting` and `crop_safe` have 0 readers, `embeddings` 1 reader behind an off-by-default flag, `retakes` empty for a single shot (grep counts, section Q4).
- Observed behaviour: 6194 s of task time for the take; RapidOCR logged an empty result 740 times.
- Quality problem or opportunity: the edit gets no picture fact at sentence or take level; cost without use.
- Root-cause hypothesis: the model of "a video is a sequence of shots" fits edited or multi-shot footage, not a locked-off take.
- Alternatives: simplest: a `talking_head` analysis profile without CLIP and OCR, sparse detection / more advanced: report by speech segment and by candidate cut point (face present, eyes, blur, hand/product), dense only there / hybrid: both, chosen by camera role and shot count after the cheap shot pass.
- Recommended approach: the hybrid.
- Expected impact: quality: medium (better cut and take choice, input to L12-001) / cost: estimated well under half of today's time (not measured) / time: same.
- Complexity: M   Risk: B-roll search loses embeddings for camera takes (they are not B-roll)   Confidence: medium
- Verification method: time per chapter; presence of per-segment picture facts in the take table; no change in outputs that consumers read.
- Status: Confirmed (measurements); redesign Experiment proposed.

### L12-008  Transcription costs 79 CPU-minutes; the hosted path is fast but drops confidence and forced alignment
- Category: cost / precision trade-off | Affected modules: audio_intelligence, editing_intelligence (consumer) | Production stages: transcription -> cut precision | Formats: all
- Current implementation: local large-v3 int8 on CPU, one job at a time (lane GPU, 1 slot); Groq option uploads 16 kHz mono FLAC windows (`groq_transcription.py:70-75, 212`), returns Whisper word times without confidence (`:15-17, 184`).
- Evidence: 1628 s for 357.5 s of audio under load, 709 s for ~532 s with less load (`run.log:619`, `report.json`); `editing_intelligence/domain/assemble.py:662` needs word confidence >= 0.7, `:435` needs `word_level`.
- Observed behaviour: 2.4x real time on average; contention changed it from 1.3x to 4.6x.
- Quality problem or opportunity: with hosted ASR every word has no confidence; trims are expected to lose word precision (inferred from code).
- Root-cause hypothesis: the hosted engine was added as an engine swap; the aligner was left behind.
- Alternatives: simplest: `large-v3-turbo` locally (-35 % CPU per `docs/model_audit/IMPLEMENTATION_REPORT.md`, accuracy on German not verified) / more advanced: hosted text + LOCAL wav2vec2 forced alignment (about 2 min measured for 6 min of audio) so times and confidence stay first class / hybrid: turbo locally for NDA projects, hosted + local alignment otherwise; one audio file per recording (L12-002).
- Recommended approach: hosted (or turbo) text + local alignment, after a small accuracy check.
- Expected impact: quality: neutral to better cut precision on the hosted path / cost: about -70 CPU-minutes per video / time: about -1 h on a fresh run.
- Complexity: M   Risk: privacy (audio leaves the machine; this benchmark is not sponsored, but the consent flag must stay)   Confidence: medium
- Verification method: same chapter through three paths; compare word boundaries at 20 pauses against the waveform; names/numbers recall; wall time.
- Status: Confirmed (cost); alternatives Experiment proposed.

### L12-009  Content analysis ignores the script and segments each chapter by lexical TF-IDF
- Category: wrong tool for a scripted video | Affected modules: content_intelligence, story_architecture (consumer) | Production stages: content analysis -> story | Formats: scripted formats
- Current implementation: `EmbeddingSettings.model = None` selects lexical similarity (`content_intelligence/domain/config.py:91-93`); the pipeline sets only the device (`executors.py:894-896`); cues, figures, references and stance come from regex lexicons (Q7 rows 11-16).
- Evidence: `similarity=lexical-tfidf-v1`, segments 9/12/13/6, topics 7/7/8/3 for the four chapters (`run.log:2182-2227`); story sections 3/2/2/3.
- Observed behaviour: the "story" of each chapter is derived from about 500 recognised words, repeats included; S01-S24 are not an input.
- Quality problem or opportunity: section labels, hooks and "key information" are guessed from ASR text although the owner wrote them down.
- Root-cause hypothesis: Layer 2 was built for unscripted footage first.
- Alternatives: simplest: when a script exists, map speech to script scenes (L12-001's alignment) and let the scenes be the segments / more advanced: keep content analysis only for ad-libs and unscripted parts / hybrid: script-led with a fallback to the present method when no script is given.
- Recommended approach: the hybrid.
- Expected impact: quality: medium (structure and labels match the script) / cost: none / time: none.
- Complexity: M   Risk: low   Confidence: medium (how much of the story plan survives into the delivered video was not traced; Layer 3 scope)
- Verification method: section boundaries of the story plan against S01-S24 times.
- Status: Confirmed (code and log); effect Needs investigation with the Layer 3 auditor.

### L12-010  German content words are treated as fillers; three different filler lists
- Category: rule quality | Affected modules: editing_intelligence (L3), spoken_truth, content_intelligence, production_project (L3) | Production stages: cleanup, retake test | Formats: German speech
- Current implementation: `FILLER_PHRASE_WORDS` includes `also, ja, genau, naja, halt, eben, so, okay` and a sentence of up to 4 such tokens is "pure filler" (`editing_intelligence/domain/speech.py:31-35, 58-61`); other lists at `spoken_truth/domain/build.py:38`, `content_intelligence/domain/lexicon.py:191`, `conform.py:294`.
- Evidence: quoted above (Q2).
- Observed behaviour: not seen running; whether a "Genau." or "Also, ja." that carries meaning was cut in the baseline was not checked.
- Quality problem or opportunity: small losses of natural speech; inconsistent behaviour between modules.
- Root-cause hypothesis: lists grew per module.
- Alternatives: simplest: one shared hesitation list (äh, ähm, hm), discourse words never cut alone / more advanced: decide expendability with the script as reference (a short sentence not in the script and not an answer) / hybrid.
- Recommended approach: the simplest now; the script-based rule comes with L12-001.
- Expected impact: quality: small / cost: none / time: none.
- Complexity: S   Risk: low   Confidence: medium
- Verification method: list every cut classified "pure filler" in the benchmark edit and read them.
- Status: Confirmed (code); effect Needs investigation. Supports speech-quality A04.

### L12-011  None of the speech-quality audit's recommendations is in the tree
- Category: process | Affected modules: audio_intelligence, editing_intelligence | Production stages: cleanup | Formats: all
- Current implementation / Evidence: table in Q2 (A01, A04, A07, A11, A12, A13, A15: not implemented; A02, A05 partly, pre-existing). The docs are uncommitted and say "proposals, not completed production fixes".
- Observed behaviour: the tree equals the audited state.
- Quality problem or opportunity: known boundary risks remain (meaningful pauses shortened, unfingerprinted VAD and snap settings).
- Root-cause hypothesis: waiting for approval and for a labelled reference (A03).
- Alternatives / Recommended approach: do not start with A01/A02 for this benchmark; take selection (L12-001) moves minutes, pause rules move seconds. Use the ALDI take as the labelled reference A03 asks for.
- Expected impact: ordering only.   Complexity: -   Risk: -   Confidence: high
- Verification method: -
- Status: Confirmed.

### L12-012  Scheduling: lanes do not describe a CPU-only machine
- Category: cost | Affected modules: media_pipeline | Production stages: all analysis | Formats: all
- Current implementation: transcription and content analysis are in lane GPU (1 slot) even with `--cpu-only`; inspect in LIGHT (4 slots) although it decodes; video analysis in CPU (2 slots) (`media_pipeline/domain/plan.py:122-129`).
- Evidence: peak 7 tasks at once (`report.json` `peak_total: 7`) on 16 threads, each multi-threaded; ASR real-time factor 1.3x to 4.6x depending on what ran beside it.
- Observed behaviour: wall 5948.6 s for the analysis pass.
- Quality problem or opportunity: wall time; no quality effect.
- Root-cause hypothesis: lanes were designed around a GPU.
- Alternatives: simplest: fix L12-006 (removes the worst contention) / more advanced: a CPU budget in threads per task instead of slots / hybrid.
- Recommended approach: L12-006 first, then measure again before changing the scheduler.
- Expected impact: time only.   Complexity: S-M   Risk: low   Confidence: medium
- Verification method: wall time of the analysis pass before/after.
- Status: Hypothesis (contention inferred from timings).

## (g) Not verifiable statically; needs the benchmark or a look at stored results

1. Transcript accuracy on this take: WER, recall of the script's product names and numbers, the content of the 22 / 14
   transcript warnings, and what Whisper produced for the 13 effect clips (words from bangs and music?).
2. The words within +-5 s of the three chapter boundaries (lost, doubled or split sentences).
3. Which repeated scenes survived into the 14:17 edit and why (needs the edit plan and conform output; Layer 3).
4. Why the delivered picture is dark: raw exposure (backlit), or a full-range (yuvj420p) file read as video range in
   Resolve. One frame compare, source versus delivered, settles it.
5. Whether the benchmark files carry firmware `HD9.` in the stored inspection (so `gopro_hero_9` would be detected) and
   what `color_range` the inspection stored.
6. Cost of `video_improvement` and `audio_improvement` on 32.6 min (never run in the baseline).
7. Whether `mediapipe 1.1.0` installs and runs on this Windows / Python 3.13 environment, and how long faces take.
8. The exact rule behind `word_level` and the behaviour of the edit with a hosted (no-confidence) transcript.
9. `large-v3-turbo` versus `large-v3` on German with product names; behaviour of an `initial_prompt` in WhisperX
   (API details not checked against current WhisperX documentation: the `ctx7` lookup was not run in this audit).
10. Consumers of proxies and of `asset_relationships` claims in Layers 3-5 (only the import lists were read).
11. Attribute-read counts in Q4 are grep counts over consumer modules: `lighting`, `crop_safe`, `body` with 0 reads are
    solid; generic names (`text`, `content`, `quality`) are upper bounds.
12. Tests were not run and not read in depth; "no real media" rests on the fixture folder and file-name survey.
