# Aurora Ledger · 0.8.0

**0.11.2** · Today and Board show daily decision counts and recent progress associations when present. Pending offers can expire between refreshes. Always review and accept privately in Telegram. A progress link does not close a commitment. See the [installation and activation guide](../DAY_ELEVEN_TWO_HANDOVER.md). Older release instructions below are historical.

**0.11.1 review candidate.** The read-only Board view includes confirmed counts and earliest reviews by visible adviser. The System view reports Chair and planning usage. No profile wording is added to the export. See [current operating instructions](../DAY_ELEVEN_ONE_HANDOVER.md) and [scope and limits](CHIEF_OF_STAFF.md). Earlier release notes below apply to their respective versions.

[Start here on the Mac mini](../DAY_EIGHT_HANDOVER.md) · [Installation](LEDGER_INSTALLATION.md) · [Privacy boundary](LEDGER_SECURITY.md) · [Calculations](LEDGER_METRICS.md)

Open Today for the next commitment and the strongest improvement worth reviewing. Capture, corrections, approvals and reminders stay in private Telegram. The browser cannot send a message or start work.

![Today with synthetic records](ledger/today-1440.png)

## Try it locally

From a development checkout with [offline prerequisites](../README.md#offline-development), run these as a normal user.

~~~bash
make ledger-test
make ledger-demo
~~~

Open **http://127.0.0.1:8787/** locally or through the [SSH tunnel](LEDGER_INSTALLATION.md). Stop with Ctrl-C. The unauthenticated demo occupies the same loopback port as the default service. Run it before starting the service. A separate temporary PostgreSQL cluster and a fixed clock replace real data and configuration. The report uses the same owner checks, calculations and HTML as the installed service. The demo never loads the production report.

## A five-minute tour

1. **Today** shows Friday 26 June at 14:15 BST. Open Waiting for to see the garage quote. The upcoming review is a plan. The 5h of recorded effort includes 4h 15m of firm intervals, 30m of approximate reading and 15m of unplaced paperwork. The latter was corrected from 25m. During leave, the daily page tones down reminders and hides the recommended change.
2. **[Time](ledger/time-1440.png)** lets you switch to Yesterday to find a meeting overlap, or Last 7 days to compare daily intervals. Expand dates. An uncertain meeting range stays outside the totals. Approximate intervals carry a text label. Use /timeline for optional corrections. [Phone Time](ledger/time-390.png) · [Phone Opportunities](ledger/opportunities-390.png). Use /calendar to review attendance.
3. **[Opportunities](ledger/opportunities-1440.png)** links the top three to their supporting records. Expand Evidence and assumptions. Five reporting sessions support a scenario of 56m per week before upkeep. Delegating coordination and simplifying invoice sorting are also options. Repetition alone warrants investigation. Valued routines are protected.
4. **[Progress](ledger/progress-1440.png)** shows an active shopping trial, a dismissed project-board idea, a successful filing change and an unsuccessful reminder experiment. The trial results add to 1h 15m net. The disabled builder contributes no savings.
5. **[Inbox](ledger/inbox-1440.png)** separates first assessments, repeat scans, classification, open follow-ups and alert outcomes for selected accounts. Switch periods for processing counters. Current status and open counts stay current across periods. Use private Telegram to inspect an individual item. [Phone Inbox](ledger/inbox-375.png).
6. **[System](ledger/system-1440.png)** separates a disabled integration from an unknown result. Budget figures are simulated in the demo. Refresh reloads the latest local report. It cannot request a sync, poll or AI response.

[Phone layout](ledger/today-390.png) uses bottom navigation. Light and dark colours follow device preferences. The demo spans 35 days including time off, exercise, leisure, professional and personal work. Test coverage also exercises an empty account and active leave.

## Design record

The original leasks/aurora-ledger at df82d2a used React and Vite to simulate a task list against energy and focus limits. Its useful idea was a short recommendation next to evidence. This implementation keeps that focus and draws on real activity records. A simulated score, editable sliders and a second task store would undermine read-only reporting. No code or assets were taken from the old project.

FastAPI renders accessible HTML with native links, forms and expandable sections. The chart, illustration, icons and CSS are local. No JavaScript, frontend compiler, Node runtime, remote fonts or external analytics. There is no new subscription. A separate two-minute timer trades a little freshness for a web process without database permissions.

The read-only [portfolio page](DAY_THIRTEEN.md#mail-and-ledger) is available under /portfolio in 0.13.0. Refresh the snapshot before checking a permission change. It contains project labels and reference-level summaries only. No new account or endpoint for writes.
