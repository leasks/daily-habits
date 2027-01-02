import argparse
import asyncio
import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx

from . import (
    calendar_sync,
    capabilities,
    db,
    email_sync,
    job_health,
    jobs,
    polling,
    workday,
    worker,
)
from .config import Settings
from .telegram import Bot


async def admin(cfg, command):
    async with httpx.AsyncClient() as client:
        bot = Bot(cfg, client)
        if command.startswith("telegram-menu-"):
            print(await capabilities.manage_menu(bot, command.split("-")[-1]))
        elif command == "telegram-status":
            print(await bot.status())
        elif cfg.transport == "polling":
            await bot.call("deleteWebhook", drop_pending_updates=False)
            print("Webhook removed. Pending updates retained.")
        else:
            raise ValueError


def scheduled(conn, cfg, now):
    try:
        with db.transaction(conn, cfg) as c:
            ok = jobs.tick(c, cfg, now)
    except Exception as exc:
        with db.transaction(conn, cfg) as c:
            job_health.failure(c, now, "tick", exc, True)
        return False
    if cfg.mailopoly_enabled and cfg.mailopoly_scheduled:
        try:
            result = asyncio.run(email_sync.sync(conn, cfg, now, scheduled=True))
        except Exception as exc:
            with db.transaction(conn, cfg) as c:
                job_health.failure(c, now, "email-sync", exc)
        else:
            if result and result != "Already syncing":
                print(result)
    if ok and cfg.cos_proactive_ai_enabled:
        from . import checkin

        try:
            asyncio.run(checkin.assess(conn, cfg, now))
        except Exception as exc:
            logging.getLogger(__name__).warning(
                "Assessment unavailable (%s)", type(exc).__name__
            )
    return ok


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "command",
        choices=[
            "intelligence",
            "budget-report",
            "email-verify",
            "email-status",
            "email-report",
            "email-alert-preview",
            "email-accounts",
            "email-preview",
            "email-sync",
            "email-purge",
            "workday-preview",
            "worker",
            "tick",
            "jobs-report",
            "calendar",
            "calendar-status",
            "import-ics",
            "polling-status",
            "telegram-status",
            "telegram-menu-preview",
            "telegram-menu-status",
            "telegram-menu-install",
            "telegram-menu-remove",
            "remove-webhook",
            "preview",
            "check",
        ],
    )
    parser.add_argument("arg", nargs="?")
    args = parser.parse_args()
    cmd = args.command
    now = datetime.now(UTC)
    if cmd == "workday-preview":
        print(workday.PROMPT)
        for step, (_, labels) in workday.STEPS.items():
            print(step, " · ".join(labels))
        return
    if cmd == "telegram-menu-preview":
        for entry in capabilities.native_commands():
            print("/" + entry["command"], "·", entry["description"])
        return
    cfg = Settings.load()
    day = now.astimezone(cfg.zone).date()
    if cmd == "polling-status":
        with db.connect() as conn, db.transaction(conn, cfg) as c:
            print(polling.status(c, cfg))
        return
    if cmd == "intelligence":
        from .intelligence import report as diagnostic

        with db.connect() as conn, db.transaction(conn, cfg) as c:
            print(diagnostic(c, cfg, now, args.arg or "today"))
        return
    if cmd == "budget-report":
        from . import ai

        with db.connect() as conn, db.transaction(conn, cfg, readonly=True) as c:
            print(ai.reconciliation(c, cfg))
        return
    if cmd == "email-verify":
        from .email_verify import run

        return asyncio.run(run(cfg, args.arg or "local", now))
    if cmd in ("email-report", "email-alert-preview"):
        from . import email_alerts, email_report

        with db.connect() as conn, db.transaction(conn, cfg, readonly=True) as c:
            print(
                email_report.report(c, cfg, now)
                if cmd == "email-report"
                else email_alerts.preview(c, cfg, now)
            )
        return
    if cmd.startswith("email-"):
        if cmd == "email-purge" and args.arg != "DELETE":
            parser.error("Confirm with DELETE")
        with db.connect() as conn:
            asyncio.run(email_sync.command(conn, cfg, now, cmd))
        return
    if cmd == "jobs-report":
        with db.connect() as conn, db.transaction(conn, cfg, readonly=True) as c:
            print(job_health.report(c, cfg, now))
        return
    if cmd == "tick":
        try:
            with db.connect() as conn:
                ok = scheduled(conn, cfg, now)
        except Exception as exc:
            logging.getLogger("aurora.jobs").error(
                "%s", job_health.describe("tick", exc, True)
            )
            raise
        if not ok:
            raise SystemExit("Essential processing failed. Check make jobs-report")
        return
    if cmd == "calendar-status":
        print(
            "Direct subscription configured"
            if cfg.ics_subscription_url
            else "No direct subscription"
        )
        if cfg.icloud_username and cfg.icloud_password:
            print(calendar_sync.calendar_status(cfg))
        else:
            print("iCloud credentials missing")
        return
    if cmd == "worker":
        return asyncio.run(worker.run(cfg))
    if cmd.startswith("telegram-menu-") or cmd in ("telegram-status", "remove-webhook"):
        return asyncio.run(admin(cfg, cmd))
    first, last = day - timedelta(days=14), day + timedelta(days=45)
    if cmd == "calendar":
        failed = False
        for label, enabled, fetch in (
            ("iCloud", cfg.calendar_include, calendar_sync.icloud),
            ("Subscription", cfg.ics_subscription_url, calendar_sync.subscription),
        ):
            if not enabled:
                continue
            try:
                items = fetch(cfg, first, last)
                with db.connect() as conn, db.transaction(conn, cfg) as c:
                    calendar_sync.store(c, items)
                    from .chief import selection

                    jobs.heartbeat(c, "calendar:" + label, datetime.now(UTC))
                    c.execute(
                        "UPDATE integration_sync_state SET coverage_from=%s,coverage_until=%s,selection_hash=%s WHERE name=%s",
                        (
                            None if isinstance(items, calendar_sync.Partial) else first,
                            last,
                            selection(cfg, label),
                            "calendar:" + label,
                        ),
                    )
                print(f"{label} processed {len(items)} calendar entries")
            except Exception as exc:
                # Provider exceptions can contain private feed URLs.
                with db.connect() as conn, db.transaction(conn, cfg) as c:
                    c.execute(
                        "UPDATE integration_sync_state SET coverage_from=NULL WHERE name=%s",
                        ("calendar:" + label,),
                    )
                print(f"{label} sync failed ({type(exc).__name__})")
                failed = True
        if failed:
            raise SystemExit(1)
        return
    if cmd == "import-ics":
        items = calendar_sync.expand(
            Path(args.arg).read_bytes(), "local", first, last, cfg
        )
    with db.connect() as conn, db.transaction(conn, cfg) as c:
        if cmd == "import-ics":
            calendar_sync.store(c, items)
            print(f"Processed {len(items)} calendar entries")
        if cmd == "preview":
            if args.arg not in ["morning", "evening", "weekly"]:
                parser.error("Use morning, evening or weekly")
            from . import attention, briefings

            with conn.transaction(force_rollback=True):
                attention.refresh(c, cfg, now)
                print(briefings.render(c, cfg, now, args.arg, {}))
        if cmd == "check":
            from . import chief, roles, specialists

            if set(roles.CARDS) != set(specialists.REGISTRY) or not callable(
                chief.execute
            ):
                raise ValueError("Missing Chief of Staff roles")
            print(email_sync.diagnostics(cfg))
            if not cfg.telegram_bot_token:
                raise ValueError("Missing bot token")
            print("Database owner verified. Mode", cfg.transport)
            print(
                "Calendar configuration ·",
                "iCloud" if cfg.calendar_include else "no iCloud selection",
                "with subscription" if cfg.ics_subscription_url else "",
            )
            if cfg.calendar_include and not (
                cfg.icloud_username and cfg.icloud_password
            ):
                raise ValueError("Missing calendar credential")
            print(polling.status(c, cfg))
            print(
                "Undelivered",
                c.execute(
                    "SELECT count(*) AS n FROM outbox WHERE sent_at IS NULL"
                ).fetchone()["n"],
            )


def configure_logging():
    logging.basicConfig(level=logging.WARNING, force=True)
    logging.getLogger("aurora").setLevel(logging.INFO)
    logging.getLogger().handlers[0].addFilter(
        lambda record: record.name.startswith("aurora")
    )
    for name in ("caldav", "httpx", "httpcore", "urllib3"):
        logging.getLogger(name).disabled = True
        logging.getLogger(name).propagate = False
        logging.getLogger(name).handlers = [logging.NullHandler()]


if __name__ == "__main__":
    configure_logging()
    try:
        main()
    except Exception as exc:
        raise SystemExit(
            f"Aurora failed ({type(exc).__name__}). Check credentials, database, transport and permissions."
        ) from None
