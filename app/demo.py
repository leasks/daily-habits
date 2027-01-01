"""Only invoked in a new private cluster by scripts/disposable.sh."""

import asyncio
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import psycopg
from psycopg.rows import dict_row

from . import activities, calendar_sync, telegram, worker
from .config import Settings
from .db import transaction


def fixture():
    directory = os.environ["AURORA_FIXTURE"]
    import json

    area = Path(directory)
    socket = json.loads((area / "socket.json").read_text())["path"]
    if (
        socket != os.environ["PGHOST"]
        or not socket.startswith("/tmp/aurora-s-")
        or not (area / "cluster" / "PG_VERSION").exists()
    ):
        raise RuntimeError
    return psycopg.connect(
        host=socket,
        port=55741,
        user="aurora",
        dbname="aurora_test",
        autocommit=True,
        row_factory=dict_row,
    )


async def demo():
    cfg = Settings(
        telegram_user_id=1001,
        projects="Aurora,Football Team Planner,Professional development,Financial data automation,Family administration",
    )
    now = datetime(2026, 6, 14, 17, tzinfo=UTC)
    print("AURORA · offline simulation · 8–14 June 2026")
    with fixture() as conn:
        with transaction(conn, cfg) as c:
            for i, msg in enumerate(
                [
                    "Spent 40 minutes chasing weekly reports. This happens every Friday and is really frustrating.",
                    "Worked from 09:00 to 10:30 on strategic thinking; Spent an hour on exercise",
                    "Spent 25 minutes gathering status numbers. Really frustrating",
                    "I promised to review the proposal on Thursday",
                    "Spent 45 minutes collecting weekly figures",
                    "Spent the evening with my family. Best part of the day.",
                    "Worked from 09:00 to 10:00 on a client meeting; Worked on Aurora",
                ]
            ):
                print(
                    msg,
                    "→",
                    activities.handle(c, msg, now - timedelta(days=6 - i), cfg, i),
                )
            print(
                "Actually that meeting only lasted 30 minutes →",
                activities.handle(
                    c, "Actually that meeting only lasted 30 minutes", now, cfg, 7
                ),
            )
            calendar_sync.store(
                c,
                calendar_sync.expand(
                    Path("tests/week.ics").read_bytes(),
                    "fixture",
                    now.date() - timedelta(days=6),
                    now.date(),
                    cfg,
                ),
            )
            telegram.ingest(
                c,
                [
                    {
                        "message": {
                            "voice": {"file_id": "fixture", "duration": 15},
                            "chat": {"type": "private", "id": 1001},
                            "from": {"id": 1001},
                            "date": now.timestamp(),
                        },
                        "update_id": 85,
                    }
                ],
                cfg,
            )

        async def transcript(*args):
            print(
                "Simulated AI transcript → Just finished an hour of football coaching and loved it."
            )
            return "Just finished an hour of football coaching and loved it."

        await worker.process(conn, SimpleNamespace(cfg=cfg, voice=transcript))
        with transaction(conn, cfg) as c:
            for mode in ["today", "evening", "weekly"]:
                print()
                print(activities.report(c, now.date(), cfg, mode, True))


if __name__ == "__main__":
    asyncio.run(demo())
