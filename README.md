# Aurora • Daily Habits

A private Telegram activity log and weekly review for one person. Record what happened, track promises, and look for one way to save time each week. Runs on Ubuntu Server with PostgreSQL and outbound HTTPS. Text capture and deterministic summaries work without AI.

**Start with [Day 4 handover](DAY_FOUR_HANDOVER.md)** for the existing server. Use the [Git transition](docs/MIGRATE_TO_GIT.md) once and [reviewed upgrades](docs/GIT_DEPLOYMENT.md) thereafter. See [operations](docs/OPERATIONS.md) and [rollback](docs/ROLLBACK.md).

Explore [conversation examples](docs/CONVERSATION_EXAMPLES.md), [memory](docs/MEMORY.md), [modes](docs/RESPONSE_MODES.md) and [intelligence](docs/CONVERSATIONAL_INTELLIGENCE.md). For engineering guidance read [AGENTS.md](AGENTS.md).

Try `Spent 40 minutes chasing weekly reports. Really frustrating.` Then `Actually that only took 30 minutes`, `/today`, `/undo` or `/week`. Use `/help` for commands. A calendar event is only a plan until confirmed.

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
make intelligence-demo
make passive-capture-demo
make workday-preview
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
