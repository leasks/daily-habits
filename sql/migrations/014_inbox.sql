-- Existing rows have no new-mail evidence. Never backfill the notification queue.
ALTER TABLE email_progress ADD COLUMN alert_after timestamptz;
ALTER TABLE follow_ups ADD COLUMN importance text,
 ADD COLUMN withheld boolean NOT NULL DEFAULT false;
CREATE TABLE email_runs (
 user_id int NOT NULL REFERENCES users, mailbox text NOT NULL,
 run_id uuid NOT NULL, stamp timestamptz NOT NULL, stage text NOT NULL,
 recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(), counters jsonb NOT NULL DEFAULT '{}', PRIMARY KEY(user_id,mailbox,run_id)
);
CREATE INDEX email_window ON email_runs(user_id,stamp DESC);
CREATE TABLE email_seen (
 user_id int NOT NULL REFERENCES users, mailbox text NOT NULL, source_key text NOT NULL,
 observed timestamptz NOT NULL, reason text NOT NULL,
 alert text NOT NULL DEFAULT 'none', detail text NOT NULL DEFAULT '',
 policy_key text, domain_key text, event_key text, ref text, queued timestamptz, delivered timestamptz,
 PRIMARY KEY(user_id,mailbox,source_key)
);
CREATE INDEX email_pending ON email_seen(user_id,alert,observed);
CREATE INDEX email_event ON email_seen(user_id,mailbox,event_key) WHERE event_key IS NOT NULL;
CREATE INDEX email_ref ON email_seen(user_id,ref) WHERE ref IS NOT NULL;
DO $$
DECLARE t text;
BEGIN
 FOREACH t IN ARRAY ARRAY['email_seen','email_runs']
 LOOP
 EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY',t);
 EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY',t);
 EXECUTE format('CREATE POLICY owner_only ON %I TO aurora_app USING(user_id=aurora_uid()) WITH CHECK(user_id=aurora_uid())',t);
 EXECUTE format('GRANT SELECT,INSERT,UPDATE,DELETE ON %I TO aurora_app',t);
 END LOOP;
END$$;
GRANT SELECT(version) ON aurora_versions TO aurora_app;
