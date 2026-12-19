import argparse
import asyncio
import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx

from . import calendar_sync, db, jobs, worker
from .activities import report
from .config import Settings
from .telegram import Bot


async def admin(cfg, command):
    async with httpx.AsyncClient() as client:
        bot = Bot(cfg, client)
        if command == "telegram-status":
            print(await bot.status())
        elif cfg.transport == "polling":
            await bot.call("deleteWebhook", drop_pending_updates=False)
            print("Webhook removed. Pending updates retained.")
        else:
            raise ValueError


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "command",
        choices=[
            "worker",
            "tick",
            "calendar",
            "import-ics",
            "telegram-status",
            "remove-webhook",
            "preview",
            "check",
        ],
    )
    parser.add_argument("arg", nargs="?")
    args = parser.parse_args()
    cfg = Settings.load()
    cmd = args.command
    now = datetime.now(UTC)
    day = now.astimezone(cfg.zone).date()
    if cmd == "worker":
        return asyncio.run(worker.run(cfg))
    if cmd in ("telegram-status", "remove-webhook"):
        return asyncio.run(admin(cfg, cmd))
    if cmd in ("calendar", "import-ics"):
        first, last = day - timedelta(days=14), day + timedelta(days=45)
        if cmd == "calendar":
            if not cfg.calendar_include:
                return
            items = calendar_sync.icloud(cfg, first, last)
        else:
            items = calendar_sync.expand(
                Path(args.arg).read_bytes(), "local", first, last, cfg
            )
    with db.connect() as conn, db.transaction(conn, cfg) as c:
        if cmd == "tick":
            jobs.tick(c, cfg, now)
        if cmd in ("calendar", "import-ics"):
            calendar_sync.store(c, items)
            print(f"Processed {len(items)} calendar entries")
        if cmd == "preview":
            if args.arg not in ["morning", "evening", "weekly"]:
                parser.error("Use morning, evening or weekly")
            print(report(c, day, cfg, args.arg))
        if cmd == "check":
            print("Database owner verified. Mode", cfg.transport)
            print(
                "Undelivered",
                c.execute(
                    "SELECT count(*) AS n FROM outbox WHERE sent_at IS NULL"
                ).fetchone()["n"],
            )


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    logging.getLogger().handlers[0].addFilter(
        lambda record: record.name.startswith("aurora")
    )
    for name in ("caldav", "httpx", "httpcore", "urllib3"):
        logging.getLogger(name).disabled = True
    try:
        main()
    except Exception as exc:
        raise SystemExit(
            f"Aurora failed ({type(exc).__name__}). Check credentials, database, transport and permissions."
        ) from None
