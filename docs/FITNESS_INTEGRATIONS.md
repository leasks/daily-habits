# Fitness Coach and provider evidence

Reviewed 26 December 2026 using public documentation. No account was queried.

## What works

Send “Spent 35 minutes running” to the private bot and ask “How consistent have I been with exercise?” or use /fitness. Confirmed text and voice records with recognised exercise wording contribute to rolling seven and 28 day comparisons, month to date, weekdays, recorded enjoyment and activity mix. Workday, planned sessions, live timers, related subsets and calendar attendance guesses are excluded. Descriptions are imperfect classifiers. Check /timeline and correct the original if necessary. Duration sums can overlap. Untimed sessions count separately. Use /fitness goal run three times a week and confirm only if that is your actual target. Calendar week progress uses recorded runs. “Help me find three opportunities to exercise next week” checks candidate half-hour windows against recorded plans, buffers, protected and working hours. Verify each before arranging anything.

## Strava decision

The [API Agreement](https://www.strava.com/legal/api) incorporates the [API Policy](https://www.strava.com/legal/api_policy). Sections 3.5 and 5.3 explicitly allow subscribers to bring a personal AI application to the official MCP for their own data subject to operational requirements. Conventional API use for AI, including derived and anonymised data, is prohibited. The MCP exception does not resolve every retention, aggregation or redisplay question. Review section 5.4 before combining sources. Aurora does not use REST, wrappers, scraped data, a second assistant’s tokens or cached Strava statistics.

The [Strava Help Centre](https://support.strava.com/en-us/articles/15401531-how-do-i-connect-strava-to-an-ai-assistant) lists the Strava + Runna bundle as eligible. Check the actual linked account and subscription under Settings and [Runna’s joint subscription instructions](https://support.runna.com/en/articles/11668568-how-to-connect-your-strava-runna-accounts-with-the-joint-subscription). A Runna-only purchase does not establish that entitlement. Strava documents read-only OAuth, Claude including Claude Code at https://mcp.strava.com/mcp and Gemini with regional and account restrictions. Within a supported assistant an owner can approve the Strava connector, check a known activity against Strava and disconnect in Strava Settings → AI Assistants or revoke its application access. Approval there gives Aurora no access.

| Question | Evidence and remaining requirement |
|---|---|
| Data | First-party examples cover history, training load, fitness, volume, pace and cross-sport trends. No confirmed independent tool names, pagination, equipment, best efforts, split or heart-rate fields. Do not promise those fields. |
| Headless Ubuntu | [Developer documentation](https://developers.strava.com/) describes V3 REST OAuth. No verified independent MCP registration, redirect requirements, token audience, renewal, revocation protocol or headless approval sequence found. A published endpoint alone is insufficient. |
| Operation | Obtain explicit details for tool discovery, scopes, rate limits, interactive versus scheduled reads, retention, AI processing, derived summaries, private display and disconnection deletion. No background reads, provider display or account connection in 0.9.1. |

**Next step** Request Strava’s personal MCP client onboarding contract and confirm whether Ubuntu plus a browser on a second device is supported. Only then test isolated credentials, account matching, read-only allowlists, bounded responses and revocation. Until then use manual records and `make fitness-demo`. The synthetic demonstration reconciles normalised copies only. It does not emulate an undocumented wire protocol.

## Watch, Health and Runna

[Runna’s Watch setup](https://support.runna.com/en/articles/18489776-how-to-use-your-apple-watch-with-runna) describes recording with Runna or Apple Workouts, Health permissions and onward syncing through Runna to Strava. Use one recording and forwarding path. Check the completed run in each app. A completed activity does not expose the Runna plan, future intervals or coaching instructions. Those need a supported Runna integration or owner input.

[HealthKit authorisation](https://developer.apple.com/documentation/healthkit/authorizing-access-to-health-data) is on-device and type-specific. Ubuntu cannot directly query the store. A future iPhone companion could request workouts and separately authorised distance samples, derive pace from compatible elapsed or moving time, and consider heart rate or sleep only with separate consent and actual availability. Do not infer recovery from missing samples. [Health export](https://support.apple.com/en-gb/guide/iphone/iph5ede58c3d/ios) can contain extensive XML history. Keep that archive private. A user-run Shortcut could be evaluated on device for available sample filters and explicit review of a minimal duration summary. Workout coverage, automatic triggers and secure delivery remain unverified.

Keep future health records separate from general chat and omit GPS, routes and biometrics by default. Require owner consent and applicable provider rights before external analysis. app/fitness.py defines a local completed-workout contract. Use stable owner/source identifiers and an explicit link table before merging sources. Replays with identical canonical identity count once. Conflicting copies are rejected. Similar times, sport and duration are only candidates for owner confirmation. Never combine independent feeds on similarity alone.

## 0.9.1 recommendation · 26 December 2026

**Stephen, keep a single Watch recording path and log a brief summary in Telegram for now.** A small on-device experiment with a workout you recorded yourself is the next useful check. Keep it on the phone. Do not duplicate an entry already logged. If Shortcuts cannot show both the source and a stable identifier, prefer a small HealthKit reader for reliable future automation. Neither path is connected here.

### What a phone could supply

[Apple Watch workouts](https://support.apple.com/en-lamr/guide/watch/apd95450de2a/watchos) can be recorded without Ubuntu access. Check which app actually wrote the sample. [Runna’s Watch troubleshooting](https://support.runna.com/en/articles/18489816-troubleshooting-guide-for-the-apple-watch) is relevant when there are multiple recording or sync paths. Distinguish completed sessions from planned training.

| Field | Authorised HealthKit app on iPhone | Shortcut |
|---|---|---|
| Sport, start, end, duration | [HKWorkout](https://developer.apple.com/documentation/healthkit/hkworkout) exposes workoutActivityType, sample dates and duration. Pauses can make duration differ from wall time. | Verify the workout type and each time field on the actual phone |
| Distance and pace | Check compatible distance quantities and [workout statistics](https://developer.apple.com/documentation/healthkit/hkworkout/statistics(for:)). Optional, with explicit units. Only derive pace with a known distance and matching duration basis. | Unverified for workouts. Never estimate from time alone |
| Source and identity | [sourceRevision](https://developer.apple.com/documentation/healthkit/hkobject/sourcerevision) identifies the writer and [UUID](https://developer.apple.com/documentation/healthkit/hkobject/uuid) identifies an object. A replacement or imported copy may have a new UUID. | No stable workout identifier or source contract verified |
| Heart rate, sleep, routes | Separate protected data and permissions. Exclude from the first design. | Do not request |

Apple describes [Find and Filter actions](https://support.apple.com/guide/shortcuts/intro-to-find-and-filter-actions-apd3c845e881/ios) and [Get Contents of URL](https://support.apple.com/en-tm/guide/shortcuts/apd58d46713f/ios) with JSON requests. This establishes a possible transport. It does not establish a workout sample schema, secure credential storage or reliable locked-phone automation. Try Find Health Samples and an on-device preview, with an explicit owner check of fields, source, timezone and pauses. Stop if the workout is unavailable or provenance uncertain. A manual alternative is an owner-reviewed transcription of the minimal fields from a Health export. Aurora has no archive parser. Never upload the full export.

### Future design only

Prefer an owner correction over any feed, then a single authorised original Watch or Runna-written Health workout over forwarded copies. Preserve explicit links to manual logs. Keep identity scoped to owner, source and object ID. Idempotently replace a correction to the same identity with version history. Handle deleted or replaced objects with tombstones and explicit relinking. Times, sport and duration suggest possible duplicates for review only. Quarantine conflicts and ambiguous imports. Do not bring Strava-origin records or derivatives through Health, exports or Shortcuts to evade provider limits.

Any future receiver needs a separate private HTTPS service and a per-device revocable credential with workout-submit scope only. Require an authenticated timestamp, nonce, expiry, replay store and idempotency key, strict field and unit checks, a small payload limit and throttling. Reject extra fields. Use protected device storage, short retention and content-free logs. Provide a kill switch and owner review before linking. If Shortcuts cannot satisfy this, use a companion. No public endpoint, Ledger writes, external analysis, raw location or biometric storage is authorised by this design.

## 0.10.0 decision · 26 December 2026

Rechecked public primary sources, without device or account tests. Start with the [offline workout-only interchange](WORKOUT_IMPORT.md). For future automation prefer a purpose-limited iPhone exporter with HealthKit read consent for workouts. Ubuntu cannot directly query the phone’s HealthKit store. [HealthKit permissions](https://developer.apple.com/documentation/healthkit/authorizing-access-to-health-data) are granular. [Workout duration](https://developer.apple.com/documentation/healthkit/hkworkout/duration) may differ from elapsed time. [Apple Health export](https://support.apple.com/en-asia/guide/iphone/iph5ede58c3d/27/ios/27) covers all data in XML and is unsuitable as the routine transfer. [Shortcuts](https://support.apple.com/en-il/guide/shortcuts/apd932ff833f/ios) documents Apple Watch Workout → End. This does not verify access to the completed sample, ID, distance, unlocked execution, authorisation storage or reliable retry. No tested Shortcut recipe is available.

[Runna duplicate handling](https://support.runna.com/en/articles/9776737-handling-duplicate-activities) supports checking for duplicate recordings. [Strava’s MCP FAQ](https://support.strava.com/en-us/articles/15401526-strava-api-and-mcp-faq) and [personal export help](https://support.strava.com/en-us/articles/15401919-how-do-i-export-my-strava-data) distinguish access to a download from application rights. Recheck the linked subscription, supported MCP clients, actual permitted tools, retention and combination rights before considering a connector. Never import Strava-derived records through a different source. No account, access token or entitlement has been verified.
