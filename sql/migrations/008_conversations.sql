CREATE TABLE conversation_turns(
 user_id int NOT NULL REFERENCES users, ref text NOT NULL,
 serial bigserial, occurred timestamptz NOT NULL, incoming_id bigint, sent_ids bigint[] DEFAULT '{}',
 message text, response text, subject jsonb NOT NULL, latency_ms int,
 PRIMARY KEY(user_id,ref)
);
CREATE INDEX recent_turns ON conversation_turns(user_id,occurred DESC);
CREATE TABLE knowledge(
 id bigserial PRIMARY KEY, user_id int NOT NULL REFERENCES users,
 kind text NOT NULL, content text NOT NULL, active boolean DEFAULT true,
 expires date, created_at timestamptz DEFAULT now(),
 UNIQUE(user_id,kind,content)
);
ALTER TABLE outbox ADD COLUMN turn_ref text;
ALTER TABLE automation_opportunities ADD COLUMN investigation jsonb NOT NULL DEFAULT '{}';
ALTER TABLE automation_opportunities ADD COLUMN suggested date;
ALTER TABLE automation_opportunities ADD COLUMN revisit date;
ALTER TABLE interpretation_queue ADD COLUMN notified boolean DEFAULT false;
ALTER TABLE ai_usage ADD COLUMN completed boolean DEFAULT false;
UPDATE ai_usage SET completed=true WHERE result IS NOT NULL OR tokens IS NOT NULL;
ALTER TABLE conversation_turns ENABLE ROW LEVEL SECURITY;
ALTER TABLE conversation_turns FORCE ROW LEVEL SECURITY;
ALTER TABLE knowledge ENABLE ROW LEVEL SECURITY;
ALTER TABLE knowledge FORCE ROW LEVEL SECURITY;
CREATE POLICY owner_turns ON conversation_turns TO aurora_app USING(user_id=aurora_uid()) WITH CHECK(user_id=aurora_uid());
CREATE POLICY owner_facts ON knowledge TO aurora_app USING(user_id=aurora_uid()) WITH CHECK(user_id=aurora_uid());
GRANT SELECT,INSERT,UPDATE,DELETE ON conversation_turns,knowledge TO aurora_app;
GRANT USAGE ON SEQUENCE conversation_turns_serial_seq,knowledge_id_seq TO aurora_app;
GRANT SELECT ON aurora_versions TO aurora_app;
ALTER TABLE conversation_turns ADD COLUMN fallback boolean DEFAULT false;
