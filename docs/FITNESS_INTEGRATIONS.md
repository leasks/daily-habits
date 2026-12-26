# Fitness Coach and provider evidence

Reviewed 26 December 2026 using public documentation. No account was queried.

## What works

Send “Spent 35 minutes running” to the private bot and ask “How consistent have I been with exercise?” or use /fitness. Confirmed timed text and voice records with recognised exercise wording contribute to rolling seven and 28 day comparisons, month to date, weekdays, recorded enjoyment and activity mix. Workday, planned sessions, live timers, related subsets and calendar attendance guesses are excluded. Descriptions are imperfect classifiers. Check /timeline and correct the original if necessary. Duration sums can overlap. Fitness goals are counted, with no invented progress or medical interpretation. “Help me find three opportunities to exercise next week” checks candidate half-hour windows against recorded plans, buffers, protected and working hours. Verify each before arranging anything.

## Strava decision

The [API Agreement](https://www.strava.com/legal/api) incorporates the [API Policy](https://www.strava.com/legal/api_policy). Sections 3.5 and 5.3 explicitly allow subscribers to bring a personal AI application to the official MCP for their own data subject to operational requirements. Conventional API use for AI, including derived and anonymised data, is prohibited. The MCP exception does not resolve every retention, aggregation or redisplay question. Review section 5.4 before combining sources. Aurora does not use REST, wrappers, scraped data, a second assistant’s tokens or cached Strava statistics.

The [Strava Help Centre](https://support.strava.com/en-us/articles/15401531-how-do-i-connect-strava-to-an-ai-assistant) lists the Strava + Runna bundle as eligible. Check the actual linked account and subscription under Settings and [Runna’s joint subscription instructions](https://support.runna.com/en/articles/11668568-how-to-connect-your-strava-runna-accounts-with-the-joint-subscription). A Runna-only purchase does not establish that entitlement. Strava documents read-only OAuth, Claude including Claude Code at https://mcp.strava.com/mcp and Gemini with regional and account restrictions. Within a supported assistant an owner can approve the Strava connector, check a known activity against Strava and disconnect in Strava Settings → AI Assistants or revoke its application access. Approval there gives Aurora no access.

| Question | Evidence and remaining requirement |
|---|---|
| Data | First-party examples cover history, training load, fitness, volume, pace and cross-sport trends. No confirmed independent tool names, pagination, equipment, best efforts, split or heart-rate fields. Do not promise those fields. |
| Headless Ubuntu | [Developer documentation](https://developers.strava.com/) describes V3 REST OAuth. No verified independent MCP registration, redirect requirements, token audience, renewal, revocation protocol or headless approval sequence found. A published endpoint alone is insufficient. |
| Operation | Obtain explicit details for tool discovery, scopes, rate limits, interactive versus scheduled reads, retention, AI processing, derived summaries, private display and disconnection deletion. No background reads, Ledger display or account connection in 0.9.0. |

**Next step** Request Strava’s personal MCP client onboarding contract and confirm whether Ubuntu plus a browser on a second device is supported. Only then test isolated credentials, account matching, read-only allowlists, bounded responses and revocation. Until then use manual records and `make fitness-demo`. The synthetic demonstration reconciles normalised copies only. It does not emulate an undocumented wire protocol.

## Watch, Health and Runna

[Runna’s Watch setup](https://support.runna.com/en/articles/18489776-how-to-use-your-apple-watch-with-runna) describes recording with Runna or Apple Workouts, Health permissions and onward syncing through Runna to Strava. Use one recording and forwarding path. Check the completed run in each app. A completed activity does not expose the Runna plan, future intervals or coaching instructions. Those need a supported Runna integration or owner input.

[HealthKit authorisation](https://developer.apple.com/documentation/healthkit/authorizing-access-to-health-data) is on-device and type-specific. Ubuntu cannot directly query the store. A future iPhone companion could request workouts and separately authorised distance samples, derive pace from compatible elapsed or moving time, and consider heart rate or sleep only with separate consent and actual availability. Do not infer recovery from missing samples. [Health export](https://support.apple.com/en-gb/guide/iphone/iph5ede58c3d/ios) can contain extensive XML history. Keep that archive private. A user-run Shortcut could be evaluated on device for available sample filters and explicit review of a minimal duration summary. Workout coverage, automatic triggers and secure delivery remain unverified.

Keep future health records separate from general chat and omit GPS, routes and biometrics by default. Require owner consent and applicable provider rights before external analysis. app/fitness.py defines a local completed-workout contract. Use stable owner/source identifiers and an explicit link table before merging sources. Replays with identical canonical identity count once. Conflicting copies are rejected. Similar times, sport and duration are only candidates for owner confirmation. Never combine independent feeds on similarity alone.
