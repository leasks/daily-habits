# Day 14 architecture review

Baseline 7fd403c (0.13.3, schema 20) includes executable 9c6c463. Main ad1166c lacks open Day 12 and 13 work.

## Current flow

Telegram authenticates private updates and commits the inbox and polling cursor. The session-locked worker checks timestamps, transcribes authorised voice separately and calls semantic.interpret outside the write transaction. memory.recent selects a reply or expiring latest subject. Explicit commands, callbacks and pending controls bypass AI First. capabilities.REGISTRY describes menus but tools.VIEWS, semantic.Decision, PROMPT, chief and portfolio separately define subsets. The Responses HTTP client meters strict Pydantic JSON through ai.request, reserving before submission, caching for recovery and recording diagnostics. A second AuthorityCheck judges durable effects from the original instruction. activities.handle serialises by owner, reuses completed turns and delegates to semantic_dispatch or local controls. Writes, turn and queued replies are transactional. Adviser, planning, chat and optional acknowledgement requests run outside writes. Delivery rechecks grants and records sent IDs, separately from generation.

The classifier has counts and booleans, no registered project identity. An unmatched portfolio write saves first and warns afterwards. A short acceptance faces fresh independent interpretation without the original proposal. Protected previous subjects veto independent input. Completion conflates elapsed work and running sessions. Local idea assessment can obscure missing specialist permission. A failed question inherits activity recovery. One broad intent constrains otherwise independent effects.

## Proposed flow

Keep ingress, explicit controls, financial and delivery boundaries. In AI First tools mode select only screened current input, safe context flags and bounded references. Use the existing provider's strict JSON with an array of operation-specific models generated from registrations. Resolve local quotes and revisions, recheck the snapshot, retain independent verification for durable portfolio and chief effects and invoke shared typed execution directly. No second intent parser. Validate quantity coverage across a whole observation batch. Compose bounded compatible actions under the turn lock. Use returned records for receipts and private local retrieval. Reuse adviser grant and resumption paths. Bind direct acceptance to a delivered, unconsumed proposal. Keep clarification separate from observation storage. Legacy stays available on schema 20.

## Implemented boundaries

The pilot derives strict command groups from dispatch.registry and shares the execution portion of semantic_dispatch with legacy. The adapter uses semantic.Decision and Operation as internal values. It never sends a generated natural-language command back through semantic.interpret. semantic.records and quantity.coverage remain application validators. AuthorityCheck remains a separate paid role call for chief and portfolio effects. The server constructs the original evidence from the current message. Confirmation text and nonce callbacks use dispatch.confirm, and permissions for specialist assessments still resume through idea_review.accept.

The aggregate report includes selection, repair and authority usage. Existing /why and ai_usage remain authoritative for linked role calls. A separate [pilot guide](AI_DISPATCHER.md) describes the deliberately bounded combinations, local-only paths and entity coverage.
