"""Page-atomic, owner-scoped ingestion. No database transaction spans a provider call."""

from collections import Counter
from contextlib import asynccontextmanager
from datetime import UTC, date, timedelta
from importlib.util import find_spec
from uuid import uuid4

from . import correspondence as mail
from . import db, email_report, mailopoly
from .mailopoly import CoverageError, Message, Provider, address, authorised, selected

# An unlabelled row with other channel metadata needs separate review.
AMBIGUOUS_CHANNEL_FIELDS = frozenset(
    {
        "kind",
        "type",
        "message_type",
        "provider",
        "app",
        "metadata",
        "app_id",
        "app_name",
        "channel_id",
        "account_type",
        "mailbox_type",
        "chat_id",
        "conversation_id",
        "platform",
    }
)


def normalise(row, account, first, last, cfg, report=None):
    """Independent evidence checks, then one conversion for both verification and sync."""
    from pydantic import ValidationError

    from .mail_schema import timestamp

    if not isinstance(row, dict) or account not in selected(cfg):
        raise CoverageError
    time_key = "date" if "date" in row else "timestamp_received"
    stamp, format_info = timestamp(row.get(time_key))
    if (
        "date" in row
        and "timestamp_received" in row
        and timestamp(row["timestamp_received"])[0] != stamp
    ):
        stamp, format_info = None, "conflicting timestamps"
    matched = (
        isinstance(row.get("account"), str) and row["account"].casefold() == account
    )
    assumed = (
        matched
        and "source" not in row
        and cfg.mailopoly_email_only_account.strip().casefold() == account
    )

    identifier = row.get("email_id")
    channel = (
        (row.get("source") == "email" or assumed)
        and (not assumed or AMBIGUOUS_CHANNEL_FIELDS.isdisjoint(row))
        and row.get("app_context") is None
        and row.get("result_source", "local") == "local"
        and all(
            row.get(key, "email") == "email"
            for key in ("channel", "channel_type", "message_source", "source_type")
        )
        and row.get("is_email", True) is True
    )
    checks = {
        "Account filtering": matched,
        "Message identifier": isinstance(identifier, str)
        and bool(identifier.strip())
        and len(identifier) <= 512,
        "Timestamp mapping": stamp is not None and first <= stamp.date() <= last,
        "Email channel identity": channel,
    }
    if report is not None:
        for name, passed in checks.items():
            if report.get(name) != "FAIL":
                report[name] = "PASS" if passed else "FAIL"
        if assumed and channel:
            report["Channel basis"] = "ASSUMED (email-only account)"
        if channel and "Channel basis" in report:
            report["Email channel identity"] = "ASSUMED"
        if time_key == "timestamp_received" and time_key in row:
            report["Time basis"] = "ASSUMED (timestamp_received)"
        if report.get("Unread indicator present") != "ABSENT":
            report["Unread indicator present"] = (
                "PASS"
                if any(type(row.get(k)) is bool for k in ("read", "is_read", "unread"))
                else "ABSENT"
            )
        if not checks["Timestamp mapping"]:
            print(
                "Require date or timestamp_received with explicit zone in the requested UTC window ·",
                format_info if time_key in row else "missing",
            )
        if not channel:
            print(
                "Check source, email-only account selection and conflicting channel or app metadata."
            )
        if not checks["Account filtering"]:
            print("Require a matching explicit account on each row.")
    if (
        not all(checks.values())
        or row.get("untrusted")
        or row.get("folder") in ("spam", "deleted")
    ):
        raise CoverageError
    fields = {
        k: row[k]
        for k in Message.model_fields
        if k in row and row[k] is not None and k != "snippet"
    }
    fields["date"] = stamp
    if assumed:
        fields["source"] = "assumed_email"
    if cfg.mailopoly_content_mode == "snippet" and isinstance(row.get("snippet"), str):
        fields["snippet"] = row["snippet"][:400]
    try:
        msg = Message.model_validate(fields)
    except ValidationError:
        raise CoverageError from None
    if not address(msg.sender_email):
        raise CoverageError
    if msg.sent_by_user is None:
        if row.get("email_type") in ("sent", "received"):
            msg.sent_by_user = row["email_type"] == "sent"
        else:
            msg.sent_by_user = msg.sender_email.casefold() == account
    return msg


def validate(data, account, first, last, offset, limit, cfg, *, report=None):
    if account not in selected(cfg):
        raise PermissionError
    batch = data.get("results")
    if not isinstance(batch, list) or len(batch) > limit:
        raise CoverageError
    messages = [normalise(row, account, first, last, cfg, report) for row in batch]
    if report is not None:
        report["Message schema"] = "PASS" if messages else "BLOCKED"
        report["Coverage"] = "FAIL"
    if any(
        data.get(k)
        for k in (
            "ignored_operators",
            "ignored_filters",
            "partial",
            "incomplete",
            "untrusted",
            "error",
            "provider_error",
            "truncated",
        )
    ):
        raise CoverageError
    # The indexed search normally includes a human-readable coverage note.
    # Only structured evidence establishes whether the window is complete.
    if any(data.get(k) is not None for k in ("coverage", "next_call")) or (
        data.get("coverage_note") is not None
        and not isinstance(data["coverage_note"], str)
    ):
        raise CoverageError
    if data.get("complete") is False or data.get("coverage_complete") is False:
        raise CoverageError
    if (
        not data.get("indexed_history_start")
        or date.fromisoformat(data["indexed_history_start"][:10]) > first
    ):
        raise CoverageError
    if report is not None:
        report["Coverage"] = "PASS"
        report["Pagination"] = "FAIL"
    count = data.get("total_count")
    if (
        type(count) != int
        or type(data.get("offset")) != int
        or data["offset"] != offset
        or not isinstance(batch, list)
        or len(batch) > limit
        or offset + len(batch) > count
        or (not batch and count > offset)
    ):
        raise CoverageError
    return sorted(messages, key=lambda x: x.date), count


def prune(c, cfg, now, purge=False):
    cutoff = now - timedelta(days=cfg.mailopoly_retention_days)
    c.execute("DELETE FROM email_sources WHERE %s OR imported_at<%s", (purge, cutoff))
    c.execute(
        """DELETE FROM follow_ups WHERE status IN ('INFORMATION','REQUEST_RECEIVED','POTENTIAL_COMMITMENT')
        AND (%s OR stamp<%s)""",
        (purge, cutoff),
    )
    c.execute("DELETE FROM email_seen WHERE %s OR observed<%s", (purge, cutoff))
    c.execute(
        "DELETE FROM email_runs WHERE %s OR stamp<%s", (purge, now - timedelta(days=30))
    )
    if purge:
        c.execute("DELETE FROM email_progress")


def diagnostics(cfg):
    return (
        f"Workday {'on' if cfg.workday_enabled else 'off'} · Mailopoly {'enabled' if cfg.mailopoly_enabled else 'off'}"
        f" · SDK {'present' if find_spec('mcp') else 'optional, missing'} · selected {len(mail.mailboxes(cfg))}"
        f" · search verified {cfg.mailopoly_search_verified} · scheduled {cfg.mailopoly_scheduled}"
    )


def progress(c, account):
    return (
        c.execute(
            "SELECT * FROM email_progress WHERE mailbox=%s", (mail.key(account),)
        ).fetchone()
        or {}
    )


def failure(c, account, now):
    failures = min(8, progress(c, account).get("failures", 0) + 1)
    c.execute(
        """INSERT INTO email_progress(user_id,mailbox,outcome,next_attempt,failures)
         VALUES(aurora_uid(),%s,'incomplete',%s,%s) ON CONFLICT(user_id,mailbox) DO UPDATE SET
         outcome=excluded.outcome,next_attempt=excluded.next_attempt,failures=excluded.failures""",
        (
            mail.key(account),
            now + timedelta(minutes=min(360, 5 * 2 ** (failures - 1))),
            failures,
        ),
    )


async def ingest(
    conn, cfg, now, provider: Provider, account, budget, preview, run, counts
):
    with db.transaction(conn, cfg) as c:
        state = progress(c, account)
        if not preview:
            email_report.update(c, account, run, now, "searching", counts)
            if not cfg.email_alerts_enabled:
                c.execute(
                    "UPDATE email_progress SET alert_after=NULL WHERE mailbox=%s",
                    (mail.key(account),),
                )
    last = state.get("window_end") or now
    checkpoint = state.get("checkpoint")
    first = (
        checkpoint - timedelta(hours=24)
        if checkpoint
        else last - timedelta(days=cfg.mailopoly_initial_lookback_days - 1)
    ).date()
    offset = state.get("page_offset", 0)
    scanned = saved = 0
    while scanned < budget:
        limit = min(budget - scanned, 50)
        data = await provider.page(account, first, last.date(), offset, limit)
        if isinstance(data, dict) and isinstance(data.get("results"), list):
            counts["rows"] += len(data["results"])
        rows, total = validate(data, account, first, last.date(), offset, limit, cfg)
        page_counts = counts.copy()
        page_counts["valid"] += len(rows)
        offset += len(rows)
        scanned += len(rows)
        complete = offset == total
        with db.transaction(conn, cfg) as c:
            for msg in rows:
                if msg.date < now - timedelta(days=cfg.mailopoly_retention_days):
                    page_counts["expired"] += 1
                    continue
                saved += (
                    int(mail.classify(msg, cfg) is not None)
                    if preview
                    else mail.store(c, msg, cfg, now, page_counts)
                )
            if not preview:
                c.execute(
                    """INSERT INTO email_progress(user_id,mailbox,checkpoint,window_end,page_offset,next_attempt,outcome)
                  VALUES(aurora_uid(),%s,%s,%s,%s,%s,%s) ON CONFLICT(user_id,mailbox) DO UPDATE SET
                  checkpoint=excluded.checkpoint,window_end=excluded.window_end,page_offset=excluded.page_offset,
                  next_attempt=excluded.next_attempt,outcome=excluded.outcome,failures=0""",
                    (
                        mail.key(account),
                        last if complete else checkpoint,
                        None if complete else last,
                        0 if complete else offset,
                        now
                        + timedelta(
                            minutes=cfg.mailopoly_sync_interval_minutes
                            if complete
                            else 5
                        ),
                        "indexed" if complete else "partial",
                    ),
                )
                email_report.update(
                    c,
                    account,
                    run,
                    now,
                    "indexed" if complete else "partial",
                    page_counts,
                )
                if complete and cfg.email_alerts_enabled:
                    c.execute(
                        "UPDATE email_progress SET alert_after=coalesce(alert_after,%s) WHERE mailbox=%s",
                        (now, mail.key(account)),
                    )
        counts.clear()
        counts.update(page_counts)
        if complete:
            return scanned, saved, True
    return scanned, saved, False


@asynccontextmanager
async def connection(cfg, fixture):
    if fixture is not None:
        yield fixture
    else:
        async with mailopoly.connect(cfg) as provider:
            yield provider


async def sync(conn, cfg, now, *, scheduled=False, preview=False, fixture=None):
    if (
        not authorised(cfg)
        or not cfg.mailopoly_search_verified
        or (scheduled and not cfg.mailopoly_scheduled)
    ):
        raise PermissionError
    accounts = selected(cfg)
    if not conn.execute("SELECT pg_try_advisory_lock(817363) ok").fetchone()["ok"]:
        return "Already syncing"
    try:
        with db.transaction(conn, cfg) as c:
            due = {a: progress(c, a).get("next_attempt") for a in accounts}
        accounts = sorted(
            [a for a, t in due.items() if not scheduled or not t or t <= now],
            key=lambda a: due[a] or now - timedelta(days=3650),
        )
        if not accounts:
            return ""
        scanned = saved = errors = 0
        run = uuid4()
        remaining = set(accounts)
        if not preview:
            with db.transaction(conn, cfg) as c:
                for account in accounts:
                    email_report.update(c, account, run, now, "connecting", {})
        failed = False
        try:
            async with connection(cfg, fixture) as provider:
                health = await provider.accounts()
                for i, account in enumerate(accounts):
                    budget = (cfg.mailopoly_max_messages_per_sync - scanned) // (
                        len(accounts) - i
                    )
                    if budget <= 0:
                        budget = cfg.mailopoly_max_messages_per_sync - scanned
                    if not budget:
                        break
                    counts = Counter()
                    stage = "account unavailable"
                    if health.get(account) in ("active", "connected"):
                        counts["account validated"] = 1
                        stage = "search failed"
                        try:
                            n, m, complete = await ingest(
                                conn,
                                cfg,
                                now,
                                provider,
                                account,
                                budget,
                                preview,
                                run,
                                counts,
                            )
                        except Exception as exc:
                            failed = True
                            stage = (
                                "invalid coverage"
                                if isinstance(exc, CoverageError)
                                else "search failed"
                            )
                            scanned += budget
                        else:
                            scanned += n
                            saved += m
                            errors += int(not complete)
                            remaining.remove(account)
                            continue
                    errors += 1
                    if not preview:
                        with db.transaction(conn, cfg) as c:
                            failure(c, account, now)
                            email_report.update(c, account, run, now, stage, counts)
                    remaining.remove(account)
        except Exception as exc:
            if not preview:
                with db.transaction(conn, cfg) as c:
                    for account in remaining:
                        failure(c, account, now)
                        email_report.update(
                            c, account, run, now, "connection failed", {}
                        )
            raise CoverageError from exc
        if remaining and not preview:
            with db.transaction(conn, cfg) as c:
                for account in remaining:
                    email_report.update(c, account, run, now, "capacity", {})
        if failed:
            raise CoverageError
        if scheduled and not preview:
            from . import job_health, jobs

            with db.transaction(conn, cfg) as c:
                if not errors and not remaining:
                    jobs.heartbeat(c, "jobs.email", now)
                    job_health.recovered(c, "email-sync")
                else:
                    job_health.failure(c, now, "email-sync", CoverageError())
        label = "preview candidates" if preview else "new observations"
        return f"Indexed mail only · scanned {scanned} · {label} {saved} · incomplete {errors + len(remaining)}"
    finally:
        conn.execute("SELECT pg_advisory_unlock(817363)")


async def command(conn, cfg, now, cmd):
    if cmd == "email-purge":
        with db.transaction(conn, cfg) as c:
            c.execute("SELECT pg_advisory_xact_lock(817363)")
            prune(c, cfg, now, True)
        print("Removed temporary sources, tentative items and cursors.")
        return
    print(diagnostics(cfg))
    if not authorised(cfg):
        if cmd != "email-status":
            raise PermissionError
        return
    if cmd in ("email-status", "email-accounts"):
        async with mailopoly.connect(cfg) as provider:
            health = await provider.accounts()
            print(
                "Discovery succeeded · indexed search advertised",
                mailopoly.SEARCH in provider.tools,
            )
            if cmd == "email-accounts":
                for name, value in health.items():
                    print(name, value)
            else:
                with db.transaction(conn, cfg) as c:
                    print(mail.status(c, cfg, now.astimezone(cfg.zone).date()))
                print(
                    "Local search check ·",
                    provider.search_check(health, now.astimezone(UTC).date()),
                )
                print(
                    "Active mailboxes",
                    sum(v in ("active", "connected") for v in health.values()),
                )
        return
    print(await sync(conn, cfg, now, preview=cmd == "email-preview"))
