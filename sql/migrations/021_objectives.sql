ALTER TABLE activities ADD COLUMN ongoing_effort boolean NOT NULL DEFAULT false;
CREATE TABLE weekly_outcomes (
 id bigserial PRIMARY KEY, user_id int NOT NULL REFERENCES users,
 week date NOT NULL, title text NOT NULL CHECK(length(title) BETWEEN 1 AND 180),
 adviser text NOT NULL, parent_ref text, revision int NOT NULL DEFAULT 1,
 status text NOT NULL DEFAULT 'open' CHECK(status IN ('open','done','deferred','dropped')),
 history jsonb NOT NULL DEFAULT '[]', UNIQUE(user_id,week,title)
);
CREATE TABLE objective_rules (
 user_id int NOT NULL REFERENCES users, target text NOT NULL,
 version int NOT NULL CHECK(version>0), subject_revision text NOT NULL,
 first_day date NOT NULL, last_day date CHECK(last_day>=first_day),
 measure text NOT NULL CHECK(measure IN ('baseline','count','frequency','minutes','cumulative','consecutive','qualifying','milestone','owner','subjective','later','never')),
 evidence text NOT NULL CHECK(evidence IN ('strength','run','project','owner')),
 trial_id bigint, project_id int, threshold int CHECK(threshold>0), periods int CHECK(periods>0),
 automatic boolean NOT NULL DEFAULT false, exclude_leave boolean NOT NULL DEFAULT false,
 activity_floor bigint NOT NULL DEFAULT 0, agreed_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(user_id,target,version),
 FOREIGN KEY(user_id,project_id) REFERENCES projects(user_id,id)
);
CREATE TABLE objective_links (
 user_id int NOT NULL REFERENCES users, target text NOT NULL, target_revision text NOT NULL,
 rule_version int NOT NULL, activity_id bigint NOT NULL, source_revision text NOT NULL,
 day date NOT NULL, contribution int CHECK(contribution>=0),
 classification text NOT NULL CHECK(classification IN ('possible','measured','friction')),
 decision text CHECK(decision IN ('done','progress','reject','later','stop','undo')),
 decided_at timestamptz,
 PRIMARY KEY(user_id,target,target_revision,rule_version,activity_id,source_revision),
 FOREIGN KEY(user_id,activity_id) REFERENCES activities(user_id,id) ON DELETE CASCADE
);
CREATE INDEX objective_activity ON objective_links(user_id,activity_id);
DO $$
DECLARE t text;
BEGIN
 FOREACH t IN ARRAY ARRAY['weekly_outcomes','objective_rules','objective_links'] LOOP
 EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY',t);
 EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY',t);
 EXECUTE format('CREATE POLICY owner_only ON %I TO aurora_app USING(user_id=aurora_uid()) WITH CHECK(user_id=aurora_uid())',t);
 EXECUTE format('GRANT SELECT,INSERT,UPDATE ON %I TO aurora_app',t);
 END LOOP;
END$$;
GRANT USAGE ON SEQUENCE weekly_outcomes_id_seq TO aurora_app;
