# Model selection roadmap (2026-11-17)

Prioritised, each step independently testable and revertible. **Every step needs the owner's
approval before it is built.** Order = risk removed per hour of work.

| # | Step | Why (measured) | Change | Test | Effort | Spend |
|---|---|---|---|---|---|---|
| R1 | **Send `reasoning` per route** | Haiku 5.5 returns empty answers on long prompts (MS-05); every Claude 5.x route affected | `LlmSettings.reasoning: dict \| None`; `loopback_llm._build_payload` adds it for OpenRouter; route table carries the value | unit test on the payload; one live Haiku blueprint call answers < 30 s | S | < 0.05 USD |
| R2 | **Refresh route tables** | first routes are retired or weakest (`claude-3.5-haiku`, `qwen-2.5-72b`, Gemini 2.5; Flash-Lite 0.85 on BM-1; Gemini 3.8 0.34 error rate as creative first route) | `routing.py` `_REMOTE_MATRICES` + `MODEL_CATALOG` prices per `RECOMMENDED_MODEL_CONFIGURATION.md` | architecture + routing unit tests; `bench_fact_check.py` re-run on the new fast route | S | ~0.05 USD |
| R3 | **Book billed cost** | ledger off by 0.3× to 4.1× (Sonnet booked 0.09, billed 0.35) | send `usage: {include: true}`, book `usage.cost`, fall back to the estimate | fake-response unit test; one live call compares ledger vs credit delta | S | < 0.01 USD |
| R4 | **Script fact gate** | number/superlative gates miss moved details and invented verdicts; 11-38 hard flags / 100 sentences in BM-2 | new step after revision: per-sentence check (Haiku 5.5, reasoning off, cached brief; DeepSeek when the writer is Claude); flags go to the owner list, no auto-rewrite | `score_scripts.py` logic as fixture test; BM-1 hard set as regression (≥ 0.95) | M | ~0.02 USD per script |
| R5 | **Privacy flag per project** | privacy is checked on the first route only; failover can still send the brief out | `remote_ai: none \| zdr_only \| allowed`; `zdr_only` adds `provider: {zdr: true, data_collection: "deny"}`; `none` drops remote routes incl. failover | unit test: `none` never yields a remote route | S | 0 |
| R6 | **Acceptance record** | cost per accepted result cannot be measured today | log per generated item: kept / edited / dropped + edit size (owner's action in the UI) | repository test; shows up after one real project | M | 0 |
| R7 | **BM-3: confirm the writer** | BM-2 is n = 1 | 3 runs each: GPT-6 Luna, Haiku 5.5 low, Sonnet 5.5, on ALDI + one more brief (not Lidl) | existing harness | – | ~1.5 USD |
| R8 | **Rate-limit awareness** | new account: 20 requests/min per model (429 `new-account-rpm`) | per-model concurrency cap in the router; back off on 429 | fake 429 test | S | 0 |
| R9 | **Record served model + provider** | `openrouter/auto`, `jev-router`, `~…-latest` aliases serve different models | store response `model` and `provider` in provenance | unit test | S | 0 |
| R10 | Decision profile (Jev) | Jev: 0.3 s, recall 1.0, cheap; useful only for high-volume screens | `TaskProfile.DECISION` → `/api/alpha/decisions`, chat fallback asking the same question | needs labels first (shot ranking, continuity) | M | < 0.1 USD |
| R11 | Craft scorer vs facts | craft score rewards confident verdicts the brief leaves open (Gemini 3.8: craft 92, errors 0.34); rhythm 45-55 for every model | add the fact-gate result to the script verdict; review the rhythm rule | re-score BM-2 scripts offline | S | 0 |

**Not on the roadmap:** a complexity classifier, three-model chains, third-party routers in
production, automatic model switching from benchmark results (see routing design §4).

**Suggested first approval:** R1 + R3 + R5 together (small, no model choice involved, closes a
broken route, a broken budget and a privacy gap), then R2 + R4, then R7 before trusting the writer
choice.
