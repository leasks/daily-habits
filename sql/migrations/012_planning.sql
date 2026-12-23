-- No backfill of deadlines, preferences or acceptance.
ALTER TABLE commitments ADD COLUMN due_at timestamptz,
 ADD COLUMN waiting boolean NOT NULL DEFAULT false,
 ADD COLUMN muted boolean NOT NULL DEFAULT false;
ALTER TABLE experiments ADD COLUMN measurement jsonb;
CREATE TABLE attention (
 id bigserial PRIMARY KEY, user_id int NOT NULL REFERENCES users,
 source text NOT NULL, evidence jsonb NOT NULL, title text NOT NULL, reason text NOT NULL,
 action text NOT NULL, band text NOT NULL CHECK(band IN ('IMMEDIATE','TODAY','NEXT_BRIEFING','WEEKLY_REVIEW','BACKGROUND')),
 confidence text NOT NULL, deadline date, deadline_at timestamptz, expires timestamptz,
 status text NOT NULL CHECK(status IN ('READY','SURFACED','DISMISSED','SNOOZED','RESOLVED','EXPIRED')),
 snooze_until timestamptz, last_sent timestamptz, last_ref text, feedback text,
 revision int NOT NULL DEFAULT 1, created_at timestamptz NOT NULL, updated_at timestamptz NOT NULL,
 UNIQUE(user_id,source)
);
CREATE INDEX active_attention ON attention(user_id,status);
CREATE TABLE proactive_runs (
 user_id int NOT NULL REFERENCES users, slot bigint NOT NULL, stamp timestamptz NOT NULL,
 result text NOT NULL, ref text, delivered timestamptz, PRIMARY KEY(user_id,slot)
);
CREATE INDEX proactive_window ON proactive_runs(user_id,stamp);
CREATE TABLE daily_plans (
 user_id int NOT NULL REFERENCES users, day date NOT NULL,
 outcomes jsonb NOT NULL CHECK(jsonb_typeof(outcomes)='array' AND jsonb_array_length(outcomes)<=3),
 constraint_note text NOT NULL DEFAULT '', accepted boolean NOT NULL DEFAULT false,
 revision int NOT NULL DEFAULT 1, updated_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(user_id,day)
);
CREATE TABLE decisions (
 id bigserial PRIMARY KEY, user_id int NOT NULL REFERENCES users,
 day date NOT NULL, decision text NOT NULL, reason text, context text, alternatives text,
 expected text, goal text, project text, review_on date, outcome text, lessons text,
 status text NOT NULL DEFAULT 'active' CHECK(status IN ('active','reviewed','reversed')),
 UNIQUE(user_id,day,decision)
);
DO $$
DECLARE t text;
BEGIN
 FOREACH t IN ARRAY ARRAY['attention','proactive_runs','daily_plans','decisions']
 LOOP
 EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY',t);
 EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY',t);
 EXECUTE format('CREATE POLICY owner_only ON %I TO aurora_app USING(user_id=aurora_uid()) WITH CHECK(user_id=aurora_uid())',t);
 EXECUTE format('GRANT SELECT,INSERT,UPDATE,DELETE ON %I TO aurora_app',t);
 END LOOP;
END$$;
GRANT USAGE ON SEQUENCE attention_id_seq,decisions_id_seq TO aurora_app;
