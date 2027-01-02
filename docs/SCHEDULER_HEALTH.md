# Diagnosing scheduled processing

In 0.16.1 the optional assessment runs after the essential tick and scheduled mail attempt. Check the [assessment outcomes](PROACTIVE_ENGINE.md) separately. A model choice to stay silent is successful. A suppressed slot may indicate protection, caps or stale evidence. A blocked reservation, rejected response or deferred suggestion never authorises another call. Briefing rendering isolates a malformed stored suggestion under the deferred-advice stage. Review `make jobs-report` and timing before changing notification policy.

Compare the timer with the last successful **essential** transaction. A timer can continue firing while every service run fails. A healthy one-shot normally returns to inactive after each invocation. A queued briefing can still fail validation or delivery.

~~~bash
systemctl is-active aurora-jobs.timer aurora.service
systemctl show aurora-jobs.service -p Result -p ExecMainStatus -p ExecMainExitTimestamp
systemctl list-timers --all aurora-jobs.timer --no-pager
sudo -u aurora make -s -C /opt/aurora jobs-report
sudo journalctl -u aurora-jobs.service -u aurora.service --since '30 minutes ago' --no-pager
~~~

Keep journal output local. Compare a second report after two timer intervals. The essential timestamp should advance. Check the actual schedule and Europe/London date. Check quiet hours, full or late holiday mode, cap use, prior Board meetings and workday exclusions. A disabled or inapplicable schedule creates no run. Missing history cannot establish that a message was sent.

## What commits

The owner transaction holds advisory lock 817361. The reminder, Board review, each due briefing, email pruning, engineering monitoring, proactive slot and mail alerts have separate savepoints. A failing stage rolls back its writes, including a provisional slot. Essential failure withholds the heartbeat and returns a failing service result after independent successful work commits. An outer transaction or connection failure can still prevent the whole commit. Scheduled email sync runs after the transaction under its existing permissions and lock. Only complete, due scheduled syncs advance the email success timestamp.

Portfolio project and idea queries can fail independently. Malformed rows are skipped and candidate writes have individual savepoints. An incomplete scan withdraws unseen ready rows and retains previous delivery and snooze decisions. Normal generation refreshes attention and fingerprints the result. If optional enrichment fails, a reduced local report honours full leave, carries its own fingerprint and skips model synthesis. A delivery must still pass the current window, quiet, permissions, revision and applicable digest checks. An unexpected error during validation rejects the message. An enrichment exception leaves the committed local text available for revalidation. Provider accounting remains outside the scheduler transaction.

## Reading the report

- **Healthy** means a recent essential success with no outstanding stage failures. **Degraded** means essential processing is current but optional work needs investigation. **Failed** indicates an essential error or a missing or at least ten-minute-old heartbeat. A previously failed component stays visible until it is checked successfully again. Last observed failures remain available after recovery.
- Proactive timestamps reflect evaluated slots. Off mode and an already checked slot do not advance the timestamp. Scheduled mail success covers accounts due on that pass. Check email-report separately for individual account health.
- Owner-scoped preferences keep bounded stage summaries and the last observed date per weekday and briefing kind. Receipts distinguish suppression, failed generation, generation and queueing, final rejection, delivery, exhausted delivery attempts and expiry. The displayed time is the most recent transition. A failed attempt can be followed by a successful retry within its original window. The report cannot reconstruct pre-upgrade runs.
- Diagnostics use exception class, local module, function, source line, stage and fingerprint. Only selected missing field names are recorded. No message text, stack locals, SQL parameters or provider responses are included. Repeated identical failures are logged at most hourly per stage. Repeated optional cycle failures back off from one minute to a maximum of fifteen. Time-sensitive briefings retain the existing retry window.
- The worker checks independently each minute. After ten minutes without a fresh previously recorded heartbeat it logs one warning per outage. A notification is eligible only under normal proactive policy, including cooldown, limits and protected time. It expires after 15 minutes, is bounded to one per outage and one per local day, and is withheld if the heartbeat has recovered. A new installation with no prior heartbeat, a stopped worker or inaccessible database requires local inspection.
- Keep the normal timer running after recovery. No historical replay or automatic catch-up outside the existing two-hour window is added. Telegram acceptance followed by a crash before recording delivery still permits an ambiguous retry.

## Day 16

Optional aggregate reasoning runs only after the existing essential tick has committed and the scheduled mail path has run. For assessments filter proactive_runs by slot < 0 AND (ref IS NULL OR ref LIKE 'job:attention:checkin:%'). The independent watchdog also uses negative slots. An attempt with no terminal result can indicate a crash. The unique slot prevents a replay. Inspect job health independently of the number of AI suggestions.
