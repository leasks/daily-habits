# Architecture

In 0.15.2 [scheduled processing](SCHEDULER_HEALTH.md) uses owner transactions and nested savepoints. The independent worker checks heartbeat age. [Test and release verification](TEST_WORKSPACE.md) share a guarded ordinary-user workspace and short private sockets. The production service and PostgreSQL settings are unchanged.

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

Personal log IDs deduplicate retries. Activities use source plus reference and fragment index. Processing, edits, reply enqueue and completion commit together. A crash during send can duplicate a reply if Telegram accepted it before PostgreSQL recorded success. No Telegram exactly-once guarantee. Outbox attempts each part up to five times. Processing failures retry twice after the initial attempt. After that inspect the queue and resend if necessary. A slow provider can delay the single downstream consumer. Polling runs concurrently. Database calls use bounded synchronous psycopg transactions with no network awaits inside.

The administrator owns schema and singleton mapping. The OS account aurora uses socket peer authentication as login aurora inheriting the restricted aurora_app group. Every data transaction sets a local Telegram ID and checks it against the admin mapping. RLS denies other owners, including legacy check-ins and outputs. This is a single-owner installation. Protect the OS account and DB superuser. Historical tables are readable but no longer the write path. The old global grants and broadcast jobs are inappropriate for standalone use. Only use sql/migrate.sql and sql/bind.sql via the scripts.

## Interpretation and reviews

London dates are calculated with zoneinfo. Timed intervals use UTC, clip at local midnight and assign overlaps to earliest start then lowest ID. Ambiguous clocks require clarification. Durations without start times appear separately and may overlap. Never add those figures to timed totals. Missing time is unknown. Calendar plans stay out of totals until confirmed. Manual corrections write an event and support last-change undo. Category changes teach an exact topic preference.

Deterministic rules handle common UK phrases, multiple clauses, commands and a small set of questions. Unclassified notes can receive a validated, inferred label asynchronously. AI never supplies SQL, executable commands, durations or attendance. Optional /coach uses role-specific prompts on the question plus bounded relevant context. It does not reproduce historical questionnaires or memory updates.

Weekly review considers seven local dates and looks back up to 56 days for repetition. Pattern groups include reports, weekly figures, availability, email and information searches. Other topics use normalised words. Rank by scenario minutes then friction. Show one actionable proposal plus protected time. A trial assumes 25% of the larger of the timed union and the largest eligible duration without confirmed times, truncated to whole minutes and multiplied by 52 for a year. Estimates are not additive. Unknown effort, cognitive burden, payback and verified savings stay unknown. Approval only changes state. No action runs automatically.

## Day 2 conversation path

```mermaid
sequenceDiagram
    participant T as Telegram
    participant W as Worker
    participant P as PostgreSQL
    participant A as OpenAI
    T->>W: Private message or reply
    W->>P: Commit allowed payload and next offset
    W->>P: Read bounded subject, facts and evidence
    alt Log, correct, recall or query
        W->>P: Commit changes, turn and response together
    else Advice or coaching
        W->>P: Persist turn and reserve spend
        W->>A: Bounded request outside transaction
        W->>P: Cache result and enqueue reply
    end
    W->>T: Deliver next plain text part
    W->>P: Save Telegram ID and remaining suffix
```

A transaction advisory lock serialises owner turns. Delivery uses a separate session lock. Message IDs connect replies to previously sent chunks or incoming messages. Calendar plans are retrieved locally for summaries. They never go into AI context. Structured advice is limited to approved response choices. Explicit /coach produces free text and should be treated as advice. See [memory](MEMORY.md) and [response policy](CONVERSATIONAL_INTELLIGENCE.md).

## Day 3 inputs

```mermaid
flowchart LR
  Tick[Minute timer] --> Brief[Local summaries and optional prompt]
  Tick -->|after commit, opt in| Sync[Mailopoly session lock]
  Sync -->|account list and indexed search| MCP[Python MCP client]
  MCP --> Filter[Validate scope and coverage]
  Filter -->|one transaction per page| DB[(Sources, follow-ups and offset)]
  DB --> Brief
  Calendar[Calendar plans] --> Brief
  Inbox[Private Telegram inbox] -->|text, transcript or callback| Work[Local debrief parser and check-in state]
  Work --> Activities[(Observed activities)]
  Activities --> Brief
  Brief --> Outbox[Durable Telegram outbox]
```

Migration 009 adds forced owner policies on work_checkins, email_sources, email_progress and follow_ups, plus nullable work attributes and an outbox keyboard. Existing IDs and data remain in place. The sync lock is distinct from calendar, conversation and polling locks. Provider calls happen outside transactions. A failed search cannot roll back scheduled summaries. Follow-ups are separate from manual commitments and share a review surface. No mailbox text enters model prompts. No external action follows from an observation.

## Day 4 conversation path

The [routing audit](AI_ARCHITECTURE_AUDIT.md) supersedes earlier advice descriptions for enhanced modes. app/activities.py handles controls, known facts and local capture. app/personal.py owns interviews, hypotheses and trials. app/reasoning.py selects a bounded evidence packet and validates a strict Answer. app/worker.py separates PostgreSQL transactions from provider awaits and records final delivery. app/ai.py authorises spend and reconciles successful priced usage. app/intelligence.py reports content-free decisions and costs.

Migration 010 extends activities, knowledge and ai_usage. Forced owner policies protect reply_metrics and experiments. The restore rehearsal includes both. No new queue service, required package or timer. Scheduled synthesis reads independent permitted evidence in the worker. app/email_verify.py has no database connection. Only a separately confirmed probe may test indexed search before normal search is verified.

## Day 4.1 timing and interaction

The Telegram ingress timestamp is the original message date. The local registry routes owner commands and recognised phrases before external reasoning. Domain handlers retain permission and confirmation checks. Separate owner preferences select the amount of interaction, response style and AI processing. No model or imported text can supply a button action. See [menu operations](TELEGRAM_MENU.md).

Activities retain their IDs. Migration 011 adds nullable precision, estimate endpoints, window, relationship, linked ID and commitment reminder time. Existing table grants and forced RLS still apply. No additional restore table is needed. Elapsed time uses UTC instants, including values loaded in another database session time zone. Local date boundaries and wall clocks use Europe/London by default. [Reconciliation](ACTIVITY_RECONCILIATION.md) explains the eligibility and accounting rules.

A transaction stores the keyboard and nonce-indexed actions on the conversation turn. The normal outbox sends the keyboard on the last chunk and records the returned message ID. A callback acquires the same advisory lock as text, checks the delivered private message and expiry, then consumes the keyboard and records the next turn atomically. Record buttons compare the row transaction ID and latest activity event. Old Undo buttons cannot undo a different event. A typed reply retires an outstanding review question. Telegram acknowledgements and optional message edits occur outside the transaction. A transport retry can still duplicate a displayed message. Its nonce can only be consumed once.

An explicit one-hour commitment reminder records reminder_at through the existing event history. The minute timer checks outstanding commitments, quiet hours and the daily limit, then clears the request and enqueues a bounded reminder in one transaction. No new timer or public endpoint is required.

## Day 5 · schema 12

```mermaid
flowchart LR
  Tick[Existing minute timer] --> Lock[Owner transaction]
  Chat[Text and verified buttons] --> Lock
  Lock --> Facts[Commitments, protected hours and selected local observations]
  Facts --> Issues[(Attention by source)]
  Lock --> Plans[(Dated plans and confirmed decisions)]
  Issues --> Policy[Eligibility, cooldown and shared cap]
  Plans --> Brief[Local factual briefing]
  Policy --> Out[(Private outbox)]
  Brief --> Out
  Out --> Gate[Worker rechecks permissions and evidence]
  Gate -->|optional, bounded| Synthesis[Separate approved evidence only]
  Synthesis --> Gate2[Check again]
  Gate --> Gate2
  Gate2 --> Telegram[Private delivery]
  Telegram -->|final receipt| State[Surface and count]
```

Migration 012 adds forced owner policies to attention, proactive_runs, daily_plans and decisions. Existing commitments gain nullable due_at and waiting and muted flags. experiments gains a measurement snapshot. No historical dates are guessed. Restore verification includes all four tables. The normal owner transaction precedes source selection, schedule reservation and outbox creation. The worker checks a digest of regenerated scheduled content before sending, with a separate hash for model evidence. No provider await holds a transaction. See [attention](ATTENTION_QUEUE.md) and [delivery](PROACTIVE_ENGINE.md).

## Day 6 · optional commissioning

~~~mermaid
flowchart LR
    Owner[Private Telegram] --> Nonce[Delivered action and reviewed revision]
    Nonce --> DB[(PostgreSQL engineering_jobs)]
    Timer[Optional minute timer] --> Dispatcher[Aurora dispatcher]
    SSH[Owner starts approved ID] --> Dispatcher
    Dispatcher --> DB
    Dispatcher <-->|Narrow Unix socket| Runner[Single-use aurora-builder service]
    Mirror[Approved local bare repository] --> Runner
    Runner -->|Private subscription socket| Client[Systemd client root with standalone native Codex sandbox]
    Identity[Private Codex login] --> Client
    Client --> Subscription[Official ChatGPT provider]
    Client -->|Proposed text replacements| Check
    Runner -->|api_key| Jail[Disconnected Codex workspace]
    Jail --> Gateway[Per-job Responses gateway]
    Gateway --> API[OpenAI API]
    Runner --> Check[Independent diff and optional isolated tests]
    Check --> Files[Private report and patch]
    DB --> Morning[Existing morning briefing]
    DB --> Trial[Owner adoption and experiment]
    Leave[(Holidays)] --> TimerPolicy[Queue and delivery checks]
    TimerPolicy --> Dispatcher
    TimerPolicy --> Morning
~~~

The dispatcher commits the claim before connecting. It holds no transaction over the builder run. One revision is one queue row. The runner independently checks the local project definition and commit, then asks for a fresh go signal. No model action or network callback can create approval. See [scheduling](OVERNIGHT_WORK.md) and [threat model](BUILDER_SECURITY.md).

## Day 7 · optional read-only Ledger

~~~mermaid
flowchart LR
    DB[(Owner RLS)] -->|Read-only snapshot| Refresh[Two-minute timer as aurora]
    Refresh -->|Atomic bounded projection| Data[Private runtime report]
    Data --> Web[Dynamic web user on loopback]
    Browser[Owner browser] <-->|Authenticated over SSH tunnel| Web
~~~

The worker has no dependency on Ledger. The server reads one short-lived report per authenticated request. It renders only local CSS, SVG and escaped HTML. The timer is independent of the regular jobs tick. See [security](LEDGER_SECURITY.md) and [metrics](LEDGER_METRICS.md).
