# Media House — Audio Intelligence, Smart Sound Design, Music Direction & Automatic Mixing Engine

## 1. Overview & Architectural Principles

The Media House audio stack is upgraded end-to-end across five collaborating modules while strictly preserving Hexagonal/DDD boundaries (`tests/architecture`: 385/385 passing):

- **`media_pipeline` (`layer4_inputs.py`, `brochure_stage.py`)**: Emits deterministic, frame-accurate visual animation events (`SyncEvent` with `is_mandatory`, `mix_profile`, exact clamped animation timing) and sentence/pause `TranscriptCue` data directly from planned motion graphics, transitions, brochure pages, screen clicks, and caption emojis.
- **`music_and_sound_design`**: Separates mandatory deterministic visual SFX from contextual AI creative sound design, scores and arranges background music exclusively from the 18-track **YungBrooke** catalog, enforces contextual riser validation and conflict resolution, and plans dynamic music automation and intentional music breaks.
- **`bootstrap/ai_bridges.py`**: Connects a two-stage `SoundDesignAdvisor` via Media House's existing OpenRouter gateways:
  1. **Stage 1 (`TaskTextGenerator` / `TaskProfile.FAST_STRUCTURED`)**: Single batched JSON call per video proposing contextual creative SFX, YungBrooke music direction, and intentional breaks (strictly validated against real `SoundIndex` IDs).
  2. **Stage 2 (`DecisionService` / `typesafe/jev-1.14`)**: Optional batched cross-model verification gate (`~270 ms`, `~$0.0002`, SHA-256 cached) that vetoes figurative/off-tone false positives (`p < 0.50`) before placement. Measured on a 20-item German sound-design benchmark (10 true creative hits + 10 figurative/off-tone traps): **100.0% accuracy (20/20, 0 FP, 0 FN)** across repeat runs vs `anthropic/claude-haiku-5.5` (`4,706 ms`, `$0.000665`) and `~deepseek/deepseek-flash-latest` (`5,839 ms`, `$0.001897`). Degrades cleanly when offline.
- **Canonical Shared Asset Root (`shared/configuration/settings.py`)**: `LibrarySettings` unifies ALL shared owner asset folders under one always-on root (`~/Documents/MediaHouseAssets` -> `library`, `emoji`, `manifest.json`, `brand`, `vfx`, `broll`, `memes`). `PlanSoundDesign` automatically syncs `manifest.json` on demand whenever a home's sound library is empty or the manifest changes (tracked via a fast mtime/size stamp in `cache_root`), eliminating manual `import_sound_library.py` setup per home while remaining disabled in `Environment.TEST`.
- **`edit_plan_compiler`**: Propagates `mix_profile`, smooth `music_gain` automation, and `fade_out` metadata, and organizes SFX into separate named editable audio tracks for DaVinci Resolve (`Sound effects - Graphics`, `Sound effects - Contextual`, `Sound effects - Cinematic`).
- **`audio_mix_engine`**: Enforces the strict voice-first mixing hierarchy, voice-aware SFX ducking, accurate unpadded short-transient loudness measurement, smooth raised-cosine speech ducking, vocal-pocket bus EQ/dynamics, and loudness verification.

---

## 2. Voice-First Mixing Hierarchy

The speaking voice is always the reference and loudest element. Neither music nor SFX may obscure spoken words.

### Relative Mixing Tiers (`audio_mix_engine/domain/levels.py`, `ENGINE_VERSION = 6`)

| Mix Profile (`mix_profile`) | Usage Examples | Default Target Relative to Dialogue | Shorts Target Relative to Dialogue |
|---|---|---|---|
| **Main Speech (`dialogue`)** | Primary narrator / host | `0 LU` (reference, delivered `-14` to `-16 LUFS`, `-1.5 dBTP`) | `0 LU` (`-14.0 LUFS` delivery, `-1.5 dBTP`) |
| **Background Music (under speech)** | YungBrooke instrumental bed | `-20.0 LU` (smooth lift in gaps) | `-19.5 LU` (smooth lift to `-13.0 LU` in gaps) |
| **`MAJOR_IMPACT`** | Heavy slam, explosion, fireworks, flash hit | `-10.0 LU` | `-9.5 LU` |
| **`SOFT_IMPACT`** | Product card landing, camera punch-in | `-12.5 LU` | `-12.0 LU` |
| **`COMEDY`** | Contextual horn, boing, fail, record scratch | `-11.5 LU` | `-11.5 LU` |
| **`MEDIUM_ACCENT`** | Cash register / price reveal, celebration, glitch | `-14.0 LU` | `-12.5 LU` |
| **`TRANSITION`** | Whoosh, swipe, slide, page turn | `-15.0 LU` | `-14.5 LU` |
| **`RISER`** | Validated pre-reveal tension build | `-14.5 LU` | `-14.5 LU` |
| **`UI_POP`** | Graphic pop-in, text headline reveal | `-16.5 LU` | `-16.0 LU` |
| **`UI_NOTIFICATION`** | Badge/chip notice, CTA ding, modern logo chime | `-16.5 LU` | `-16.0 LU` |
| **`SUBTLE_TRANSITION`** | Graphic wipe-out / soft exit whoosh | `-19.0 LU` | `-18.5 LU` |
| **`UI_CLICK`** | Screen click, counter tick, keyword highlight | `-22.0 LU` | `-22.0 LU` |
| **`EMOJI_POP`** | Caption emoji pop-up | `-26.0 LU` | `-26.0 LU` |

### Key Mixing Safeguards
- **Voice-Aware SFX Ducking**: Non-decorative SFX (`MAJOR_IMPACT`, `SOFT_IMPACT`, `TRANSITION`, `MEDIUM_ACCENT`, `COMEDY`, `RISER`) receive an additional `-2.5 LU` attenuation when overlapping active speech.
- **Hard Safety Cap**: No SFX can ever be placed within `6.0 LU` of dialogue (`sfx_cap_lu = 6.0`), and SFX upward boost is capped at `+6.0 dB` (`max_sfx_boost_db = 6.0`).
- **Accurate Short-Transient Measurement (`ffmpeg_backend.py`)**: SFX shorter than `0.45 s` are measured via unpadded `astats` RMS instead of zero-padded 400 ms momentary EBU R128, preventing 50 ms pops from being over-boosted by 9–18 dB.
- **Smooth Raised-Cosine Ducking (`ffmpeg_graph.py`)**: Music ducking uses `(1 - cos(PI * raw)) / 2` ramps with smooth attack/release rather than abrupt linear drops.
- **Vocal-Pocket Bus Processing (`profile.py`)**: Music bus applies a subtle `-2.0 dB` vocal-presence dip around `2.2 kHz` plus gentle glue compression; SFX bus applies a `-1.5 dB` dip at `2.5 kHz` plus fast transient limiting.

---

## 3. Unified Audio Event System & Exact Timeline Sync

Visual events emit audio directly from their real animation timestamps (`media_pipeline/application/layer4_inputs.py`):
- **Clamped `ENTER_PEAK`**: Matches `skins.py` / `kit.js` / `scene_kit.js` (`min(span, max(0.12, duration * 0.45))`).
- **`Stage.FULL` Scene Mapping**: Checks explicit `_SCENE_SOUNDS` (covering all ~125 `SCENE_PARTS`, silencing ambient/footnote parts) before falling back to `"showcase"`.
- **Hero Product Cards**: Emit both card landing (`drop` / `SOFT_IMPACT`) and exact clamped `price_reveal` (`MEDIUM_ACCENT`, matching `product_sticker.js:74`).
- **Caption Emojis**: Synchronized to visual arrival (`+90 ms` clamped to span), tagged `is_mandatory=True`, `mix_profile="EMOJI_POP"`, with automatic variation across soft studio pops and permanent exclusion of owner-rejected Kenney `pluck` / `interface-sounds / drop` files.
- **Exact Envelope Peak Analysis (`sfx_signal.py`, `ANALYZER_VERSION = 2`)**: Uses 5 ms RMS envelope peak midpoint instead of a single waveform sample, and `SfxAlign.END` aligns a riser's true climax peak (+ up to 80 ms resolve) to the reveal moment rather than trailing silence.

### Deterministic vs Contextual AI Sound Design
- **Deterministic Mandatory Rules** (`EventSource.GRAPHICS`, `TRANSITION`, `CAPTION`, `EDIT`): Require zero LLM calls. Handle pops, fly-ins, wipes, card lands, price reveals, page turns, UI clicks, emojis, and CTAs.
- **Contextual AI Creative Sound Design** (`EventSource.CREATIVE`): Single batched structured JSON call per video through OpenRouter (`ai_bridges.py`). Proposes comedic/dramatic accents and intentional music breaks based on spoken narrative meaning (never naive keyword triggers).
- **Conflict & Semantic Deduplication (`sfx.py`, `PLANNER_VERSION = 14`)**:
  - Priority order: mandatory visual SFX > strong narrative accents > contextual AI SFX.
  - Contextual AI SFX never bypass spacing/conflict rules and are automatically deduplicated within `1.5 s` of a mandatory visual SFX sharing the same category (e.g., preventing double cash-register hits on `price_reveal`).
  - Heavy impacts cannot collide within `0.4 s`.
  - Risers require `riser_usage=True`, `>= 1.2 s` lead-in, a real nearby visual reveal/impact payoff, and `>= 8.0 s` spacing between risers.

---

## 4. YungBrooke Music Intelligence

All background music comes exclusively from the 18 licensed **YungBrooke** tracks in `C:\Users\L14\Documents\MediaHouseAssets\manifest.json`. Each track was audited by ear and enriched with structured metadata:
- `moods`, `usages`, `energy_level` / `energy`, `bpm`, `key`, `lufs`, `structure`, `instrumentation`, `emotional_character`
- `vocals_present`, `vocal_character` (flags vocal tracks like *Kingdom*, *No Worries*, *Dream Big* so the planner applies a `-0.45` vocal-clash penalty under continuous speech and selects clean instrumentals)
- Role suitability scores (`intro_suitability`, `main_content_suitability`, `outro_suitability`, `transition_suitability`, `build_up_suitability`)
- `best_start_seconds` & `drop_timestamps` (used by `skip_quiet_intro` to enter immediately on the beat for Shorts instead of sitting through 10–28 s quiet intros)

Dynamic music features:
- **Intentional Music Breaks**: Supported from pacing `hold_reveal` cues and AI creative advisor punchline proposals (clean fade-out / silence / punch-in).
- **Smooth Dynamic Automation**: Automatically lifts music in extended no-speech sections (`>= 1.8 s`) and outros via `Interpolation.SMOOTH` automation curves on the `MUSIC` bus.
- **Configurable UI Knobs (`MusicRules` / `SfxRules`)**: `skip_quiet_intro`, `enable_music_switching`, `enable_music_breaks`, `enable_dynamic_automation`, `mood_override`, `mandatory_animation_sfx`, `contextual_sfx`, `comedy_sfx`, `cinematic_sfx`, `riser_usage`, `emoji_sfx_enabled`, `emoji_gain_db`.

---

## 5. Expanded Sound Effects Library (`C:\Users\L14\Documents\MediaHouseAssets`)

Expanded from **109 -> 190 licensed SFX** (208 total manifest entries with the 18 YungBrooke tracks; 0 commercial-use failures, 0 unplayable OGGs):
- Promoted 23 already-licensed Mixkit/Kenney/Sonniss assets from `_archive/sfx/`.
- Added 53 studio WAVs from the official Sonniss #GameAudioGDC archive (Sonniss GDC v2.0 license: commercial YouTube allowed, no attribution required, `ai_training_allowed: false`) covering studio pops, droplet emoji pops, elastic/cinematic whooshes, glass UI ticks/scrolls/selects, soft/sub impacts, coins/money, comedy horns/boings/fails/whistles/bonks, explosions, and thunder.
- Generated 5 clean derived short climax risers (`1.6 s`, `1.8 s`, `2.8 s`) and reverse exit whooshes from existing licensed Sonniss files (originals preserved untouched).
- Cleaned and QC-measured all assets (`48 kHz 24-bit WAV`, `-1.5 dBFS` peak ceiling, single-take trimming on multi-take recordings, full DSP metadata + `LICENSES.md` Section 10).

---

## 6. DaVinci Resolve Multi-Track Editing Layout

`edit_plan_compiler/domain/tracks.py` preserves full post-export editability across 7 dedicated audio tracks:
1. `Dialogue` (`TrackRole.DIALOGUE`)
2. `Production` (`TrackRole.PRODUCTION`)
3. `Music` (`TrackRole.MUSIC`)
4. `Ambience` (`TrackRole.AMBIENCE`)
5. `Sound effects - Graphics` (`TrackRole.SFX`, lane 1 — mandatory visual SFX)
6. `Sound effects - Contextual` (`TrackRole.SFX`, lane 2 — creative AI / VFX accents)
7. `Sound effects - Cinematic` (`TrackRole.SFX`, lane 3 — major impacts, risers, stings)

---

## 7. Real Pipeline Evaluation & Listening Verification (Aldi Jugendfeuerwerk Short)

Tested end-to-end through `scratch/import_sound_library.py` (208/208 imported and measured, 0 failures) and `scratch/run_pipeline.py` (`shorts_haul`, `9:16`, `--mix-delivery shorts`, live OpenRouter advisor). Both the final mix and isolated stems were measured via `scratch/audit_audio.py` and evaluated directly by listening:

| Metric | Before (2026-12-01 Audit) | After (Upgraded Engine v2) |
|---|---|---|
| **Final Mix Loudness** | `-14.1 LUFS`, `-1.5 dBTP`, `9.5 LU LRA` | **`-14.1 LUFS`, `-1.5 dBTP`, `7.1 LU LRA`** (`0 errors, 0 warnings`) |
| **Dialogue Stem** | `~-17 LUFS` | **`-17.3 LUFS`, `-2.0 dBTP`** (100% intelligible, dominant throughout) |
| **Music Track & Intro** | Sad lofi hip-hop, `-47..-43 LUFS` for first 18 s (inaudible) | **YungBrooke *Night Life* (clean instrumental)** entering at `curated_start@13.00s`; **`-37.2 LUFS`** (`-19.9 LU` rel. voice), smooth lift to `-31 LUFS` in pauses, intentional break before CTA pivot |
| **SFX Stem & Hierarchy** | `-27..-45 LUFS`, flat `-10 LU` hierarchy, single pop file | **`-36.6 LUFS`, `-10.7 dBTP`** (`-19.3 LU` rel. voice); distinct per-tier levels (`EMOJI_POP -26 LU`, `UI_CLICK -22 LU`, `UI_POP/NOTIF -18.5 LU`, `TRANSITION -17 LU`, `MEDIUM_ACCENT -15 LU`, `SOFT_IMPACT -14.5 LU`) with varied studio SFX |
| **Listening Polish Applied** | — | Replaced retro Kenney `jingles_HIT04` on `logo_sting` with modern `Bell notification`; added `1.5 s` semantic deduplication preventing contextual AI `cash_register` from doubling mandatory `price_reveal` |
| **Resolve Track Layout** | Single SFX track | **7 Audio Tracks** (3 separate SFX tier tracks) |
