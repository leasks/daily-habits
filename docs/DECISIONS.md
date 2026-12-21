# Decisions and rationale

1. Use a single-owner modular monolith. PostgreSQL transactions and RLS provide durable state without another queue or vector service. Private polling suits a home network.
2. Week 1 acknowledged insert IDs before background labelling. Day 2 renders useful replies from persisted evidence inside the activity transaction. Delayed classification stays silent. Explicit advice uses bounded, optional provider work outside transactions.
3. Keep conversation subjects separate from durable facts. An expired subject cannot silently fall back to the newest activity. Approval changes local records only. Explicit modes override defaults. Unknown time stays unknown.
4. Host Git and live code separately. Validate a remote commit archive as the operator. Recheck its manifest before privileged use. Preserve the venv and schedules. Refuse mismatched dependencies and customised service definitions. A new dependency set needs a separately tested deployment path.
5. Schema 8 adds owner-scoped tables and backwards-compatible columns. Keep a code snapshot for rollback and never roll back the database automatically. Git tags and merges remain operator decisions.
