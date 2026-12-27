-- Additive under existing forced owner RLS. NULL participation on old rows
-- means no authoritative mapping. 'none' is an explicit negative.
ALTER TABLE activities
 ADD COLUMN mapping_source text NOT NULL DEFAULT 'historical'
 CHECK (mapping_source IN ('historical','owner','ai','local','import')),
 ADD COLUMN taxonomy text,
 ADD COLUMN participation text CHECK (participation IN ('none','unknown','run','walk','gym','ride','swim','football')),
 ADD COLUMN domains text[] NOT NULL DEFAULT '{}';
CREATE INDEX activity_mapping ON activities(user_id,day,mapping_source) WHERE NOT cancelled;
CREATE INDEX pending_turns ON conversation_turns(user_id,serial) WHERE subject ? 'unresolved';
