# Personal correspondence

Use /email or /inbox for up to five selected observations. Try /followups, /waiting, /commitments, /emailstatus, “What do I need to respond to?”, “Any subscriptions coming up for renewal?” and “Anything coming up next week?”. Morning and evening reviews surface up to three items. Reminders return in digests from their requested date. Extra digests require explicit activation.

Each item has an E number, separate from activity IDs. Use /email E12 for evidence or “Tell me more about the second one” after a list. Details may reveal a short subject in the private chat. Treat it as untrusted. A real item number is required. Implicit context expires after two hours. A direct reply can target a turn for twelve.

| Evidence or owner input | Local result |
|---|---|
| Incoming request | REQUEST_RECEIVED |
| Sent promise wording | POTENTIAL_COMMITMENT |
| /email E12 confirm | CONFIRMED |
| Sent request or “I'm waiting for them” | WAITING_ON_SOMEONE |
| Later relevant opposite-direction thread evidence | POSSIBLY_COMPLETED |
| “That's done” or /email E12 done | COMPLETED |
| “Ignore that” or /email E12 dismiss | DISMISSED |
| “Chase that next Tuesday” | DEFERRED until the local day |
| /email E12 cancel | CANCELLED |

“Ignore emails like that” dismisses the current item and mutes future imports from that exact sender while sender evidence exists. This preference spans selected accounts. No provider-side rule changes. Closed items stay out of digests. No email is sent. Use the original mailbox to verify any request.

The default metadata mode uses subject, available flags, direction, dates and thread identifiers. A matching sender address is a fallback direction hint when explicit direction is missing. Aliases and spoofing can mislead it. MAILOPOLY_CONTENT_MODE=snippet permits local inspection of the first 400 characters of a returned excerpt. Excerpts are discarded. Snippets can improve sent-promise detection. There is no full body access. Optional /emailinsight uses aggregate counts only. No model chooses tools. Rules filter obvious sensitive and promotional material. MAILOPOLY_INCLUDE_BULK=true relaxes promotional suppression. MAILOPOLY_EXCLUDE_SENDERS, MAILOPOLY_EXCLUDE_DOMAINS and MAILOPOLY_EXCLUDE_CATEGORIES are comma-separated exclusions. They apply to new ingestion. Purge separately for older material.

Subjects can signal school, family, football, household, renewal, bill, delivery, travel, project or deadline topics. A single supported UK or ISO date, British month name, weekday, today, tomorrow or within 24 hours can give a tentative date relative to local receipt. Multiple or contradictory dates stay uncertain. Negative acknowledgements alone create no request. A direct school request or travel cancellation can outweigh a newsletter or discount footer. A sender rule never proves identity. Unclear dates stay unknown. Repeated identical informational confirmations from one sender within two days are collapsed. Thread matches require an account and thread ID. They can suggest completion, never establish it. Without thread IDs linkage is limited. Identifiers are hashed locally. Confirmed records retain a category and evidence class after source expiry. They never silently become activities, durable knowledge or hours worked.

Calendar comparison uses a stated date and at least two shared title words near that date. Changes, cancellations, possible matches, conflicts and apparent omissions require review. No calendar creation or edit. Calendar sync can change a later comparison. Repeated administration produces a small checklist trial suggestion, never an inference of importance, attendance or time saved.

## Accounting for the index

Use /emailreport latest, today, 24h, 7d or 30d. With no argument the private report covers all five. Use /emailstatus for health and /inbox for the short 24-hour view. See [notifications](EMAIL_NOTIFICATIONS.md) for opt-in delivery.

- One run ID spans attempted accounts. Latest selects the newest retained run for the current scope. Today begins at local midnight. Other windows roll backwards from now. Mailbox attempts can exceed runs. Last success and checkpoint are maxima, next attempt is the earliest due time. Inspect the outcomes and health for lagging accounts.
- Connecting and searching are durable stages. An interrupted run can remain incomplete. Account unavailable, connection failure, capacity, search failure, invalid coverage, partial and indexed are distinct. A search can return rows that fail whole-page validation. Only committed valid pages count as validated. Provider responses lost before persistence cannot be counted.
- Within retained evidence, each validated row is outside retention, a repeat or a first assessment of an owner, mailbox and message ID. Classification measures first observation, independent of the date received. The same message copied to two accounts can count twice. ID replacement, expiry, pre-upgrade discards and changing search offsets limit uniqueness. Nothing reconstructs old discarded mail.
- Each new assessment has one primary outcome. Urgent and important are disjoint. Informational, background, withheld-only, unsafe, uncertain, muted and three exclusions complete the partition. Sensitive is an overlapping privacy flag. A detected security code stays withheld. A private request may retain only a generic record. Keywords and spoofable headers cannot authenticate a sender. A sale marked urgent is normally bulk. A changed flight tomorrow may be urgent. A booking receipt can be useful without requiring a reply.
- Requests, tentative promises and waiting are detected types. Retained counts new follow-ups. Updated counts changes to existing evidence, including answered repeats. Collapsed counts equivalent information combined despite different provider IDs. These measures overlap. They differ from the current open list.
- Queued and acknowledged digests use distinct references and their event timestamps. Suppressed and deferred are current item states by observation time. For latest these time counters start at that attempt. They can change on subsequent ticks. Retained run counters span up to 30 days. Item-level alert counts can be shorter with lower MAILOPOLY_RETENTION_DAYS.

## Reversible rules

Try /emailpreferences category football important, /emailpreferences category delivery quiet today, /emailpreferences domain example.invalid mute or /emailpreferences sender contact@example.invalid private. Exact sender and domain preferences are hashed. A category is a local topic such as renewal, travel or school. Inspect /emailpreferences and remove one with /emailpreferences remove CODE. Without today the rule persists. Muting takes precedence, followed by private, quiet and important. A private rule withholds details and may retain a generic important item. Use quiet for a category to suppress alerts. A stronger safety filter can still exclude a message. Rules affect future observations, with additional checks for outstanding deliveries. They do not rewrite history. Verify ambiguous references using the E number.

Use make chief-of-staff-demo for a fully synthetic week. An operator with verified live access can use make email-preview for a bounded read-only search against the current window. It cannot recover earlier discarded text or reclassify historical rows in place.

See [Day 13 watch candidates](DAY_THIRTEEN.md#mail-and-ledger) for /watchlist and /mailvolume. Neither command contacts Mailopoly. All original provider verification, read-state and retention restrictions continue to apply.
