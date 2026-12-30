# Agreeing a measure

Try “Track two strength sessions a week for eight consecutive weeks.” Check whether the preview says consecutive or qualifying. A qualifying series permits gaps. Supply an end date if the total must be reached within a wider window. If the distinction is unclear, answer the follow-up before approving.

Use `/measures` to revisit confirmed goals without useful definitions. One question can offer a specialist's options. The buttons let you decide achievement yourself, review later or stop definition questions. A later question becomes eligible after seven days. The Board can raise it at a subsequent review. To revise a specific goal, name it in the new request, for example “Change the running goal to three sessions a week starting next Monday.” Review the exact proposal before agreeing. A preview is free of durable goal changes.

| Rule | Calculation |
|---|---|
| count | Distinct qualifying manual sessions since the start |
| frequency | Sessions in the current local week |
| minutes | Known qualifying minutes in the current local week |
| cumulative | Known qualifying minutes over the agreed range |
| consecutive | Longest uninterrupted series of weeks meeting the session threshold |
| qualifying | Number of weeks reaching that threshold, allowing gaps |
| milestone, subjective, owner | Completion is Stephen's decision |
| baseline | An explicitly identified experiment with owner-verified, still-current before and after observations |

The comparison is at least the agreed positive threshold. Start defaults to the local agreement day and is displayed. Dates are inclusive. A partial opening week is not prorated. Holiday exclusion removes eligible days without changing the threshold. It does not suspend a streak. New rules append a revision with the latest activity ID as a lower bound. Consequently, old logs do not achieve a changed target. Superseded rules remain available in the database. There is no historical rescore command.

An evidence link stores IDs, revisions, day, classification, contribution and decision. Current calculations read the source again. A cancelled or edited record can invalidate the evidence. The confirmed outcome stays in place with a review warning. Source revisions use PostgreSQL xmin, as in the existing follow-through path. Restoring an archive can invalidate those stamps and requires checking old evidence. No private source prose is copied into the evidence table.

Strength and running use conservative participation and wording checks. Project effort uses the registered name or aliases. Unplaced reported durations count. Estimated durations, included effort, ongoing activity, planned items and imported records are excluded from measured minutes. Later overlapping clock intervals are skipped entirely, so totals can be conservative. Two independent floating manual entries cannot reliably be identified as the same event. Check duplicates with /today and correct the original. The workout importer remains offline.

A baseline comparison reuses /experiments. Verify comparability and actual net effort there. Aurora rechecks source dates, topic and amounts. It does not extrapolate savings to a week, infer fewer interruptions from silence or award a development milestone from recorded minutes. Use owner judgement for unsupported quantities such as lifted weight or a subjective improvement.

Confirming completion is the default. A preview explicitly marked automatic can authorise a newly defined goal or standalone weekly target for count, cumulative minutes or a series of weeks. Single repeating weekly measures, existing-rule edits and owner assessments require confirmation. The activity path is the only automatic trigger. Review after corrections or classification changes.
