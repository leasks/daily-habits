-- Existing forced owner policies and grants apply to all new columns.
ALTER TABLE commitments ADD COLUMN window_start date, ADD COLUMN review_on date,
 ADD COLUMN adviser text CHECK (adviser IN ('family','fitness','learning','engineering','work','strategy'));
ALTER TABLE knowledge ADD COLUMN goal_outcome text CHECK(goal_outcome IN ('paused','achieved','abandoned'));
ALTER TABLE knowledge ADD COLUMN adviser text CHECK (adviser IN ('family','fitness','learning','engineering','work','strategy')),
 ADD COLUMN review_on date;
ALTER TABLE integration_sync_state ADD COLUMN coverage_from date, ADD COLUMN coverage_until date,
 ADD COLUMN selection_hash text;
