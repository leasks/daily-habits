from datetime import UTC, datetime, timedelta

import pytest

from app import activities, db, specialists
from app.chief_demo import CFG

NOW = datetime(2026, 12, 27, 18, tzinfo=UTC)
DAY = NOW.date()
WEEK = timedelta(days=7)


@pytest.mark.parametrize(
    "text",
    [
        "running tests",
        "running the school fundraiser",
        "running late",
        "running a meeting",
        "running a business",
        "running a report",
        "running errands",
        "running software",
        "walking someone through a presentation",
        "reading emails",
        "reading an invoice",
        "watching football",
        "coaching football",
        "taking my child to football",
        "organising training",
        "planning a future run",
        "watching someone else exercise",
    ],
)
def test_no_activity(conn, text):
    with db.transaction(conn, CFG) as c:
        activities.handle(c, "Spent 30 minutes " + text, NOW, CFG, 1)
        assert not specialists.samples(c, "exercise", DAY)
        assert not specialists.samples(c, "learning", DAY)


@pytest.mark.parametrize(
    "text,kind",
    [
        ("Went for a run", "run"),
        ("Spent 30 minutes running", "run"),
        ("Completed my Runna session", "run"),
        ("Went jogging", "run"),
        ("Did a strength workout", "gym"),
        ("Went for a walk with the family", "walk"),
        ("Spent an hour at the gym", "gym"),
        ("Went cycling", "ride"),
        ("Completed a treadmill session", "run"),
        ("Played football", "football"),
        ("Spent 45 minutes learning Python", "learning"),
        ("Read a book about leadership", "learning"),
        ("Really enjoyed learning how Aurora works", "learning"),
    ],
)
def test_activity(conn, text, kind):
    with db.transaction(conn, CFG) as c:
        activities.handle(c, text, NOW, CFG, 1)
        rows = specialists.samples(c, "exercise", DAY) + specialists.samples(
            c, "learning", DAY
        )
        assert [a.kind for a in rows] == [kind], c.execute(
            "select title,status,kind from activities"
        ).fetchall()
        assert c.execute("select count(*) n from activities").fetchone()["n"] == 1


def test_category(conn):
    with db.transaction(conn, CFG) as c:
        activities.handle(c, "Spent about 40 minutes running", NOW, CFG, 1)
        assert specialists.samples(c, "exercise", DAY)[0].estimated
        activities.handle(c, "/correct 1 Administration", NOW, CFG, 2)
        assert not specialists.samples(c, "exercise", DAY)
        activities.undo(c)
        assert specialists.samples(c, "exercise", DAY)[0].minutes == 40
