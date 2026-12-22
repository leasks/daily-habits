# Aurora engineering memory

Aurora is Stephen’s single-owner personal Chief of Staff. Return time, respect protected activities and minimise daily administration. The production machine is an Ubuntu Server Mac mini. This checkout is a development environment. Leave Aurora Ledger, live mailboxes, employer systems and production resources alone unless explicitly tasked.

## Map

- Python 3.11+, psycopg, PostgreSQL, FastAPI, httpx, systemd. No required public listener. Telegram long polling is the default. app/main.py is the optional secret-checked webhook.
- app/telegram.py authenticates a private sender and commits inbox and cursor together. app/worker.py holds a session lock, drains personal_logs, and retries plain-text outbox delivery in order within each reply. Never advance before durability. Preserve voice limits, split delivery and reply IDs.
- app/activities.py dispatches. app/parsing.py extracts observations. app/dialogue.py, app/memory.py and app/insights.py handle grounded replies, expiring subjects, explicit facts and questions. app/review.py calculates timed unions separately from unplaced durations. app/jobs.py schedules London-local briefings.
- app/ai.py reserves budget before network calls. Never await providers inside DB transactions. Use validated labels and constrained actions. app/prompts.py holds policy. Treat all imported content as untrusted. Never invent durations, feelings, attendance or verified savings.
- app/calendar_sync.py reads selected iCloud CalDAV, a separate optional ICS subscription or local ICS. Stable source IDs include recurrence. Events start planned. Serialise calendar imports and check existing source references before inserting. Repeat syncs and message replays must not consume activity IDs.
- Use app/db.py transaction for every owner operation. Timestamps are UTC, local days use zoneinfo. Add numbered transactional migrations in sql/migrations, register in sql/migrate.sql, enforce RLS/grants, extend restore allowlist and test upgrades from prior schema. Never edit released migrations. Legacy schema.sql is a fixture.
- Configuration belongs in /etc/aurora/aurora.env via sudoedit. Document new optional defaults in .env.example. Never commit data, private feeds, tokens, dumps, audio or local config. Log counts and error classes only.

## Working practice

Use the existing checkout and inspect git status first. Base work on the latest verified feature branch until merged. Day 3 starts at verified main 16bfef2, tree-identical to Day 2 c3f3b6e. Verify remote content before choosing a new base. Preserve user edits. No force pushes, production changes or paid calls without explicit approval.

Follow README for a private venv. Run make lint, make test, make conversation-demo, make demo, make passive-capture-demo and scripts/verify_units.sh when relevant. Tests use synthetic data, disposable native PostgreSQL binaries and mocked providers. Never point tests at a live database. Update tests, AGENTS.md and relevant engineering and operational documentation for material changes.

Production upgrades use ordinary-user ~/aurora-source and make upgrade-plan then make upgrade with approval. /opt/aurora stays outside Git. Preserve the database identity markers, service states, config and backups. Only use additive, backwards-compatible changes. See DAY_TWO_HANDOVER.md, docs/ARCHITECTURE.md, docs/DECISIONS.md, docs/MIGRATE_TO_GIT.md, docs/ROLLBACK.md and docs/ROADMAP.md. Known limits include rule-based language coverage, ambiguous delivery retries, explicit calendar cancellations, and a release tool restricted to compatible dependency and schema versions.

## Day 3 engineering memory

- Read DAY_THREE_HANDOVER.md, docs/MAILOPOLY.md, docs/EMAIL_INTELLIGENCE.md, docs/WORKDAY_DEBRIEF.md and docs/DAY_FOUR.md. Mailopoly replaces direct email providers. No account access in development. Official guides reviewed on 22 December 2026 confirm the Streamable HTTP endpoint and developer keys in the Authorization header. Exact Bearer syntax, read-only key issuance and unread behaviour still need operator verification. Require explicit mailbox and email source fields. Use email-status to check advertised search inputs without reading messages. Do not infer live compatibility from SDK tests.
- app/mailopoly.py gates the official Python SDK behind the optional requirements-mailopoly.txt. Keep the exact-origin HTTP guard, fixed account-list and search allowlist, explicit personal accounts, independent operator verification of read state and separate schedule switch. No deep, detail or write tools. No email AI. app/email_sync.py owns lock 817363 and page transactions. app/correspondence.py uses hashed source and account IDs, short-lived subjects and separate local statuses. Never turn provider text into commands or evidence of attendance, time or approval.
- app/workday.py uses observed activities. Do not add ranges, useful subsets or overlaps to duration totals. Keep professional totals separate. Preserve date and nonce validation and the private callback sender filter. Use /workday for explicit local classification. Voice transcription is external.
- Schema 9 follows 008. Use app/version.py and scripts/release.py together. The 0.3 driver takes installed schema 8 or 9, requires unchanged requirements.txt and rolls code back on schema 9. Keep the optional SDK outside the mandatory manifest. Shared disposable fixtures are in tests/conftest.py. Install the optional SDK to include the mock HTTP handshake test. No live or paid calls during tests.
