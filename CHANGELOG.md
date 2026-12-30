# Changelog

## 0.15.0 · Day 15 draft

- Add delivered objective decisions, linked daily and weekly results and recalculated progress to the tools dispatcher.
- Preserve the activity receipt on an optional assessment failure. Offer one decision with the log and retain owner judgement after corrections.
- Route selected mailbox questions locally. Add opt-in, bounded goal matching and Engineering Manager evidence. No service or budget changes.
- Add migration 021, restore coverage and a synthetic evaluation extension. See [release notes](DAY_FIFTEEN_HANDOVER.md).

## 0.13.0 · Day 13 pilot

- Reconcile priced attempts even after validation failure. Preserve unknown exposure and show limiting allowances.
- Add registration to project labels, linked ideas, versioned edits and estimated backlog comparisons. Migration 020 keeps labels unregistered by default.
- Extend local attention, incident investigation drafts, watch candidates and read-only Ledger reporting. See [scope, limitations and rollout](DAY_THIRTEEN_HANDOVER.md).

## 0.8.1 · Day 8 release candidate

- Correct requests, negative acknowledgements, disruption and British date handling. Preserve valid digest members during retries and allow explicitly bounded urgent overflow. Schema 14 stays unchanged from 0.8.0.

- Add per-account run accounting, local mail classification, reversible preferences, contextual private inbox controls and explicitly enabled, baselined digests.
- Add /aiusage, bounded optional assessments, range and intent corrections, read-only Ledger Inbox and System evidence.
- Ship migration 014, updated restore and release guards and optional service state preservation. No required dependency or unit changes. See [the operator guide](DAY_EIGHT_HANDOVER.md).

## 0.7.0 · Ledger with the 0.6.1.2 Codex fixes

- Includes the Ubuntu CA bundle, validation and private login preflight changes from 8316403. Schema 13 and CLI 0.180.0 remain unchanged. Ledger and builder installation are independent. Use the [updated Day 7 pin](DAY_SEVEN_HANDOVER.md#3-fetch-and-inspect-the-proposed-branch).

## 0.6.1.2 · Ubuntu trust store and validation

- Bind and parse an explicit read-only system CA bundle. Run disconnected validation with an empty /proc. Check the ChatGPT identity in the private client before approval and again before exec. Preserve the existing CLI, credentials, database and AppArmor settings. See [upgrade instructions](DAY_SIX_ONE_TWO_HANDOVER.md).

## 0.6.1.1 · Ubuntu builder compatibility

- Move the ChatGPT client into a separate private systemd root. Run Codex's native sandbox directly and retain disconnected Bubblewrap checks for generated code. No AppArmor changes, extra capabilities, new API route, CLI upgrade or migration.
- Diagnose namespace denial, native isolation, missing client and validation failures separately. Start aurora-codex.socket before checking the builder. See the [upgrade and acceptance guide](DAY_SIX_ONE_ONE_HANDOVER.md).

## 0.6.1 · Day 6.1 review candidate

- Add explicit disabled, ChatGPT and separate API modes. Bind billing and supervised or timer launch to one-use approval. Expire incompatible approvals. No automatic API fallback.
- Isolate the official CLI from project execution, add protected device login, offline probes and a separately confirmed subscription acceptance test. Keep Codex 0.180.0 and schema 13.
- Allow 256 named sources, 32 writable paths and selected Python, TypeScript and Node checks. Add per-mode usage, failure reporting and runtime comparison. See [operator handover](DAY_SIX_ONE_HANDOVER.md).

## 0.6.0 · Day 6 review candidate

- Add private engineering briefs, one-use scheduled approvals, optional isolated Codex execution, local patch review and linked trials. Both execution switches default off.
- Support temporary Holiday Mode with Workday suppression, optional late mornings and personal planning.
- Add schema 13, retain 0.5.1 polling and protect transfer and rollback. See [handover](DAY_SIX_HANDOVER.md).

## 0.5.1 · Telegram polling

- Isolate getUpdates, validate responses, honour rate limits and yield during local backlogs. Keep reuse enabled with an operator comparison switch.
- Add safe failure and recovery records, stage timings and session reliability to /status, health and polling-status. Keep schema 12, credentials, offsets and dependencies unchanged. See [handover](DAY_FIVE_ONE_HANDOVER.md).

## 0.5.0 · Day 5 review candidate

- Add schema 12, an owner attention queue, conservative local checks, precise deadlines and private plan and decision reviews.
- Protect working hours, detect clashes and measure comparable reporting runs. Add a synthetic week and compare three conversation routes.
- Recheck pending briefings and restrict local mail when search approval is withdrawn. Preserve existing models, limits, dependencies and timer units. See [handover](DAY_FIVE_HANDOVER.md).

## 0.4.3 · Day 4.3 review candidate

- Support timestamp_received and a per-address opt-in for missing email source. Report both assumptions during verification.
- Allow null or omitted optional coverage and next_call fields and informational coverage notes. Continue rejecting conflicting responses and incomplete windows.
- See [the upgrade and verification guide](MAILOPOLY_SCHEMA_FIX.md). No schema or SDK change.


## 0.4.2 · Day 4.2 review candidate

- Add consent-gated Mailopoly schema probes, filtered field names and separate checks for account, ID, time, email channel and unread flags.
- Compare MCP response representations and reject conflicts. Share message validation across verification and sync, including zoned email dates and bounded Unix timestamps.
- Keep unidentified channels and missing dates blocked. See [operator steps](MAILOPOLY_SCHEMA_FIX.md). No migration, credential change or additional dependency.


## 0.4.1 · Day 4.1 review candidate

- Record relative intervals from the original message, clarify ambiguous British clocks and keep estimates separate from timed totals.
- Edit existing records, link overlaps and undo timing changes. Review historical records and calendar plans in a local timeline.
- Navigate with conversational shortcuts, a private inline menu and configurable action buttons. Install ten native commands explicitly. Add optional one-hour commitment reminders.
- Add schema 11, preserve the Day 4 release safeguards and rehearse the new journeys offline with make usability-demo. See [the operator handover](DAY_FOUR_ONE_HANDOVER.md).

## 0.4.0 · Day 4 review candidate

- Independent AI and response preferences, original grounded conversation, deeper reasoning, delivery diagnostics and optional scheduled synthesis.
- Private onboarding, shareable facts, evidence feedback, experiments and aggregate Workday reasoning. Fixed phantom minutes in “I am” and missed “another hour”.
- Guided Mailopoly diagnostics and confirmed raw-key header construction against support guidance. Live compatibility remains unverified.
- Schema 10, additive upgrades, rollback checks, offline evaluation and opt-in live synthetic probe.

## 0.3.0 · Day 3 review candidate

- Optional workday summaries, authenticated button check-ins, explicit overlap corrections, separate meeting totals and combined reviews.
- Reviewed Mailopoly’s official connection and security guidance. Added a local input-schema check to email-status and rejected ambiguous mailbox and messaging-channel records.
- Gated Mailopoly indexed search, per-account checkpoints, retention, local reminders and tentative calendar links. Live compatibility remains unverified.
- Additive schema 9, Day 2 upgrade and compatible code rollback, optional SDK and disposable passive capture demo.

## 0.2.0 · Day 2 review candidate

- Repeated calendar imports, schedule updates and replayed messages no longer consume activity IDs. Existing numbers are preserved.
- Meaningful acknowledgements, dialogue subjects, reply targeting, selectable modes, priorities, editable facts and investigation follow-ups.
- Bounded contextual advice, model and budget settings, local metrics, activity questions and briefing improvements.
- Schema 8, Git release planning, protected upgrades and code rollback. Operator guides and synthetic conversation evaluation.

## 0.1.0 · Week 1 baseline

Native Ubuntu deployment, PostgreSQL, Telegram polling and voice, activity capture, ICS and iCloud plans, summaries, recovery and backups. Subsequent fixes added Telegram message splitting and private subscription support. Version labels here do not create Git tags.

## 0.11.0 candidate · schema 17

Verified internal operations, adviser role prompts and numerical programme proposals, local future-calendar planning, review metadata and board follow-ups. See [Day 11](DAY_ELEVEN_HANDOVER.md) for exact compatibility, testing and limits.
