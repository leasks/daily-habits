# An offline week with Aurora 0.11.1

Run `make chief-of-staff-week-demo` with disposable PostgreSQL. This is the output of the worker test with mocked HTTP responses. The clock is synthetic. The owner, calendar and actions are fixtures. Provider behaviour and Telegram delivery remain untested.

The first meeting consults Engineering, Family and Fitness independently. The mock contributions recommend deferring the build, reserving a family afternoon and trying a short strength session. Only the Chair returns proposals. The fitness question is separate. Sunday’s second meeting receives the earlier decision states. Between Wednesday and Thursday the test opens a new connection. The first Friday planning call times out. The next request exercises the same route successfully.

## Conversation

**1. Sunday · /board**

~~~text
Weekly board meeting · 2027-01-03
Chair · Make room for family before optional development. Leave the build until the workload is clearer.
1. Arrange a family outing · proposed · Keep shared time flexible. · review 2027-01-09
2. Review the weekly report workflow · proposed · Avoid building too early. · review 2027-01-09
How should strength work complement running?
~~~

**2. Sunday · Improve upper body strength**

~~~text
Fitness Coach · save this goal · Improve upper body strength?
~~~

**3. Sunday · Yes**

~~~text
Saved locally. Check /goals.
~~~

**4. Sunday · /goals**

~~~text
1 · goal · Improve upper body strength · fitness review 10 Jan
~~~

**5. Sunday · For next week i want to make sure i do activities that are fun for my children as my wife is away. Mark that as a commitment to monitor**

~~~text
Commitment saved · activities that are fun for family · 04 Jan–10 Jan. Family and Home PA review 10 Jan. Check /commitments. What would make that time together fun?
~~~

**6. Sunday · /board resume**

~~~text
Weekly board meeting · 2027-01-03
Chair · Make room for family before optional development. Leave the build until the workload is clearer.
Family · activities that are fun for family · review 10 Jan
1. Arrange a family outing · proposed · Keep shared time flexible. · review 2027-01-09
2. Review the weekly report workflow · proposed · Avoid building too early. · review 2027-01-09
AI was consulted at opening. Showing saved local decisions.
~~~

**7. Sunday · Change the first to Spend an afternoon together**

~~~text
Revised proposal · Spend an afternoon together
1. Spend an afternoon together · proposed
2. Review the weekly report workflow · proposed · Avoid building too early. · review 2027-01-09
~~~

**8. Sunday · Agree the whole plan**

~~~text
Agreed · Spend an afternoon together / Review the weekly report workflow
1. Spend an afternoon together · accepted · review 2027-01-10 (no progress evidence yet)
2. Review the weekly report workflow · accepted · Avoid building too early. · review 2027-01-09 (no progress evidence yet)
~~~

**9. Monday · Plan today**

~~~text
Make room for family before optional development.
Check which call can move · Keep shared time flexible.
Leave the build until the workload is clearer.
Mon 04 Jan · calendar coverage unknown
Diary · Mon 10:00–11:00 · Private meeting 0
Diary · Mon 10:00–11:00 · Private meeting 1
Clash · Private meeting 0 / Private meeting 1
Commitment · activities that are fun for family · by Sun 10 Jan
Agreed priority · Spend an afternoon together
Agreed priority · Review the weekly report workflow
Mon · protect work hours
Goal · Improve upper body strength
~~~

**10. Tuesday · Ask the fitness coach for some exercises I can do for arms and chest body strength which would only use dumbbells and resistance bands or own body weight**

~~~text
Warm up for 3 minutes.
1. Try 2 sets of 8 dumbbell presses.
2. Alternate with 8 band rows.
~~~

**11. Tuesday · Shorter please**

~~~text
Try 1 set of 8 floor presses and 8 band curls after warming up.
~~~

**12. Wednesday · Spent 45 minutes playing family games**

~~~text
Logged #4 · Family and relationships · 45 minutes · family · duration
~~~

*Worker reconnect with the same database.*

**13. Thursday · /board**

~~~text
Weekly board meeting · 2027-01-03
Chair · Make room for family before optional development. Leave the build until the workload is clearer.
Family · activities that are fun for family · review 10 Jan
1. Spend an afternoon together · accepted · review 2027-01-10 (no progress evidence yet)
2. Review the weekly report workflow · accepted · Avoid building too early. · review 2027-01-09 (no progress evidence yet)
Review reminders · use Remind to opt in or Cancel to stop. No automatic commitments.
AI was consulted at opening. Showing saved local decisions.
~~~

**14. Thursday · Defer the second**

~~~text
Deferred · Review the weekly report workflow
1. Spend an afternoon together · accepted · review 2027-01-10 (no progress evidence yet)
2. Review the weekly report workflow · deferred · Avoid building too early. · review 2027-01-09
~~~

**15. Friday · Review progress**

~~~text
AI synthesis unavailable. Fri 08 Jan · calendar coverage unknown
No visible appointments. Availability is unconfirmed.
Commitment · activities that are fun for family · by Sun 10 Jan
Agreed priority · Spend an afternoon together
Fri · protect work hours
Goal · Improve upper body strength
~~~

**16. Friday · How am I progressing?**

~~~text
Compare the family activity with the intended outcome. Strength progress is uncertain.
Check whether family games met the objective · Keep shared time flexible.
Fri 08 Jan · calendar coverage unknown
No visible appointments. Availability is unconfirmed.
Commitment · activities that are fun for family · by Sun 10 Jan
Agreed priority · Spend an afternoon together
Fri · protect work hours
Goal · Improve upper body strength
~~~

**17. Saturday · What could I simplify?**

~~~text
Try a reusable report template. Measure preparation time before commissioning software.
~~~

**18. Sunday · /board**

~~~text
Weekly board meeting · 2027-01-10
Chair · Review the family outing before carrying it forward. Leave implementation open.
Family · activities that are fun for family · review 10 Jan
1. Review the deferred report before starting new work · proposed · Check for avoidable admin. · review 2027-01-16
Previous decisions · owner reports
1. Spend an afternoon together · accepted · review 2027-01-10 (no progress evidence yet)
2. Review the weekly report workflow · deferred · Avoid building too early. · review 2027-01-09
~~~

## Routing and verified state

Empty receipt lists indicate turns without an operation receipt. They can still write observations, meeting drafts, usage and conversation state. The test asserts the confirmed goal via /goals, the family commitment through the agenda and the open commitment table, the Monday clash without private diary titles in the provider request, one eligible family observation in Friday’s evidence, the deferred second action in prior meeting history and an empty engineering queue. It never claims the games completed the promise or that the fitness goal was achieved.

| Turn | Metered mock roles | Operation receipts |
|---|---|---|
| 1 | ['adviser', 'adviser', 'adviser', 'chair'] | [] |
| 2 | ['semantic'] | [{'key': '2:chief:0', 'kind': 'answer', 'record': '2027-01-03', 'outcome': 'pending', 'request': '2'}] |
| 3 | [] | [{'kind': 'goal', 'record': 1, 'outcome': 'completed'}] |
| 4 | [] | [] |
| 5 | ['semantic'] | [{'key': '5:chief:0', 'kind': 'commitment', 'record': 1, 'outcome': 'completed', 'request': '5'}] |
| 6 | [] | [] |
| 7 | ['semantic'] | [{'key': '7:chief:0', 'kind': 'amend_board', 'record': '2027-01-03', 'outcome': 'completed', 'request': '7'}] |
| 8 | ['semantic'] | [{'key': '8:chief:0', 'kind': 'agree_board', 'record': '2027-01-03', 'outcome': 'completed', 'request': '8'}] |
| 9 | ['semantic', 'planning'] | [] |
| 10 | ['semantic', 'adviser'] | [] |
| 11 | ['semantic', 'adviser'] | [] |
| 12 | ['semantic'] | [] |
| 13 | [] | [] |
| 14 | ['semantic'] | [{'key': '14:chief:0', 'kind': 'defer_board', 'record': '2027-01-03', 'outcome': 'completed', 'request': '14'}] |
| 15 | ['semantic', 'planning'] | [] |
| 16 | ['semantic', 'planning'] | [] |
| 17 | ['semantic', 'adviser'] | [] |
| 18 | ['adviser', 'adviser', 'adviser', 'chair'] | [] |
