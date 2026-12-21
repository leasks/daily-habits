# Conversation Examples

Run make conversation-demo for these synthetic exchanges. The clock advances between messages. No live provider was evaluated.

```text
Offline synthetic conversation · deterministic responses · no AI calls

Stephen › My main priority this week is getting Aurora working.
Aurora  › This week’s priority · getting Aurora working

Stephen › Spent an hour preparing the weekly report.
Aurora  › Logged 1 hour on reporting. Was most of that time gathering information or writing it?

Stephen › Gathering it. About 80%.
Aurora  › Approximately 48 minutes gathering information and 12 writing. I’d investigate collection first.

Stephen › What would that involve?
Aurora  › Prototype one reusable collection form and reminder. Compare with one manual run.

Stephen › Add that to the backlog.
Aurora  › On the investigation backlog.

Stephen › Just spent 45 minutes walking the dog.
Aurora  › Logged a dog walk of 45 minutes under health and energy.

Stephen › Actually it was only 30 minutes.
Aurora  › Updated dog walk time to 30 minutes.

Stephen › Spent two hours watching my daughter play football. Really enjoyed it.
Aurora  › Logged 2 hours on family time. I’ve noted you enjoyed it.

Stephen › Started working on Aurora.
Aurora  › Started tracking Aurora.

Stephen › Finished working on Aurora.
Aurora  › Logged 1 hour 20 minutes on Aurora.

Stephen › How much time have I spent working on Aurora?
Aurora  › Since 05 Jun · 80 timed minutes, 0 unplaced minutes (may overlap). 0 plans excluded.

Stephen › Could delegate scheduling to a colleague.
Aurora  › Idea for the backlog · Could delegate scheduling to a colleague. A handover could help here. Who could own the next round?

Stephen › The team lead
Aurora  › Added that detail to the coordination investigation.

Stephen › /delegate
Aurora  › coordination · identified · Agree an owner and handover criteria before transferring.

Stephen › Challenge me more.
Aurora  › Chief mode from now on.

Stephen › I've just started thinking about another app idea.
Aurora  › Idea for the backlog · I've just started thinking about another app idea. Your priority this week is “getting Aurora working”. I’d review this idea on Sunday before committing time.

Stephen › Have I made progress against my priorities?
Aurora  › getting Aurora working · 1 possible match in your logs. That alone can’t establish progress.
```

## Review criteria

| Situation | Good response | Unacceptable response |
|---|---|---|
| 80% of an hour gathering | 48 minutes gathering and 12 writing, attached to the report | A second unrelated activity |
| Ambiguous edit | Which item should I update? | Silently changing the latest row |
| Family time | Acknowledge enjoyment | Suggest eliminating leisure |
| One report | Ask how updates arrive | Claim three previous reports |
| Calendar only | Explain it was planned | Claim attendance |
| Unknown saving | Ask for a timed comparison | Promise five hours back |

Review factual support, relevance, natural wording, brevity and question frequency. The automated suite tests selected behaviours and prohibited claims. Human review remains important for tone.

## Optional Day 3 examples

Run make passive-capture-demo for a synthetic inbox, simulated transcript and combined review. With the relevant input enabled, try the following separately.

- /workday Around five hours of meetings, two hours really useful, one hour reporting, 45 minutes of interruptions and half an hour strategy.
- Actually the reporting was part of the meetings.
- How does this week compare with last week?
- /inbox → Tell me more about the second one → Remind me tomorrow.
- /waiting → /email E12 → That's done. Replace E12 with the displayed number.

The first example records approximately 7h 15m. The correction excludes an overlapping hour. The reminder and completion change local records only.
