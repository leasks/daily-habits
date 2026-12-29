# Day 12 command coverage

The runtime catalogue combines app/capabilities.py with app/tools.py, the semantic schema and the checked operations in app/chief.py. This inventory covers registered names, aliases and additional Telegram controls. It excludes host-only Make targets. A view means its default display, subject to feature gates. A related route covers part of the command. Explicit means use the local control. The list is an implementation inventory, not a provider accuracy claim.

All entries require the authenticated owner. Fixed views use a parameter-free server constant and the existing handler. They return private Telegram text or a feature limitation. The classifier is metered. Displaying a view does not grant data sharing. A view may update the conversational subject. Writes have separate argument schemas, approvals and replay checks. See [routing](CONVERSATIONAL_ROUTING.md).

| Command | Purpose | AI First equivalent |
|---|---|---|
| /accept | Accept opportunity | Related · board or day approval only, no opportunity acceptance |
| /advisers | Alias or local control | Explicit |
| /agents | Specialist advisers | Explicit |
| /ai | AI processing | Explicit |
| /aiusage | Alias or local control | Alias · see /intelligence |
| /ambitions | Ambitions | Explicit |
| /ask | Ask Aurora | Related · chat or consult |
| /assess | Review one opportunity | Explicit |
| /assignments | Assignments | View · assignments |
| /attention | Needs attention | Explicit |
| /automate | Find improvements | Related · opportunities |
| /board | Weekly board meeting | Related · meeting_review, reconsider, agreement or deferral |
| /breakdown | Administration breakdown | Explicit |
| /builder | Engineering | View · builder |
| /calendar | Today's calendar | Related · day or week agenda |
| /calendarstatus | Calendar status | View · calendarstatus |
| /category | Set category | Related · correct or categorise |
| /coach | Request coaching | Related · consult |
| /commission | New assignment | Explicit |
| /commitments | Commitments | View · commitments |
| /compare | Compare weeks | Explicit |
| /confirm | Confirm attendance | Explicit |
| /correct | Correct duration or category | Related · correct and confirm |
| /decisions | Decision journal | View · decisions |
| /defer | Defer opportunity | Related · board proposals only |
| /delegate | Delegation opportunities | View · delegate |
| /dismiss | Dismiss opportunity | Related · discovery question only |
| /done | Complete promise | Related · complete on displayed commitment |
| /due | Change a deadline | Explicit |
| /edit | Correct an activity | Explicit |
| /email | Important correspondence | View · email |
| /emailinsight | Email pattern review | Explicit |
| /emailpreferences | Email preferences | Explicit |
| /emailreport | Filtering report | Explicit |
| /emailstatus | Email status | View · emailstatus |
| /engineering | Engineering Manager | Related · consult or statistics |
| /evening | Evening review time | Explicit |
| /experiments | Experiments | Explicit |
| /family | Family and Home PA | Related · consult or statistics |
| /familycommit | Alias or local control | Related · commitment with family domain |
| /familyforget | Remove a private note | Related · remove the note on the current single family item |
| /fitness | Fitness Coach | Related · consult or statistics |
| /followups | Follow-ups | View · followups |
| /forget | Forget a memory | Related · forget_preference and confirmation |
| /friction | Record friction | Related · log friction |
| /goals | Current goals | View · goals |
| /help | See examples and commands | Explicit |
| /holiday | Holiday Mode | Explicit |
| /home | Alias or local control | Alias · see /menu |
| /idea | Record an idea | Related · log an idea |
| /ideas | Ideas backlog | Explicit |
| /inbox | Alias or local control | Alias · see /email |
| /insights | Behavioural patterns | Explicit |
| /intelligence | AI usage | Related · usage_today, usage_week or usage_month |
| /interaction | Button preferences | Explicit |
| /interpret | Alias or local control | Related · category or completion recovery only |
| /investigations | Active investigations | Explicit |
| /learning | Personal Development Coach | Related · consult or statistics |
| /log | Log an activity | Related · log |
| /memory | Memories | View · memory |
| /menu | Open the home menu | Explicit |
| /mode | Response style | Explicit |
| /monitor | Alias or local control | Related · new monitored commitment only |
| /morning | Morning briefing | Explicit |
| /notifications | Notifications | Explicit |
| /onboard | Onboarding | Explicit |
| /opportunities | Opportunities | View · opportunities |
| /overlaps | Review overlaps | View · overlaps |
| /pending | Alias or local control | View · pending |
| /people | People | Explicit |
| /place | Set activity time | Explicit |
| /plan | Today's plan | Related · plan or agreed_plan |
| /planning | Alias or local control | Explicit |
| /preferences | Preferences | Explicit |
| /prepare | Meeting preparation | Explicit |
| /previousday | Yesterday | Alias · see /timeline yesterday |
| /priorities | Weekly priorities | View · priorities |
| /privacy | Privacy | Explicit |
| /private | Keep fact private | Explicit |
| /proactive | Proactive settings | Explicit |
| /professional | Professional insights | Explicit |
| /profile | Personal profile | View · profile |
| /progress | Alias or local control | Related · progress and scoped answers |
| /projects | Active projects | View · projects |
| /proposals | Proposed improvements | Explicit |
| /protected | Protected time | View · protected |
| /quick | Quick check-in | Explicit |
| /reconcile | Review activities | Explicit |
| /remember | Remember a fact | Related · profile proposal and confirmation |
| /remind | Remind me about a commitment | Related · remind on visible target with explicit time |
| /review | Evening review | Explicit |
| /revisit | Revisit opportunity | Explicit |
| /savings | Verified savings | View · savings |
| /settings | Settings and preferences | Explicit |
| /share | Allow eligible fact in AI context | Explicit |
| /skip | Skip record | Explicit |
| /skipwork | Skip today | Alias · see /workday skip |
| /start | Alias or local control | Alias · see /help |
| /status | System health | View · status |
| /stop | Alias or local control | Related · timer controls |
| /strategy | Strategy Adviser | Related · consult or statistics |
| /timeline | View the day's timeline | View · timeline |
| /today | Today's activities | Related · today |
| /tomorrow | Tomorrow's plan | Alias · see /plan tomorrow |
| /undo | Undo | Related · undo_activity on latest single entry |
| /unplaced | Without confirmed times | View · unplaced |
| /values | Values | Explicit |
| /version | Version | View · version |
| /waiting | Waiting for others | View · waiting |
| /week | Review my week | Related · week |
| /weekly | Weekly review | Alias · see /week |
| /why | Explain last response | View · why |
| /work | Work Strategist | Related · consult or statistics |
| /workday | Record working day | Explicit |
| /workhistory | Workday history | Explicit |
| /worksettings | Workday settings | Explicit |
| /yesterday | Yesterday's activities | Related · yesterday |

Additional typed tools include overdue, board_review, board_resume, board_previous, board_history, domain_time, productivity and diagnostics. The last two have separate [role permissions](ADVISER_TOOLS.md). Restricted wording, including some inbox questions, can block classification before any view is selected. Use the slash shortcut in that case. Builder is status only. No commissioning or approval shortcut exists.

## 0.13.0 additions

The classifier's fixed read tools add budget, portfolio, backlog, incubator, priorities_review, assess_idea, watchlist, incidents and incident_brief. The last two display local evidence or proposed scope. The incident list refreshes aggregate detections. No read tool approves or launches a job. Semantic writes add create_project, pause_project, resume_project, capture_idea, extend_idea, link_idea and park_idea. Local recovery commands are documented in the [portfolio guide](DAY_THIRTEEN.md). These are handler additions, not new Telegram menu registrations.

## 0.13.1 additions

| Owner intent | Typed capability | Boundary |
|---|---|---|
| Open a project or idea | select_project, select_idea | Exact registered name or alias, I-number or unique quoted phrase. Up to three choices |
| Edit a selected project | project_outcome, project_milestone, project_blocker, project_priority, project_review | Current project revision and independent authorisation |
| Correct, estimate or advance a selected idea | correct_idea, estimate_idea, stage_idea, park_idea | Delivered idea and project context, verified terms and supported transition |
| Compare | priorities_review | Local totals and optional scope, route or time filters |
| Assess or draft | assess_idea, idea_brief | [One approved specialist](ADVISER_TOOLS.md) or explicitly labelled local review |
| Review a recurring issue | incidents, incident_brief | One displayed incident for conversational draft preview. Use /brief ID vREV otherwise |

Use the [portfolio guide](DAY_THIRTEEN.md) for precise local commands. New handlers preserve the existing menu registration.

## 0.13.2 · Owner controls

The typed read views timer, achievements and friction reuse /timer, /achievements and /friction. /timerdiagnostics shows the same running records. Use /stop with optional #ID and duration or local end time, or confirm /canceltimer. /completegoal ID, /complete goal ID, /pausegoal ID, /reopengoal ID and /retiregoal ID operate on goals. /complete ID checks for ambiguity. /frictionidea ID links an eligible recent observation to an investigation idea. /clearproject ID vREV accepts blocker, milestone, next_action or review_on. /ackincident ID vREV leaves the incident open. See [the controls and examples](../DAY_THIRTEEN_TWO_HANDOVER.md).

## 0.13.3 · Friction retrieval

Use read with tool friction, friction_filter and period. The offline equivalent is /friction report FILTER PERIOD. Filters include all, frustrated, leave, repeated, delegate, automate, simplify, unresolved and avoidable. A missing period means the rolling seven dates. Calendar weeks start on Monday. Use YYYY-MM-DD to YYYY-MM-DD for explicit dates. /timerdiagnostics additionally reports the count of imported running rows excluded from owner actions. See [usage and recovery](../DAY_THIRTEEN_THREE_HANDOVER.md#recovery-and-local-review).
