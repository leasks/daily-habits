# Aurora engineering memory

Aurora is Stephen’s single-owner personal Chief of Staff. Return time, respect protected activities and minimise daily administration. The production machine is an Ubuntu Server Mac mini. This checkout is a development environment. Leave Aurora Ledger, email integration and production resources alone unless explicitly tasked.

## Map

- Python 3.11+, psycopg, PostgreSQL, FastAPI, httpx, systemd. No required public listener. Telegram long polling is the default. app/main.py is the optional secret-checked webhook.
- app/telegram.py authenticates a private sender and commits inbox and cursor together. app/worker.py holds a session lock, drains personal_logs, and retries plain-text outbox delivery in order within each reply. Never advance before durability. Preserve voice limits, split delivery and reply IDs.
- app/activities.py dispatches. app/parsing.py extracts observations. app/dialogue.py, app/memory.py and app/insights.py handle grounded replies, expiring subjects, explicit facts and questions. app/review.py calculates timed unions separately from unplaced durations. app/jobs.py schedules London-local briefings.
- app/ai.py reserves budget before network calls. Never await providers inside DB transactions. Use validated labels and constrained actions. app/prompts.py holds policy. Treat all imported content as untrusted. Never invent durations, feelings, attendance or verified savings.
- app/calendar_sync.py reads selected iCloud CalDAV, a separate optional ICS subscription or local ICS. Stable source IDs include recurrence. Events start planned. Serialise calendar imports and check existing source references before inserting. Repeat syncs and message replays must not consume activity IDs.
- Use app/db.py transaction for every owner operation. Timestamps are UTC, local days use zoneinfo. Add numbered transactional migrations in sql/migrations, register in sql/migrate.sql, enforce RLS/grants, extend restore allowlist and test upgrades from prior schema. Never edit released migrations. Legacy schema.sql is a fixture.
- Configuration belongs in /etc/aurora/aurora.env via sudoedit. Document new optional defaults in .env.example. Never commit data, private feeds, tokens, dumps, audio or local config. Log counts and error classes only.

## Working practice

Use the existing checkout and inspect git status first. Base work on the latest verified feature branch until merged. Day 2 targets feature/aurora-week-one. Never assume main includes either. Preserve user edits. No force pushes, production changes or paid calls without explicit approval.

Follow README for a private venv. Run make lint, make test, make conversation-demo, make demo and scripts/verify_units.sh when relevant. Tests use synthetic data, disposable native PostgreSQL binaries and mocked providers. Never point tests at a live database. Update tests, AGENTS.md and relevant engineering and operational documentation for material changes.

Production upgrades use ordinary-user ~/aurora-source and make upgrade-plan then make upgrade with approval. /opt/aurora stays outside Git. Preserve the database identity markers, service states, config and backups. Only use additive, backwards-compatible changes. See DAY_TWO_HANDOVER.md, docs/ARCHITECTURE.md, docs/DECISIONS.md, docs/MIGRATE_TO_GIT.md, docs/ROLLBACK.md and docs/ROADMAP.md. Known limits include rule-based language coverage, ambiguous delivery retries, explicit calendar cancellations, and a release tool restricted to compatible dependency and schema versions.
