# How Aurora accounts for time

## 0.7.1 · immediate credit

The original message date survives inbox persistence, delayed transcription and retries. “Just spent”, “wrapped up”, “for the past” and similar phrases place elapsed activity at that minute. “Finished my meeting 15 minutes ago, lasted an hour” subtracts the offset before the duration. A clock or explicit date takes precedence. Estimated intervals use estimate_start and estimate_end. A broad window supplies no boundaries. “Including” links a subset. “Followed by” with an explicit recent anchor places a clear pair consecutively. Ambiguous clock changes require a 24-hour clarification or a duration.

A start creates a durable running observation. A matching finish updates the same row. The 12-hour elapsed limit and multiple matches require owner intervention. Use /correct ID 45 minutes for a checked duration or /skip ID to cancel a stale timer. A named completion without a start offers one question with optional buttons. A recent finish keeps its original anchor for the duration reply. Normal subject expiry is two hours, explicit message replies up to twelve hours. The existing /place review still asks before estimating a historical time from receipt. No automatic historical reinterpretation.

See [effort, clock coverage and recovery](LEDGER_METRICS.md) for the current reporting definitions. The following sections describe the earlier representation and editing controls.

## Why an activity can have minutes and no clock time

In Day 4, app/parsing.py extracted a duration independently from a recognised from/to or between/and range. It could derive a duration from “between 2 and 4” while leaving AM versus PM unresolved. A duration, a project and a London date sufficed to save a confirmed observation. The receipt from app/dialogue.py acknowledged the observation. No rule attached a clock interval to an ordinary report. The former range parser also missed overnight ranges, hyphenated durations and explicit relative anchors such as “the last hour”.

app/activities.py persisted that distinction. Correcting minutes could move an existing finish but could not supply a missing start. app/review.py counted confirmed intervals by union and displayed other confirmed minutes under the old “Unplaced (may overlap)” heading. That meant the log succeeded. Aurora could not tell how many additional minutes it contributed to the day.

A planned calendar item has a different problem. It has a schedule but no evidence of attendance. Calendar sync preserves confirmed changes, source references, cancellations and recurrence handling. A professional Workday observation may represent several meetings, a range or a useful subset. It stays in the separate Workday summary and correction flow. A running session stays open until matched. Notes, ideas, commitments, inferred records and cancelled entries are outside the personal placement queue.

## Evidence in 0.4.1

| Evidence | Representation and use |
|---|---|
| Two clocks or a clock and duration | Explicit UTC interval. The reverse calculation treats a supplied finish as the anchor. An earlier second clock means the next day. |
| “Just finished”, “last” or “past” with duration | Relative interval ending at the original Telegram date, at minute precision. A missing message date prompts a resend. |
| “About”, “around”, or a confirmed logging-time suggestion | Separate estimate_start and estimate_end. These stay out of the timed union even with older code. |
| Morning, afternoon, evening or before/after lunch | Label in time_window. No clock boundaries are generated. |
| Duration or unknown | Minutes or null, with no fabricated endpoints. Legacy rows retain null precision metadata and are interpreted by their existing fields. |
| Inside, overlap or after | A separate relationship to a selected same-day activity. It can coexist with an interval or a window. No implied start or finish. |

London wall times use zoneinfo. A clock must round-trip to a single UTC instant. A non-existent spring time and the repeated autumn hour require clarification. A bare hour such as “10” requests AM or PM. A 24-hour clock such as “10:00” is explicit. Durations use UTC elapsed time, including across midnight and BST transitions.

The timed total intersects confirmed intervals with local midnight boundaries and assigns shared time once, to the earliest start then lowest ID. Saved minutes with uncertain timing appear separately and can overlap each other. A linked untimed child marked inside or overlapping contributes no extra loose minutes. Partial overlap of unknown length has no reliable net value. Ordering alone makes no subtraction. Do not add the sections together. Scenario savings also exclude linked floating children. Calendar plans, empty stretches and missing workdays imply no free or wasted time.

## Review and corrections

The queue selects active confirmed records across dates, newest first. The day-specific timeline opens the same flow for that date. Review is voluntary. Skip advances through the batch and Review later ends it without scheduling a nudge. A broad window remains eligible for a later explicit correction.

app/reconcile.py checks owner-visible IDs, status, duration, dates, links and conflicting intervals. A changed duration derived from clock times requires confirmation. An explicit duration edit is sufficient instruction. A proposed interval derived from the original receipt requires approval even when its duration matches. If the receipt has expired or its date differs, Just finished explicitly shows the current anchor for review. The button never silently backfills a time.

Placement updates the same row through activities.change, preserving project, source and original title. activity_events holds the changed fields’ previous values for undo. Selecting a different date for a timed activity retains the local start and elapsed duration. Unlink before moving related entries to incompatible dates. Use the separate attendance or actual-minutes flow for calendar plans. Earlier records are never rewritten in bulk.

See [the conversation guide](USER_GUIDE.md) for examples. Run make usability-demo for a temporary synthetic conversation. The parser recognises a bounded set of phrases. When a reference is unclear, choose an entry from the timeline and use a 24-hour time.

## 0.7.1.1 duration grammar

app.durations recognises decimal, fractional and compound phrases before splitting activities, reading offsets or finding relative boundaries. Both input modes use the same parser after transcription. Workday uses the same duration grammar and keeps its component and range rules. An hour followed directly by a minute amount is one duration, optionally joined by “and”. A task name in between separates the activities. Examples include 1h15m, one hour thirty minutes, 1½ hours and three quarters of an hour. Decimal arithmetic rounds once to whole minutes, nearest with halves up. Use a decimal point. Malformed decimals and compounds with 60 or more trailing minutes request clarification. No midpoint is assigned to “between 1 and 2 hours”.

An unambiguous matching open session takes precedence over inserting an additional finish. The sent timestamp or explicit end anchors a duration within five minutes of the timer. Larger discrepancies prompt for the intended duration. The original start is recoverable through /undo. A duration-only answer to a recent finish question uses the original completion time. Use /correct ID 1.5h for an existing log.
