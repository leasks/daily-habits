# Aurora 0.12.1 · simulated conversation

Synthetic PostgreSQL and mocked HTTP. No live services.

**Stephen** · I listened to an audiobook book called What If Reform Wins for 25 minutes.

**Aurora** · Logged #1 · Learning and creativity · 25 minutes · learning · duration

**Stephen** · How much learning have I done this week?

**Aurora** · Learning · 28 Dec–28 Dec · 25 minutes of recorded participation.
0m on the clock, 0m additional approximate coverage, 25m unplaced.
Participation can overlap. Never add it to elapsed time.

**Stephen** · Was today productive and is there anything I could have spent less or more time on?

**Aurora** · I’d protect the learning time. The coverage is too thin to judge the whole day. Try comparing tomorrow’s main outcome with the time available.

**Stephen** · Ask my fitness coach for a training program I can start this week that works towards my upper body strength fitness goal.

**Aurora** · What equipment, if any, do you have at home?

**Stephen** · Dumbbells and resistance bands.

**Aurora** · Warm up for 3 minutes. Try 2 sets of 8 dumbbell floor presses and band rows. Rest 60 seconds between sets.

**Stephen** · Remember that for next time.

**Aurora** · Save a local preference with “Dumbbells and resistance bands.”? Reply yes or no.

**Stephen** · Yes

**Aurora** · Confirmed local preference #1. /profile review

**Stephen** · Make Family time a commitment this week

**Aurora** · Commitment saved · Family time · 28 Dec–03 Jan. Family and Home PA review 03 Jan. Check /commitments. What would make that time together fun?

**Stephen** · It will be fun if both of the kids are enjoying themselves and we can combine things outdoors with something sporty

**Aurora** · Would you like me to attach your last message exactly as written to this family commitment privately? Reply yes to save, no to discard or send replacement wording.

**Stephen** · Yes

**Aurora** · Saved privately with that family commitment. Say “change the note” or “remove the note”. /familyforget 2 also removes it.

**Stephen** · What have I promised?

**Aurora** · family review 03 Jan · #2 Family time · Sun 03 Jan · Private note · It will be fun if both of the kids are enjoying themselves and we can combine things outdoors with something sporty

**Stephen** · Ask my Engineering Manager to review the reliability of Aurora's AI interactions. We seem to be experiencing a lot of validation failures. What would you recommend changing to improve reliability whilst retaining appropriate safeguards?

**Aurora** · Test the reference checks first. Separate original requests from repairs and trial a 95% first-pass target before changing models.

Aurora 0.12.1 · 48 hours ending 2026-12-28 17:54 UTC
19 model attempts (including 0 unresolved). These counts cannot establish user interaction success.
19 responses · 14 validated · 5 invalid · 0 timeouts · 0 provider errors · 0 other failures.
18 initial · 0 repairs · 1 unlabelled.
Repairs · 0 validated · 0 failed.
Estimated USD 0.0026 · 6 attempts without estimates.
Validated / responses · adviser 4/9 (44.4%), semantic 10/10 (100.0%)
Leading failure reasons · invalid evidence 5

**Stephen** · Which release is this?

**Aurora** · Aurora 0.12.1

## Technical appendix

Time evidence uses screened manual aggregates. Engineering sees grouped usage only. Activity IDs and operations below come from committed turns.

Turn | Route | Intent | Tool | Roles | Receipts or subjects | Mock requests
---|---|---|---|---|---|---
1 | semantic | log | — | [] | [1] | 1
2 | semantic | statistics | domain_time | [] | [] | 1
3 | adviser | consult | productivity | ['strategy'] | [] | 2
4 | adviser | consult | — | ['fitness'] | [] | 2
5 | adviser | consult | — | ['fitness'] | [] | 2
6 | semantic | profile | — | [] | [] | 1
7 | local | local | — | [] | [] | 0
8 | semantic | act | — | [] | [{'key': '8:chief:0', 'kind': 'commitment', 'record': 2, 'outcome': 'completed', 'request': '8'}] | 2
9 | local | local | — | [] | [] | 0
10 | local | local | — | [] | [] | 0
11 | semantic | read | commitments | [] | [] | 1
12 | adviser | consult | diagnostics | ['engineering'] | [] | 3
13 | semantic | read | version | [] | [] | 1

## Reliability check with a deliberately wrong classifier

Run `make conversational-chief-demo` for the transcript above and `make reliability-demo` for the following independent run. Both go through the worker with synthetic PostgreSQL, mocked provider responses and simulated Telegram. The reporting window closes before the adviser and repair requests for that turn. The target below is a recommendation. No live success rate was measured.

The first classifier proposed a commitment. The independent check returned consult. The first adviser answer invented a failure rate and the repair replaced it. The remaining turns exercise two linked activities, a goal check and a domain query.

~~~text
Stephen · Ask my Engineering Manager to review the reliability of Aurora's AI interactions. We seem to be experiencing a lot of validation failures. What would you recommend changing to improve reliability whilst retaining appropriate safeguards?
Aurora ·
Test the validator against a small synthetic sample. Try a 95% first-pass target.
PostgreSQL · [] · open commitments 0

Stephen · I've just finished a 40-minute run. I also listened to 25 minutes of my audiobook whilst running. Log both, tell me how I'm progressing against my fitness goal and ask the Fitness Coach whether I should do strength training tomorrow.
Aurora · Logged #1 · Health and energy · 40 minutes · run · fitness · relative
#2 · Learning and creativity · 25 minutes · learning · included · duration
Fitness goal · Build fitness. Last 14 days · 0 confirmed and 0 partial links. The new activity may contribute. Progress needs your confirmation in /progress.
Try 2 sets of 8 wall press-ups tomorrow if rested.
PostgreSQL · [{'minutes': 40, 'relation': None}, {'minutes': 25, 'relation': 'inside'}] · open commitments 0

Stephen · How much learning in the last seven days?
Aurora · Learning · 22 Dec–28 Dec · 25 minutes of recorded participation.
0m on the clock, 0m additional approximate coverage, 25m unplaced.
25m in included or overlapping activities.
Participation can overlap. Never add it to elapsed time.
PostgreSQL · [{'minutes': 40, 'relation': None}, {'minutes': 25, 'relation': 'inside'}] · open commitments 0
~~~
