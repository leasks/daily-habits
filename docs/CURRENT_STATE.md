# Daily Habits before Aurora (ae062fd)

The only HTTP routes were FastAPI GET / and POST /webhooks/telegram. A synchronous psycopg upsert remembered the first sender, then an in-process BackgroundTask classified leadership vs goals or used pending intraday/eod state. No allowlist, private-chat check, shared webhook secret or durable replay existed. JOB_SECRET was unused. A lost task after HTTP 200 lost work. No Python tests, CI, AGENTS.md or deployment manifest were present. Baseline unittest discovery ran zero tests.

Check-ins and reflections upserted by server date. Intraday goal_updates preserved original goals. Coaching used recent history, memories and OpenAI Responses prompts. Telegram escaped Markdown to HTML but splitting markup could break it. Separate CLI jobs broadcast to every Telegram user and generated weekly memories without deduplication. README's positional ping differed from --mode. TEST_MODE stubs returned no DB rows. Raw provider errors could leak data. Old variables included DATABASE_URL, TELEGRAM_BOT_TOKEN, OPENAI_API_KEY, JOB_SECRET, LLM_MODEL and TEST_MODE.

Migration 001 added pending type, 002 sender, 003 forced RLS with a permissive app-wide policy, 004 goal updates (missing from README). app had broad grants. Preserve these tables and IDs, isolate imported roles and restrict the new login to the bound owner. Don't replay schema.sql on production. See RENDER_MIGRATION.md.

History includes early acknowledgement (25c3712), goal updates (9e1f846), leadership (dbb9fa9) and formatting (ee5f0bf). No Render manifest or Render-labelled commit found. Recover schedules and host from operator records. Retain the prompts, schema and framework, replacing unsafe broadcast and external-call paths.
