# Agreeing a measure

## Day 16.1 evidence handling

A confirmed observation and its objective-specific interpretation are separate. An obstacle receives friction classification, with no automatic progress decision. Preparation carries a zero contribution. Both veto credit for that source revision in the calculator and cannot prompt for completion. A completed measured session with an independent frustration flag remains eligible. Direct progress on an unmeasured target never closes it. A possible completion needs confirmation. Owner rejection and undo remain suppressive. /privacy audit reads up to twenty old automatic friction/progress combinations. It changes no historical record.

Try “Track two strength sessions a week for eight consecutive weeks.” Check whether the preview says consecutive or qualifying. A qualifying series permits gaps. Supply an end date if the total must be reached within a wider window. If the distinction is unclear, answer the follow-up before approving.

Use `/measures` to revisit confirmed goals without useful definitions. One question can offer a specialist's options. The buttons let you decide achievement yourself, review later or stop definition questions. A later question becomes eligible after seven days. The Board can raise it at a subsequent review. To revise a specific goal, name it in the new request, for example “Change the running goal to three sessions a week starting next Monday.” Review the exact proposal before agreeing. A preview is free of durable goal changes.

| Rule | Calculation |
|---|---|
| count | Distinct qualifying manual sessions since the start |
| frequency | Sessions in the current local week |
| minutes | Eligible reported and permitted estimated minutes in the current local week |
| cumulative | Eligible reported and permitted estimated minutes over the agreed range |
| consecutive | Longest uninterrupted series of weeks meeting the session threshold |
| qualifying | Number of weeks reaching that threshold, allowing gaps |
| milestone, subjective, owner | Completion is Stephen's decision |
| baseline | An explicitly identified experiment with owner-verified, still-current before and after observations |

The comparison is at least the agreed positive threshold. Start defaults to the local agreement day and is displayed. Dates are inclusive. A partial opening week is not prorated. Holiday exclusion removes eligible days without changing the threshold. It does not suspend a streak. New rules append a revision with the latest activity ID as a lower bound. Consequently, old logs do not achieve a changed target. Superseded rules remain available in the database. A policy-only edit keeps the original lower bound and copies prior rejections and suppression. Its approval explicitly authorises local recalculation without immediate completion.

An evidence link stores IDs, revisions, day, classification, contribution and decision. Current calculations read the source again. A cancelled or edited record can invalidate the evidence. The confirmed outcome stays in place with a review warning. Source revisions use PostgreSQL xmin, as in the existing follow-through path. Restoring an archive can invalidate those stamps and requires checking old evidence. No private source prose is copied into the evidence table.

## Deciding whether an activity counts

The AI First tools request classifies each observation separately. A completed resistance session needs strength evidence, gym participation and the fitness domain. A personal run needs running evidence and the corresponding sport and domain. A workout with a coach can qualify. Discussion, study, spectating, coaching others and uncertain participation cannot establish a personal session. Ongoing, planned and cancelled activities do not contribute. Minutes are optional for a session count. Project effort needs the registered project name or alias.

The dispatcher stores the interpretation and its source once. Invalid optional classification becomes uncertain. Older AI gym entries may need an owner decision because gym alone does not establish resistance training. Existing running participation can still qualify. Explicit local logging keeps conservative local classification. Open `/evidence` for the six most recent eligible activities. Use `/evidence 12` for a particular completed personal activity, check the description and choose Strength, Run or Other. The change is audited and reversible with `/undo`. No historical material goes to a provider. Use `/correct 12 sport none` to correct a sport. Recheck `/outcomes` after editing.

## Time and completion

The period follows the owner timezone and BOARD_DAY. Weekly effort splits placed intervals at local midnight using UTC elapsed time, including daylight saving transitions. Session counts follow the recorded local activity day. An approximate clock time remains separate from an approximate duration. The report shows total against target, reported minutes, estimated minutes, unplaced minutes and overlap removed. Unplaced time is part of the total. It must never be added again.

Reported minutes take precedence where estimated intervals overlap them. Only additional coverage contributes. Included or explicitly overlapping child rows add no independent effort. Source identity prevents replays. Calendar and offline workout imports supply no objective credit. Distinct unplaced logs of the same real event lack a reliable common identifier. Correct the original or remove the duplicate with `/skip ID`.

| Estimate policy | Behaviour |
|---|---|
| exclude | Excludes approximate durations. Existing schema 21 rules and downgrade writers get this default. |
| include | Counts estimated duration for new time measures. Aurora asks before closing if the threshold depends on it. |
| automatic | Explicitly permits estimated minutes to trigger an already automatic measure. Read the approval carefully. |

Ask “How am I doing against my Aurora time goal?” to inspect the measure. Say “Include estimated minutes in my Aurora target” or “Exclude estimated durations from my Aurora goal.” Check the goal, policy and recalculation date, then agree. Changing the estimate policy does not turn on automatic completion. For a previously automatic cumulative goal, an explicit request to allow estimated minutes to trigger automatic completion has its own preview. A change to a numeric target starts a new measure with new evidence.

A baseline comparison reuses /experiments. Verify comparability and actual net effort there. Aurora rechecks source dates, topic and amounts. It does not extrapolate savings to a week, infer fewer interruptions from silence or award a development milestone from recorded minutes. Use owner judgement for unsupported quantities such as lifted weight or a subjective improvement.

Confirming completion is the default. A preview explicitly marked automatic can authorise a newly defined goal or standalone weekly target for count, cumulative minutes or a series of weeks. Single repeating weekly measures, existing-rule edits and owner assessments require confirmation. The activity path is the only automatic trigger. Review after corrections or classification changes.

## Day 16

Completed measured goals use the recorded achievement day to establish the final local period. Calculations reread source evidence to catch cancellation and correction. For an undated legacy achievement, show the unknown date and avoid assigning a new measurement period. Active maintenance targets still roll over. A semantic link alone cannot contribute a session.
