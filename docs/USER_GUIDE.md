# Using Aurora in Telegram

For 0.7.1 try “Just finished an hour reading”, “45 minutes on emails today” or “Starting gardening” followed by “All done”. All count when complete. Use /today, /timeline and /week. A start time is optional. [Examples and corrections](../DAY_SEVEN_ONE_HANDOVER.md).

Say **Show me my options** in your private chat. Tap a section, then an action. **Back** returns to the previous menu and **Home** opens all twelve sections. You can also tap Telegram’s command menu once the operator has [installed it](TELEGRAM_MENU.md).

## Plan in the private chat

| Start with | Then try |
|---|---|
| Plan my day. | **Accept plan** or **Adjust priorities**. An empty plan invites your first priority. |
| My main priority today is Aurora. | Add priority exercise. Replace priority 2 with football planning. |
| Help me plan tomorrow. | **Accept tomorrow’s plan**. Open today’s plan before moving an outcome forward. |
| What needs attention? | Read the first item, then **Remind later**, **Useful**, **Not useful**, **Too frequent** or **Incorrect**. Use the A number for another item. |
| Do I have any clashes tomorrow? | **Today → Meeting preparation**. Check the schedule before relying on a gap. |
| What have I promised people? | **Complete #…** or **Remind in 1h**. With one promise, say “That’s done” or “I’m waiting for someone else”. |
| I’ve decided to delegate reporting because collection takes too long. | **Save decision**, then “Remind me to revisit this in a month”. |
| Proactive settings | Start with **Briefings Only**. **Off** leaves your existing schedules in place. |

See [planning](DAILY_PLANNING.md), [attention](ATTENTION_QUEUE.md), [decisions](DECISION_JOURNAL.md) and [trial measurement](EXPERIMENTS.md). Voice uses the existing separate transcription permission.

## Record something once

| Say | What happens |
|---|---|
| Spent 45 minutes walking the dog. | Aurora saves the walk and its duration. You can leave it there. |
| Just finished a 45-minute walk. | The original message time supplies the finish. Aurora calculates the start. |
| Spent the last hour working on Aurora. | Aurora records that hour, including any time before midnight. |
| Worked from 09:00 to 10:30 on strategic planning. | The timeline gains 90 minutes, less any overlap with other confirmed intervals. |
| Spent 30 minutes reading this morning. | Aurora keeps the morning window separate from confirmed times. |

For a short label such as “Lunch”, tap **Log activity → Log an activity**, then send the label. You can still send a voice note if transcription is enabled. Voice transcription uses an external service.

## Fix the last record

Choose **Set time** under the log or say **Change the previous activity**. If another conversation intervened, use Telegram’s Reply on the original receipt or open **Timeline → Correct an activity**.

- Send **14:00** to keep the existing duration. Send **end 15:00** to work backwards. Send **14:00 15:00** to specify both. If the minutes differ, check the proposed change before tapping **Yes**.
- Try **That was between 2pm and 3pm**, **The meeting started at 10** or **Finished at half past eleven**. Pick the correct clock option when Aurora asks about morning or evening.
- Say **That was actually yesterday afternoon** or **That happened before lunch** to record a broad window. Tap **Change date** for a different date, such as **14/06/2026**.
- Tap **Edit → Edit duration** and send **35 minutes**. **Change category** takes a category such as **Administration**. A category correction also teaches Aurora how to label that topic.
- For an included task, say **That was part of the meeting** or **That was included in the five hours of meetings**. Choose the matching activity. **Inside** means all its time belongs to the other entry. Use **Overlap** for shared time. **After my afternoon meeting** records ordering once you choose a matching meeting.
- For two entries logged together, say **Those two activities happened at the same time**. Otherwise tap **Link to another activity** and select a record. **Unlink** removes the relationship.
- Say **Undo that** to reverse the latest supported record change. Check the number on an Undo button before pressing it.

## Review old activities when you want to

Say **What haven't I assigned a time to?** or choose **Timeline → Without confirmed times**. The list includes older entries, eight per page. **Next page** goes further back.

Choose **Review activities** to go through the displayed records. **Just finished** offers an estimated interval based on the available log time. Check its date and times. **Yes** saves that estimate. **Change time** lets you supply exact times. **Morning**, **Afternoon** and **Evening** save a window. **Keep duration only** clears any time estimate or interval. **Skip** leaves this record unchanged and moves on. **Stop**, **Review later** and **Leave as recorded** end the conversation without another prompt. Changes already saved remain in place.

Say **Show my timeline** or **Timeline yesterday**. Confirmed times appear in order. Estimates, saved durations and calendar plans have separate headings when present. **Attended** confirms a specific scheduled event, so only use it when the scheduled times are accurate. A blank stretch of the timeline means Aurora has no confirmed activity there.

## Find the next action

| Say | Or tap |
|---|---|
| What have I done today? | Today → Today's activities |
| Show me yesterday. | Timeline → Yesterday for a chronological view |
| How’s my week looking? | My week → Review my week |
| What are my priorities? | Goals → Weekly priorities |
| Let’s review my working day. | Workday → Record working day or Quick check-in |
| What should I delegate? | Delegation → Delegation opportunities |
| What have you learned about me? | About me → Personal profile |
| How much AI have I used? | Intelligence → AI usage |
| Why did you say that? | Intelligence → Explain last response |
| Show my commitments. | Today → Commitments, then Complete or Remind in 1h |
| How much time have I spent on administration this week? | My week → Administration breakdown or Compare weeks |

Workday and personal correspondence need separate operator configuration. Use high-level work summaries without confidential details. A reminder is for an open personal commitment and waits for the existing notification schedule, limits and quiet hours. **Investigate** adds a suggested opportunity to active investigations. It never contacts another person.

## Choose how Aurora responds

**Settings → Button preferences** offers **Minimal** for fewer unsolicited actions, **Balanced** for common shortcuts and **Interactive** for extra report actions. You can say **Use minimal buttons**, **Use balanced buttons** or **Use interactive buttons**. Menus and confirmation questions remain available.

Say **Be less chatty** or **Switch on Chief mode** for different wording. These choices leave AI processing unchanged. Check **Settings → AI processing** separately. Confirm only if you want eligible personal messages processed externally. **Local** turns off conversational AI. Voice transcription has a separate switch.

## Optional shortcuts

Use the number shown next to your own activity in place of 42.

```text
/menu    /home    /help
/today    /timeline today    /timeline yesterday    /week
/unplaced    /unplaced yesterday    /reconcile    /reconcile 2026-06-14
/place 42 14:00
/place 42 end 15:00
/place 42 yesterday 14:00 15:00
/place 42 around 14:00
/place 42 morning
/place 42 inside 41
/place 42 unlink
/correct 42 35 minutes
/undo
/interaction balanced
```

## Time away and engineering

Try “I'm taking Friday off” and choose a mode. Review [dates and settings](HOLIDAY_MODE.md). Ask “What could I automate?”, open /builder opportunities and select a case. Follow [commissioning](ENGINEERING_ASSIGNMENTS.md) to prepare, edit and schedule a brief. A request to investigate never starts a job. Use /builder stop for an emergency stop. Review local results before accepting. No automatic publication or adoption follows.
