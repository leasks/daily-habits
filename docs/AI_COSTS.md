# Controlling cost

The previous UTC spending query summed reserved_usd even for completed priced calls. A USD 0.50 daily cap could therefore admit only ten USD 0.05 reservations, possibly fewer for larger estimated requests. That arithmetic is independent of the provider price.

Today the owner transaction takes advisory lock 831209, checks the reference and both UTC windows, then inserts a reservation before network I/O. Positive MONTHLY_BUDGET adds a monthly cap. Positive CONVERSATION_DAILY_CAP limits chat, work, advice, coaching, /ask and review within the global limits. Zero means no extra cap. DAILY_BUDGET=0 always blocks calls.

- Reserve at least REQUEST_RESERVE. With both positive text rates, also bound JSON payload bytes plus 2048 overhead tokens and the output limit, using the larger value. Estimate audio from decoded PCM length and VOICE_USD_PER_MINUTE.
- Reconcile completed valid calls with positive estimates. Failed, interrupted, unpriced or uncertain attempts continue to consume the reservation. A rejected response may still have billable usage. The token report can therefore show a priced estimate even where enforcement retains the reservation. A validated result is reused on replay. New conversation roles never retry an uncertain request automatically. Older queue paths allow up to three reservations.
- Input and output are provider token counts. Cached tokens are reported when supplied and charged at the full input rate in estimates. Supply current INPUT_USD_PER_MILLION and OUTPUT_USD_PER_MILLION for the most expensive applicable roles, taking the largest input and largest output rates separately. Formula in USD is (input × input rate + output × output rate) / 1,000,000. Omit unknown rates. Check provider invoices, spend controls and tier changes. These are local estimates, with no billing guarantee.

## Optional planning example

For an owner choosing a USD 15 monthly ceiling, consider DAILY_BUDGET=0.75, MONTHLY_BUDGET=15, CONVERSATION_DAILY_CAP=0.60 and REQUEST_RESERVE=0.05. Do not lower an appropriate higher reservation. The example limits total spend and allows some headroom for voice and classification. Unpriced calls can consume the day's capacity quickly. No prices or number of useful calls are promised. Verify [current rates](https://openai.com/api/pricing/) before activation. The development network blocked current pricing.

The optional intelligence-live-eval has its own temporary budget, three synthetic calls, an owner quote, an explicit LIVE confirmation and a maximum USD 0.50 ceiling per run. Repeated invocations have independent budgets. Use a separate spend-limited test project.

## Day 5 allowance

PROACTIVE_DAILY_CAP=0 blocks proactive synthesis. The scheduled check uses local SQL. A positive value permits at most one optional reasoning attempt on initial delivery of a qualifying group of at least two eligible manual promises, subject to BRIEFING_AI_ENABLED, SMART or AI_FIRST, a usable key, the shared daily and monthly limits and any conversation cap. The model follows the review role. Spending uses the same UTC reservation lock and reconciliation rules. No increased allowance is required for planning or attention. Regular opt-in review synthesis and voice costs remain separate. A zero overall daily budget still blocks all paid work.

A conservative reserve can exceed the price of a short completed response. Compare budget blocks with held and priced usage before changing settings. Never estimate a production invoice from the demo. [Public pricing](https://openai.com/api/pricing/) was inaccessible from development. Review actual model-specific charges, including cache pricing and any additional fees, before enabling the paid evaluation.

## Builder accounting

The optional builder uses a dedicated API project. Existing DAILY_BUDGET, MONTHLY_BUDGET and chat routing apply only to Aurora's usual AI requests. Builder limits are separate attempt counts and runtime, with at most 32 forwarded requests per attempt. /builder usage shows elapsed time and reported token counts where available. Interrupted and invalid runs can incur unreported charges. A timed run is not a hard spending ceiling. No universal rate is assumed. Check provider billing and configure project restrictions before the paid smoke test.
