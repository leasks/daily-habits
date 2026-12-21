# Personal correspondence

Use /email or /inbox for up to five selected observations. Try /followups, /waiting, /commitments, /emailstatus, “What do I need to respond to?”, “Any subscriptions coming up for renewal?” and “Anything coming up next week?”. Morning and evening reviews surface up to three items. Reminders return in digests from their requested date. There is no message per email.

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

The default metadata mode uses subject, available flags, direction, dates and thread identifiers. A matching sender address is a fallback direction hint when explicit direction is missing. Aliases and spoofing can mislead it. MAILOPOLY_CONTENT_MODE=snippet permits local inspection of the first 400 characters of a returned excerpt. Excerpts are discarded. Snippets can improve sent-promise detection. Full body access and email AI analysis are unavailable. No model chooses tools. Rules filter obvious sensitive and promotional material. MAILOPOLY_INCLUDE_BULK=true relaxes promotional suppression. MAILOPOLY_EXCLUDE_SENDERS, MAILOPOLY_EXCLUDE_DOMAINS and MAILOPOLY_EXCLUDE_CATEGORIES are comma-separated exclusions. They apply to new ingestion. Purge separately for older material.

Subjects can signal school, family, football, household, renewal, bill, delivery, travel, project or deadline topics. A single supported UK or ISO date, weekday, today or tomorrow can give a tentative date. Unclear dates stay unknown. Repeated identical informational confirmations from one sender within two days are collapsed. Thread matches require an account and thread ID. They can suggest completion, never establish it. Without thread IDs linkage is limited. Identifiers are hashed locally. Confirmed records retain a category and evidence class after source expiry. They never silently become activities, durable knowledge or hours worked.

Calendar comparison uses a stated date and at least two shared title words near that date. Changes, cancellations, possible matches, conflicts and apparent omissions require review. No calendar creation or edit. Calendar sync can change a later comparison. Repeated administration produces a small checklist trial suggestion, never an inference of importance, attendance or time saved.
