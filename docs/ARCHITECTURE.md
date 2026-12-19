# Architecture

```mermaid
flowchart LR
  TG[Private Telegram chat] -->|getUpdates| W[Async worker]
  TG -. optional .-> F[FastAPI secret webhook]
  W --> A[Owner filter]
  F --> A
  A --> I[(PostgreSQL inbox + offset)]
  I --> D[Interpret and dispatch]
  D --> L[(Activity history and promises)]
  D --> Q[Budgeted AI queue]
  Q --> O[OpenAI]
  O --> L
  C[ICS or read-only CalDAV] -->|plans| L
  T[systemd timers] --> R[Daily and weekly reviews]
  L --> R
  R --> B[(Outbox)]
  D --> B
  B --> W
  W -->|sendMessage| TG
```

## Boundaries and recovery

The worker owns a session advisory lock. A poll batch and next offset commit together before the next getUpdates acknowledges the batch. Only the allowed private sender can enter the inbox. Other updates advance the cursor without recording content. The cursor expires after six idle days because Telegram can randomise IDs after a week. Keep the same bot identity. A new bot requires a separate reviewed database or ID migration. Telegram's retention limits still apply during long outages.

Personal log IDs deduplicate retries. Activities use source plus reference and fragment index. Processing, edits, reply enqueue and completion commit together. A crash during send can duplicate a reply if Telegram accepted it before PostgreSQL recorded success. No Telegram exactly-once guarantee. Outbox retries five times. Processing failures retry twice after the initial attempt. After that inspect the queue and resend if necessary. A slow provider can delay the single downstream consumer. Polling runs concurrently. Database calls use bounded synchronous psycopg transactions with no network awaits inside.

The administrator owns schema and singleton mapping. The OS account aurora uses socket peer authentication as login aurora inheriting the restricted aurora_app group. Every data transaction sets a local Telegram ID and checks it against the admin mapping. RLS denies other owners, including legacy check-ins and outputs. This is a single-owner installation. Protect the OS account and DB superuser. Historical tables are readable but no longer the write path. The old global grants and broadcast jobs are inappropriate for standalone use. Only use sql/migrate.sql and sql/bind.sql via the scripts.

## Interpretation and reviews

London dates are calculated with zoneinfo. Timed intervals use UTC, clip at local midnight and assign overlaps to earliest start then lowest ID. Ambiguous clocks stay unplaced. Durations without start times appear separately and may overlap. Never add those figures to timed totals. Missing time is unknown. Calendar plans stay out of totals until confirmed. Manual corrections write an event and support last-change undo. Category changes teach an exact topic preference.

Deterministic rules handle common UK phrases, multiple clauses, commands and a small set of questions. Unclassified notes can receive a validated, inferred label asynchronously. AI never supplies SQL, executable commands, durations or attendance. Optional /coach uses the original prompt styles on provided text only. It does not reproduce historical questionnaires or memory updates.

Weekly review considers seven local dates and looks back up to 56 days for repetition. Pattern groups include reports, weekly figures, availability, email and information searches. Other topics use normalised words. Rank by scenario minutes then friction. Show one actionable proposal plus protected time. A trial assumes 25% of the larger of the timed union and one largest unplaced duration, truncated to whole minutes and multiplied by 52 for a year. Estimates are not additive. Unknown effort, cognitive burden, payback and verified savings stay unknown. Approval only changes state. No action runs automatically.
