# Local specialist advisers

Use /agents or ask a question. Each consultation ends with the reply. /menu returns to the normal bot menu. The single authenticated owner transaction supplies evidence, with no new process or credentials. SPECIALISTS_DISABLED takes comma-separated registry identifiers. Work also requires WORKDAY_ENABLED and pauses during leave.

| Command | Positive evidence list | Limits |
|---|---|---|
| /fitness | Confirmed timed manual exercise over 56 days and current explicit fitness goal count | No health platform or physiology. The coordinator can check availability separately. |
| /family | Dated upcoming commitments and planned calendar times for the next seven days | No mail access. Check /followups separately. No inferred attendance. |
| /work | Eligible Workday totals for seven days, including meeting and reporting/admin minutes | No employer system, private transcripts or meeting range estimates. Subtotals can overlap. |
| /learning | Timed manual learning, reading, Aurora and development records, enjoyment and estimates | No presumption that a hobby is wasteful. |
| /engineering | Open opportunity and active job counts and current verified net trial results | No approval, builder access or execution. |
| /strategy | Up to 30 active confirmed goals and priorities | Count and decision prompt only. Use /priorities to review the underlying goals. |

app/specialists.py defines the registry and local assessment. The coordinator uses a fixed projection for each source. It rejects keys outside the specialist’s allowlist. Advisers receive no database connection, arbitrary tools, provider transport or delegation interface. Unlisted sources are excluded. They have zero external budget and cannot expand permissions. The local assessment carries reporting dates, bounded evidence references where available, completeness, attribution and a suggestion. Treat evidence as partial. The board stores each weekly result, while direct reviews recompute from current records. No independent memory copy or specialist learning from feedback.

For cross-domain questions Aurora combines only these summaries, never inferred causes. Action options and decision history belong to [the board](BOARD_MEETING.md). There is no finance adviser. Tests in tests/test_board.py cover routing, projection refusal, disabled advisers, holiday behaviour, delivery checks, decisions and representative evidence.
