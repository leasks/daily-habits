# Local specialist advisers

Starting a run, walk, ride, swim, gym session or football match stores intent on the timer. Confirmation of completion makes it eligible for exercise evidence. Running and cancelled rows are excluded. Mixed-domain corrections can change participation while leaving primary category and elapsed time intact. /correct ID sport none is a manual override. Private manual workout selections are excluded from external analysis.

**0.10.2** · [Structured choices](SEMANTIC_ROUTING.md) persist with the activity. Fitness reads completed sport, learning reads the explicit learning domain and family can count confirmed family-domain entries. No title reconstruction when structured participation is present. /correct ID sport none removes a session independently of category. Historical rows retain participation rules. In First a natural question incurs classification even for local statistics. Use slash commands for an explicit report.

Use /agents or ask a question. Each consultation ends with the reply. /menu returns to the normal bot menu. The single authenticated owner transaction supplies evidence, with no new process or credentials. SPECIALISTS_DISABLED takes comma-separated registry identifiers. Work also requires WORKDAY_ENABLED and pauses during leave.

| Command | Positive evidence list | Limits |
|---|---|---|
| /fitness | Confirmed manual exercise over 56 days and current explicit fitness goal count | No health platform or physiology. The coordinator can check availability separately. |
| /family | Dated upcoming commitments and planned calendar times for the next seven days | No mail access. Check /followups separately. No inferred attendance. |
| /work | Eligible Workday totals for seven days, including meeting and reporting/admin minutes | No employer system, private transcripts or meeting range estimates. Subtotals can overlap. |
| /learning | Manual learning, reading, Aurora and development records, enjoyment and estimates | No presumption that a hobby is wasteful. |
| /engineering | Open opportunity and active job counts and current verified net trial results | No approval, builder access or execution. |
| /strategy | Up to 30 active confirmed goals and priorities | Count and decision prompt only. Use /priorities to review the underlying goals. |

app/specialists.py defines the registry and local assessment. The coordinator uses a fixed projection for each source. It rejects keys outside the specialist’s allowlist. Advisers receive no database connection, arbitrary tools, provider transport or delegation interface. Unlisted sources are excluded. They have zero external budget and cannot expand permissions. The local assessment carries reporting dates, bounded evidence references where available, completeness, attribution and a suggestion. Treat evidence as partial. The board stores each weekly result, while direct reviews recompute from current records. No independent memory copy or specialist learning from feedback.

For cross-domain questions Aurora combines only these summaries, never inferred causes. Action options and decision history belong to [the board](BOARD_MEETING.md). There is no finance adviser. Tests in tests/test_board.py cover routing, projection refusal, disabled advisers, holiday behaviour, delivery checks, decisions and representative evidence.

## 0.9.1 controls

Ask “How is my run training going?” or “Is all this time developing Aurora worthwhile?” for a review. A narrow [coordinator assessment](AI_ROUTING.md) is optional. No adviser gets independent API, builder, employer, mail or calendar write access.

Use /fitness goal to inspect one local objective. Send /fitness goal run three times a week or “I would like to run three times a week” to draft one. Confirm explicitly. Replace it the same way or send /fitness goal remove and confirm. Each other adviser supports its own /name goal command. Wording stays local. Only a simple weekly running target is compared numerically. Other text is shown for context and gives that domain weight where a supported candidate exists. It does not establish compliance or enforce scheduling constraints.

app/participation.py checks participation and learning in context. Reading correspondence, running a process, coaching and future plans do not establish exercise or study. Confirmed untimed activities can count without supplying minutes. A family walk remains one elapsed record. Check /timeline. For example, /correct 42 Administration excludes that record from exercise. Use the actual record number and an available category. /undo reverses the last eligible change. A saved meeting is historical. Use /board preview to recalculate.

WORKDAY_EXCLUDE overrides WORKDAY_INCLUDE and WORKDAY_DAYS for prompts. It leaves historical records available. Recorded leave suppresses routine work consultation through the day before return. An explicit /work still permits local retrospective review when Workday is enabled. Quiet mode affects prompts and scheduled delivery independently.

### Day 10

See [profile scope, coaching and feedback](DAY_TEN.md). A fitness objective with no eligible workouts prompts an evidence check. Football counts towards exercise only when participation is recorded. Known time-of-day buckets need at least three starts in 28 days. Ask about the previous month after /fitness. The [workout comparison](WORKOUT_IMPORT.md) is independent.
