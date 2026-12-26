# Mailopoly on Ubuntu

**Keep message search and scheduled sync disabled until the operator checks below pass.** Aurora uses a separate developer credential. A ChatGPT connection supplies no authorisation to the Mac mini. Workday capture needs neither a Mailopoly key nor its SDK.

## Day 4.3 schema discovery

Authentication, discovery and search inputs passed on the operator’s installation. The sample lacked both `date` and `source`. Keep the working credential, endpoint and SDK. See [the Day 4.3 runbook](../MAILOPOLY_SCHEMA_FIX.md) for the upgrade, redacted sample and interpretation.

After step 2 below, prepare the isolated synthetic mailbox described in step 3. Run `sudo -u aurora make -C /opt/aurora email-schema`. Confirm READ ONLY then SEARCH SYNTHETIC. This reads one result at offset zero. The optional `email-schema-local` variant adds LOCAL NAMES before search and recognises extra combinations of reviewed schema words. Both commands make a live read. Never use either on real correspondence. Check unread flags after every attempt.

The diagnostic compares advertised output properties, structured content and textual JSON. Conflicting results are rejected. The same normaliser checks every verification and runtime row. A missing date can use timestamp_received under the same zone and window checks. If both fields exist they must agree. Only null and omitted coverage or next_call at the search envelope are equivalent. An informational coverage_note string is allowed. Actual coverage blocks or follow-up requests still stop ingestion.

By default every row needs source=email. For an email-only connection the operator may set MAILOPOLY_EMAIL_ONLY_ACCOUNT to one exact allowlisted address. A matching row with no source and no conflicting channel evidence then qualifies as assumed email. Explicit null and non-email sources still fail. ASSUMED in the report marks operator assumptions about time or channel. Unlabelled app messages could be misclassified. Clear this setting before linking other channels and restart the worker. Leave both switches off on unresolved discrepancies.

## Official documentation review · 22 December 2026

All three requested guides returned HTTP 200. This was a review of public documentation and connector schemas. We made no requests to the live MCP endpoint or a personal account.

| Source | What it confirms | What Aurora does |
|---|---|---|
| [Email for AI agents](https://www.mailopoly.com/email-for-ai-agents/) and [Connect](https://www.mailopoly.com/connect/) | One connection can cover every linked mailbox and messaging channel. Individual-account search is supported. | Send one selected address per search. Require an explicit mailbox on every returned item and apply the channel policy above. |
| [Any agent, script or scheduled job](https://www.mailopoly.com/agents/any-agent/) and [MCP setup](https://www.mailopoly.com/mcp/) | The endpoint is https://mcp.mailopoly.com over Streamable HTTP. Browserless jobs can use a developer API key in the Authorization header. OAuth 2.1 is also available. Switchboard registration needs change permission. | Use the Python MCP SDK and only that origin, with optional trailing slash. No redirects, environment proxies, OAuth fallback, agent registration, wake scripts or webhooks. The alternate support URL is outside the allowlist. |
| [AI email access](https://www.mailopoly.com/security/ai-email-access/) | Reading, making changes and sending are separate grants. Assistant connections can be inspected and revoked under Settings → Security → Connected AI assistants. Mailopoly itself uses internal and third-party AI. | Require reading only and a personal-only account. Aurora does no additional email AI processing. Confirm revocation for the specific developer key separately. |
| [Mailopoly reference](https://www.mailopoly.com/llms-full.txt) | The connection is included with an active subscription or trial. Tool calls are audit-logged. | Check entitlement before diagnosis. Keep outgoing queries limited to account and window filters. |

## Day 4 product support guidance

Mailopoly’s support assistant confirms personal developer keys for unattended jobs, the exact header `Authorization: Bearer <key>`, read-only grants and independent revocation. The owner supplied this guidance. We verified construction with synthetic keys, without authenticating a live account. Keep the public origin above. The support reference https://fastapi.prod.aws.mailopoly.com/mcp-server is outside Aurora’s allowlist. Redirects remain disabled.

1. Open [the Mailopoly application](https://app.prod.aws.mailopoly.com). Go to Settings → Security → Connected AI assistants → Create API key.
2. Choose a descriptive name and expiry. Grant **Read only**. Leave Write and Send email disabled. Confirm the connection has no employer accounts. Revoke the key in the same area when no longer needed.
3. Save the displayed raw secret securely. In the protected configuration set MAILOPOLY_API_KEY to the raw value alone. No Bearer prefix, spaces or shell export. The client adds Bearer once and rejects malformed keys.

Permissions apply to a connection. Provider-enforced mailbox scoping is unconfirmed. A credential might expose all linked accounts. Always maintain an explicit personal allowlist. The declared common result fields omit account, thread_id and sent_by_user. Omission from the declaration proves neither presence nor absence on the server. A returned address remains mandatory. A mailbox ID or a requested filter cannot substitute for verified identity. Direction falls back to email_type then sender comparison, which may misinterpret aliases. Thread context is limited when IDs are absent.

## Tool and data checks

The installed Mailopoly Inbox connector declarations describe the following two tools. These are evidence for the adapter design. The standalone MCP server must also advertise compatible tools at runtime. The Python SDK validates advertised output schemas when provided. Aurora additionally validates required fields and coverage. The synthetic transport test uses SDK 1.30.0 with an HTTPX mock.

| Permitted tool | Scope and checks |
|---|---|
| `list_email_accounts` | No arguments. Accept only `kind=mailbox` and a valid address. Reject duplicate mailbox addresses. Only active or connected selected mailboxes with no explicit sync or permission failure qualify. The private accounts command can display unselected mailbox addresses. |
| `search_emails` | Require the search attestation and an exact selected address. Send an empty query, UTC start and end dates, oldest sort, offset and limit up to 50. Reject missing or mismatched account, missing source outside the exception, non-email source, app context, live-provider rows, ignored filters, coverage gaps and invalid pagination. |

All other tools are denied, including detail reads that can return attachment text. Aurora never follows a suggested next call. No deep search, write, mark-read, task, link, attachment or messaging operation is issued. The service may independently search outside the index. Refusing those results cannot prevent upstream processing. A key may cover the whole connected estate. Never use an estate containing employer systems. Aurora cannot determine whether an address is personal.

## Operator verification

Follow the [Day 4 handover](../DAY_FOUR_HANDOVER.md) for SDK installation. Run commands privately as shown. The verification process opens no Aurora database, writes no records and never changes the search or schedule switches.

1. **Local** — run `sudo -u aurora make -C /opt/aurora email-verify`. Check SDK, origin, configuration, header and allowlist. No network. An invalid endpoint may fail settings validation before this report.
2. **Discovery** — set MAILOPOLY_ENABLED=true, both MAILOPOLY_SEARCH_VERIFIED and MAILOPOLY_SCHEDULED false, and one exact personal test address in MAILOPOLY_ALLOWED_ACCOUNTS. Run `sudo -u aurora make -C /opt/aurora email-verify STAGE=discover`. Confirm READ ONLY after inspecting the key. Only tool discovery and account health run, including local validation of query inputs. Verify selected active count and compatible inputs. No search.
3. **Controlled search** — use an isolated personal test mailbox with only synthetic data. Arrange two today-UTC examples at distinct times, one inbound unread and one outbound. In the native mailbox list record order, folders, flags and directions. Disable any preview that marks items read. Run `sudo -u aurora make -C /opt/aurora email-verify STAGE=search`. Confirm READ ONLY then SEARCH SYNTHETIC. Expect an empty indexed query, UTC today, oldest first and limit one at offsets 0, 1, 0. Only the controlled synthetic search and schema probes can search before attestation. Check the status of timestamps, IDs, selected address, email source, direction, sort, counts and coverage. Use the schema probe above for filtered field names and types. A missing account or ignored filter is a hard failure.
4. **Readiness** — refresh the native lists without opening messages. Check the same items in the same folders and confirm the unread example remains unread. Type MATCH and UNCHANGED only on actual agreement. Repeated API flags alone prove nothing. If a probe fails, still check flags independently. PASS (operator) records a manual assertion for this run. WARN requires review, FAIL, BLOCKED, OPERATOR REQUIRED or NOT VERIFIED leaves sync blocked. Even a clean small sample leaves scheduling at WARN. It cannot certify all accounts or future index coverage.

After success only, consider MAILOPOLY_SEARCH_VERIFIED=true. Review the real selection and account health, preview privately, compare counts, then decide on manual sync and later scheduling. Recheck after any account, key or schema change. If the server exposes only mailbox_id, seek documented stable mapping before enabling. No separate MCP client is needed.

## Progress and recovery

The default first window spans seven UTC dates. Further windows overlap the previous successful checkpoint by at least 24 hours. Each validated page and its next offset commit together. A partial page budget continues after five minutes. An interrupted run resumes the fixed window. A complete run normally waits 60 minutes. Failures back off from five minutes to six hours. A PostgreSQL session lock serialises syncs. The default cap is 50 rows per run across accounts. Search results can shift between offsets. Cursors cannot guarantee a complete history.

Unexpected schemas, missing addresses, mismatched mailboxes, ignored filters, index gaps, incomplete coverage, untrusted rows or provider errors block checkpoint advancement. Never interpret zero results as proof of absence. If the server omits per-row account, rejects the empty query or reports an index newer than your window, leave scheduling off. Inspect current schemas and narrow the initial lookback where appropriate. Never relax the account check. Restart with cleared cursors only after reviewing the destructive purge below.

To stop retrieval, set MAILOPOLY_SCHEDULED=false and MAILOPOLY_ENABLED=false with sudoedit, restart the worker and revoke the key at source. An in-flight tick can finish. Remove the stored key. Recheck the attestation before replacing a key or changing the estate. For immediate revocation use the provider first.

Temporary subjects expire after MAILOPOLY_RETENTION_DAYS (30 by default). To remove **all** local imported sources, processing counters, short-lived identities, baselines, cursors and tentative requests, information and potential promises, disable retrieval first. Run only when deletion is intended.

```bash
cd /opt/aurora
sudo -u aurora .venv/bin/python -m app.cli email-purge DELETE
```

Confirmed and other managed follow-up records, dismissals, sender preferences, conversation excerpts, Telegram history and backups have separate lifetimes. Re-enabling starts a fresh lookback. See [email intelligence](EMAIL_INTELLIGENCE.md) for interpretation and [privacy](PRIVACY.md) for residual risks.

## Day 8 checks

Use the installed service account for make email-report. This reads retained counters only. The existing jobs timer checks per-account eligibility each minute. Choose MAILOPOLY_SYNC_INTERVAL_MINUTES=15 only after confirming enough capacity for overlapping results. Leave the provider limits and explicit personal scope intact. Monitor partial and invalid stages separately from the parent job. See [the release guide](../DAY_EIGHT_HANDOVER.md).
