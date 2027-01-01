\set ON_ERROR_STOP on
BEGIN;
SELECT pg_advisory_xact_lock(871144);
SET LOCAL TIME ZONE 'UTC';
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
CREATE TABLE IF NOT EXISTS aurora_versions(version int PRIMARY KEY, applied_at timestamptz DEFAULT now());
\ir base.sql
\ir migrations/001_add_pending_reply_type.sql
\ir migrations/002_add_telegram_from_id.sql
\ir migrations/004_add_goal_updates_column.sql
SELECT NOT EXISTS (SELECT FROM aurora_versions WHERE version=5) AS pending \gset
\if :pending
\ir migrations/005_aurora.sql
INSERT INTO aurora_versions VALUES (5);
\endif
SELECT NOT EXISTS (SELECT FROM aurora_versions WHERE version=6) AS pending \gset
\if :pending
\ir migrations/006_delivery.sql
INSERT INTO aurora_versions VALUES (6);
\endif
SELECT NOT EXISTS (SELECT FROM aurora_versions WHERE version=7) AS pending \gset
\if :pending
\ir migrations/007_cost.sql
INSERT INTO aurora_versions VALUES (7);
\endif
SELECT NOT EXISTS (SELECT FROM aurora_versions WHERE version=8) AS pending \gset
\if :pending
\ir migrations/008_conversations.sql
INSERT INTO aurora_versions VALUES (8);
\endif
SELECT NOT EXISTS (SELECT FROM aurora_versions WHERE version=9) AS pending \gset
\if :pending
\ir migrations/009_passive.sql
INSERT INTO aurora_versions VALUES (9);
\endif
SELECT NOT EXISTS (SELECT FROM aurora_versions WHERE version=10) AS pending \gset
\if :pending
\ir migrations/010_intelligence.sql
INSERT INTO aurora_versions VALUES (10);
\endif
SELECT NOT EXISTS (SELECT FROM aurora_versions WHERE version=11) AS pending \gset
\if :pending
\ir migrations/011_timing.sql
INSERT INTO aurora_versions VALUES (11);
\endif
SELECT NOT EXISTS (SELECT FROM aurora_versions WHERE version=12) AS pending \gset
\if :pending
\ir migrations/012_planning.sql
INSERT INTO aurora_versions VALUES (12);
\endif
SELECT NOT EXISTS (SELECT FROM aurora_versions WHERE version=13) AS pending \gset
\if :pending
\ir migrations/013_commissioning.sql
INSERT INTO aurora_versions VALUES (13);
\endif
SELECT NOT EXISTS (SELECT FROM aurora_versions WHERE version=14) AS pending \gset
\if :pending
\ir migrations/014_inbox.sql
INSERT INTO aurora_versions VALUES (14);
\endif
SELECT NOT EXISTS (SELECT FROM aurora_versions WHERE version=15) AS pending \gset
\if :pending
\ir migrations/015_semantics.sql
INSERT INTO aurora_versions VALUES (15);
\endif
SELECT NOT EXISTS (SELECT FROM aurora_versions WHERE version=16) AS pending \gset
\if :pending
\ir migrations/016_opportunity.sql
INSERT INTO aurora_versions VALUES (16);
\endif
SELECT NOT EXISTS (SELECT FROM aurora_versions WHERE version=17) AS pending \gset
\if :pending
\ir migrations/017_chief.sql
INSERT INTO aurora_versions VALUES (17);
\endif
SELECT NOT EXISTS (SELECT FROM aurora_versions WHERE version=18) AS pending \gset
\if :pending
\ir migrations/018_reviews.sql
INSERT INTO aurora_versions VALUES (18);
\endif
SELECT NOT EXISTS (SELECT FROM aurora_versions WHERE version=19) AS pending \gset
\if :pending
\ir migrations/019_diagnostics.sql
INSERT INTO aurora_versions VALUES (19);
\endif
SELECT NOT EXISTS (SELECT FROM aurora_versions WHERE version=20) AS pending \gset
\if :pending
\ir migrations/020_portfolio.sql
INSERT INTO aurora_versions VALUES (20);
\endif
SELECT NOT EXISTS (SELECT FROM aurora_versions WHERE version=21) AS pending \gset
\if :pending
\ir migrations/021_objectives.sql
INSERT INTO aurora_versions VALUES (21);
\endif
SELECT NOT EXISTS (SELECT FROM aurora_versions WHERE version=22) AS pending \gset
\if :pending
\ir migrations/022_effort.sql
INSERT INTO aurora_versions VALUES (22);
\endif
COMMIT;
