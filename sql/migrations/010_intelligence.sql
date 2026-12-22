-- Day 3 writers may still insert rows using their old column lists.
ALTER TABLE activities ADD COLUMN ai_excluded boolean NOT NULL DEFAULT false;
ALTER TABLE knowledge ADD COLUMN provenance text NOT NULL DEFAULT 'owner',
 ADD COLUMN verified_at timestamptz, ADD COLUMN shareable boolean NOT NULL DEFAULT false,
 ADD COLUMN revision integer NOT NULL DEFAULT 1, ADD COLUMN confidence text NOT NULL DEFAULT 'confirmed';
ALTER TABLE ai_usage ADD COLUMN role text NOT NULL DEFAULT 'legacy',
 ADD COLUMN provider_completed boolean NOT NULL DEFAULT false,
 ADD COLUMN validated boolean NOT NULL DEFAULT false,
 ADD COLUMN input_tokens int, ADD COLUMN output_tokens int, ADD COLUMN cached_tokens int,
 ADD COLUMN latency_ms integer, ADD COLUMN failure text;
UPDATE ai_usage SET provider_completed=completed, validated=completed;
CREATE TABLE reply_metrics(
 user_id int NOT NULL REFERENCES users, ref text NOT NULL,
 stamp timestamptz NOT NULL DEFAULT now(), route text NOT NULL, reason text NOT NULL,
 eligible boolean NOT NULL DEFAULT false, generated boolean NOT NULL DEFAULT false,
 fallback boolean NOT NULL DEFAULT false, delivered timestamptz, latency_ms integer,
 evidence jsonb NOT NULL DEFAULT '{}', reusable boolean NOT NULL DEFAULT false,
 PRIMARY KEY(user_id,ref)
);
CREATE INDEX reply_window ON reply_metrics(user_id,stamp);
CREATE TABLE experiments(
 id bigserial PRIMARY KEY, user_id int NOT NULL REFERENCES users, proposal text NOT NULL,
 reason text NOT NULL, baseline text NOT NULL, expected text NOT NULL,
 started date NOT NULL, review_on date NOT NULL, outcome text, assessment text,
 status text NOT NULL DEFAULT 'active' CHECK(status IN ('active','closed','stopped'))
);
DO $$
DECLARE t text;
BEGIN
 FOREACH t IN ARRAY ARRAY['reply_metrics','experiments']
 LOOP
 EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY',t);
 EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY',t);
 EXECUTE format('CREATE POLICY owner_only ON %I TO aurora_app USING(user_id=aurora_uid()) WITH CHECK(user_id=aurora_uid())',t);
 EXECUTE format('GRANT SELECT,INSERT,UPDATE,DELETE ON %I TO aurora_app',t);
 END LOOP;
END$$;
GRANT USAGE ON SEQUENCE experiments_id_seq TO aurora_app;
