# Objectives and evidence

Start with “What have I achieved this week?” in AI First tools mode or use `/outcomes` privately. The Chief of Staff can show recorded results, missing evidence and decisions still needed. Use `/today` for a timeline and `/progress` for the earlier activity association review.

| Owner intent | Authority | Effect |
|---|---|---|
| Longer-term ambition or personal boundary | Personal knowledge and existing adviser controls | Direction or protected time. No attendance or completed effort inferred. |
| Sustained goal | Confirmed knowledge record and its revision | Optional versioned rule. Existing pause, reopen, achievement events and grants remain authoritative. |
| Weekly result | Accepted Board choice, or a dated weekly outcome created separately | One decision for the selected result. An accepted Board choice is read in place. |
| Daily result | Accepted dated plan | A new daily result uses one of three slots. An existing draft must first be reviewed. |
| Commitment | Existing commitment and activity identity | An outcome description can resolve to the existing promise. Explicit confirmation uses the native completion event and undo path. |
| Project and idea | Registered project and portfolio backlog | A milestone can inform a result. Effort cannot demonstrate delivery. |
| Activity | Confirmed manual record | One source can support several results. Evidence links never create additional effort. |

## Everyday use

1. Say “I want to do my upper body workout today.” Check the title and local date, then agree. A weekly result can name an existing goal. A daily result can name a weekly result or goal. Parent references describe intent and do not cascade status.
2. Log the activity normally. Aurora considers eligible records locally, including exact registered project matches, specific activity wording and existing participation. A permitted semantic candidate can also suggest a connection. One immediate question can accompany the receipt.
3. Choose **Achieved**, **Progress only**, **Unrelated**, **Ask later** or **Stop suggesting**. A rejection excludes this activity from the current measure. Stop suppresses suggestions independently of calculation and previously authorised automatic completion. Ask later leaves the result open for review and schedules nothing. Use `/unlink` to review removal of the last confirmed association. Removing evidence preserves an achievement.
4. Review `/outcomes`, `/goals`, `/achievements` and `/commitments` as needed. For a standalone result shown as weekly:4, use `/outcomes defer 4`, `/outcomes drop 4` or `/outcomes reopen 4` and the confirmation button. Deferral creates a fresh next-week result. Revisit its measure. Use /plan and /board for their own move, replace and revision controls.

## Storage and review

Schema 22 retains forced owner RLS. Standalone weekly rows have revision, week, status, parent and event history. Daily additions have an opaque ID stored inside the native outcome. Older daily and Board choices use a date, position and title fingerprint, guarded by the parent revision. Reordering old choices can invalidate prior associations. Saved daily plans remain dated. The system does not recreate past versions of overwritten plan text.

The local week starts on BOARD_DAY. Day boundaries use the configured zone. The local review includes accepted daily and weekly outcomes through the review date, visible current Board choices, manual promises, active goals and achievements. The review orders overdue and current outcomes before measurable goals and history. A review is bounded to ten results, three on a manual Board and four in a productivity supplement. Use the next page link such as /outcomes 2 for longer lists. Filter conversationally by today's outstanding outcomes, the week, unmet measures or this week's achievements. Missing a target partway through a period is not proof of falling behind. An explicit review can re-offer a deferred decision. Old decisions without a reliable date cannot be assigned to this week. Missing coverage is inconclusive.

The Board limits the view by enabled advisers, can raise one unresolved definition, and can offer a linked next-week session count for an active frequency or multi-week goal. No new outbound schedule, commitment or calendar event is created. Protected activities, quiet mode and full holiday mode suppress immediate choices. Work and mail evidence retain their existing restrictions.

The local progress savepoint sits inside the owner turn. Failure rolls back the optional assessment and preserves the activity. `/why` shows the selected operation and retained event counts. `make objectives-report` requires the installed service account and reports retained seven-day counts plus combined selection cost. A number of invitations is not a delivery count. A logged activity can match several targets. The dispatcher report and budget report remain necessary for authority, synthesis and other role costs.

See [measurement](GOAL_MEASUREMENT.md) and [continuation](CONVERSATION_CONTINUITY.md).

The aggregate completion reply percentage uses retained continuations of a completion question as its denominator. Intermediate narrowing replies are included. The percentage is undefined without those replies. It does not measure a model's intent accuracy or whether the owner agreed with a suggestion.
