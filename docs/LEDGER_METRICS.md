# Reading Ledger evidence

## Time

The database stores instants in UTC. Today's date, Monday weeks, the rolling periods and custom ranges use the owner's configured zone, normally Europe/London. The report covers the last 56 local dates including today, plus upcoming calendar plans through seven days ahead. The clock is the snapshot time. Refresh after a day boundary.

* app.review.window and totals are shared with Telegram. Timed means confirmed intervals clipped at local midnight, with overlap assigned once to earliest start then lowest ID. A 23-hour or 25-hour local day follows actual elapsed time. Overnight activities appear on both affected days. Cancelled records drop out and corrections use the current row.
* The ring contains timed minutes only. Known unplaced minutes have their own category subtotal. Approximate timing is a subset. Inside and overlap links cannot add floating minutes. Missing durations have no midpoint. A missing record provides no evidence about how the time was spent.
* Calendar time is the union of timed plans, excluding all-day entries. A confirmed event leaves that series. Manual confirmation alongside another timed log uses the same overlap rule. Scheduled, unplaced and Workday figures must never be added to the ring.
* Workday matches the component rule in app.workday.summary. Reported and estimated minutes are separate. Exclude bands and subsets. Meeting and useful minutes are already inside their parent effort. The web report suppresses employer details and custom Workday titles. Disabled Workday hides this section's data.
* Comparisons require a finished range, an equally long preceding range inside the reporting window and recorded time in both. Compare matching categories only. Gaps and holiday days change observed totals without proving a change in behaviour.

## Opportunities

Ledger recalculates from current observations through app.review.opportunities, using seven dates for current evidence and up to 56 for recurrence. Existing status, pattern dismissals and numeric investigation inputs survive. It does not call the Telegram path that saves recommendations. Only high-level reporting from Workday is eligible. Loose notes and commitments are excluded. A protected category or enjoyed observation in the available history takes precedence. A bare repeat is an investigation unless accompanied by friction, an explicit change signal, a recorded setup assumption or an indication the task is unnecessary.

The conservative effort is the larger of confirmed timed union or the largest eligible duration without a start. The weekly scenario is one quarter of this figure, rounded down. No additive portfolio forecast. Average duration uses confirmed entries with recorded minutes and no link. It can differ from the conservative base. Unknown effort and maintenance remain unknown. Payback is supplied setup minutes divided by positive weekly potential after supplied maintenance.

For shortlisting, subtract known weekly maintenance, weight low confidence at 60% and medium at 100%, halve for a high risk label and deduct one twelfth of known setup minutes. These are sorting assumptions, not measured probabilities. Missing costs are omitted from sorting and may overstate a case. Frequency, friction and topic break ties. Up to three positive recurring cases qualify. No technology bonus. Decisions beyond identification and investigation stay out of this queue. Dismissed and deferred items remain in the decision history. Use /automate and /experiments privately for follow-up.

## Time Dividend

The source is the existing experiment measurement. At least three baseline and two later runs must be from the same topic on distinct dates and match the current sample IDs, minutes and dates. The exporter rechecks with the same function as /experiments, omitting row locks inside its read-only snapshot. The owner must still judge equivalent scope, quality and completeness. Verification records that judgement. The system cannot independently observe hidden work.

Gross difference = (mean baseline minutes − mean later minutes) × number of recorded later runs. Net = gross − setup − review − maintenance. Include preparation and implementation in setup, and correction work in review or maintenance exactly once. Older trials may have no separate review field. Check the inputs before verification. Display rounds minutes after arithmetic. Unverified values appear only on individual trials. Stale or reused observation sets cannot contribute to the aggregate. Negative verified results count. Distinct IDs cannot prove independent effort, so avoid overlapping trials of the same process. No savings arise from approval, a passing test, deployment or absent logs.

The demo returns 135 − 30 − 15 − 10 = 80 minutes on receipts and 60 − 30 − 15 − 20 = −5 minutes on list reminders. The net is **75 minutes**. Verification has no separate dated event in schema 13. Ledger therefore shows a cumulative total and avoids a fictional monthly recovery series.

## System

Provider-completed calls, known prices, unpriced attempts and token totals are taken from ai_usage. Generated and local counts use delivered reply_metrics and can differ from call counts. Usage is local-month based. Budget accounting uses the shared UTC rules including unreconciled reservations. Prices are estimates. Codex allowance and any future subscription are separate. No live checks occur.

Polling reuses app.polling.status, including staleness and successful empty polls. The message timestamp is receipt of the latest processed input. A scheduled entry does not confirm delivery. Mail reports the latest completed checkpoint across accounts. Calendar row changes can include edits and cannot prove successful sync. The backup directory and administrative schema table are inaccessible to Ledger. System shows expected schema and unknown backup status. Verify both using make health and the independent restore procedure.
