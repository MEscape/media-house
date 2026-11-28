# Task → model selection matrix (2026-11-17)

One row per AI task from `AI_MODEL_USAGE_INVENTORY.md`. "Measured" means a benchmark in
`MODEL_BENCHMARK_RESULTS.md` backs the choice; "hypothesis" means it follows from a measured
neighbour task or from price/capability only. Model ids are OpenRouter ids unless marked.

| Task | Kind | Needs | Best non-LLM option | Recommended model | Backup | Evidence |
|---|---|---|---|---|---|---|
| L1 Brief → item list | extraction, JSON | exact copy of names/values, no invention | parser for tabular briefs (PDF tables) where the layout is known | `anthropic/claude-haiku-5.5` (reasoning off) | `nvidia/nemotron-3-ultra-550b-a55b:free` | hypothesis (fact-check accuracy BM-1 is the nearest measure) |
| L2 Brief → catalogue | extraction, JSON | same as L1 | same | same as L1 | same | hypothesis |
| L3 Story concepts | creative, JSON | ideas tied to the brief | none | `openai/gpt-6-luna` (balanced) / `anthropic/claude-sonnet-5.5` (quality) | `anthropic/claude-haiku-5.5` (effort low) | BM-2 (n=1) |
| L4 Blueprint (scene plan) | creative + rule-heavy JSON | loops opened/closed, feelings from a list, scene ids | rule validator already exists (keeps) | `anthropic/claude-sonnet-5.5` (1 refusal in 13 calls) or `openai/gpt-6-luna` | Haiku 5.5 (effort low) | BM-2 (n=1); Haiku off broke loop rules |
| L5 Full script | long creative German | voice, rhythm, facts kept | craft scorer (`craft.py`) judges, cannot write | `openai/gpt-6-luna` (balanced: fewest fact errors, 0.01 USD) / `anthropic/claude-sonnet-5.5` (quality) | Haiku 5.5 (effort low) | BM-2 (n=1); **not** Nemotron or Gemini 3.8 first (0.38 / 0.34 hard-flag rate); **never** DeepSeek |
| L6 Revision pass | rewrite to a score | follow concrete critique | craft scorer gives the critique | same as L5 | same as L5 | BM-2 (n=1) |
| L7 Scene-by-scene | creative JSON per scene | exact `scene_id`, length | none | same as L5 | same as L5 | BM-2 (Haiku refused for wrong `scene_id` 3×) |
| L8 Rewrite one scene (user) | creative, interactive | speed + voice | none | same as L5 | same as L5 | hypothesis |
| L9 Story plan from recordings | reasoning over transcript | ordering, no invention | deterministic beat order exists | `anthropic/claude-haiku-5.5` (reasoning low) | local model | hypothesis |
| L10 Transcript refine | segmentation + topics | stable boundaries | VAD/pauses + embeddings (already local) | local first; Haiku 5.5 if enabled | Nemotron free | hypothesis |
| L11 B-roll query expansion | short list | synonyms | embeddings + thesaurus (local) | non-LLM first | `~deepseek/deepseek-flash-latest` | hypothesis |
| L12 Shot ranking | choice | pick best id | sharpness/face/motion scores (local) | non-LLM; decision model only once labels exist (`typesafe/jev-1.14` candidate) | Haiku 5.5 | not benchmarked: no labels |
| L13 Continuity risk 0..1 | score | calibrated number | pose/frame diff (local) | non-LLM; `typesafe/jev-1.14` score question as candidate | Haiku 5.5 | not benchmarked: no labels |
| L14 Motion beat planner | structured plan | follow catalog | rules in `beat_planner` | Haiku 5.5 (reasoning off) | Nemotron free | hypothesis |
| L15–L17, L19 Advice tips | short text | useful, cheap | templates | Haiku 5.5 (reasoning off) | Nemotron free | hypothesis (low risk: advice only) |
| L18 Thumbnail concepts / critique | vision + text | read faces/text in images | OCR + face detector (local) | keep current (`google/gemini-3.5-flash-lite`, owner rule) | Haiku 5.5 (vision) | not benchmarked |
| L20–L21 Frame description | vision | literal description | OCR / detectors | keep current | Haiku 5.5 | not benchmarked |
| **New: script fact gate** | yes/no per sentence | catch moved/invented facts, independent of writer | number + superlative gates (keep, run first) | `anthropic/claude-haiku-5.5` (reasoning off, JSON) | `~deepseek/deepseek-flash-latest` when the writer is Claude | **measured** BM-1 (0.975) |
| **New: high-volume screens** | yes/no, many items | cheap, fast, high recall | rules | `typesafe/jev-1.14` (decisions API) | `liquid/d1.2` | measured BM-1 (recall 1.0, 3-4 false alarms / 17) |
| G1 Reaction poses | image edit with face | likeness | none | `google/gemini-nano-banana-2.1` (keep) | – | measured 2026-11-15 |
| G2 Text → image | image | style | none | `black-forest-labs/flux.2-klein-4b` (keep) | – | not re-run |
| Transcription / OCR / B-roll search | speech, text, retrieval | 0 USD, no upload | local models (keep) | none | – | measured in `docs/model_audit/` |

## Reading the matrix

* **Jev's place:** screening many yes/no items where a miss costs more than a false alarm, and
  only with a stronger model or a person behind it. Not the final judge (BM-1: probabilities
  drift between runs; 3-4 false alarms on 17 good sentences).
* **Haiku 5.5's place:** default for every short structured task, *with reasoning switched off*.
  Without the `reasoning` field it fails on long prompts (MS-05).
* **Non-LLM first** wherever a local detector or rule gives the answer (L11-L13, transcription,
  OCR). The LLM is the backup, not the default.
