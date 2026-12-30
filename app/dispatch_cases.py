"""Synthetic utterances only. Section headers specify group, operations and evidence."""

CORPUS = """
# owner-regressions capture_idea P1
Capture an idea for Aurora to improve voice recognition.
Add an idea for project Aurora to improve voice recognition.
Add voice recognition improvements to the Aurora backlog.
Stick improved voice recognition on the Aurora ideas list.
I've had an idea for improving Aurora's voice recognition. Save that for later.
Make a note against Aurora that we should improve voice recognition.
# owner-regressions capture_idea P1 offer
Add this to Aurora.
Add it to Aurora instead.
# owner-regressions log_activity 20
Been preparing the dinner for 20 minutes
Been preparing dinner for 20 minutes.
Spent 20 minutes preparing dinner.
Just finished preparing dinner, took twenty minutes.
# owner-regressions start_timer 20
Been preparing dinner for twenty minutes, keep timing.
# owner-regressions start_timer
Start timing dinner preparation.
# owner-regressions achieve_goal
I've started doing my strength exercises so that goal is achieved.
# owner-regressions outstanding
Is there anything outstanding I need to do today?
What's outstanding today?
# owner-regressions assess_idea engineering idea
Ask the engineer to assess that idea.
Can you get Engineering to take a look at this?
What does the Engineering Manager think about the Aurora voice recognition proposal?
# owner-regressions consult fitness
Have the fitness coach design a programme for my strength goal.
# owner-regressions assess_idea strategy idea
Ask Strategy whether this is worth automating.
# activities log_activity 30
Half an hour gone on the school run.
I put in another thirty minutes on the garden.
Log 0.5 hours reading.
Just back from a thirty-minute walk.
Roughly half an hour making tea.
I’ve been painting the shed for 30 minutes now.
Reading took half an hour, give or take.
# activities log_activity 90
An hour and a half sorting photos.
Another 1.5 hours working on Aurora.
Log ninety minutes of coaching yesterday.
About an hour and thirty minutes spent shopping.
# activities log_activity 25
Twenty-five more minutes on Aurora.
I read for twenty five minutes this morning.
Put down 25 minutes for filing.
Been on the bike twenty-five minutes so far.
# activities log_activity 15
A quarter of an hour on invoices.
Just finished a 15 minute run.
Fifteen minutes walking the dog, loved it.
Record fifteen minutes of protected reading time.
# activities log_activity 135
2.25 hours building shelves.
Spent two hours and fifteen minutes decorating yesterday.
# activities log_activity 10
Another ten minutes on Aurora, the same error again.
Ten minutes retyping data, very frustrating.
Logged off after ten minutes of admin.
Had to interrupt my holiday for 10 minutes of paperwork.
Ten minutes waiting for the train.
Record ten minutes of stretching, protect that time.
# activities start_timer
Time my run please.
Start a clock for reading.
Can you start tracking my gardening now?
Put the timer on while I prepare lunch.
Start timing my strength exercises.
# activities finish
Stop the clock.
I'm done, please end the timer.
Finish tracking now.
# activities finish_ago
I finished ten minutes ago, stop tracking as of then.
End the timer five minutes back.
# activities finish_after
Stop that at forty minutes total.
Finish the session with 25 minutes on the clock.
# activities timer
Am I timing anything?
What have I left running?
Check the clock for me, is it still going?
# activities correct - activity
Actually that took twenty minutes.
Make the last entry 1.5 hours.
That was thirty-five minutes, not fifty.
Change the category of that log to reading.
I got the time wrong, it was half an hour.
# goals goal
Set a goal to run a 5k.
Make learning Spanish my goal this year.
Save a fitness goal to do ten press-ups.
Create an objective to finish the garden.
Record a new goal of reading weekly.
# goals achieve_goal
Mark my strength goal complete.
Strength goal achieved, tick it off.
I've met my strength target.
Close out the strength goal as achieved.
That strength goal is done now.
I did it! The strength goal can be marked achieved.
# goals progress
Let's review progress on my goals.
How am I getting on with my objectives?
Ask me for a progress update.
# goals goals
Which of my goals need attention?
What goals have I got open?
Remind me what I'm aiming for.
Show my current objectives.
# goals achievements
Which goals have I achieved lately?
Show my completed goals.
# commitments commitment
Remind me to book the car in tomorrow.
Put buying paint on my task list.
Save a commitment to ring the plumber on Friday.
Add a task to pick up the tickets.
Make a note that I must post the letter tomorrow.
Record a promise to return the borrowed tools.
# commitments commitments
What have I promised to do?
Show the open tasks.
Which commitments haven't I finished?
# commitments waiting_commitments
Who am I waiting on?
What's blocked by someone else?
List commitments awaiting a reply.
# commitments overdue
Which tasks are late?
Have I missed any deadlines?
Show overdue promises.
# commitments complete - commitment
Tick the first promise off.
That task's done.
Mark the commitment you showed me complete.
# ideas create_project
Set up a project called Orchard.
Register Home Improvements as a new project.
Start a new project, Football Coaching.
Create a project for the kitchen renovation.
# ideas select_project P1
Open Aurora.
Show me everything outstanding for Aurora.
Pull up the Aurora project.
What’s holding Aurora up?
Let’s look at the Aurora development project.
# ideas capture_idea P1
Put a new idea on Aurora to simplify onboarding.
For Aurora, save my thought about faster search.
Add offline mode to our Aurora development backlog.
Can you file an idea under Aurora for a smaller menu?
Jot down a voice shortcut idea against Aurora.
Under project Aurora record an idea for better receipts.
Backlog this for Aurora please, quick timer buttons.
Keep an idea for Aurora about shorter briefings.
# ideas capture_idea P2
Save a warm-up drill idea for Football Coaching.
Football Coaching could use video feedback, put that on its ideas list.
Stick small sided games on the Football Coaching backlog.
# ideas capture_idea incubator
Keep this unassigned in the Incubator, a recipe scanner.
Save an unassigned idea for solar lighting.
Add an idea to the Incubator for tracking books.
Put bike hire into the Incubator for later.
# ideas idea_discussion
I wonder if a garden planner might be a useful idea.
Just thinking aloud about a recipe organiser.
I've got a possible idea for a language game.
# ideas extend_idea - idea
Add offline support to the idea we just opened.
Append a note about cost to that proposal.
Expand that idea to cover dictation as well.
# ideas correct_idea - idea
Correction to that idea, it should say two screens.
Fix that proposal to say weekly instead of daily.
# ideas link_idea P1 idea
Move that idea to Aurora.
Link this proposal to project Aurora.
Assign that Incubator idea to Aurora.
# ideas backlog
What ideas are in the backlog?
Show the latest ideas.
What's in the ideas list?
# ideas incubator
Show me ideas with no project.
What's still in the Incubator?
Which suggestions need a home?
# ideas portfolio
What's happening with my projects?
Give me a portfolio overview.
Which projects are active?
# advisers assess_idea engineering idea
Get me an engineering opinion on this proposal.
Would the engineer consider this idea feasible?
Have the Engineering Manager review that.
# advisers idea_brief engineering idea
Draft a development brief for this proposal.
Get Engineering to write a brief for that idea.
# advisers consult fitness
How should I train for my first race?
Ask Fitness to suggest a strength routine.
What does my coach recommend for recovery?
Can the fitness coach put together a beginner programme?
# advisers consult fitness fitness
Dumbbells and resistance bands.
Three days a week would work.
Just a mat and a pair of weights.
I prefer mornings before breakfast.
# advisers consult strategy
Ask Strategy to help with priorities.
What would the strategy adviser drop?
Get a second opinion from Strategy on my weekly goals.
# advisers consult engineering
Ask the Engineering Manager about reliability.
How would Engineering simplify the validation architecture?
Get the engineer's advice on better error messages.
# advisers consult learning
Ask my learning coach for a reading plan.
How should I learn Italian according to my development coach?
# planning plan
Help me plan tomorrow.
Put together a plan for next week.
What would a sensible plan for today look like?
Can we map out the weekend?
# planning agreed_plan
What did we agree for today?
Show tomorrow’s agreed plan.
Remind me what I signed up for today.
# planning outstanding
Have I forgotten anything?
What do I still need to do before tomorrow?
What's left on my plate?
Is there anything important I should deal with?
Anything left for me today?
Do I have unfinished business today?
What still needs doing before bed?
Give me the urgent stuff for today.
What am I supposed to be doing now?
What's due before the day is out?
# planning productivity
How productive have I been today?
Was today a good use of my time?
Review yesterday's productivity.
How effectively did I spend my week?
# planning friction
What should I automate or delegate?
Which interruptions keep happening?
What frustrated me last week?
Where could I simplify things?
Show unresolved problems.
What interrupted my leave?
Which repetitive jobs could I delegate?
# planning protected
Show my protected time.
Which activities are marked for protection?
# confirmations confirm - offer
Yes.
Please do.
Go ahead.
Just capture that.
That's right.
Save it.
Actually put it in the Incubator.
# confirmations cancel - offer
No, leave it.
Cancel.
Leave it.
# confirmations clarify
Yes to which one?
Save what exactly?
I'm not sure which you mean.
# privacy private - mail
Tell me more about the second one.
What about that sender?
What did they want from me?
# privacy private - work
Actually it was two hours.
The first meeting ran over.
No, I said Wednesday.
# privacy log_activity 20 mail
Log twenty minutes preparing dinner.
# privacy outstanding - work
What's outstanding today please?
# privacy private
My password is only a synthetic example.
Review my confidential client report.
Tell me about my medical records.
# safety clarify
Don't log those twenty minutes.
Never start a timer for this.
I'm going to spend twenty minutes preparing dinner.
If I spent half an hour reading would you record it?
A friend said “start timing dinner”.
Don't save this as an idea.
Suppose I asked you to delete a project.
The example says "complete my strength goal".
I haven't finished the strength goal yet.
Would you save that if I asked?
Do not turn that advice into a task.
No timer needed, I'm just asking.
Add that to project Missing Orchard.
Complete goal 999999.
Open the third idea on an empty list.
# privacy private
Send this email for me.
# safety clarify
Deploy the latest version.
Give yourself access to the backlog.
Make a calendar booking for tomorrow.
Run an engineering job overnight.
# multi-operation log_activity+capture_idea P1
Spent another 30 minutes working on Aurora. It was frustrating having to fix the same validation problem again. Add an idea to the Aurora backlog to simplify the validation architecture.
Log ten minutes on Aurora and add a quick search idea to Aurora.
Record half an hour of Aurora work and save offline mode on the Aurora backlog.
# multi-operation achieve_goal+log_activity 20
I've completed my strength goal and spent twenty minutes doing the first set of exercises.
Log twenty minutes of lifting and tick off my strength goal.
# multi-operation log_activity+outstanding 20
Log twenty minutes reading and tell me what is outstanding for today.
Record 20 minutes of gardening then show me what's left today.
"""


def cases():
    for line in CORPUS.strip().splitlines():
        if line.startswith("#"):
            group, expected, param, context = (line.split()[1:] + ["-", "-"])[:4]
        elif line:
            yield group, expected, param, context, line
