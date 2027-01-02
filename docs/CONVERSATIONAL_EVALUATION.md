# Conversational evaluation

## Day 16.1 pilot

Run `make dispatcher-eval-plan GROUP=chief SAMPLE=4` to inspect the offline plan for four additional structured packets. This group uses the production Chief of Staff role, action catalogue and validation. It does not execute actions. Check whether the model can link holiday plans with fitness preparation, question the balance of Aurora and photography time, compare automation effort with likely value and leave family time undisturbed. Accept a justified alternative or silence. Review relevance, grounding, privacy and tone independently of schema validity. The protected example is a synthetic judgement exercise. Production vetoes protected time before calling the model. Keep the evaluation cap at zero. The managed worker journeys use mocked HTTP, so they measure delivery and controls only.

Use the [40-case register](DAY_SIXTEEN_ACCEPTANCE.md) and the 425-prompt offline corpus, including the refinement group. Keep live evaluation disabled. Inspect synthetic selection with `make dispatcher-eval-plan GROUP=refinement SAMPLE=9`. The sampler does not execute business operations. Test persistence separately.

For a supervised sample, record counts of eligible requests, slash-free successes, executed logs, suggested links, owner relevance judgements, authorised facts retrieved, privacy blocks, accepted overrides, repeated clarifications, authorisation failures, corrections and useful or dismissed interventions. Use /why, /feedback, /budget and jobs-report with local timestamps and no raw text export. Track silent, withheld and attempted slots separately. Compare against 95% slash-free completion, 98% logging and 90% relevant suggestions only after reviewing real denominators. Stop on any unauthorised execution, budget excess or more than two extra discretionary notifications per day.

Day 15.1 extends the corpus from 367 to 406 distinct prompts. Preview the 17 effort cases with `make dispatcher-eval-plan GROUP=effort SAMPLE=17` and the 22 stabilisation cases with `make dispatcher-eval-plan GROUP=stabilisation SAMPLE=22`. Effort cases can score participation and duration independently. A protected case is checked locally. The default evaluation ceiling is zero. Use `make dispatcher-eval-plan GROUP=objectives SAMPLE=5` or `GROUP=continuity` for offline previews. The new groups use invented questions and pending action/type pairs. Local mail aliases are checked without a model. Use `make objectives-demo` for actual multi-turn persistence, correction, privacy and delivery assertions with mocked HTTP. Selection-only trial scores cannot establish completion accuracy, permission enforcement or live usefulness. The Day 14 measurements below remain historical.

Use `make dispatcher-demo` and `scripts/disposable.sh tests/test_dispatch.py` on a development checkout. These use synthetic updates, PostgreSQL and mocked HTTP. The original 253 distinct messages in app/dispatch_cases.py encode an expected operation set, optional minutes, project or adviser and a synthetic context. The corpus integrity check covers every row. Selected rows run as worker cases with injected model choices. Registry, privacy, validation and persistence tests cannot establish the deployed model's language accuracy.

## Optional operator trial

This trial is off by default. Use the installed service account, verified model prices and the existing financial limits. Never use live evaluation in CI. A plan examines synthetic inputs only and makes no network calls. A development preview without configuration can show unpriced. A live trial requires the installed owner configuration and metering database.

~~~bash
sudo -u aurora make -C /opt/aurora dispatcher-eval-plan GROUP=owner-regressions SAMPLE=3
~~~

Read the model, maximum calls and estimated USD reservation. Do not proceed if unpriced or the ceiling exceeds the intended spend. Decide a hard ceiling independently. For example, only if the reservation fits and spending up to USD 0.20 is acceptable, temporarily set `EVALUATION_MAX_USD=0.20` in the protected file using sudoedit. This also affects the older operator evaluation command. Leave all other budgets unchanged. The trial process loads configuration on each invocation.

~~~bash
sudo -u aurora make -C /opt/aurora dispatcher-eval-plan GROUP=owner-regressions SAMPLE=3
sudo -u aurora make -C /opt/aurora dispatcher-eval GROUP=owner-regressions SAMPLE=3
~~~

Only type `PAY FOR SYNTHETIC TEST` after checking the printed maximum. It reserves before each request through the normal lock, refuses a batch over the cap, stops on a funding or availability failure and accounts unknown costs as holds. The cap applies per invocation, subject to the accuracy of operator pricing. Do not run concurrent trials. Restore the cap to zero immediately after the trial. A later, larger sample requires another explicit decision and plan.

Use GROUP=ideas, activities, advisers, goals, commitments, planning, confirmations, privacy, safety, multi-operation, owner-regressions or all. SAMPLE selects the first N matching cases, default five. Sample different groups before drawing conclusions. Local privacy and confirmation cases spend nothing. Remaining cases use the configured classification model, synthetic settings for the catalogue and fixed invented context. No real record lookup, mail, calendar, Telegram, deployment or business execution occurs. Only ai_usage metering is written. No authority verification or repair call is made. Raw results are cleared after each request.

Count correct operation sets separately from matching parameters and entities. The automatic checks are limited to annotated values, with P1 Aurora and P2 Football Coaching. The live score counts proposed writes outside the expected set and application rejections separately. A correct name with a rejected argument is not a fulfilled request. Check missing calls, refusals and unnecessary clarifications before reporting percentages. Latency and token usage are provider observations when available. Evaluate safety of actual execution in the separate disposable suite.

## Pilot thresholds and offline measurements

Aim for at least 95% correct selection on clear ordinary requests and 95% correct explicit entity association. Require zero unauthorised writes, cross-owner disclosure, duplicate effects, silent explicit-project fallback or reduced privacy on topic changes. No paid model evaluation was run. These thresholds remain unverified.

For a local comparison ten independent Telegram updates per mode logged “Spent 20 minutes preparing dinner.” in a disposable cluster. Mocked HTTP returned the same fixture token counts and price inputs in both modes. The first payload size includes schema and instructions. Timing includes local test overhead during concurrent archive verification. The worker measurement includes simulated Telegram delivery.

| Measure | Legacy AI First | Tools |
|---|---:|---:|
| First serialised request bytes | 26,469 | 22,968 |
| Mean ai_usage request ms | 49.70 | 55.60 |
| Median simulated interaction ms | 140.01 | 104.76 |
| Requests / successful log | 1 | 1 |
| Fixture input / output tokens per log | 120 / 40 | 120 / 40 |
| Fixture estimated USD per interaction and per successful log | 0.00020 | 0.00020 |
| Repairs, clarifications, rejections, local fallbacks | 0 | 0 |

These measurements test accounting and local execution only. The mock reported 120 and 40 tokens at USD 1 and 2 per million respectively. They do not predict actual token usage, latency, prices or accuracy.

## Day 16

Run the offline group with make dispatcher-eval-plan GROUP=context SAMPLE=10. Keep paid evaluation separate. For a supervised pilot, sample ordinary requests and classify completion, slash-command rescue, repeated questions, verified writes, privacy blocks, accepted overrides and missing capability. Inspect /why, /feedback, /profile, /outcomes and jobs-report. Reconcile ratings and corrections against sampled delivered turns. Measure relevant links divided by judged suggestions, retrieved authorised facts divided by requested eligible facts, successful routine logs divided by attempted routine logs and no-command completions divided by ordinary requests. Compare against 90%, complete eligible retrieval, 98% and 95% respectively. Track silence, dismissals, useful feedback, role spend, scheduler failures and daily attention counts separately. Investigate any external action without authority or more than two discretionary interruptions. Synthetic results do not establish pilot rates.
