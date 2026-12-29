-- A null state remains a historical label, even on inserts by older clients.
ALTER TABLE projects ADD UNIQUE(user_id,id),
 ADD COLUMN state text CHECK(state IN ('proposed','exploring','active','paused','completed','archived')),
 ADD COLUMN aliases text[] NOT NULL DEFAULT '{}',
 ADD COLUMN category text NOT NULL DEFAULT 'general',
 ADD COLUMN outcome text, ADD COLUMN adviser text, ADD COLUMN milestone text,
 ADD COLUMN next_action text, ADD COLUMN blocker text, ADD COLUMN review_on date,
 ADD COLUMN repository text, ADD COLUMN priority integer NOT NULL DEFAULT 0,
 ADD COLUMN registered_at timestamptz, ADD COLUMN updated_at timestamptz,
 ADD COLUMN revision int NOT NULL DEFAULT 1, ADD COLUMN history jsonb NOT NULL DEFAULT '[]';
CREATE INDEX project_label ON projects(user_id,lower(name));
CREATE INDEX investment ON activities(user_id,project,day) WHERE NOT cancelled;
ALTER TABLE activities ADD UNIQUE(user_id,id);
CREATE TABLE ideas (
 id bigserial PRIMARY KEY,user_id int NOT NULL REFERENCES users,
 project_id int,activity_id bigint,source_ref text NOT NULL,origin text NOT NULL,
 original text NOT NULL,notes text[] NOT NULL DEFAULT '{}',adviser text,
 stage text NOT NULL DEFAULT 'captured' CHECK(stage IN
 ('captured','exploring','assessed','prioritised','ready','in progress','in review','delivered','measuring','parked','archived')),
 review_on date,revision int NOT NULL DEFAULT 1,history jsonb NOT NULL DEFAULT '[]',
 assessment jsonb,confirmed_result text,created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(), UNIQUE(user_id,source_ref),
 FOREIGN KEY(user_id,project_id) REFERENCES projects(user_id,id),
 FOREIGN KEY(user_id,activity_id) REFERENCES activities(user_id,id)
);
CREATE INDEX backlog ON ideas(user_id,project_id,stage,updated_at DESC);
ALTER TABLE engineering_jobs ADD UNIQUE(user_id,id);
CREATE TABLE incidents (
 id bigserial PRIMARY KEY,user_id int NOT NULL REFERENCES users,project_id int NOT NULL,
 component text NOT NULL, symptom text NOT NULL,first_seen timestamptz NOT NULL,last_seen timestamptz NOT NULL,
 occurrences int NOT NULL,sample int NOT NULL,revision int NOT NULL DEFAULT 1,
 status text NOT NULL DEFAULT 'open' CHECK(status IN ('open','recovering','resolved')),
 job_id bigint,UNIQUE(user_id,project_id,component,symptom),
 FOREIGN KEY(user_id,project_id) REFERENCES projects(user_id,id),
 FOREIGN KEY(user_id,job_id) REFERENCES engineering_jobs(user_id,id)
);
CREATE INDEX usage_window ON ai_usage(user_id,created_at);
DO $$
DECLARE t text;
BEGIN
 FOREACH t IN ARRAY ARRAY['ideas','incidents'] LOOP
 EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY',t);
 EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY',t);
 EXECUTE format('CREATE POLICY owner_only ON %I TO aurora_app USING(user_id=aurora_uid()) WITH CHECK(user_id=aurora_uid())',t);
 EXECUTE format('GRANT SELECT,INSERT,UPDATE ON %I TO aurora_app',t);
 END LOOP;
END$$;
GRANT DELETE ON ideas TO aurora_app;
GRANT USAGE ON SEQUENCE ideas_id_seq,incidents_id_seq TO aurora_app;
