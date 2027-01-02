# When Aurora interrupts

## Day 16.1 model-led assessment

See the [settings, role prompt and evidence contract](../DAY_SIXTEEN_ONE_HANDOVER.md#paid-assessments-and-costs). Scheduled inference stays off by default. The existing jobs timer checks at most two configured local times after essential processing and mail. It requires proactive mode, AI First, provider configuration, positive prices and available budget. Policy, occupancy and interruption limits can veto a call or a delivery. A scheduled slot cannot be replayed after restart.

The application supplies evidence, including ordinary and met objectives, without preselecting problems. The model judges whether to speak, proposes the connection and writes the message. No predefined recommendation list or mandatory action applies. It may remain silent or defer advice to the same evening. A provisional window includes a coverage warning. A proposed duration is free text. A recorded amount uses a cited integer field such as `{{key.remaining}}`. The validator checks references and optional tool arguments. Stale packets are discarded. A failed optional assessment leaves essential jobs independent.

COS_PROACTIVE_AGGREGATES separately enables richer metadata about eligible objectives, recent effort, projects, friction, timing and recent feedback. With that switch enabled, inspect `/privacy assessment` and approve individual descriptions for cross-domain use. `/privacy unassess` clears scheduled wording. `/privacy pause` stops new provider calls. `/privacy local` holds conversation only. Consult [privacy](PRIVACY.md) before activation.

The owner can mark a recommendation Useful or Dismiss. Only an offered review action supports Review now or a current affirmative reply. It opens a local plan, objective view, friction report, project list, idea-sharing check or specialist report. No plan insertion, external specialist call or implementation follows automatically. Shared cooldowns and reminder exclusion reduce duplicates. An identical thought from different evidence may still recur.

## Shared notification policy

The existing minute timer checks one UTC interval of PROACTIVE_INTERVAL_MINUTES (default 15, range 5–60). No catch-up loop runs after downtime. London dates govern schedules and caps. The owner’s saved /proactive choice takes precedence over PROACTIVE_MODE.

| Mode | Additional behaviour |
|---|---|
| off | No scheduled attention evaluation or enhanced summaries. On-demand features, ordinary jobs and explicit reminders remain. |
| briefings_only | Default. Add eligible items to scheduled summaries. No extra alert. |
| balanced | Also allow a grouped alert for open, unmuted manual promises with an exact deadline over five and at most 90 minutes away. |
| proactive | Also consider a clash or tight transition starting in the next two hours. |

No speculative email, overdue date-only task or behavioural hypothesis triggers a standalone alert. Snoozing makes an issue eligible again after an hour if still relevant. A reminder request on a promise takes precedence over attention. A supplied deadline and a reminder are different.

The default shared DAILY_NOTIFICATION_LIMIT is four jobs per local day. Keep a lower existing setting. The dispatcher considers a due explicit reminder first, then regular jobs. Additional alerts leave at least one slot or the number of outstanding explicit reminders due that day, whichever is greater. Up to three related items share an alert. Extra messages have a 180-minute cooldown from queueing (PROACTIVE_COOLDOWN_MINUTES, 60–1440). They are blocked within 30 minutes of an enabled briefing or prompt, during quiet hours, quiet mode, days off, protected periods and known occupied intervals. A slot can be consumed even if delivery fails. The cap counts jobs, not Telegram chunks. A zero cap disables scheduled sends including reminders.

An alert expires after 20 minutes or at the first deadline, whichever comes first. The worker checks eligibility again, including after optional reasoning. It drops a stale batch as a unit. Ordinary briefings retain a two-hour local window. Changes to factual content can suppress that delivery. Use /attention, /plan and /review for a fresh view. After a transport timeout Telegram may have accepted a send even if the worker never got a receipt. The system cannot guarantee exactly-once display.

See [queue semantics](ATTENTION_QUEUE.md), [permissions](PRIVACY.md) and [spending](AI_COSTS.md). Changing an environment switch requires restarting the worker. The next job reads its own settings.

## Day 13 pilot

See [local candidates, eligibility and holiday exceptions](DAY_THIRTEEN.md#attention-and-engineering). The queue shares its existing timer, notification capacity and feedback. Response style and /proactive remain separate. Personal interventions are opt-in during ordinary leave. Do not treat a missing progress link as a missed workout.

## Day 16 historical behaviour before 0.16.1

COS_PROACTIVE_AI_ENABLED defaults to false. Set COS_PROACTIVE_AI_TIMES to one or two distinct local HH:MM values separated by a comma. Default 11:30,16:30. The existing CLI timer assesses only matching minutes after successful essential processing and the scheduled mail attempt. AI First and proactive mode are required. There is no catch-up or second service.

The model sees counts for accepted plan presence, manual activity and due commitments and locally eligible options. Strength requires shared measurable evidence and COS_OBJECTIVE_CONTEXT. Idea counts require PORTFOLIO_ATTENTION and PROJECT_INTERRUPTIONS. Repeated manual interruptions use recent signals. No raw notes, profile text, mail or calendar descriptions are supplied. Occupancy is a local veto. The model chooses silence, deferral to the evening briefing, a question, suggestion or adviser review. Local templates render eligible options and delivery checks evidence again. Dismiss suppresses the topic for the day. No adviser call or project action follows automatically.

For assessment status filter proactive_runs by slot < 0 AND (ref IS NULL OR ref LIKE 'job:attention:checkin:%'). Health alerts also use negative slots and conservatively reduce available opportunities. The existing PROACTIVE_DAILY_CAP, discretionary and notification limits, quiet time, leave, occupancy and cooldowns apply. A silent-local result costs nothing. A silent model decision still incurs inference cost.
