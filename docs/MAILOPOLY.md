# Mailopoly on Ubuntu

**Leave this integration disabled until the operator checks below pass.** Aurora uses a separate developer credential. A ChatGPT connection supplies no authorisation to the Mac mini. Workday capture needs neither a Mailopoly key nor its SDK.

## Evidence and limits

The Cloud proxy denied all three official pages with HTTP 403, including a second attempt outside the command sandbox. Review [Email for AI agents](https://www.mailopoly.com/email-for-ai-agents/), [Connect](https://www.mailopoly.com/connect/) and [Any agent](https://www.mailopoly.com/agents/any-agent/) before authorising the service. The requested public MCP URL and Bearer scheme remain **operator-supplied and unverified**. Only https://mcp.mailopoly.com with optional trailing slash is allowed. Aurora refuses alternate hosts including the support URL. Redirects, environment proxies and automatic MCP session deletion are disabled. If the official host, transport or scheme differs, stop and review the client.

The available Mailopoly Inbox connector declarations were inspected without any account call. They describe an account list, indexed search, optional inline searches outside the index, and detail reads that can include attachment text. They do not prove what the standalone server exposes or whether searches leave unread flags unchanged. A real Python MCP SDK 1.30.0 client negotiated a synthetic Streamable HTTP session using an HTTPX mock. The Ubuntu application discovers tools at runtime, checks inputs against advertised JSON schemas and requires compatible outputs.

| Permitted tool | Scope and checks |
|---|---|
| list_email_accounts | No arguments. Reads address and connection health. The private accounts command lists addresses, including potentially unselected ones. Only active or connected selected mailboxes with no explicit sync or permission failure qualify. |
| search_emails | Requires the search attestation and an exact selected address. Empty query, inclusive UTC date filters, oldest sort, offset and limit up to 50. Ignores no unsupported filter. No direct provider crawl is requested. |

Everything else is denied. No message detail, attachment, link, deep search, task, draft, send, mark-read or mailbox modification tool. An upstream search might independently consult a provider. Aurora refuses merged live rows and incomplete pages. Use a personal-only Mailopoly estate. Even a read-only key may cover the entire estate. Never authorise an estate with employer accounts or connected workplace applications. Aurora cannot identify your employer from a domain name.

## Operator verification

1. Verify current developer guidance, account scope, paid plan or rate limits, independent key revocation and the precise HTTPS origin. Provision a separate **read-only** key. If the provider offers only write-capable credentials or cannot isolate employer systems, leave it off.
2. Follow [the handover](../DAY_THREE_HANDOVER.md) for the optional SDK. Keep MAILOPOLY_SCHEDULED and MAILOPOLY_SEARCH_VERIFIED false. Use sudoedit to set the key and MAILOPOLY_ENABLED. Use email-status for discovery and account health. Only email-accounts prints addresses. Run privately.
3. In an isolated personal test mailbox, use a trusted operator-controlled MCP client to check search_emails with a known unread synthetic message. Compare read state, flags and folders before and after directly in the mailbox. Confirm no mark-read, account spill, unexpected live retrieval or update. Test an empty query with account, start_date, end_date, timezone UTC, sort_order oldest, limit 1, offset 0 then 1. Confirm account and stable email_id on each row, explicit timezone, total_count, offset and indexed_history_start. Verify both sent and received coverage. Do not enable on uncertainty. This test is outside Aurora because Aurora blocks search until attested.
4. Set MAILOPOLY_ALLOWED_ACCOUNTS to a comma-separated list of exact personal addresses. Set MAILOPOLY_SEARCH_VERIFIED=true only after verification. Preview, then run one manual sync. Compare with the test mailbox before enabling the schedule. Never paste provider payloads into support messages.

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
