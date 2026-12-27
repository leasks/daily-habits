# Using AI First in 0.10.1

Keep the existing installation and limits. Read [configuration](AI_CONFIGURATION.md), [costs](AI_COSTS.md) and [privacy](PRIVACY.md) before opting in. Check /ai in the private owner chat. /ai first persists across restarts and overrides AI_PROCESSING_MODE. /ai smart restores hybrid processing. /ai local stops external text interpretation. VOICE_ENABLED remains independent. If First was already selected, its new behaviour takes effect on upgrade. Select /ai local before maintenance if you want to review disclosure first.

## What leaves the server

AI First sends eligible ordinary personal wording to the classification model even for a short duration or a factual question. It includes configured category choices, screened project options, local time and zone, response style and a few subject flags. Use non-sensitive category and project names. Keep employer material, other people's details, mail, health data and secrets out of ordinary chat. The screen can miss sensitive wording. Use /workday for high-level professional capture and /onboard for local profile answers. /log is an explicit local parser request. Choose /ai local before recording anything that must also be excluded from later personal context.

ADVISER_QUESTION_CONTEXT=intent_only is the default for the **additional adviser request**. It does not hide the original message from the First classifier or govern general conversation. screened_personal lets a permitted adviser receive eligible question wording up to 360 characters outside work and engineering, plus at most one valid same-day, same-domain recommendation on follow-up. There is no guarantee of perfect redaction. Adviser and board grants are independent. /ask uses the separate general reasoning packet. Eligible activity titles and approved chat facts can appear there. Board AI never requires six calls.

## Inspect a real turn

1. After checking budgets, send /ai first then “Spent 45 minutes running with my Apple Watch.” Check /why immediately, then /today and /fitness. Check the ID and participation separately.
2. Try “Spent 45 minutes running tests on the server.” Check for a software category and no extra exercise. A valid model choice is authoritative even if it is wrong. /correct 42 Software development changes the category. /correct 42 sport none removes a false session. /correct 42 sport run confirms a run. /correct 42 35 minutes changes duration. Replace 42 with the actual ID. /undo reverses the latest eligible change. /skip 42 hides a mistaken log.
3. Try “I walked with my family for 45 minutes.” One record can contribute to family and exercise, with effort counted once. Inspect /timeline for unplaced or included work. Compare /aiusage week and /why after a correction. The source counts are text and voice **rows by activity date**, including explicit logs. Unresolved **turns** and provider calls are separate measures. A multi-activity turn can add several rows. Counts are not an accuracy score.
4. With optional adviser permission, ask “How is my running going?” then “What would make that more realistic?” Check /why after the exchange. /board preview is free. /board saves the meeting. Try “Challenge the second one” after opening it. A fresh recommendation needs a current subject, available domain and compatible evidence.
5. /profile review shows local facts and grants. A suggested preference needs yes or no. For a proposed replacement check the old wording and use replace. /remember 17 corrected wording edits an existing memory. /profile until 17 YYYY-MM-DD sets an inclusive last day. /profile allow 17 fitness grants one eligible current fact to enabled approved_personal contexts. /private 17 clears both specialist and chat sharing. /forget 17 asks for confirmation. No automatic preference follows a category edit on First rows.

Use real personal observations only when ready for external processing. For an offline comparison run `make ai-first-demo` in the source venv. Its deliberate disagreement tests persistence. Its mocked choices provide no evidence of live model quality. For an owner trial track correct category, sport, quantities, inappropriate suggestions, latency and cost per useful turn. Use /ai smart or /ai local if the trade-off is poor.

## Pending observations

When the model cannot decide or a request fails, the message is retained under the owner turn for at most the shorter of RAW_DAYS and seven days from its timestamp. Inspect /pending promptly. It lists the oldest 20. There is no automatic retry, workout, inferred work or provisional duration. Messages that might be questions are held too. Use a factual slash command directly when needed.

| Example with Telegram update 123 | Effect |
|---|---|
| /interpret 123 show | Review eligible original wording. Restricted items are not echoed. Consult the original Telegram message privately |
| /interpret 123 retry | Explicit new potentially paid attempt in First, using original event time and current permissions. Only validated log results can resolve a retry. Ask questions again separately |
| /interpret 123 local | Choose the deterministic activity parser for this observation. The result is excluded from later AI |
| /interpret 123 category Administration | Store one local owner-classified observation with duration and participation unknown. Use /correct with the returned activity ID for details |
| /interpret 123 dismiss | Remove it from pending. Earlier messages and backups retain their normal lifetimes |

Budget denials require waiting for the UTC daily or monthly rollover or using the local controls. Check verified prices, key presence and mode for disabled or unpriced results. For invalid or uncertain answers, review the original and clarify. Private items cannot be externally retried. An explicit retry or a second Telegram message is a new request. Telegram redelivery of the same update is deduplicated.

[Mapping audit and limitations](SEMANTIC_ROUTING.md) · [installation and rollback](../DAY_TEN_ONE_HANDOVER.md)
