# AI model usage inventory (2026-11-17)

Traced from the call sites, not from file names. Every hosted text call goes through ONE place:
`content_intelligence` `AiRouter` (`application/router.py`) behind the contracts `TaskTextGenerator`
/ `TextGenerator`. It picks a route from `domain/routing.py` by **preset** (`balanced`, `quality`,
`free_only`) × **task profile** (`fast_structured`, `reasoning_editorial`, `creative_longform`,
`vision_multimodal`), fails over on quota/error/validation, keeps circuit breakers, a reply cache
and a spend ledger (`daily_budget_usd` 2.0, `per_run_budget_usd` 0.5 by default).

Providers wired (`content_intelligence/domain/config.py:139`): Gemini (direct), Groq, Cerebras,
OpenRouter, Ollama/llama.cpp (loopback), in-process Hugging Face (`transformers_llm.py`).
Keys present in `.env`: Gemini, Groq, OpenRouter (Cerebras commented out).

**What the ALDI benchmark run (E0) actually used:** no hosted model at all (cost 0, see
`docs/audit/COST_AND_PERFORMANCE_BASELINE.md`). All hosted LLM use today is in the Brief-to-Cut
steps, the Thumbnail Studio and optional advice bridges.

## 1. Language-model calls (through the router)

| # | Task | Call site | Profile | Output | In default pipeline? |
|---|---|---|---|---|---|
| L1 | Brief → item list (products, facts) | `production_project/application/brief_step.py:167` (`brief_items_prompt`) | fast_structured | JSON | Brief-to-Cut |
| L2 | Brief → catalogue | `brief_step.py:225` (`catalogue_prompt`) | fast_structured | JSON | Brief-to-Cut |
| L3 | Story concepts (brainstorm) | `story_step.py:227` (`concepts_prompt`) | creative_longform | JSON | Brief-to-Cut |
| L4 | Script blueprint (scene plan) | `story_step.py:414` (`blueprint_prompt`) | creative_longform | JSON | Brief-to-Cut |
| L5 | Full script | `story_step.py:464` (`script_prompt`) | creative_longform | JSON, ~6-10k tokens out, ~15k in | Brief-to-Cut |
| L6 | Script revision pass | `story_step.py:590` (`_refine`) | creative_longform | JSON | Brief-to-Cut |
| L7 | Scene-by-scene writing | `story_step.py:670` (`scene_prompt`) | creative_longform | JSON | when script too short |
| L8 | Rewrite one scene (user action) | `story_step.py:924` (`rewrite_prompt`) | creative_longform | JSON | UI |
| L9 | Story plan from recordings | `story_architecture/application/plan_story.py:477` | creative_longform | JSON | analysis (optional) |
| L10 | Transcript refine: segments, key points, topics | `content_intelligence/application/analyze_content.py:1031` (`domain/refine.py:68`) | reasoning_editorial | JSON | analysis, if an LLM is enabled |
| L11 | B-roll query expansion | `broll_intelligence/application/retrieval.py:195` | fast_structured | JSON map | broll, optional |
| L12 | Shot ranking for coverage (pick best shot) | `editing_intelligence/infrastructure/llm_advisors.py:74` | reasoning_editorial | ordered ids | editing, optional |
| L13 | Jump-cut continuity risk (0..1 + reason) | `llm_advisors.py:147` | reasoning_editorial | float | editing, optional |
| L14 | Motion beat planner (which graphic on which sentence) | `opportunity_engine/application/beat_planner.py:124` | fast_structured | JSON list | Opportunity Engine branch |
| L15 | Graphic/B-roll opportunity tips | `bootstrap/ai_bridges.py:147` | fast_structured | ≤3 notes | advice only |
| L16 | Caption emphasis tips | `ai_bridges.py:164` | fast_structured | tips | advice only |
| L17 | Thumbnail headline critique | `ai_bridges.py:181` | fast_structured | tips | advice only |
| L18 | Thumbnail concepts, reaction/reference description, picture critique | `ai_bridges.py:221` (`_ThumbnailCreativeBridge`) | vision_multimodal / fast | JSON | Thumbnail Studio |
| L19 | Revision advice from feedback | `ai_bridges.py:314` | fast_structured | tips | review |
| L20 | Screen-recording UI frame description | `ai_bridges.py:331` | vision_multimodal | text | screen recordings |
| L21 | Frame description (router vision backend) | `ai_bridges.py:91` | vision_multimodal | text | video analysis, if allowed |

## 2. Generation (paid, outside the text router, through `PaidSpend`)

| # | Task | Where | Model | Cost |
|---|---|---|---|---|
| G1 | Reaction poses from the owner's photos | `control_center/application/creative_studio.py:72`, `visual_asset_generation/infrastructure/hosted_image_generator.py` | `google/gemini-nano-banana-2.1` (OpenRouter) | measured 0.045-0.048 USD/pose |
| G2 | Image from text (no reference) | `hosted_image_generator.py:22` | `black-forest-labs/flux.2-klein-4b` | per image |

No video generation, no voice generation (TTS), no voice correction exists in the code.

## 3. Local specialist models (no API cost; measured in `docs/model_audit/`)

| Task | Model | Where |
|---|---|---|
| Transcription + word timing | faster-whisper large-v3 int8 + WhisperX alignment (turbo opt-in); Groq Whisper optional (`remote_transcription`) | `audio_intelligence/infrastructure/whisperx_engine.py`, `groq_transcription.py` |
| Faces, pose | MediaPipe tasks | `video_intelligence/infrastructure/mediapipe_engines.py` |
| Shot embeddings, B-roll text→picture | CLIP ViT-B/32 | `video_intelligence/infrastructure/clip_engines.py`, `broll_intelligence` |
| On-screen text | RapidOCR (onnxruntime) | `video_intelligence/infrastructure/rapidocr_text.py` |
| Frame captions (local) | HF image-text-to-text model | `video_intelligence/infrastructure/vlm_descriptions.py` |
| Sentence embeddings | HF encoder (`EmbeddingSettings.model`, default none = lexical) | `content_intelligence/infrastructure/transformers_embedder.py` |
| Product cut-outs | rembg BiRefNet general lite | `visual_asset_generation/infrastructure/rembg_segmenter.py` |

## 4. Already deterministic (no model, and should stay so)

Silence/pause detection and loudness (signal processing), the craft scorer
(`production_project/domain/craft.py`), the claim and number gates (`claims.py`, `numbers.py`),
fact-key grounding (`grounding.py`), schema validation of every JSON answer (router validators),
QC and export validation, story/foreign-clip assignment by folder convention (`_cam/_arc`).

## 5. Gaps found while tracing

1. **Model ids in `routing.py` are stale.** `anthropic/claude-3.5-haiku`, `qwen/qwen-2.5-72b-instruct`,
   `google/gemini-2.5-flash` are 1-2 generations old; current equivalents cost less (see landscape).
2. **No decision-model path.** L12, L13, L16, L17 and the yes/no checks are typed choices, but they
   are asked of chat models as free JSON. OpenRouter now has typed-decision models (Jev etc.).
3. **Fact checking of scripts is numbers + superlatives only** (`docs/script-craft/research.md` §10):
   mixed-up product details pass.
4. **Privacy switch is per first route**, not per project: failover can reach a hosted model
   (`research.md` §10, still open).
5. **No acceptance record**, so cost per *accepted* result cannot be computed from history yet.
