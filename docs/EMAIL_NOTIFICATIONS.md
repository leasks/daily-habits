# Important personal email · 0.8.1

Alerts are optional. Use the [Day 8 procedure](../DAY_EIGHT_HANDOVER.md) to stage them. Leave the existing worker, minute jobs timer, calendar timer, owner binding and private bot unchanged. No separate daemon.

| Setting | Default | Effect |
|---|---|---|
| EMAIL_ALERTS_ENABLED | false | Explicit opt-in for extra private digests |
| EMAIL_ALERTS_MODE | important | Includes urgent. Use urgent for urgent alone |
| EMAIL_ALERTS_MAX_PER_DAY | 3 | 0–10 queued digests per local date, subject to the shared limit |
| EMAIL_ALERTS_URGENT_MAX_PER_DAY | 0 | 0–5 additional urgent-only digests after ordinary capacity runs out. Explicitly increases the possible total. A zero shared or ordinary mail cap always blocks delivery |
| EMAIL_ALERTS_GROUP_MINUTES | 15 | 0–120 minutes from first observation for ordinary important items |
| EMAIL_ALERTS_DURING_HOLIDAY | true | Allows opted-in personal alerts during leave. Also permits a local count in full holiday briefings |
| EMAIL_ALERTS_SENSITIVE_MODE | generic | Use off to exclude even generic private alerts |

## From discovery to delivery

1. A validated page commits findings and their disposition together. Activation records a silent baseline per selected mailbox at the first complete enabled check. Initial observations, existing IDs, old arrivals and backfill dated at or before the baseline cannot trigger alerts. When disabling, let at least one jobs tick finish with the switch off to clear baselines. A toggle between ticks is invisible.
2. For later inbound observations, require important or urgent evidence, a receipt in the previous 18 hours and a completed indexed window. Suppress answered mail, stale dates, owner decisions, quiet rules, future timestamps and repeated event signatures within 48 hours. The signature uses mailbox scope, thread or normalised subject, sender, evidence and date. This can combine distinct updates or miss rewritten duplicates. No cross-account identity assumption.
3. The minute tick runs local jobs before scheduled search. The next tick can queue up to three items, urgent first. Urgent mail skips the initial grouping wait. Ordinary mail observes the larger of 15 minutes and the grouping interval. Urgent queues ignore routine cooldown and observe a separate 15-minute spacing within the local day. Quiet hours, quiet response mode, protected blocks, timed calendar occupancy, holiday policy and caps can defer work until it expires. /proactive off stops extra alerts. One shared daily slot is reserved. With DAILY_NOTIFICATION_LIMIT=4 and two scheduled jobs already recorded, one ordinary mail slot remains. Explicit urgent overflow can exceed the shared limit. To reserve one slot within four, set the shared limit to three and overflow to one. A queued slot counts even if delivery later fails.
4. The private outbox keeps retries and a 30-minute expiry. Before sending, recheck current authorisation, filters, preferences, scope, eligibility, complete outcome, versions and time gates. Discard stale members individually and rebuild the text, actions and context with the original slot, expiry and retries. Suppress an empty group. Only final Telegram acknowledgement marks delivery. A network failure after acceptance can still produce a duplicate. Delayed indexing and downtime can miss events. Check the native mailbox for deadlines.

Use /email E12 with the actual number to see the local reason while retained. Buttons on one item offer More detail, Remind tomorrow, Add commitment, Already handled and Dismiss. In a group select Details first. A commitment is a local follow-up. A reminder resurfaces in review. Confirm replies and bookings yourself in the source app.

## Diagnosis

Use make email-report for local counts and make email-alert-preview in a private terminal for the current shared gate and up to three open examples. Preview neither creates a baseline nor simulates exact future recipients. To audit silence check selected accounts, last attempt and checkpoint, partial pages, baseline fraction, quiet/leave rules, the shared ceiling and the outbox. A successful timer alone proves none of these. See [accounting](EMAIL_INTELLIGENCE.md).
