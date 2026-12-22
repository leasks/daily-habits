"""Synthetic London week through the real scheduler. Acknowledge deliveries locally."""

from datetime import UTC, datetime, timedelta
from itertools import count

from . import activities, calendar_sync, db, jobs, proactive
from .config import Settings
from .demo import fixture
from .parsing import Activity


def demo():
    print(
        "OFFLINE · synthetic week, 8–14 June 2026 · simulated Telegram acknowledgements · no model or email traffic"
    )
    cfg = Settings(
        telegram_user_id=1001,
        proactive_mode="balanced",
        workday_enabled=True,
        daily_notification_limit=3,
        ai_processing_mode="local",
    )
    seq = count(1)
    with fixture() as conn, db.transaction(conn, cfg) as c:

        def at(day, hour, minute=0):
            return datetime(2026, 6, day, hour, minute, tzinfo=cfg.zone).astimezone(UTC)

        def say(now, text):
            print(f"\n{now.astimezone(cfg.zone):%a %H:%M} · Stephen · {text}")
            print(activities.handle(c, text, now, cfg, next(seq)))

        def tick(now, expected=None):
            jobs.tick(c, cfg, now)
            check = c.execute(
                "SELECT result FROM proactive_runs WHERE stamp=%s", (now,)
            ).fetchone()["result"]
            print(f"\n{now.astimezone(cfg.zone):%A %H:%M} · local check · {check}")
            if expected:
                assert check == expected
            for r in c.execute(
                "SELECT * FROM outbox WHERE sent_at IS NULL ORDER BY id"
            ).fetchall():
                assert proactive.valid(c, cfg, r, now)
                print(r["body"])
                proactive.delivered(c, r["turn_ref"], now)
                c.execute(
                    "UPDATE outbox SET body=NULL,sent_at=%s WHERE id=%s", (now, r["id"])
                )

        def schedule(title, minute):
            start = at(8, 18, minute)
            return Activity(
                source_type="calendar",
                source_ref=title,
                title=title,
                day=start.date(),
                start_at=start,
                end_at=start + timedelta(hours=1),
                status="PLANNED",
            )

        family = schedule("Family dinner", 0)
        football = schedule("Football fixture", 30)
        calendar_sync.store(c, [family, football])
        say(at(8, 6, 20), "/priorities Finish the Aurora review")
        say(at(8, 6, 25), "I want to protect Saturday mornings for family.")
        tick(at(8, 6, 45))
        say(at(8, 6, 50), "Accept plan")
        say(at(8, 7), "/attention")
        print("\nSynthetic calendar update · football cancelled")
        calendar_sync.store(c, [football.model_copy(update={"cancelled": True})])
        say(at(8, 7, 5), "/attention")
        print(
            "Resolved",
            c.execute(
                "SELECT count(*) n FROM attention WHERE status='RESOLVED'"
            ).fetchone()["n"],
        )
        say(at(8, 11), "I promised to call today by 12:00")
        say(at(8, 11, 1), "I will collect tickets today by 12:15")
        tick(at(8, 11, 15), "queued")
        say(at(8, 11, 30), "/commitments")
        for r in c.execute(
            "SELECT activity_id FROM commitments ORDER BY activity_id"
        ).fetchall():
            say(at(8, 11, 45), f"/done {r['activity_id']}")
        say(at(8, 15), "I promised to return the book today by 16:00")
        tick(at(8, 15, 15), "cap")
        say(at(8, 15, 20), "Show my commitments")
        say(at(8, 15, 25), "That's done.")
        say(
            at(8, 17),
            "/workday 4 hours of meetings, 45 minutes frustrating reporting, 2 hours strategic planning",
        )
        say(at(8, 20), "Plan my day.")
        say(at(8, 20, 1), "I don't have the energy for that tonight.")
        say(at(8, 20, 2), "Move that to tomorrow.")
        tick(at(8, 20, 30))
        say(at(9, 9), "I promised to check the family request tomorrow")
        say(at(9, 9, 1), "I'm waiting for someone else.")
        say(at(9, 9, 2), "Who am I waiting for?")
        tick(at(9, 17, 30))
        say(
            at(9, 17, 35),
            "/workday 45 minutes frustrating reporting and 2 hours meetings",
        )
        say(
            at(10, 10),
            "I've decided to delegate reporting because collection takes too long.",
        )
        say(at(10, 10, 1), "Yes")
        say(at(10, 10, 2), "/decisions D1 review 12/06/2026")
        say(at(10, 17), "/workday 45 minutes frustrating reporting")
        say(at(10, 18), "/insights")
        say(
            at(11, 9),
            "/experiments start Share reporting | Repeated effort | Three reports | Less prep",
        )
        say(at(11, 17), "/workday 25 minutes reporting")
        tick(at(12, 6, 45))
        say(at(12, 17), "/workday 25 minutes reporting")
        ids = ",".join(
            str(r["id"])
            for r in c.execute(
                "SELECT id FROM activities WHERE topic='reporting' ORDER BY id"
            )
        )
        say(at(12, 17, 5), f"/experiments measure 1 {ids} 10 5")
        tick(at(13, 9), "idle")
        say(at(13, 9, 1), "Find me an hour to work on Aurora.")
        say(at(13, 12), "Spent the morning with family. Best part of the day.")
        tick(at(14, 18))
        assert not c.execute("SELECT 1 FROM ai_usage").fetchone()
        print("\nEnd · no external action or paid requests.")


if __name__ == "__main__":
    demo()
