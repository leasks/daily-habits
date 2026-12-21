\set ON_ERROR_STOP on
BEGIN;
INSERT INTO users(channel,channel_user_id,telegram_from_id)
VALUES ('telegram', :'owner_id', :'owner_id') ON CONFLICT(channel,channel_user_id) DO NOTHING;
INSERT INTO aurora_owner(user_id,telegram_id)
SELECT id, :'owner_id'::bigint FROM users WHERE channel='telegram' AND channel_user_id=:'owner_id'
 AND (telegram_from_id IS NULL OR telegram_from_id=:'owner_id')
ON CONFLICT(singleton) DO NOTHING;
SELECT EXISTS(SELECT FROM aurora_owner WHERE telegram_id=:'owner_id'::bigint) AS valid \gset
\if :valid
COMMIT;
\else
ROLLBACK;
\echo Owner mismatch - verify historical registration
DO $$ BEGIN RAISE EXCEPTION 'owner mismatch'; END $$;
\endif
