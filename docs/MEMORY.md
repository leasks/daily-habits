# Memory

**0.14.0** · Use /context to inspect the active subject or /new for a fresh topic. This leaves long-term facts and saved records intact. Reply to the specific delivered idea offer if more than one is pending. See [dispatcher controls](AI_DISPATCHER.md).

**0.12.1** · A same-day coach reply and one refinement can carry the screened equipment answer and original request. Inspect the exact wording before confirming a proposed memory. Saving does not grant sharing. After a family question, use a short general note, then yes, no or replacement wording. Use “change the note” or “remove the note” on the current single family item. Use /familyforget ID even if a revision change has hidden the note.

**0.11.2** · A profile role grant can target planning. /profile allow ID planning replaces the existing role grant. /private ID revokes it. /planning family ID approves only a fixed general summary. /progress links existing records without making a new personal fact. See the [installation and activation guide](../DAY_ELEVEN_TWO_HANDOVER.md). Older release instructions below are historical.

**0.11.1 review candidate.** Confirmed objectives from the board and adviser commands now use knowledge goals. Existing adviser preferences remain hints. Confirm explicitly. Edits change the revision and reset sharing. See [current operating instructions](../DAY_ELEVEN_ONE_HANDOVER.md) and [scope and limits](CHIEF_OF_STAFF.md). Earlier release notes below apply to their respective versions.

For 0.11.0 use the [Day 11 guide](../DAY_ELEVEN_HANDOVER.md) and [Chief of Staff changes and limits](CHIEF_OF_STAFF.md). Earlier release instructions below remain historical.

In [AI First](AI_FIRST.md), a natural profile suggestion is a local draft until confirmed. A replacement requires the referenced current revision. /private ID clears chat and adviser access. The profile list is bounded separately from approved retrieval. Unresolved observations can retain up to 4096 characters in owner turns until pruning. A dismissal clears pending status, with normal retention still applying.

1. **Conversation** · conversation_turns retains message and response excerpts, subject IDs, pending answers and reply links. The latest turn expires for implicit follow-ups after two hours. A Telegram reply targets a specific turn for up to twelve hours. A subject switch cancels implicit targeting. Use explicit IDs for older edits.
2. **Operational** · activities, plans, commitments, current sessions, correction events and outbox. Use /today, /commitments and /undo. IDs remain available for corrections.
3. **Behavioural** · category corrections by topic, response mode and opportunity evidence. Fourteen-day comparisons and weekly review use observations. A repeated pattern does not create a confirmed preference.
4. **Strategic** · knowledge holds explicitly supplied goals, preferences, boundaries, projects, ambitions and priorities. Weekly priorities run through Sunday. /memory shows up to 60 recent facts including paused and expired items. /remember followed by text creates a fact. /remember 3 followed by new text edits item 3. /forget 3 asks for confirmation. A different next topic cancels the implicit confirmation. Forgetting removes the knowledge entry only. Earlier logs, short-lived turns, caches and backups retain independent copies.

Use /goals, /projects and /priorities alone to inspect or append text to add. Try “My main priority this week is getting Aurora working”, “I want to protect Saturday mornings for family”, “Pause that goal”, “Put Football Team Planner on hold” or “Resume Football Team Planner”. Pausing a project does not discard historical records.

All new data is owner-scoped. Explicit facts take precedence over inferred labels. Week 1 legacy memories remain in place, separate from the new editable knowledge. The minute job prunes turns after the shorter of RAW_DAYS or seven days. Ordinary message and response excerpts are 500 characters each. A queued coaching prompt can retain the full input until pruning.

Day 4 adds [the private interview](ONBOARDING.md) and [explicit sharing and revision controls](PERSONAL_KNOWLEDGE.md). Only eligible, delivered conversational excerpts can be reused. Controls, digests and work replies are excluded. Archived records and metrics have separate lifetimes.

### 0.10.2 · Recovery lifetime

Pending menu choices are scoped to the owner's short-lived turn and sent Telegram message. /pending reopens a fresh menu within the original lifetime. Resolving or dismissing removes the unresolved flag. Local manual recovery creates an AI-excluded activity with ordinary activity retention. Event history supports undo independently of pending retention.

## 0.13.0 · Portfolio retention

A speculative offer stores a turn reference. Only a delivered recent offer can supply a previous message for confirmed capture. Ideas retain their original permitted quote and additions separately from conversation retention. Project/idea targets are ID and revision pairs. Restore and Telegram history have distinct lifetimes. See [pilot guide](DAY_THIRTEEN.md).

## 0.13.1 · Context and disclosure

Contextual idea handles carry the idea ID, idea revision, nullable project ID and nullable project revision. Delivery requires a Telegram ID and a finished outbox row. Ordinary continuity lasts two hours, direct replies up to twelve. Reopen old two-field handles after upgrading. The project register is local. Exact references from the current message resolve against the owner’s records.

The per-idea specialist grant lives under a private user preference with the handle, one role and a fresh nonce. It persists across restarts until revoked or made inapplicable. Revocation invalidates the inference fingerprint, including after re-granting. Retained proposals are explicit entries in idea history. Edits preserve prior proposals, which display as stale after a revision change. A current owner estimate survives an extension with a stale marker. Conversation records, AI usage, Telegram, exports and backups have independent retention. Deleting an idea makes its handle unusable. Revoke first to clear the preference as well.

Notification mutes and previous incident assignment IDs also use owner preferences. Never send these private entries to a provider. See [the 0.13.1 handover](../DAY_THIRTEEN_ONE_HANDOVER.md).

## 0.13.2 · Recovery and evidence

Read [Day 13.2](../DAY_THIRTEEN_TWO_HANDOVER.md). A psycopg cursor is consumed by iteration. The first remote rehearsal caught a local timer regression after a new anomaly scan. Fetch locked rows once. Use SELECT 1 for existence tests with dictionary rows since a zero-column row is falsey.

Owner preferences retain :goal_event.ID.REVISION for local dates and outcomes, :friction.ID for bounded vocabulary annotations, :incident_sample.ID and :incident_ack.ID for accounting evidence and feedback. :idea_once.ID is independent of :idea_grant.ID, so 13.1 cannot reuse a single-request approval. These keys are internal and persist independently of conversation text retention. Only join to eligible live records. Never use the preferences as profile context. No historical reclassification or reservation settlement during upgrade.

## 0.13.3 · Ordinary logging

The original written number grammar matched the suffix of twenty-five. Decimal amounts with “more” reached integer conversion before scaling. Use durations.number, minutes_for and quantity.coverage on complete expressions. The local range fixture “between two and four hours” must remain ambiguous. See [duration matrix and pilot](../DAY_THIRTEEN_THREE_HANDOVER.md).

The owner timer boundary is source_type text or voice. Exclude imports consistently from interpretation counts, session matching and recovery, including discard. Keep friction attached to its original activity. Do not count an included child again. Similarity uses structured evidence and cannot establish cause.

The optional ack role receives four booleans only. It is post-commit, separately capped and uses the same UTC accounting lock as other conversational roles. Verify an HTTP failure cannot erase a log or duplicate a reply. Do not use the eligible marker to initiate background work.

## Day 16

Use app/privacy.py for local disclosure policy, app/profile.py for specialist facts, app/feedback.py for response ratings and app/checkin.py for optional assessments. Preserve the owner lock and the two-stage AI reservation check. Keep model-selected links separate from measured contributions. Review approved title scope, forgotten facts, stale drafts and silent outcomes on every release.

## Day 16.1

Keep one matching projection through privacy.candidates. A general goal share is insufficient. Never give the Board all specialist grants by default. Preserve preparation and friction independently of performance. Draft edits retain original content and revalidate the destination. Keep future assessments model-led under the [standing engineering decision](DECISIONS.md#model-led-chief-of-staff-assessments). The application supplies evidence, capabilities and safeguards. New opportunities must be expressible without adding a Python scenario. Retest the consent boundary and real message delivery with synthetic inputs.
