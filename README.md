# Aurora • Daily Habits

**Aurora 0.16.1 · draft** | [Installation, pilot settings and rollback](DAY_SIXTEEN_ONE_HANDOVER.md) · [Offline acceptance register](docs/DAY_SIXTEEN_ACCEPTANCE.md)

The optional [Chief of Staff assessment](docs/PROACTIVE_ENGINE.md) can connect approved priorities across domains, write its own suggestion, or stay silent. `/privacy assessment` previews item-level wording controls. `/privacy unassess` removes those grants. Leave paid assessments disabled for the first pilot.

Use `/privacy` to review effective access. Matching requires per-title consent even with legacy context enabled. Specialist approvals exclude the Board unless explicitly widened. Use `/privacy pause` for a provider hold, `/privacy audit` to inspect historical friction links, and `/profile` for recipients. Extended scheduled reasoning is separately opt-in. The release remains stacked on Day 15.2. Earlier notes below describe their original releases.

**Aurora 0.16.0 · draft** | [Day 16 setup, status and limitations](DAY_SIXTEEN_HANDOVER.md)

Use /privacy to review processing, /privacy objectives to approve individual matching titles and /profile to inspect specialist context. For example, ask your fitness coach to remember your home equipment and check the preview before saving. Use /feedback to review recent ratings. Existing installations stay strict by default. Additional scheduled inference is off.

For a single full test run during installation use `make upgrade-preview TARGET="$pin"` for a quick read-only review, then follow the backup, restore and approval steps in the handover for the selected release before `make upgrade TARGET="$pin"`. The optional `upgrade-plan` is a separate full rehearsal. The installation gate never skips tests.

**Previous 0.15.2 installation candidate** · [Day 15.2 handover](DAY_FIFTEEN_TWO_HANDOVER.md) · [Test storage](docs/TEST_WORKSPACE.md) · [Scheduler health](docs/SCHEDULER_HEALTH.md). Select the new source driver before planning an upgrade. Check capacity with `make test-storage`. On the installed system run `sudo -u aurora make -s -C /opt/aurora jobs-report`. Earlier release notes below are historical.

**0.15.1 draft** · [Start here](DAY_FIFTEEN_ONE_HANDOVER.md) · [Objectives](docs/OBJECTIVES.md) · [Measurement](docs/GOAL_MEASUREMENT.md). Run `make objectives-demo` offline. Use the 0.15.1 release driver for schema 22. Existing goals and commitments stay in place.

**0.14.0 draft** · [Day 14 handover](DAY_FOURTEEN_HANDOVER.md) · [Conversational dispatcher](docs/AI_DISPATCHER.md) · [Synthetic evaluation](docs/CONVERSATIONAL_EVALUATION.md). Start with `make dispatcher-demo` offline. The tools pilot is opt-in.

**0.13.3 previous candidate** · [Ubuntu pilot, exact pin and regression matrix](DAY_THIRTEEN_THREE_HANDOVER.md). Run `make cos-experience-demo` offline. Optional acknowledgement calls default off.

**0.13.2 previous candidate** · [Pinned installation, recovery and limitations](DAY_THIRTEEN_TWO_HANDOVER.md). Use `make cos-experience-demo` for synthetic Telegram and database checks. Start with `/timer`, `/pending` and `/goals`.

**0.13.1 previous candidate** · [Day 13.1 pin, tests and upgrade gates](DAY_THIRTEEN_ONE_HANDOVER.md) · [Specialist sharing](docs/ADVISER_TOOLS.md). Run `make day131-demo day131-acceptance` offline. New specialist access, monitoring and interruption settings default off.

**0.13.0 original pilot** · [Day 13 handover and installation gates](DAY_THIRTEEN_HANDOVER.md) · [Portfolio and attention guide](docs/DAY_THIRTEEN.md). Run `make day13-demo` with disposable PostgreSQL. Use `/budget` for local reconciliation. No automatic project creation or builder activation.

**0.12.1 review candidate** · [Controlled upgrade and verification](DAY_TWELVE_ONE_HANDOVER.md) · [Natural commands](docs/CAPABILITY_REGISTRY.md) · [Mock conversation](docs/DAY_TWELVE_DEMO.md). Run `make reliability-acceptance` and `make reliability-demo` offline.

**0.11.2.1 AI diagnostics** · [Operator guide and managed upgrade](AI_DIAGNOSTICS_HANDOVER.md). Read the release status before installation. Run `make ai-diagnostics-demo` offline.

A private Telegram activity log and weekly review for one person. Record what happened, track promises, and look for one way to save time each week. Runs on Ubuntu Server with PostgreSQL and outbound HTTPS. Text capture and deterministic summaries work without AI.

**Start with [Day 11.2 handover](DAY_ELEVEN_TWO_HANDOVER.md) and [AI First controls](docs/AI_FIRST.md)** for the existing server. Use the [Git transition](docs/MIGRATE_TO_GIT.md) once and [reviewed upgrades](docs/GIT_DEPLOYMENT.md) thereafter. See [operations](docs/OPERATIONS.md) and [rollback](docs/ROLLBACK.md).

Explore [conversation examples](docs/CONVERSATION_EXAMPLES.md), [memory](docs/MEMORY.md), [modes](docs/RESPONSE_MODES.md) and [intelligence](docs/CONVERSATIONAL_INTELLIGENCE.md). For engineering guidance read [AGENTS.md](AGENTS.md).

Try `Spent 40 minutes chasing weekly reports. Really frustrating.` Then `Actually that only took 30 minutes`, `/today`, `/undo` or `/week`. Use `/help` for commands. A calendar event is only a plan until confirmed.

## 0.8.1 · Personal inbox

Try /inbox, /emailreport 7d, /aiusage and /assess. Run `make chief-of-staff-demo` with the development environment for a synthetic week. [Local filtering](docs/EMAIL_INTELLIGENCE.md), [optional notifications](docs/EMAIL_NOTIFICATIONS.md) and [AI permissions](docs/AI_INTELLIGENCE.md) operate independently. Use the pinned 0.8.1 release driver for schema 14 and rollback.

## 0.7.1.1 · Count the time you report

“Just finished 45 minutes of reporting” ends at the Telegram message time. “About an hour of gardening this morning” counts towards recorded effort without needing a start. Try “Starting to work on Aurora” and then “Just finished”. Use /timeline and /week to compare effort and clock coverage. Workday stays separate. See [how the figures work](docs/LEDGER_METRICS.md).

Run `make time-demo` for a disposable conversational week. On an already upgraded server use `sudo -u aurora make -s -C /opt/aurora time-audit` for historical counts only. No migration, configuration replacement or key rotation.

## Aurora 0.5.0 · planning and attention

Say **Plan my day**, **What needs attention?** or **Do I have any clashes tomorrow?**. Review proposals under **Today**. Acceptance changes an internal plan only. The [local evaluation cycle](docs/PROACTIVE_ENGINE.md) defaults to briefings only, with no extra messages or proactive AI spend. Mailopoly remains optional. [Try the synthetic week](docs/PROACTIVE_WEEK.md) or follow the [Telegram guide](docs/USER_GUIDE.md).

## Conversation and buttons in 0.4.1

Say **Show me my options**. Log **Spent 45 minutes walking the dog**, tap **Set time** and send **07:15**. Say **Show my timeline** or **What haven’t I assigned a time to?**. For an interval ending at the message time say **Spent the last 45 minutes walking the dog**. An ordinary duration counts as effort immediately.

See the [user guide](docs/USER_GUIDE.md), [timing rules](docs/ACTIVITY_RECONCILIATION.md) and [Telegram menu](docs/TELEGRAM_MENU.md). The inline home menu works immediately. Only the operator installs native commands. Schema 11 adds nullable fields without rewriting prior activities. No new mandatory dependencies.

## Optional capture in 0.3.0

[Workday](docs/WORKDAY_DEBRIEF.md) supports high-level text, existing voice transcription and quick buttons. [Personal correspondence](docs/EMAIL_INTELLIGENCE.md) uses selected Mailopoly accounts. Both default off. [Provider checks](docs/MAILOPOLY.md) are required before live use. Only synthetic MCP traffic was tested. The Ubuntu connection is independent of ChatGPT.

## Offline development

Use Python 3.11+, make, FFmpeg, local PostgreSQL 14+ binaries including initdb, and ShellCheck. Run as an ordinary user. The optional pgserver developer wheel can supply disposable PostgreSQL on supported machines without native binaries. Only use it for synthetic tests.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
# Only if native binaries are missing on a supported development platform
# .venv/bin/python -m pip install pgserver==0.1.4 shellcheck-py
make doctor
make proactive-demo
make intelligence-demo
make passive-capture-demo
make workday-preview
make usability-demo
make telegram-menu-preview
make conversation-demo
make demo
make test
make lint
```

Demo and tests initialise their own temporary socket-only clusters and remove them on exit. They don't read a personal configuration. Use make test rather than running the database tests directly.

## Guides

- [Demo](docs/DEMO.md) · [Architecture](docs/ARCHITECTURE.md) · [Previous system](docs/CURRENT_STATE.md)
- [Ubuntu](docs/UBUNTU_SERVER_SETUP.md) · [Telegram](docs/TELEGRAM_SETUP.md) · [Calendar](docs/CALENDAR_SETUP.md)
- [Recovery from Render](docs/RENDER_MIGRATION.md) · [systemd](docs/SYSTEMD.md) · [Backups](docs/BACKUP_AND_RECOVERY.md)
- [Privacy and costs](docs/PRIVACY.md) · [Next steps](docs/ROADMAP.md)

## Aurora 0.4.0

Choose /ai first and /mode chief after [configuration review](docs/AI_CONFIGURATION.md). Try /ask, /why, /intelligence, /onboard, /profile and /insights. [Costs](docs/AI_COSTS.md), [experiments](docs/EXPERIMENTS.md) and [Mailopoly verification](docs/MAILOPOLY.md) explain separate controls. Workday, scheduled synthesis and mail require independent permission. No production upgrade runs automatically.

## Aurora 0.6.1.2 · Holiday Mode and engineering

Try “I'm off work next week” and review the dates. Use /holiday status or /holiday cancel. Open /builder from Automations or Delegation. Run `make builder-demo` in the development checkout to see a synthetic assignment, one-use approval, isolated patch and trial.

The core upgrade needs no builder package or key. [Register projects](docs/PROJECT_REGISTRY.md) and [review isolation](docs/BUILDER_SECURITY.md) before separately installing or enabling execution. No automatic publication, merge or deployment. Start with [Stephen’s handover](DAY_SIX_ONE_TWO_HANDOVER.md).

For approved projects the preferred [ChatGPT login](docs/BUILDER_AUTHENTICATION.md) uses the official CLI with shared plan allowance or applicable credits. Execution, authentication and scheduling default off. The dedicated paid API route requires explicit selection. No fallback. Start with `make builder-install-plan`, read the [review](docs/BUILDER_AUTH_REVIEW.md) and complete the supervised test before scheduling. Chat and voice retain separate API budgets.

## Aurora Ledger · 0.7.0

[Today, Time, Opportunities, Progress and System](docs/LEDGER.md) are available through an optional read-only loopback dashboard. Run `make ledger-demo` from the development environment and open http://127.0.0.1:8787/ locally. The [installation guide](docs/LEDGER_INSTALLATION.md) covers a separate refresh timer, private authentication and SSH access. No schema or required package change. The web service and builder default off.

## Aurora 0.10.0 · schema 14

[Personal profile and coaching](docs/DAY_TEN.md) · [Offline workout files](docs/WORKOUT_IMPORT.md)

Open /agents, ask “How’s my running going?” or try /board preview. [Specialists](docs/SPECIALIST_AGENTS.md) and the [weekly meeting](docs/BOARD_MEETING.md) use local evidence. Adviser AI, board AI, scheduled boards and [private mobile access](docs/MOBILE_ACCESS.md) are opt-in. See [AI routing](docs/AI_ROUTING.md) and [fitness integrations](docs/FITNESS_INTEGRATIONS.md).

## Aurora 0.11.2 review candidate · schema 18

See [Chief of Staff](docs/CHIEF_OF_STAFF.md) for verified internal actions, adviser programmes and forward planning. Run `make chief-of-staff-check chief-of-staff-week-demo chief-of-staff-acceptance` offline. Use [the exact upgrade guide](DAY_ELEVEN_TWO_HANDOVER.md) before changing a managed installation.

Read the [mock week](docs/DAY_ELEVEN_TWO_DEMO.md) and [optional operator evaluation](docs/AI_EVALUATION_112.md). Use a controlled upgrade after the pinned checks and a verified restore.
