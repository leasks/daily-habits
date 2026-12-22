# Why ordinary conversation rarely used AI

The starting point was Day 3 c237b78. The 236 baseline tests passed. This is a static diagnosis and synthetic reproduction. No production logs, key, token history, configured prices or actual budget were inspected.

| Input after private sender check and durable ingest | Day 3 | Day 4 |
|---|---|---|
| Duplicate, invalid sender or callback | Deduplicate, discard or run local check-in | Same. A callback never requests a model |
| Voice | Download, bound, convert in memory, transcribe and dispatch the text | Same with VOICE_ENABLED control, separate role and spend |
| /mode, memory, corrections, exact reports and counts | Local transaction | Same plus profile, interview, feedback, trials, /ai and diagnostics |
| Ordinary statement | Parser and dialogue templates, sometimes a local follow-up | AI_FIRST uses one structured chat call for eligible text. SMART skips simple captures |
| Unrecognised note | Log, then classify in an idle worker. No rewrite of the delivered reply | A conversational turn removes the pending classification, and can infer a label on an untouched note. Legacy classification remains available |
| Questions | A few factual queries and pattern answers. Other wording could become a note or get a generic limitation | Open discussion uses chat. Exact totals, confirmations and changes remain local |
| Advice | insights.query required COACHING, key, budget and one of five prefixes. Worker recognised “Advice pending.” The contract selected NEXT_STEPS or a fixed clarification | Legacy retains that behaviour. SMART and AI_FIRST use original validated prose. /ask selects deeper reasoning |
| /coach | Explicit free text on idle path with a retry queue | Still opt-in. Explicit LOCAL blocks it. No coaching flag needed for chat |
| Correspondence and Workday | Local rules | Mail stays excluded. Recognised debrief text stays local. An optional separate work call sees only aggregates |
| Daily and weekly | Deterministic tick, digest and outbox | Same, with optional synthesis on first delivery from a separate evidence packet |

## Evidence and defects

A valid API key never guaranteed chat. Day 3 model calls could silently label notes or select wording that looked local. Low use was consistent with that design. The advice prompt omitted most personal history. A failed advice request returned a generic reply and a fallback flag. The status counter could not establish delivery. The budget query summed the original reservation indefinitely within each spending window, even when a much smaller estimate was available.

The new worker first persists capture and route. It builds bounded evidence, reserves and commits before HTTP. A strict result supplies the reply itself. The worker validates reference membership and labels, records a safe reason, and commits the final response, permitted inference, outbox and processed flag together. A crash may leave a pending turn. The same reference reuses a validated result and a reserved but uncertain chat request falls back locally. The final sent chunk establishes delivery. Telegram retries remain at least once.

## Limits of the audit

The synthetic evaluation exposed overly broad Workday interception of hypothetical delegation questions. The router now distinguishes time and debrief questions from open strategy discussion in enhanced modes. The model cannot authorise actions. A schema and lexical checks cannot establish truth, judgement or tone. Review real responses using the [operator acceptance test](../DAY_FOUR_HANDOVER.md).
