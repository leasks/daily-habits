"""Seven synthetic days through the same authorised inbox and worker as Telegram."""

import asyncio
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from . import db, ledger_export, telegram, worker
from .config import Settings
from .demo import fixture
from .time_audit import audit


async def demo():
    cfg = Settings(telegram_user_id=1001, projects="Aurora", workday_enabled=True)
    bot = SimpleNamespace(cfg=cfg)
    start = datetime(2026, 12, 7, 9, tzinfo=UTC)
    with fixture() as conn:
        for i in range(7):
            messages = [
                "Just back from a 30 minute walk",
                "An hour of admin this morning",
                "Spent 45 minutes reporting, automate this"
                if i < 5
                else "Spent an hour reading",
                "Starting to work on Aurora",
                "Just finished",
                "/today",
            ]
            if i == 6:
                messages.append("/week")
            for j, text in enumerate(messages):
                now = start + timedelta(days=i, hours=j)
                uid = 100 + i * 10 + j
                with db.transaction(conn, cfg) as c:
                    telegram.ingest(
                        c,
                        [
                            {
                                "update_id": uid,
                                "message": {
                                    "from": {"id": 1001},
                                    "chat": {"id": 1001, "type": "private"},
                                    "text": text,
                                    "date": int(now.timestamp()),
                                },
                            }
                        ],
                        cfg,
                    )
                assert await worker.process(conn, bot)
                with db.transaction(conn, cfg) as c:
                    reply = c.execute(
                        "SELECT body FROM outbox WHERE turn_ref=%s", (str(uid),)
                    ).fetchone()["body"]
                    print(now, text, "→", reply)
        option = next(
            p
            for p in ledger_export.collect(conn, cfg, now)["options"]
            if p["topic"] == "reporting"
        )
        assert (option["minutes"], option["weekly"]) == (225, 56)
        print("Reporting 225m · 25% scenario 56m/week · no verified saving")
        print(audit(conn, cfg, now.date()))


if __name__ == "__main__":
    asyncio.run(demo())
