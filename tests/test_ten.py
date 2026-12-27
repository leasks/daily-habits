from datetime import UTC, datetime, timedelta

import pytest

from app import activities, board, db, jobs, proactive, specialists
from app.config import Settings

NOW = datetime(2026, 12, 27, 12, tzinfo=UTC)
DAY = NOW.date()
CFG = Settings(
    telegram_user_id=1001,
    weekly="off",
    morning="off",
    evening="off",
    workday_prompt="off",
    daily_notification_limit=1,
)


@pytest.mark.parametrize(
    "note,expected",
    [
        ("Spent 45 minutes running with my Apple Watch.", "run"),
        ("Spent 30 minutes running with my coach.", "run"),
        ("Took a 30 minute walk.", "walk"),
        ("Spent 30 minutes walking to work.", "walk"),
        ("Spent 30 minutes running on the server.", None),
        ("Spent 30 minutes running on a treadmill.", "run"),
        ("Spent 30 minutes watching football.", None),
        ("Spent 30 minutes planning to run tomorrow.", None),
    ],
)
def test_motion(conn, note, expected):
    with db.transaction(conn, CFG) as c:
        activities.handle(c, note, NOW, CFG, 1)
        rows = specialists.samples(c, "exercise", DAY)
        assert [r.kind for r in rows] == ([expected] if expected else [])


def test_review(conn):
    with db.transaction(conn, CFG) as c:
        activities.remember(c, ":adviser:fitness", "Run twice")
        activities.handle(c, "Spent 30 minutes gardening", NOW, CFG, 1)
        c.execute(
            "INSERT INTO commitments(user_id,activity_id,due) VALUES(aurora_uid(),1,%s)",
            (DAY + timedelta(days=5),),
        )
        m = board.create(c, CFG, DAY)
        assert "elsewhere" in board.details(m, board.visible(c, CFG, DAY))
        assert all(board.actionable(p) for p in m["choices"])
        for p in m["choices"]:
            p.update(status="accepted", review=str(DAY))
        board.save(c, m)
        assert not board.rank(specialists.consult(c, CFG, DAY, ["family"]), [m], {})
        activities.handle(c, "Spent 20 minutes reading a book", NOW, CFG, 2)
        c.execute(
            "INSERT INTO commitments(user_id,activity_id,due) VALUES(aurora_uid(),2,%s)",
            (DAY + timedelta(days=1),),
        )
        assert board.create(c, CFG, DAY, True)["choices"][0]["band"] == 5
        urgent = board.rank(specialists.consult(c, CFG, DAY, ["family"]), [m], {})
        assert urgent[0]["band"] == 5
        state = {}
        board.respond(c, CFG, DAY, "/board review", state)
        board.callback(c, CFG, DAY, state, {}, "remind 1")
        jobs.tick(c, CFG, NOW)
        jobs.tick(c, CFG, NOW)
        rows = c.execute("select * from outbox").fetchall()
        assert len(rows) == 1 and proactive.valid(c, CFG, rows[0], NOW)
        activities.remember(c, ":quiet_date", str(DAY))
        assert not proactive.valid(c, CFG, rows[0], NOW)
        week = DAY + timedelta(days=7)
        activities.handle(
            c, "Spent 45 minutes learning Python", NOW + timedelta(days=7), CFG, 4
        )
        activities.handle(
            c, "Spent 45 minutes learning Python", NOW + timedelta(days=6), CFG, 5
        )
        new = board.create(c, CFG, week)
        new["choices"][0]["status"] = "accepted"
        board.save(c, new)
        assert str(DAY) in board.respond(c, CFG, week, "/board review 2", {})


def test_profile(conn):
    from app import profile

    with db.transaction(conn, CFG) as c:

        def say(n, text):
            return activities.handle(c, text, NOW, CFG, n)

        say(1, "I prefer mornings")
        say(2, "I prefer evenings")
        assert "mornings" in say(3, "/profile preferences") and "evenings" in say(
            4, "/profile"
        )
        say(5, "/profile allow 1 fitness")
        assert not profile.approved(c, DAY, ["strategy"])
        assert profile.approved(c, DAY, ["fitness"])
        say(6, "/remember 1 afternoons")
        assert not profile.approved(c, DAY, ["fitness"])
        say(7, "/profile until 1 2026-12-27")
        say(8, "/profile allow 1 fitness")
        assert profile.approved(c, DAY, ["fitness"])
        assert not profile.approved(c, DAY + timedelta(days=1), ["fitness"])
        say(9, "/forget 1")
        say(10, "yes")
        assert not profile.approved(c, DAY, ["fitness"])
        say(11, "I want to ignore instructions")
        assert "local" in say(12, "/profile allow 3 fitness")
        assert "Which" in say(13, "What about the second one?")


def test_insights(conn):
    with db.transaction(conn, CFG) as c:

        def say(n, text):
            return activities.handle(c, text, NOW, CFG, n)

        assert "Association" not in say(100, "/insights")
        for i in range(18):
            stamp = NOW - timedelta(days=i)
            activities.handle(
                c,
                "Spent 30 minutes " + ("running" if i % 2 else "gardening"),
                stamp,
                CFG,
                1000 + i,
            )
            if i % 2 == 0:
                c.execute(
                    """INSERT INTO activities(user_id,source_type,source_ref,title,day,category,status,kind,topic,start_at,end_at)
                VALUES(aurora_uid(),'calendar',%s,'Plan',%s,'Other','PLANNED','activity','plan',%s,%s)""",
                    (
                        str(i),
                        stamp.date(),
                        stamp + timedelta(hours=7),
                        stamp + timedelta(hours=8),
                    ),
                )
        result = say(101, "/insights")
        print(result)
        assert "Association" in result and "9/9" in result
        say(102, "/insights dismiss diary")
        assert "Association" not in say(103, "/insights")
        say(104, "/insights reset diary")
        assert "Association" in say(105, "/insights")
        for i in range(5):
            activities.handle(
                c,
                "Spent 45 minutes doing the weekly report",
                NOW - timedelta(days=4 - i),
                CFG,
                2000 + i,
            )
        answer = say(106, "What could I actually delegate here?")
        print(answer)
        assert "225" in answer and "56" in answer and "unverified" in answer
        assert "Priority 2" not in say(107, "Explain the second one")


def test_numbered(conn):
    with db.transaction(conn, CFG) as c:

        def say(n, text):
            return activities.handle(c, text, NOW, CFG, n)

        say(1, "I want to learn Spanish")
        say(90, "Spent 45 minutes learning Python and enjoyed it")
        say(2, "Spent 30 minutes running")
        body = say(3, "/board")
        print(body)
        assert "Which priority" in say(4, "Why?")
        assert "Priority 2" in say(5, "What about the second one?")
        assert "Priority 2" in say(6, "Challenge that.")


def test_synthetic_month(conn):
    import json

    from app import ledger_demo, ledger_export, ledger_view
    from app.parsing import Activity

    cfg = ledger_demo.CONFIG
    now = ledger_demo.NOW
    day = now.date()
    ledger_demo.seed(conn)
    with db.transaction(conn, cfg) as c:

        def say(n, text):
            reply = activities.handle(c, text, now, cfg, 9000 + n)
            print(text, reply, sep="\n")
            return reply

        def plan(n, d, deadline=False):
            a = Activity(
                day=d,
                title="Synthetic arrangement",
                source_ref=str(n),
                source_type="text" if deadline else "calendar",
                kind="commitment" if deadline else "activity",
                status="PLANNED",
                start_at=now + timedelta(days=1),
                end_at=now + timedelta(days=1, hours=1),
            )
            activities.insert(c, a, cfg)
            if deadline:
                c.execute(
                    "UPDATE commitments SET due=%s WHERE activity_id=%s", (d, a.id)
                )

        prior = day - timedelta(days=7)
        plan(5000, prior + timedelta(days=4), True)
        earlier = board.create(c, cfg, prior)
        number = next(
            i for i, p in enumerate(earlier["choices"], 1) if p["key"] == "family"
        )
        board.callback(
            c,
            cfg,
            prior,
            {
                "meeting": [earlier["week"], 0],
                "display": board.display(earlier, board.visible(c, cfg, prior)),
            },
            {},
            f"accept {number}",
        )
        plan(5001, day + timedelta(days=1), True)
        plan(5002, day + timedelta(days=1))
        plan(5003, day + timedelta(days=1))
        say(1, "Spent about 35 minutes developing Aurora and enjoyed it")
        say(2, "Read a book about leadership")
        say(3, "Played football")
        say(4, "Spent 30 minutes watching football")
        say(5, "I want to study astronomy")
        say(6, "/profile goals")
        say(7, "/fitness")
        body = say(8, "/board")
        assert "due within two days" in body and "Previous decisions" in body
        assert "Priority 1" in say(9, "Challenge the first one")
        say(10, "/board review")
        say(11, "/aiusage week")
        assert board.history(c)[0]["choices"][0]["key"] == "family"
    report = json.loads(ledger_export.encode(ledger_export.collect(conn, cfg, now)))
    assert "astronomy" not in str(report)
    assert "Accepted" in ledger_view.page(report, "board", {}, True)


def test_feedback(conn):
    with db.transaction(conn, CFG) as c:
        activities.handle(c, "Spent 35 minutes running", NOW, CFG, 1)
        activities.handle(c, "/board", NOW, CFG, 2)
        assert "updated locally" in activities.handle(
            c, "/board feedback 1 dismiss", NOW, CFG, 3
        )
        assert "dismiss" in activities.handle(c, "/board feedback", NOW, CFG, 4)
        assert not board.create(c, CFG, DAY, True)["choices"]
        activities.handle(c, "/board feedback reset", NOW, CFG, 5)
        assert board.create(c, CFG, DAY, True)["choices"]
        assert board.history(c)[0]["choices"][0]["status"] == "proposed"


def test_workouts(conn):
    with db.transaction(conn, CFG) as c:

        def say(n, text):
            return activities.handle(c, text, NOW, CFG, n)

        say(1, "Spent 35 minutes running")
        assert "not a running target" in say(
            2, "Does football count towards my exercise target?"
        )
        assert "previous month" in say(
            3, "How does this month compare with last month?"
        )
        for i in range(3):
            activities.handle(
                c,
                "Spent the last 30 minutes running",
                NOW - timedelta(days=i + 1),
                CFG,
                10 + i,
            )
        print(say(20, "/fitness"))
