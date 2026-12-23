-- One row per revision. A spent approval is never reused.
CREATE TABLE engineering_jobs (
 id bigserial PRIMARY KEY, user_id int NOT NULL REFERENCES users,
 revision integer NOT NULL DEFAULT 1 CHECK(revision>0),
 previous bigint REFERENCES engineering_jobs, topic text, experiment bigint REFERENCES experiments,
 brief jsonb NOT NULL, policy jsonb NOT NULL, created_at timestamptz NOT NULL,
 status text NOT NULL DEFAULT 'draft' CHECK(status IN
 ('draft','deferred','superseded','scheduled','expired','cancelled','running',
  'failed','review','accepted','rejected','adopted')),
 approved_at timestamptz, approval text, due_at timestamptz, expires timestamptz,
 started timestamptz, deadline timestamptz, finished timestamptz, result jsonb,
 UNIQUE(previous), CHECK(status NOT IN ('scheduled','running') OR
 (approved_at IS NOT NULL AND approval IS NOT NULL AND due_at IS NOT NULL AND expires>due_at))
);
CREATE UNIQUE INDEX engineering_single_run ON engineering_jobs(user_id) WHERE status='running';
CREATE INDEX engineering_due ON engineering_jobs(user_id,status,due_at);

CREATE TABLE holidays (
 id bigserial PRIMARY KEY, user_id int NOT NULL REFERENCES users,
 first_day date NOT NULL, return_day date NOT NULL CHECK(return_day>first_day),
 full_mode boolean NOT NULL, release_hours boolean NOT NULL, late boolean NOT NULL,
 pause_builder boolean NOT NULL, cancelled boolean NOT NULL DEFAULT false
);
DO $$
DECLARE t text;
BEGIN
 FOREACH t IN ARRAY ARRAY['engineering_jobs','holidays'] LOOP
 EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY',t);
 EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY',t);
 EXECUTE format('CREATE POLICY owner_only ON %I TO aurora_app USING(user_id=aurora_uid()) WITH CHECK(user_id=aurora_uid())',t);
 EXECUTE format('GRANT SELECT,INSERT,UPDATE ON %I TO aurora_app',t);
 END LOOP;
END$$;
GRANT USAGE ON SEQUENCE engineering_jobs_id_seq, holidays_id_seq TO aurora_app;
