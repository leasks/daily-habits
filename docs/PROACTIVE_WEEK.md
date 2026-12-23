# A week with Aurora

Run `make proactive-demo` or `make simulate-week` with a development venv. Both use a fresh synthetic database. This demonstration samples the scheduler at the times shown. Idle means no additional alert. The example deliberately enables balanced mode with three slots to illustrate grouping and suppression. Production defaults to briefings only.

```text
OFFLINE · synthetic week, 8–14 June 2026 · simulated Telegram acknowledgements · no model or email traffic

Mon 06:20 · Stephen · /priorities Finish the Aurora review
This week’s priority · Finish the Aurora review

Mon 06:25 · Stephen · I want to protect Saturday mornings for family.
I’ll keep this time protected in my suggestions · Saturday mornings for family

Monday 06:45 · local check · idle
Good morning, Stephen · Monday 08 June
Scheduled · attendance unknown
18:00 · Family dinner
18:30 · Football fixture
Suggested outcomes · Mon 08 Jun
1. Finish the Aurora review
Possible window 08:00–09:00 · check availability.
Protect · Saturday mornings for family
Needs attention
A1 · Clash · Mon 18:30 · Family dinner / Football fixture → Check both arrangements

Mon 06:50 · Stephen · Accept plan
Accepted outcomes · Mon 08 Jun
1. Finish the Aurora review
Scheduled · 18:00 Family dinner
Scheduled · 18:30 Football fixture
Possible window 08:00–09:00 · check availability.
Employer calendar unknown. Suggestions stay in Aurora.

Mon 07:00 · Stephen · /attention
A2 · Scheduled · Mon 18:00 · Family dinner → Check arrangements
A1 · Clash · Mon 18:30 · Family dinner / Football fixture → Check both arrangements
A3 · Scheduled · Mon 18:30 · Football fixture → Check arrangements
Actions apply to A2. Choose another with /attention A…

Synthetic calendar update · football cancelled

Mon 07:05 · Stephen · /attention
A2 · Scheduled · Mon 18:00 · Family dinner → Check arrangements
Actions apply to A2. Choose another with /attention A…
Resolved 2

Mon 11:00 · Stephen · I promised to call today by 12:00
Open promise · I promised to call today by 12:00.

Mon 11:01 · Stephen · I will collect tickets today by 12:15
Open promise · I will collect tickets today by 12:15.

Monday 11:15 · local check · queued
Coming up
A4 · Due 08 Jun 12:00 · #3 I promised to call today by 12:00 → Complete or reschedule
A5 · Due 08 Jun 12:15 · #4 I will collect tickets today by 12:15 → Complete or reschedule

Mon 11:30 · Stephen · /commitments
#3 I promised to call today by 12:00 · Mon 08 Jun 12:00
#4 I will collect tickets today by 12:15 · Mon 08 Jun 12:15

Mon 11:45 · Stephen · /done 3
Updated #3. /undo to reverse.

Mon 11:45 · Stephen · /done 4
Updated #4. /undo to reverse.

Mon 15:00 · Stephen · I promised to return the book today by 16:00
Open promise · I promised to return the book today by 16:00.

Monday 15:15 · local check · cap

Mon 15:20 · Stephen · Show my commitments
#5 I promised to return the book today by 16:00 · Mon 08 Jun 16:00

Mon 15:25 · Stephen · That's done.
Updated #5. /undo to reverse.

Mon 17:00 · Stephen · /workday 4 hours of meetings, 45 minutes frustrating reporting, 2 hours strategic planning
Workday · 2026-06-08 · 6h 45m
#6 Meeting · 4h
#7 Reporting · 45m
#8 Strategic leadership · 2h
Friction · Reporting

Mon 20:00 · Stephen · Plan my day.
Accepted outcomes · Mon 08 Jun
1. Finish the Aurora review
Scheduled · 18:00 Family dinner
Possible window 20:00–21:00 · check availability.
Employer calendar unknown. Suggestions stay in Aurora.

Mon 20:01 · Stephen · I don't have the energy for that tonight.
Accepted outcomes · Mon 08 Jun
1. Finish the Aurora review
Low energy · leave room for rest tonight.
Scheduled · 18:00 Family dinner
Employer calendar unknown. Suggestions stay in Aurora.

Mon 20:02 · Stephen · Move that to tomorrow.
Accepted outcomes · Mon 08 Jun
1. Finish the Aurora review · deferred
Low energy · leave room for rest tonight.
Scheduled · 18:00 Family dinner
Employer calendar unknown. Suggestions stay in Aurora.

Monday 20:30 · local check · idle
Evening · Mon 08 Jun
Scheduled, attendance unknown
18:00 #1 Family dinner
Did you attend #1? /confirm 1
Keep in view · Saturday mornings for family / Finish the Aurora review
Workday recorded · /workday for the detail.
Accepted plan · open means unconfirmed
Finish the Aurora review · deferred
Suggested outcomes · Tue 09 Jun
1. Finish the Aurora review

Tue 09:00 · Stephen · I promised to check the family request tomorrow
Open promise · I promised to check the family request tomorrow.

Tue 09:01 · Stephen · I'm waiting for someone else.
Updated commitment #9. /undo to reverse.

Tue 09:02 · Stephen · Who am I waiting for?
Waiting · #9 I promised to check the family request tomorrow · Wed 10 Jun

Tuesday 17:30 · local check · idle
You mentioned reporting friction. Did it recur today?
Send a short voice note or text about time, achievements, friction or delegation. Keep it high-level. Omit names, clients, confidential projects, figures and incident details.

Tue 17:35 · Stephen · /workday 45 minutes frustrating reporting and 2 hours meetings
Workday · 2026-06-09 · 2h 45m
#10 Reporting · 45m
#11 Meeting · 2h
Friction · Reporting

Wed 10:00 · Stephen · I've decided to delegate reporting because collection takes too long.
Record this decision privately? I've decided to delegate reporting because collection takes too long

Wed 10:01 · Stephen · Yes
Decision D1 recorded. Say “Remind me to revisit this in a month”.

Wed 10:02 · Stephen · /decisions D1 review 12/06/2026
D1 · day 10 Jun 2026 · decision I've decided to delegate reporting · reason collection takes too long · review on 12 Jun 2026 · status active

Wed 17:00 · Stephen · /workday 45 minutes frustrating reporting
Workday · 2026-06-10 · 45m
#12 Reporting · 45m
Friction · Reporting

Wed 18:00 · Stephen · /insights
reporting · 3 recorded days (#12, #10, #7). Perhaps preparation can be shared. Trial a handover and measure review effort.
Goal #1 · No clear word match. Check the next milestone before taking on more. Missing logs cannot establish progress.
Partial evidence · /insights helpful ID or /insights dismiss ID for a repeated topic.

Thu 09:00 · Stephen · /experiments start Share reporting | Repeated effort | Three reports | Less prep
Started trial #1. Review in a week. No saving assumed.

Thu 17:00 · Stephen · /workday 25 minutes reporting
Workday · 2026-06-11 · 25m
#13 Reporting · 25m

Friday 06:45 · local check · idle
Good morning, Stephen · Friday 12 June
Suggested outcomes · Fri 12 Jun
1. Finish the Aurora review
Possible window 08:00–09:00 · check availability.
Protect · Saturday mornings for family
Needs attention
A7 · Waiting for someone 10 Jun · #9 I promised to check the family request tomorrow → Check progress
A9 · Review due · I've decided to delegate reporting → Compare the outcome with your intention

Fri 17:00 · Stephen · /workday 25 minutes reporting
Workday · 2026-06-12 · 25m
#14 Reporting · 25m

Fri 17:05 · Stephen · /experiments measure 1 7,10,12,13,14 10 5
reporting · 3 baseline observations averaging 45 min → 2 after averaging 25 min. Estimated gross 40 min. Setup 10 min · maintenance 5 min. Estimated net 25 min over recorded runs. Only if scope, effort and actual time returned are comparable and correct, send /experiments verify 1.

Saturday 09:00 · local check · idle

Sat 09:01 · Stephen · Find me an hour to work on Aurora.
Sat 13 Jun · Possible window 12:00–13:00 · check availability. Employer calendar unknown.

Sat 12:00 · Stephen · Spent the morning with family. Best part of the day.
Logged family time. I’ve noted you enjoyed it. Approximate window · morning

Sunday 18:00 · local check · idle
Seven days to 2026-06-14 · 1 confirmed records
AUTOMATE · reporting (IDENTIFIED)
Records [7, 10, 12, 13, 14] · 5 in history · reported unknown · friction signals 3
Predictability unknown · confidence low. Check privacy and dependencies first.
Prototype one reusable collection form and reminder. Compare with one manual run.
Saving unknown.
Effort, cognitive burden and payback unknown. No verified savings.
/accept reporting · /dismiss or /defer with same topic
Protect · morning with family best part of day
Professional · 5 workday(s) reported · 11h 05m
Purpose · Other 6h, Reporting 3h 05m, Strategic leadership 2h
Meetings within total · 6h
Partial evidence only. Keep separate from other logs.
Friction · Reporting ×3
Needs attention
A10 · Repeated friction or delegation notes · reporting → Consider a measured handover

End · no external action or paid requests.
```
