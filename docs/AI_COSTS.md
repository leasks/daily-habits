# Controlling cost

## Day 16.1 offline estimates

Offline o200k_base tokenisation of Python json.dumps request bodies measured 9,047 input tokens (34,154 bytes) for the original 0.16.0 synthetic dinner log and 9,943 (37,540 bytes) for 0.16.1. Matching uses the same classification call. At input price P USD per million, incremental uncached input for that example is about 896 × P / 1,000,000.

The four captured synthetic proactive HTTP bodies including instructions and schema measured 973 tokens for walking, 1,056 for competing projects, 1,020 for automation and 1,385 for mixed targets. A sample silent response was 30 tokens. At hypothetical prices of USD 1 input and USD 2 output per million, the 1,385-token packet plus 150 generated tokens would cost about USD 0.001685. Two such assessments would be about USD 0.00337 per day. Larger contexts cost more. With the feature off, incremental scheduled cost is zero. These are offline estimates. Actual pricing, provider tokenisation and output length vary. The existing conservative reservation uses bytes and the output ceiling, so it may withhold even a cheap request. Check /budget and proactive role usage. No provider, model choice or spending ceiling changed.

A denied second authorisation check deletes the unsubmitted reservation in a committed transaction before returning a refusal. A submitted timeout may still cost money, so the hold can remain. /why shows classification attempts, validated count and estimated or held USD for the selected turn. /aiusage week separates retained turns and explicit retries from activity rows and role totals. Retention limits turn counts. Reused results share an existing usage record. There is no classification accuracy estimate. The larger contract can raise input cost and the conservative reservation.

**0.10.2** · Each eligible First observation can reserve one semantic request against daily, monthly and conversation limits. It uses RESPONSE_TOKENS and the full schema. Chat, advice and opportunity analysis can add a separate request. Voice is independent. Pending entries do not auto-retry. /interpret ID retry can spend again. Missing positive price inputs block semantic and coordinator requests. Keep the shared rate pair at verified upper bounds for all enabled models. Different rates make estimates conservative. No price, cap or project entitlement is inferred.

The previous UTC spending query summed reserved_usd even for completed priced calls. A USD 0.50 daily cap could therefore admit only ten USD 0.05 reservations, possibly fewer for larger estimated requests. That arithmetic is independent of the provider price.

Today the owner transaction takes advisory lock 831209, checks the reference and both UTC windows, then inserts a reservation before network I/O. Positive MONTHLY_BUDGET adds a monthly cap. Positive CONVERSATION_DAILY_CAP limits chat, work, advice, coaching, /ask and review within the global limits. Zero means no extra cap. DAILY_BUDGET=0 blocks Aurora conversational and voice calls.

- Reserve at least REQUEST_RESERVE. With both positive text rates, also bound JSON payload bytes plus 2048 overhead tokens and the output limit, using the larger value. Estimate audio from decoded PCM length and VOICE_USD_PER_MINUTE.
- Reconcile completed valid calls with positive estimates. Failed, interrupted, unpriced or uncertain attempts continue to consume the reservation. A rejected response may still have billable usage. The token report can therefore show a priced estimate even where enforcement retains the reservation. A validated result is reused on replay. New conversation roles never retry an uncertain request automatically. Older queue paths allow up to three reservations.
- Input and output are provider token counts. Cached tokens are reported when supplied and charged at the full input rate in estimates. Supply current INPUT_USD_PER_MILLION and OUTPUT_USD_PER_MILLION for the most expensive applicable roles, taking the largest input and largest output rates separately. Formula in USD is (input × input rate + output × output rate) / 1,000,000. Omit unknown rates. Check provider invoices, spend controls and tier changes. These are local estimates, with no billing guarantee.

## Optional planning example

For an owner choosing a USD 15 monthly ceiling, consider DAILY_BUDGET=0.75, MONTHLY_BUDGET=15, CONVERSATION_DAILY_CAP=0.60 and REQUEST_RESERVE=0.05. Do not lower an appropriate higher reservation. The example limits total spend and allows some headroom for voice and classification. Unpriced calls can consume the day's capacity quickly. No prices or number of useful calls are promised. Verify [current rates](https://openai.com/api/pricing/) before activation. The development network blocked current pricing.

The optional intelligence-live-eval has its own temporary budget, three synthetic calls, an owner quote, an explicit LIVE confirmation and a maximum USD 0.50 ceiling per run. Repeated invocations have independent budgets. Use a separate spend-limited test project.

## Day 5 allowance

PROACTIVE_DAILY_CAP=0 blocks proactive synthesis. The scheduled check uses local SQL. A positive value permits at most one optional reasoning attempt on initial delivery of a qualifying group of at least two eligible manual promises, subject to BRIEFING_AI_ENABLED, SMART or AI_FIRST, a usable key, the shared daily and monthly limits and any conversation cap. The model follows the review role. Spending uses the same UTC reservation lock and reconciliation rules. No increased allowance is required for planning or attention. Regular opt-in review synthesis and voice costs remain separate. A zero application daily budget still blocks these AI features.

A conservative reserve can exceed the price of a short completed response. Compare budget blocks with held and priced usage before changing settings. Never estimate a production invoice from the demo. [Public pricing](https://openai.com/api/pricing/) was inaccessible from development. Review actual model-specific charges, including cache pricing and any additional fees, before enabling the paid evaluation.

## Builder accounting

The official ChatGPT-authenticated Codex client can draw from eligible plan allowance shared with other Codex use. Model, plan, account and organisation policy affect availability. Purchased credits, automatic top-ups or other additional usage arrangements may apply. Disable unwanted options in the account before testing. No monetary equivalent or remaining quota is inferred. Check [current terms](https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan) and the account's Codex usage.

The explicit api_key gateway uses separate usage-based API billing with up to 32 forwarded requests per job. Ordinary Aurora AI and audio transcription continue to use the application's API credentials and budgets. These application budgets do not cap builder activity. No automatic API fallback exists.

Use /builder usage for London-month attempts grouped by route, selected model, job state and outcome, elapsed seconds and reported token totals. A complete outcome may later be accepted, rejected or adopted. Only started cancellations count toward attempt caps. Missing usage is unknown, including on interrupted or failed runs. Partial token totals can understate consumption. Authentication errors and usage limits are classified from known CLI messages. A live successful response confirms access then, never a charge or balance. The separately confirmed smoke test and external CLI sessions are outside this ledger. Check plan and API dashboards independently.

## Day 8 · read the receipt

Use /aiusage today, /aiusage week or /aiusage month. Report windows use local calendar boundaries. Budget enforcement uses UTC. Delivered replies, completed calls, validated outputs and attempted calls measure different events. Local includes delivered fallbacks. Cache reuse can produce a response without a new provider attempt. The latest completion need not have been validated or delivered. Reasons report retained routing decisions. Missing pricing or provider token details remain unknown.

Email and opportunity second opinions use the existing chat model and count against the conversation limit if positive, plus the global limits. Classification, voice and scheduled reviews retain existing controls. No fee is added for local statistics, alert decisions or reading Ledger. Existing subscriptions and provider charges are separate.

For a planning example only, if configured rates were USD 2 per million input and USD 8 per million output tokens, 1,000 in and 150 out would estimate USD 0.0032. Two such uncached requests a day for 30 days would estimate USD 0.192 before other usage. These hypothetical rates are not a provider quote. The up-front reserve can be much larger. Actual rates, token volume, refusals and cache hits change the result. Leave missing prices unknown.

Day 9 local reviews consume no model reservation. Strategic SMART questions can now use the configured reasoning role. /assess can produce longer structured responses on its existing budget. Verify both roles' prices before activation. [Routing and attribution](AI_ROUTING.md).

In 0.9.1 adviser and board requests count towards the same daily, monthly and conversational controls. No specialist has its own paid loop. /aiusage week shows attempts by role. A cache hit can count as an assisted reply without a new provider attempt. The daily adviser key binds the intent, eligible evidence, identity, model and sharing scope. A saved board can receive at most one fresh assessment on creation. Failed or uncertain calls can retain reservations. Board scheduling alone grants no paid permission. Voice remains separate. None of these estimates establish an invoice or measure recovered time.

### Day 10

One eligible opinion or first meeting can use one reservation. Reopening has no API cost. New follow-up questions may cost another request. Longer structured replies and approved text may increase actual usage. Display depth does not change the token ceiling. The shared rate pair cannot express different role prices. Use independently verified upper bounds across all enabled text models, including relevant tiers and long-context rates. Leave synthesis off if the tariff cannot be represented. Check [OpenAI pricing](https://openai.com/api/pricing/) and [platform](https://openai.com/api/) for your actual models before activation. Public platform reviewed 26 December 2026. No rate or model entitlement is inferred. No limits or provider defaults changed.

## 0.13.0 · Reconciliation

Use /budget or the installed make budget-report. Both are local. The CLI uses a read-only transaction. Today and month refer to UTC admission dates. /intelligence activity windows remain local. A known estimate replaces the hold even on a rejected reply. Unknown costs, including abandoned calls, retain the original reservation through the applicable budget windows. No expiry releases uncertain billing inside a window. Replayed cached results add no new usage. The current API path requires nonzero total usage, usable input and output prices and consistent counts. An all-zero token packet alone cannot establish free execution. Explicit stored zero estimates are honoured. Cached inputs are conservatively priced at the full configured input rate. Audio uses the existing WAV length estimate when priced. Neither provider invoices nor discounts are verified.

The report shows limits, effective totals, known estimates, unknown exposure and counts, failed validation, tagged repairs and the ten most expensive roles today. Costs overlap between role and failure/repair breakdowns. No separate conversation limit applies to note or voice. A semantic authority call, repair, planning pass or adviser call reserves separately. The minimum hold can understate a large schema reservation. The retry control uses the current priced classifier body. Other concurrent work may still exhaust the allowance after display. A role or time breakdown with unpriced calls is incomplete unless outstanding holds are included. Do not delete usage or lower holds to clear a block. Check configured rates and timezone before comparing against billing.

## Day 16

Day 16 extends the normal semantic contract. Relationship selection and profile proposals add no independent inference. An approved retry can use selection, the existing bounded repair and authority verification. Scheduled paid assessments default to zero. If enabled, at most two scheduled opportunities use role proactive and the existing shared cap. Estimate incremental USD as (extra input tokens × configured input price + extra output tokens × configured output price) / 1,000,000. Compare measured semantic input and output by role before and after rollout. Reservations and local usage estimates are separate from provider billing. Mock usage is synthetic.

### Offline sizing check

The same synthetic dinner log and dispatch_eval.fixture packet, default tools catalogue and standard Python json.dumps serialisation produced 30,819 bytes with the archived 0.15.2 dispatch module and 34,154 with Day 16. Counting the entire serialised request using gpt-tokenizer 4.1.2 and o200k_base gave 8,223 versus 9,047 tokens. A compact empty relationships field added about three output tokens. A sample check-in with four activities, one due task, an accepted plan and one of two strength sessions used 1,059 bytes or 280 serialised tokens. A compact SILENT result used 11 tokens. Counts include JSON overhead. Provider-side schema processing, caching and tokenisation can differ. No price discovery or inference was performed.

With synthetic prices of USD 1 and USD 2 per million input and output tokens, the illustrative increment is (824 + 3 × 2) / 1,000,000 = USD 0.00083 per log. A silent check is (280 + 11 × 2) / 1,000,000 = USD 0.000302. The default request reserve in this fixture was USD 0.05 for each example. The temporary tokenizer is outside the product and adds no deployment dependency.
