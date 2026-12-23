-- Workday components remain ordinary activities. A range has no midpoint.
ALTER TABLE activities ADD COLUMN work_format text,
 ADD COLUMN work_band text, ADD COLUMN work_subset text, ADD COLUMN useful_minutes integer;
ALTER TABLE outbox ADD COLUMN keyboard jsonb;
CREATE TABLE work_checkins (
 user_id int NOT NULL REFERENCES users, day date NOT NULL,
 step text NOT NULL, nonce text NOT NULL, answers jsonb NOT NULL DEFAULT '{}',
 updated_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(user_id,day)
);
CREATE TABLE email_progress (
 user_id int NOT NULL REFERENCES users, mailbox text NOT NULL,
 checkpoint timestamptz, window_end timestamptz, page_offset int NOT NULL DEFAULT 0,
 next_attempt timestamptz, failures int NOT NULL DEFAULT 0, outcome text NOT NULL,
 PRIMARY KEY(user_id,mailbox)
);
CREATE TABLE email_sources (
 user_id int NOT NULL REFERENCES users, mailbox text NOT NULL, source_key text NOT NULL,
 thread_key text, stamp timestamptz NOT NULL, outbound boolean NOT NULL,
 sender_key text NOT NULL, subject text NOT NULL, imported_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(user_id,mailbox,source_key)
);
CREATE TABLE follow_ups (
 id bigserial PRIMARY KEY, user_id int NOT NULL REFERENCES users,
 mailbox text NOT NULL, source_key text NOT NULL, thread_key text, evidence_key text,
 stamp timestamptz NOT NULL, kind text NOT NULL, evidence text NOT NULL,
 confidence text NOT NULL, due date, remind date, action text NOT NULL,
 status text NOT NULL CHECK(status IN ('REQUEST_RECEIVED','POTENTIAL_COMMITMENT','CONFIRMED',
 'WAITING_ON_SOMEONE','POSSIBLY_COMPLETED','COMPLETED','DISMISSED','DEFERRED','CANCELLED','INFORMATION')),
 updated_at timestamptz NOT NULL DEFAULT now(), UNIQUE(user_id,mailbox,source_key)
);
CREATE INDEX follow_thread ON follow_ups(user_id,mailbox,thread_key,stamp);
CREATE INDEX follow_due ON follow_ups(user_id,status,due);
DO $$
DECLARE t text;
BEGIN
 FOREACH t IN ARRAY ARRAY['work_checkins','email_progress','email_sources','follow_ups']
 LOOP
 EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY',t);
 EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY',t);
 EXECUTE format('CREATE POLICY owner_only ON %I TO aurora_app USING(user_id=aurora_uid()) WITH CHECK(user_id=aurora_uid())',t);
 EXECUTE format('GRANT SELECT,INSERT,UPDATE,DELETE ON %I TO aurora_app',t);
 END LOOP;
END$$;
GRANT USAGE ON SEQUENCE follow_ups_id_seq TO aurora_app;
