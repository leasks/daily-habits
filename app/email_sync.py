"""Page-atomic, owner-scoped ingestion. No database transaction spans a provider call."""

from contextlib import asynccontextmanager
from datetime import UTC, date, timedelta
from importlib.util import find_spec

from . import correspondence as mail
from . import db, mailopoly
from .mailopoly import CoverageError, Message, Provider, address, authorised, selected


def normalise(row, account, first, last, cfg, report=None):
    """Independent evidence checks, then one conversion for both verification and sync."""
    from pydantic import ValidationError

    from .mail_schema import timestamp

    if not isinstance(row, dict) or account not in selected(cfg):
        raise CoverageError
    stamp, format_info = timestamp(row.get("date"))
    identifier = row.get("email_id")
    channel = (
        row.get("source") == "email"
        and row.get("app_context") is None
        and row.get("result_source", "local") == "local"
        and all(
            row.get(key, "email") == "email"
            for key in ("channel", "channel_type", "message_source", "source_type")
        )
        and row.get("is_email", True) is True
    )
    checks = {
        "Account filtering": isinstance(row.get("account"), str)
        and row["account"].casefold() == account,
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
        if report.get("Unread indicator present") != "ABSENT":
            report["Unread indicator present"] = (
                "PASS"
                if any(type(row.get(k)) is bool for k in ("read", "is_read", "unread"))
                else "ABSENT"
            )
        if not checks["Timestamp mapping"]:
            print(
                "Require date with explicit zone in the requested UTC window ·",
                format_info if "date" in row else "missing",
            )
        if not channel:
            print(
                "Require explicit source=email and no conflicting channel or provider context."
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
            "coverage",
            "coverage_note",
            "next_call",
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


async def ingest(conn, cfg, now, provider: Provider, account, budget, preview):
    with db.transaction(conn, cfg) as c:
        state = progress(c, account)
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
        rows, total = validate(data, account, first, last.date(), offset, limit, cfg)
        offset += len(rows)
        scanned += len(rows)
        complete = offset == total
        with db.transaction(conn, cfg) as c:
            for msg in rows:
                if msg.date < now - timedelta(days=cfg.mailopoly_retention_days):
                    continue
                saved += (
                    int(mail.classify(msg, cfg) is not None)
                    if preview
                    else mail.store(c, msg, cfg, now)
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
        remaining = set(accounts)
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
                    if health.get(account) not in ("active", "connected"):
                        errors += 1
                        if not preview:
                            with db.transaction(conn, cfg) as c:
                                failure(c, account, now)
                    else:
                        n, m, complete = await ingest(
                            conn, cfg, now, provider, account, budget, preview
                        )
                        scanned += n
                        saved += m
                        errors += int(not complete)
                    remaining.remove(account)
        except Exception as exc:
            if not preview:
                with db.transaction(conn, cfg) as c:
                    for account in remaining:
                        failure(c, account, now)
            raise CoverageError from exc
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
