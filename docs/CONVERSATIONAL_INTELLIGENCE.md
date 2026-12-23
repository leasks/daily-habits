# Conversation policy

Use British English. Reflect the actual observation, acknowledge simply and only ask a question with a useful purpose. Detailed wording lives in app/dialogue.py and model policy in app/prompts.py. The preferred name defaults to Stephen and is supplied sparingly as context. Do not treat leisure or unrecorded time as waste.

Routing checks owner, modes, knowledge, follow-ups and constrained queries before parsing new activities. An explicit Telegram reply selects an earlier subject. Unknown or ambiguous references ask for clarification. Separate observations with semicolons. An explicit /correct ID 30 minutes remains the reliable escape hatch.

Reporting, coordination, data entry, document preparation and other topics may lead to investigation. /opportunities and /delegate list candidates. /automate produces the weekly recommendation. Use /accept reporting, /defer reporting, /dismiss reporting or /revisit reporting. “Let’s revisit that next week” sets a seven-day deferment, rechecked on review. “Don’t suggest that again” suppresses further recommendations for the topic. An investigation stores process clues and constraints alongside evidence. No external automation is performed.

In legacy mode the scope is rule-based for logging and factual questions. Use the optional coaching flag and budget for advice. For selected open advice questions a strict schema limits intent, confidence, evidence type and next step. Aurora chooses approved wording. Unsupported questions get a limitation instead of an invented answer. Explicit /coach is generative and can be wrong. Model outputs never directly edit facts or execute code. Cached provider results reduce repeat spending.

Run make conversation-demo and make test offline. The behavioural suite checks semantic cues, numbers, brevity, missing evidence and state changes. It cannot judge human tone completely. Optional make live-eval asks privately for a test API key, current prices, a positive reservation limit up to USD 1 and LIVE confirmation. It sends one synthetic advice request using a throwaway DB, without production configuration. The default model is gpt-4.1-mini. It refuses reservations above the cap. Operator-supplied rates and local estimates cannot guarantee the provider invoice.

For the enhanced Day 4 path read [the audit](AI_ARCHITECTURE_AUDIT.md) and [diagnostics](INTELLIGENCE.md). Use make intelligence-demo and the optional independently authorised make intelligence-live-eval.
