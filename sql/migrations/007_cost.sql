ALTER TABLE ai_usage ADD COLUMN estimated_usd numeric CHECK (estimated_usd>=0);
ALTER TABLE ai_usage ADD COLUMN audio_seconds numeric;
