# Telegram polling on Ubuntu

Use a private terminal. Never run a second worker, call getUpdates manually, print credentials, enable HTTP debug tracing, delete the webhook or reset the cursor to investigate a delay. Check [the investigation](TELEGRAM_POLLING_INVESTIGATION.md) and [upgrade steps](../DAY_FIVE_ONE_HANDOVER.md).

## Read-only checks

```bash
cd ~/aurora-source
make health
sudo -u aurora make -s -C /opt/aurora polling-status
sudo journalctl -u aurora.service --since '15 minutes ago' -o cat --no-pager |
  grep -E '^(INFO|WARNING):aurora:(Telegram (polling|receipt|processing|delivery|reply)|AI request|Worker event loop|Worker restarting|Reply deferred)'
```

These commands do not contact Telegram. /status in private chat uses the same snapshot, so prefer the local command during outages. Session counters start at lock acquisition and reset on restart. The percentage is the fraction of completed attempts that succeeded, including empty polls. It is not uptime. OK means the latest recorded poll succeeded. DEGRADED means an open failure sequence. STARTING has no result yet. UNKNOWN lacks a usable snapshot. STALE means the snapshot age exceeds the refresh interval plus retry and network allowances. DISABLED is expected in webhook mode. Confirm actual service and lock state separately.

A single owner-only :poll_health value records aggregates and UTC timestamps at startup, first success, failure onset, recovery, long server waits and otherwise at the first completion after 60 seconds. Snapshot age and counters may lag by an additional in-flight request or sleep. Retry is the last scheduled delay in that snapshot, not a countdown. No content or message IDs enter the summary. Earlier sessions are not accumulated. Logs contain one warning for each failed attempt and one recovery per completed sequence. An interrupted session may end without recovery.

## Controlled comparison

Keep the same version, bot, timeout settings, network and similar activity in both arms. Review /etc/aurora/aurora.env with sudoedit and remember whether the keepalive line was absent. Start A with TELEGRAM_POLL_KEEPALIVE=true (the default). Use a single setting per key. Drain active replies first. Run the following block once per arm. Start each from a worker restart so the session summary measures just that observation. Record the UTC start and confirm the session timestamp matches it. During each wait send a few private /version commands at comparable intervals, for example around minutes 2, 6 and 10.

```bash
date -u
sudo systemctl restart aurora.service
sudo systemctl is-active aurora.service
sleep 900
sudo -u aurora make -s -C /opt/aurora polling-status
```

For B, use `sudoedit /etc/aurora/aurora.env` to change only TELEGRAM_POLL_KEEPALIVE to false. Repeat the block. Restore the original value or remove the added line with sudoedit and restart the service. The [handover](../DAY_FIVE_ONE_HANDOVER.md) includes commands to retain both summaries privately.

Compare per-session successes, failures by category, success fraction, mean request seconds including failures, recoveries per observed minute and mean external lag with sample size. Use actual snapshot times. A new session midway, too few probes or missing snapshots invalidate the comparison. Healthy idle polls may average about 25 seconds. A lower mean can indicate fast failures. If B substantially reduces stalls and message lag, repeat A and B over longer comparable periods such as 24 hours each. Reconnection adds TLS and DNS work. Improvement suggests reuse sensitivity but cannot locate a fault. If neither arm reproduces it, the isolated client itself, timing or changed network conditions may be relevant.

## Read the warning

| Category | Interpretation and next step |
|---|---|
| read_timeout | Waiting for incoming data. Compare elapsed time to the read limit and check alternating successes and loop lag. Compare A/B. |
| connect_timeout, connect_error | Check DNS, routes, IPv4 and IPv6 availability, proxy policy, TLS trust and host clock. A connect error alone cannot distinguish these. |
| read_error, write_error, remote_protocol_error | Possible resets, broken pipes or invalid peer response. Compare fresh sockets, firewall idle limits and network changes. |
| write_timeout | Check outbound congestion and loop delay during the small POST. |
| pool_timeout | Investigate local pool contention or an unreleased response. Expect one active request. |
| transport_error, http_error | Use the class to check local proxy, protocol, TLS and network settings. |
| bad_request (400) | Review request fields, timeout and cursor logic against the API. Preserve pending updates. |
| unauthorized (401), forbidden (403) | Verify the managed credential and bot access privately. Check intermediary denials. Do not print the key or change bot identity. |
| conflict_consumer_or_webhook (409) | Check older installations, jobs, containers and other hosts for the same bot. Check webhook state separately with authorised getWebhookInfo. The local lock only covers this database. |
| rate_limit (429) | Wait through retry_seconds. The greater of backoff and valid Telegram retry_after wins. Check other consumers and call volume. |
| server_error (5xx) | Compare provider incidents and proxy failures. Let the retry loop recover. |
| invalid_json, decoding_error | Suspect a non-JSON intermediary or response encoding fault. Inspect the network path without logging response bodies. |
| missing_field, invalid_response, telegram_error | Check API compatibility, safe codes and validation stage. A malformed batch is retried before acknowledgement. |
| value_error, key_error, database_error, unexpected | Check stage, local configuration, database permissions, lock waits, disk capacity and worker restarts. Preserve the inbox. Unexpected and database exceptions leave the session. |

Local checks without bot requests include `timedatectl status`, `getent ahosts api.telegram.org`, `ip -4 route` and `ip -6 route`. Keep infrastructure details private. Never include raw logs, request paths or environment values in support reports.

## Locate the delay

- elapsed_seconds covers the request through JSON validation. attempt_seconds also includes offset access and any ingestion. since_success_seconds and interruption_seconds are monotonic within one session. Recovery runs from first failed attempt start through successful commit or empty response.
- external_lag_seconds and external_total_seconds use Telegram's second-resolution creation time against host UTC at receipt and final accepted delivery. They include clock skew and transport time. They can be negative and exclude display on the phone. Missing dates and callbacks have no external sample. Only new owner inserts count. Total requires a linked original turn.
- ingest_seconds is monotonic receipt through batch commit. ready_wait_seconds compares host UTC with the inbox transaction time or next eligibility after retry. outbox_age_seconds compares host UTC with the enqueue transaction time and can include synthesis, retries and earlier chunks. Both database estimates may overlap other stages.
- processing_seconds includes local handling and any provider or voice work in that attempt. ai_seconds measures an existing provider operation including setup and validation. delivery_seconds covers one outbound part including edit fallback. These use monotonic time. Never add nested timings. Background AI can be unrelated. Compare the timing of isolated probes with the event-loop lag warning and /intelligence today. No success line is emitted per empty poll.
