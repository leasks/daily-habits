-- Existing rows retain their original evidence. Estimates never populate the
-- confirmed interval, even if the application is rolled back.
ALTER TABLE activities
 ADD COLUMN timing_precision text CHECK(timing_precision IN ('explicit','relative','estimated','window','duration','unknown')),
 ADD COLUMN time_window text,
 ADD COLUMN reminder_at timestamptz,
 ADD COLUMN estimate_start timestamptz,
 ADD COLUMN estimate_end timestamptz,
 ADD COLUMN relation text CHECK(relation IN ('overlap','inside','after')),
 ADD COLUMN related_id bigint REFERENCES activities(id),
 ADD CHECK (estimate_end > estimate_start),
 ADD CHECK (related_id <> id),
 ADD CHECK ((relation IS NULL) = (related_id IS NULL));
CREATE INDEX activities_related ON activities(user_id,related_id) WHERE related_id IS NOT NULL;
