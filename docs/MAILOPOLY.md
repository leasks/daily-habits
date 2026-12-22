# Mailopoly on Ubuntu

**Keep message search and scheduled sync disabled until the operator checks below pass.** Aurora uses a separate developer credential. A ChatGPT connection supplies no authorisation to the Mac mini. Workday capture needs neither a Mailopoly key nor its SDK.

## Official documentation review · 22 December 2026

All three requested guides returned HTTP 200. This was a review of public documentation and connector schemas. We made no requests to the live MCP endpoint or a personal account.

| Source | What it confirms | What Aurora does |
|---|---|---|
| [Email for AI agents](https://www.mailopoly.com/email-for-ai-agents/) and [Connect](https://www.mailopoly.com/connect/) | One connection can cover every linked mailbox and messaging channel. Individual-account search is supported. | Send one selected address per search. Require an explicit mailbox and an email source on every returned item. |
| [Any agent, script or scheduled job](https://www.mailopoly.com/agents/any-agent/) and [MCP setup](https://www.mailopoly.com/mcp/) | The endpoint is https://mcp.mailopoly.com over Streamable HTTP. Browserless jobs can use a developer API key in the Authorization header. OAuth 2.1 is also available. Switchboard registration needs change permission. | Use the Python MCP SDK and only that origin, with optional trailing slash. No redirects, environment proxies, OAuth fallback, agent registration, wake scripts or webhooks. The alternate support URL is outside the allowlist. |
| [AI email access](https://www.mailopoly.com/security/ai-email-access/) | Reading, making changes and sending are separate grants. Assistant connections can be inspected and revoked under Settings → Security → Connected AI assistants. Mailopoly itself uses internal and third-party AI. | Require reading only and a personal-only account. Aurora does no additional email AI processing. Confirm revocation for the specific developer key separately. |
| [Mailopoly reference](https://www.mailopoly.com/llms-full.txt) | The connection is included with an active subscription or trial. Tool calls are audit-logged. | Check entitlement before diagnosis. Keep outgoing queries limited to account and window filters. |

**What the guides leave open.** They specify the Authorization header without spelling out the developer key prefix. Aurora uses `Authorization: Bearer <key>` from the assignment. Confirm that exact form, read-only key availability and revocation with Mailopoly before entering a real key. No alternate authentication scheme will be tried. A read-only permission description alone cannot establish how each search affects unread state. The guides do not publish complete tool schemas or promise that indexed search returns a mailbox address on every row.

## Tool and data checks

The installed Mailopoly Inbox connector declarations describe the following two tools. These are evidence for the adapter design. The standalone MCP server must also advertise compatible tools at runtime. The Python SDK validates advertised output schemas when provided. Aurora additionally validates required fields and coverage. The synthetic transport test uses SDK 1.30.0 with an HTTPX mock.

| Permitted tool | Scope and checks |
|---|---|
| `list_email_accounts` | No arguments. Accept only `kind=mailbox` and a valid address. Reject duplicate mailbox addresses. Only active or connected selected mailboxes with no explicit sync or permission failure qualify. The private accounts command can display unselected mailbox addresses. |
| `search_emails` | Require the search attestation and an exact selected address. Send an empty query, UTC start and end dates, oldest sort, offset and limit up to 50. Reject missing or mismatched account, missing or non-email source, app context, live-provider rows, ignored filters, coverage gaps and invalid pagination. |

All other tools are denied, including detail reads that can return attachment text. Aurora never follows a suggested next call. No deep search, write, mark-read, task, link, attachment or messaging operation is issued. The service may independently search outside the index. Refusing those results cannot prevent upstream processing. A key may cover the whole connected estate. Never use an estate containing employer systems. Aurora cannot determine whether an address is personal.

## Operator verification

1. Confirm the credential requirements above. If read-only scope, Bearer format or personal-only access cannot be established, keep Mailopoly off. Do not grant making changes or sending to resolve a failed check.
2. Follow [the handover](../DAY_THREE_HANDOVER.md) to install the SDK and configure the key. Keep MAILOPOLY_SCHEDULED and MAILOPOLY_SEARCH_VERIFIED false. Use email-status and email-accounts privately, then set MAILOPOLY_ALLOWED_ACCOUNTS to exact comma-separated personal addresses.
3. Run email-status again. It contacts the server for tool discovery and account health, then locally validates two representative pages against the advertised input schema. Expect **compatible inputs only**. No message search runs. A missing tool, incompatible schema or unavailable mailbox needs investigation before continuing.
4. Independently test search_emails with a trusted operator-controlled MCP client and a personal test mailbox containing synthetic messages. Record the read flags and folders first. Use an empty query, one account, start_date and end_date inside indexed history, timezone UTC, sort_order oldest, limit 1 and offset 0 then 1. Verify distinct IDs, total_count, offset, indexed_history_start, a matching account, source=email, sender_email, subject and timezone-aware date. Check sent and received examples and a known unread message. Verify no read flag or folder changes, no account spill and no unexpected provider retrieval. Aurora keeps searches blocked during this check.
5. Only after success set MAILOPOLY_SEARCH_VERIFIED=true. Preview, compare the counts, run one manual sync, verify the records and enable scheduling last. Stop on ambiguity. Never paste private payloads or credentials into support messages.

## Progress and recovery

The default first window spans seven UTC dates. Further windows overlap the previous successful checkpoint by at least 24 hours. Each validated page and its next offset commit together. A partial page budget continues after five minutes. An interrupted run resumes the fixed window. A complete run normally waits 60 minutes. Failures back off from five minutes to six hours. A PostgreSQL session lock serialises syncs. The default cap is 50 rows per run across accounts. Search results can shift between offsets. Cursors cannot guarantee a complete history.

Unexpected schemas, missing addresses, mismatched mailboxes, ignored filters, index gaps, incomplete coverage, untrusted rows or provider errors block checkpoint advancement. Never interpret zero results as proof of absence. If the server omits per-row account, rejects the empty query or reports an index newer than your window, leave scheduling off. Inspect current schemas and narrow the initial lookback where appropriate. Never relax the account check. Restart with cleared cursors only after reviewing the destructive purge below.

To stop retrieval, set MAILOPOLY_SCHEDULED=false and MAILOPOLY_ENABLED=false with sudoedit, restart the worker and revoke the key at source. An in-flight tick can finish. Remove the stored key. Recheck the attestation before replacing a key or changing the estate. For immediate revocation use the provider first.

Temporary subjects expire after MAILOPOLY_RETENTION_DAYS (30 by default). To remove **all** local imported sources, cursors and tentative requests, information and potential promises, disable retrieval first. Run only when deletion is intended.

```bash
cd /opt/aurora
sudo -u aurora .venv/bin/python -m app.cli email-purge DELETE
```

Confirmed and other managed follow-up records, dismissals, sender preferences, conversation excerpts, Telegram history and backups have separate lifetimes. Re-enabling starts a fresh lookback. See [email intelligence](EMAIL_INTELLIGENCE.md) for interpretation and [privacy](PRIVACY.md) for residual risks.
