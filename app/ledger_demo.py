"""No production settings. Seed only a disposable, private socket cluster."""

import json
from datetime import UTC, datetime, timedelta

from psycopg.types.json import Jsonb

from . import activities, measurement
from .config import Settings
from .db import transaction
from .demo import fixture
from .ledger_export import collect, encode
from .ledger_metrics import DAY
from .parsing import Activity

NOW = datetime(2026, 6, 26, 13, 15, tzinfo=UTC)
CONFIG = Settings(
    telegram_user_id=1001,
    workday_enabled=True,
    calendar_include="Synthetic",
    monthly_budget=10,
    daily_budget=1,
)


def seed(conn):
    day = NOW.date()
    with transaction(conn, CONFIG) as c:
        index = 0

        def log(offset, title, category, minutes=None, start=None, **kw):
            nonlocal index
            index += 1
            d = day - offset * DAY
            stamp = (
                datetime.combine(
                    d, datetime.strptime(start, "%H:%M").time(), CONFIG.zone
                )
                if start
                else None
            )
            a = Activity(
                day=d,
                title=title,
                category=category,
                minutes=minutes,
                topic=kw.pop("topic", title.lower()),
                source_ref=str(index),
                start_at=stamp,
                end_at=stamp + timedelta(minutes=minutes)
                if stamp and minutes
                else None,
                **kw,
            )
            activities.insert(c, a, CONFIG)
            return a

        for i in reversed(range(35)):
            d = day - i * DAY
            if d.weekday() < 5 and i not in (10, 11):
                log(
                    i,
                    "Quarterly planning",
                    "Strategic work",
                    90 if i == 0 else 60 + i % 3 * 15,
                    "09:00",
                    topic="planning",
                )
                log(
                    i,
                    "Team check-in",
                    "Career and leadership",
                    45,
                    "10:30",
                    timing_precision="relative",
                    topic="stand-up",
                )
                log(
                    i,
                    "Weekly reporting",
                    "Administration",
                    45,
                    "11:30",
                    topic="reporting",
                    frustration=True,
                    automation=True,
                )
                if i:
                    log(
                        i,
                        "Review the project board",
                        "Administration",
                        25,
                        "14:00",
                        topic="project board",
                    )
                    log(
                        i,
                        "Coaching session",
                        "Career and leadership",
                        60,
                        "15:00",
                        topic="coaching session",
                        enjoyment=True,
                    )
            if i % 2 == 0:
                log(i, "Morning run", "Health and energy", 30, "07:00", enjoyment=True)
            if i:
                log(
                    i,
                    "Dinner with family",
                    "Family and relationships",
                    60,
                    "18:30",
                    enjoyment=True,
                )
                if i % 3 == 0:
                    log(i, "Reading", "Rest and leisure", 35, "21:00", enjoyment=True)
        log(1, "Project catch-up", "Career and leadership", 30, "10:15")
        log(
            0,
            "Lunch with family",
            "Family and relationships",
            45,
            "12:45",
            enjoyment=True,
        )
        log(
            0,
            "Reading",
            "Learning and creativity",
            30,
            estimate_start=NOW - timedelta(minutes=35),
            estimate_end=NOW - timedelta(minutes=5),
            timing_precision="estimated",
            confidence="estimated",
        )
        corrected = log(0, "Household paperwork", "Administration", 25)
        activities.change(c, corrected, "correct", minutes=15)
        log(0, "Sort out travel insurance", "Administration")
        log(
            2,
            "Meetings",
            "Career and leadership",
            source_type="workday",
            status="OBSERVED",
            work_band="2–4 hours",
        )
        for i in (1, 3, 4):
            log(
                i,
                "Collect team availability",
                "Administration",
                35,
                "16:00",
                topic="availability",
                delegation=True,
            )
            log(
                i,
                "Sort incoming invoices",
                "Administration",
                20,
                "17:00",
                topic="invoices",
                frustration=True,
            )
        for title, start, n in [
            ("Design review", "14:30", 45),
            ("Catch up with James", "16:00", 30),
            ("Family dinner", "18:30", 60),
        ]:
            log(0, title, "Other", n, start, source_type="calendar", status="PLANNED")
        c.execute(
            "UPDATE activities SET updated_at=%s WHERE source_type='calendar'", (NOW,)
        )
        for title, due, waiting in [
            ("Review the project proposal", -1, False),
            ("Confirm the weekend plans", 0, False),
            ("Send the weekly update", 0, False),
            ("Revised quote from the garage", 2, True),
        ]:
            a = log(1, title, "Other", kind="commitment", status="PLANNED")
            c.execute(
                "UPDATE commitments SET due=%s,waiting=%s WHERE activity_id=%s",
                (day + due * DAY, waiting, a.id),
            )
        c.execute(
            "INSERT INTO holidays(user_id,first_day,return_day,full_mode,release_hours,late,pause_builder) VALUES(aurora_uid(),%s,%s,true,true,true,true)",
            (day - 11 * DAY, day - 9 * DAY),
        )
        for topic, status, build, cost in [
            ("reporting", "IDENTIFIED", 60, 5),
            ("availability", "INVESTIGATING", 25, 0),
            ("project board", "DISMISSED", 0, 0),
            ("invoices", "IDENTIFIED", 10, 0),
            ("receipts", "IMPLEMENTED", 30, 10),
            ("shopping", "APPROVED", 15, 5),
        ]:
            c.execute(
                "INSERT INTO automation_opportunities(user_id,topic,status,investigation,details) VALUES(aurora_uid(),%s,%s,%s,'{}')",
                (topic, status, Jsonb({"build": build, "maintenance": cost})),
            )
        for name, topic, after, maintenance in [
            ("Batch receipt filing", "receipts", 15, 10),
            ("Automated list reminders", "lists", 40, 20),
            ("Shared shopping list", "shopping", None, 0),
        ]:
            trial = c.execute(
                """INSERT INTO experiments(user_id,proposal,reason,baseline,expected,started,review_on)
                VALUES(aurora_uid(),%s,'Routine','Manual','Less time',%s,%s) RETURNING id""",
                (name, day - 15 * DAY if after else day - 2 * DAY, day + 5 * DAY),
            ).fetchone()["id"]
            if after:
                ids = [
                    log(
                        i,
                        name,
                        "Administration",
                        60 if i > 15 else after,
                        "20:00" if topic == "receipts" else "16:00",
                        topic=topic,
                    ).id
                    for i in (32, 26, 19, 14, 12, 8)
                ]
                measurement.measure(
                    c,
                    day,
                    f"measure {trial} "
                    + ",".join(map(str, ids))
                    + f" 30 {maintenance} 15",
                )
                measurement.measure(c, day, f"verify {trial}")
                c.execute(
                    "UPDATE experiments SET status=%s WHERE id=%s",
                    ("closed" if after == 15 else "stopped", trial),
                )
        c.execute(
            """INSERT INTO engineering_jobs(user_id,topic,experiment,brief,policy,created_at,status,result)
          VALUES(aurora_uid(),'receipts',1,%s,'{}',%s,'adopted','{"tests":"passed"}')""",
            (Jsonb({"base": "fa123456" * 5}), NOW - 16 * DAY),
        )
        for i in range(23):
            c.execute(
                """INSERT INTO ai_usage(user_id,ref,role,model,reserved_usd,estimated_usd,input_tokens,output_tokens,provider_completed,completed,created_at)
              VALUES(aurora_uid(),%s,%s,'fixture',0.05,0.012,1400,162,true,true,%s)""",
                (str(i), "ask" if i % 3 else "review", NOW - i * DAY),
            )
        c.execute(
            """INSERT INTO reply_metrics(user_id,ref,stamp,route,reason,generated,delivered)
          SELECT aurora_uid(),i::text,%s,'chat','fixture',i<16,%s FROM generate_series(1,72) i""",
            (NOW, NOW),
        )
        c.execute(
            "INSERT INTO scheduled_job_runs(user_id,job,day,created_at) VALUES(aurora_uid(),'morning',%s,%s)",
            (day, NOW - timedelta(hours=7)),
        )


def synthetic_board(conn):
    from . import board

    with transaction(conn, CONFIG) as c:
        m = board.create(c, CONFIG, NOW.date())
        for i, action in enumerate(("accept", "defer"), 1):
            if i <= len(m["choices"]):
                board.callback(
                    c,
                    CONFIG,
                    NOW.date(),
                    {
                        "meeting": [m["week"], i - 1],
                        "display": board.display(
                            m, board.visible(c, CONFIG, NOW.date())
                        ),
                    },
                    {},
                    f"{action} {i}",
                )


if __name__ == "__main__":
    import asyncio

    from .chief_demo import CFG, simulate
    from .ledger_web import serve

    with fixture() as conn:
        seed(conn)
        asyncio.run(simulate(conn))
        synthetic_board(conn)
        report = json.loads(encode(collect(conn, CFG, NOW)))
    print("Synthetic Ledger · http://127.0.0.1:8787 · Ctrl-C to stop", flush=True)
    serve(demo=report)
