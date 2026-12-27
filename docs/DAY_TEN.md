# Personal intelligence in Aurora 0.10.0

For 0.10.1 use [AI First](AI_FIRST.md). Natural input in that mode now incurs interpretation, including simple observations and questions. Profile suggestions require confirmation. Earlier behaviour below describes Day 10.

Start with [Stephen’s upgrade guide](../DAY_TEN_HANDOVER.md). No new service or database migration is needed. New adviser permissions default to aggregate context. The following examples use fictional data.

## Operating profile

Use /profile review, /profile goals, /profile preferences, /profile priorities and /profile boundaries. The regular profile shows up to 30 active records. /memory includes paused and expired records. “I want to learn Spanish”, “I prefer exercising in daylight”, “I want to protect Saturday afternoons” and “My priority this week is finishing a chapter” are direct instructions to save, not suggestions extracted by a model. Weekly priorities expire on Sunday. /ambitions and /values also accept explicit entries. /onboard asks one question at a time, skips known categories and confirms each draft. Use /onboard skip, /onboard pause, /onboard resume or /onboard status. Avoid names, children’s details, confidential work and medical information.

Use actual IDs in place of 17. /remember 17 New wording replaces a fact, /profile until 17 2027-01-31 sets an inclusive local expiry and /forget 17 requests confirmation before deletion. Edits clear sharing. Different statements coexist. Review conflicts explicitly, as the bot cannot reliably resolve them. A hypothesis in /insights is never promoted automatically. /fitness goal is a separate confirmed adviser preference, always local.

**Scope matters.** /share 17 authorises existing general AI use, including the eligible strategy count. It does not authorise wording in specialist requests. /profile allow 17 fitness selects one domain for wording, replacing the previous specialist grant. Choices are fitness, learning, family or strategy. This grant covers both on-demand advice and meetings when their respective context switches permit it. It does not enable general chat. /private 17 revokes both. Check /profile and /ai. Use plain general wording. Screening cannot guarantee detection of identifying details. Only confirmed, current, short entries of allowed kinds qualify. Never paste secrets or forwarded instructions.

## Advice and decisions

Direct factual queries remain local. Try “How is my running going?”, “What should I stop doing?” or “What would you do in my position?” for an opinion. /profile depth concise, balanced or detailed limits displayed AI perspectives to one, three or five. The default is balanced. This controls display, not the spending limit. /ask remains a different general reasoning route with its own privacy rules.

Follow “Why?”, “Tell me more”, “Challenge that”, “What else could I do?”, “That wouldn’t work for me” or “What would happen if I did nothing?” with a specific adviser question if the reference is unclear. A direct reply to an older Telegram message can select that subject for up to 12 hours. Otherwise the latest turn lasts two hours. Reopen /board for a fresh set of buttons. Use “What about the second one?” then “Challenge that” for a saved meeting. Numbers refer to stable local priority numbers. Preview is unsaved. A new experiment or reminder needs an explicit control. Arbitrary pronouns, disagreement and multi-topic corrections cannot always be resolved.

A confirmed report can be followed by “What could I actually delegate here?” The local comparison covers eligible manual reporting in seven days. It uses conservative time, distinguishes an illustrative quarter from recovered time, and respects recorded vetoes. Keep professional details out of manual logs. /work is the separate Workday review. /assess looks at the leading eligible personal pattern. Test elimination and batching before building. Compare setup, maintenance, review and recurring work through /experiments. Starting, completing or accepting an intention never verifies savings.

## Insights and feedback

/insights and /insights month can show a single additional 28-day association. The denominator is days with a confirmed manual log. Each group needs five days, at least four logged exercise days overall and an absolute rate gap of 30 percentage points. A late plan starts at or after 18:00 local time. Calendar plans do not establish attendance. Uneven logging, backfills, leave and unrelated circumstances can affect the result. No proactive insight job exists. /insights dismiss diary hides this comparison until /insights reset diary. Use /insights helpful 42, /insights dismiss 42, /insights investigate 42 or /insights reset 42 with a current activity ID. Inspect adjustments with /insights feedback. Board ranking feedback is separate. No model is trained.

## Synthetic walkthrough

Run make insights-demo for a diary comparison, an illustrative saving, a numbered follow-up and a five-week history based on the Ledger fixture. It includes exact, estimated and untimed work, running, football and spectatorship, enjoyable development, a learning goal, holiday, dismissed case, verified trials and calendar clashes. The verified dividend includes negative results. make profile-demo covers profile changes and mocked provider replies. make fitness-demo exercises participation and calendar comparisons. make fitness-import-demo exercises private file changes. make board-demo (also agents-demo) covers revisions and approvals. make ai-routing-demo and make intelligence-demo exercise provider boundaries. All use synthetic evidence.

Extract from the five-week local transcript, with surrounding detail omitted:

~~~text
Stephen   /board
Aurora    Chair · Check the diary first. Review the approaching deadline. Protect time for exercise around those plans.
          Engineering Manager · 3 open opportunities · 0 active assignments. Verified Time Dividend · 75 min net.
          Family and Home PA · 4 upcoming plans · first Sat 27 Jun · 2 possible clashes.
          Fitness Coach · Rolling 7 days · 5 sessions on 4 days, 120 min · 1 untimed. Previous 7 · 3 sessions, 90 min.
          1. Review the approaching deadline. · proposed · due within two days
          2. Choose one goal to protect. · proposed · confirmed objective
          3. Test a simpler process before building. · proposed · open improvement case
          Challenge · How much learning time would you keep even if it recovered no time elsewhere?
Stephen   Challenge the first one
Aurora    Priority 1 · Review the approaching deadline. · due within two days
          Challenge · What would you give up to make room for this? Compare that cost with the alternative. Review the week’s plans together.
~~~

The previous accepted arrangement remains in /board review. A separate missing-evidence fixture asks where workouts were recorded. A scripted provider returns “Try anchoring a short run to an existing routine.” This verifies acceptance and routing only. It cannot demonstrate production model quality.
