# Investigation register

One orchestrator, many specialists. Every investigation has an owner, a scope, an output file and a state.
Finding IDs carry the owner's prefix. The orchestrator reconciles into `IMPROVEMENT_BACKLOG.md`.

| # | Specialist | Prefix | Scope | Output | State |
| --- | --- | --- | --- | --- | --- |
| 0 | orchestrator | BASE- | benchmark folder, baseline run, reconciliation | `EXPERIMENT_RESULTS.md`, `COST_AND_PERFORMANCE_BASELINE.md`, `FINAL_VIDEO_QUALITY_ASSESSMENT.md`, `IMPROVEMENT_BACKLOG.md`, `OPEN_QUESTIONS.md`, `AUDIT_EXECUTIVE_SUMMARY.md` | E0 done 2026-11-14; first versions written 2026-11-15 |
| 1 | pipeline-architect | ARCH- | wiring, task graph, stores, dependencies | `SYSTEM_INVENTORY.md`, `PRODUCTION_PIPELINE_MAP.md`, `MODULE_DEPENDENCY_MAP.md`, `DATABASE_AND_DATA_FLOW_MAP.md` | cut off by the usage limit twice; nothing on disk; resume alone |
| 2 | analysis-layer-auditor | L12- | Layer 1-2: inspection, improvement, audio/video/content analysis, alignment, spoken truth, screen recording | `parts/L1-L2_foundation_analysis.md` | cut off twice; nothing on disk; resumed alone 2026-11-15 |
| 3 | editorial-and-story-auditor | L3- | brief, script, conform, story, pacing, B-roll, edit plan, opportunity engine, auto brief | `parts/L3_editorial_story.md` | questions 1, 2, 6, 5, 4 answered with evidence; 3, 7, 8 and its own findings list open; findings consolidated in the backlog |
| 4 | finishing-and-graphics-auditor | L4- | style, stills, motion graphics, captions, transitions, VFX, sound design, thumbnails | `parts/L4_finishing.md` | questions 1-8 answered; 9, 10, module table, findings list open; findings consolidated in the backlog |
| 5 | timeline-delivery-auditor | L56- | compiler, builder, Resolve, mix, deliver, QC, review, export, publishing | `parts/L5-L6_timeline_delivery_review.md` | stub only; resume alone |
| 6 | format-auditor | FMT- | formats and profiles across modules | `VIDEO_FORMAT_INVENTORY.md`, `FORMAT_CAPABILITY_MATRIX.md`, `FORMAT_SPECIFIC_QUALITY_CRITERIA.md`, `SHARED_AND_SPECIALIZED_PIPELINES.md` | cut off twice; nothing on disk; resume alone |
| 7 | ai-model-and-algorithm-inventory | AI- | every model, prompt, API, classic algorithm, rule table | `AI_MODEL_AND_ALGORITHM_INVENTORY.md` | cut off twice; nothing on disk; resume alone |

Wave 2 (after wave 1 and the baseline render; scopes are fixed when wave 1 reports):
final video assessment, cross-module hand-offs and gates, technology decisions (algorithms, database, search),
model and technique research, cost and performance, benchmark and metrics design.

## Rules of the register

- A specialist writes only its own output file. Production code stays untouched.
- A finding is `Confirmed` only with file:line evidence or a measured fact from the benchmark.
- Conflicts between specialists are resolved by the orchestrator against the code and noted here.
- New investigations proposed by a specialist are added below with a decision (taken / merged / dropped, and why).

## Proposed follow-ups

- Lesson (2026-11-14): seven specialists in parallel used the account's whole 5-hour allowance before one file was written.
  Two in parallel worked for about ten minutes. Rule from now: ONE specialist at a time, lean budget, write to disk after every answer.
- From L3: read the text of the two "unfilled slot" cuts in E0 (taken into `OPEN_QUESTIONS.md`).
- From L4: read the stored sound plan for the 59 declined effects; check bundled fonts for Ä Ö Ü ß € ≠ → (open).
