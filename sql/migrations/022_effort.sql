-- Existing owner RLS and table grants apply to these additive fields.
ALTER TABLE activities
 ADD COLUMN effort_kind text CHECK(effort_kind IN
 ('strength','run','other','study','discussion','coaching','spectator','planned',
 'hypothetical','negated','ongoing','uncertain')),
 ADD COLUMN effort_source text CHECK(effort_source IN ('dispatcher','owner')),
 ADD CONSTRAINT effort_provenance CHECK ((effort_kind IS NULL) = (effort_source IS NULL));
-- Preserve the Day 15 policy for all previous rules and older writers.
ALTER TABLE objective_rules ADD COLUMN estimate_policy text NOT NULL DEFAULT 'exclude'
 CHECK(estimate_policy IN ('exclude','include','automatic'));
