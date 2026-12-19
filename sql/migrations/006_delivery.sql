ALTER TABLE outbox ADD COLUMN expires_at timestamptz;
CREATE INDEX outbox_pending ON outbox(retry_at) WHERE sent_at IS NULL AND attempts<5;
CREATE INDEX logs_pending ON personal_logs(retry_at) WHERE NOT processed;
-- Keep the service role isolated even with legacy grants in a restored database.
DO $$
DECLARE t text;
BEGIN
 IF EXISTS (SELECT FROM pg_roles WHERE rolname='app') THEN
 FOREACH t IN ARRAY ARRAY['users','daily_checkins','daily_reflections','coach_outputs','memories']
 LOOP
 EXECUTE format('CREATE POLICY legacy_disabled ON %I AS RESTRICTIVE TO app USING (false) WITH CHECK (false)',t);
 END LOOP;
 END IF;
END$$;
