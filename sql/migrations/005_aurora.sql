-- Provision aurora_app as a restricted group BEFORE migrating.
CREATE TABLE aurora_owner (
 singleton boolean PRIMARY KEY DEFAULT true CHECK(singleton),
 user_id int UNIQUE NOT NULL REFERENCES users, telegram_id bigint NOT NULL CHECK(telegram_id>0)
);
GRANT SELECT ON aurora_owner TO aurora_app;
CREATE TABLE projects (
 id serial PRIMARY KEY,user_id int NOT NULL REFERENCES users,name text NOT NULL, UNIQUE(user_id,name)
);
CREATE TABLE activities (
 id bigserial PRIMARY KEY,user_id int NOT NULL REFERENCES users,
 source_type text NOT NULL,source_ref text NOT NULL,original_text text,
 title text NOT NULL,description text,day date NOT NULL,
 start_at timestamptz,end_at timestamptz, minutes int CHECK(minutes>=0),
 category text NOT NULL,project text,energy text,enjoyment boolean,frustration boolean,
 perceived_value text,frequency text,automation boolean,delegation boolean,
 confidence text, status text NOT NULL CHECK(status IN ('CONFIRMED','OBSERVED','INFERRED','PLANNED')),
 kind text NOT NULL,topic text NOT NULL,cancelled boolean NOT NULL DEFAULT false,
 all_day boolean NOT NULL DEFAULT false,modified timestamptz,
 created_at timestamptz DEFAULT now(),updated_at timestamptz DEFAULT now(),
 UNIQUE(user_id,source_type,source_ref),CHECK(end_at>=start_at)
);
CREATE INDEX activities_day ON activities(user_id,day);
CREATE TABLE activity_events (
 id bigserial PRIMARY KEY,user_id int NOT NULL REFERENCES users,activity_id bigint REFERENCES activities,
 action text NOT NULL,previous jsonb,undone boolean DEFAULT false,created_at timestamptz DEFAULT now()
);
CREATE TABLE personal_logs (
 user_id int NOT NULL REFERENCES users,update_id bigint NOT NULL,payload jsonb,
 received timestamptz NOT NULL,processed boolean DEFAULT false,attempts int DEFAULT 0,
 retry_at timestamptz DEFAULT now(), PRIMARY KEY(user_id,update_id)
);
CREATE TABLE commitments (
 user_id int NOT NULL REFERENCES users, activity_id bigint PRIMARY KEY REFERENCES activities,
 due date, done boolean DEFAULT false
);
CREATE TABLE automation_opportunities (
 user_id int NOT NULL REFERENCES users,topic text NOT NULL,details jsonb NOT NULL,
 status text DEFAULT 'IDENTIFIED' CHECK(status IN ('IDENTIFIED','INVESTIGATING','APPROVED','IMPLEMENTED','MEASURING','VERIFIED','DISMISSED','DEFERRED')),
 verified_minutes int,updated_at timestamptz DEFAULT now(),PRIMARY KEY(user_id,topic)
);
CREATE TABLE user_preferences (
 user_id int NOT NULL REFERENCES users,key text NOT NULL,value text NOT NULL,PRIMARY KEY(user_id,key)
);
CREATE TABLE integration_sync_state (
 user_id int NOT NULL REFERENCES users,name text NOT NULL,cursor_value bigint,updated_at timestamptz DEFAULT now(), PRIMARY KEY(user_id,name)
);
CREATE TABLE scheduled_job_runs (
 user_id int NOT NULL REFERENCES users, job text NOT NULL,day date NOT NULL, created_at timestamptz DEFAULT now(),PRIMARY KEY(user_id,job,day)
);
CREATE TABLE ai_usage (
 user_id int NOT NULL REFERENCES users,ref text NOT NULL,model text NOT NULL,
 reserved_usd numeric NOT NULL,tokens int,result jsonb, created_at timestamptz DEFAULT now(), PRIMARY KEY(user_id,ref)
);
CREATE TABLE outbox (
 id bigserial PRIMARY KEY,user_id int NOT NULL REFERENCES users, body text,
 attempts int DEFAULT 0,retry_at timestamptz DEFAULT now(), sent_at timestamptz, created_at timestamptz DEFAULT now()
);
CREATE TABLE interpretation_queue (
 user_id int NOT NULL REFERENCES users, activity_id bigint PRIMARY KEY REFERENCES activities, attempts int DEFAULT 0,retry_at timestamptz DEFAULT now()
);
-- Restrictive policy also caps inherited permissive policies on legacy objects.
CREATE FUNCTION aurora_uid() RETURNS integer LANGUAGE sql STABLE AS $$
 SELECT user_id FROM public.aurora_owner
 WHERE telegram_id = nullif(current_setting('aurora.telegram_id',true),'')::bigint
$$;
DO $$
DECLARE t text; predicate text;
BEGIN
 FOREACH t IN ARRAY ARRAY['users','daily_checkins','daily_reflections','coach_outputs','memories',
 'projects','activities','activity_events','personal_logs','commitments','automation_opportunities',
 'user_preferences','integration_sync_state','scheduled_job_runs','ai_usage','outbox','interpretation_queue']
 LOOP
 predicate := CASE t WHEN 'users' THEN 'id = public.aurora_uid()'
 WHEN 'coach_outputs' THEN 'checkin_id IN (SELECT id FROM public.daily_checkins WHERE user_id=public.aurora_uid())'
 ELSE 'user_id = public.aurora_uid()' END;
 EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY',t);
 EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY',t);
 EXECUTE format('CREATE POLICY aurora_access ON %I TO aurora_app USING (true)',t);
 EXECUTE format('CREATE POLICY aurora_bound ON %I AS RESTRICTIVE TO aurora_app USING (%s) WITH CHECK (%s)',t,predicate,predicate);
 IF t IN ('users','daily_checkins','daily_reflections','coach_outputs','memories') THEN
 EXECUTE format('GRANT SELECT ON %I TO aurora_app',t);
 ELSE
 EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON %I TO aurora_app',t);
 END IF;
 END LOOP;
END$$;
GRANT USAGE ON SCHEMA public TO aurora_app;
GRANT USAGE ON SEQUENCE activities_id_seq,activity_events_id_seq,projects_id_seq,outbox_id_seq TO aurora_app;
