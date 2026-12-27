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


@pytest.mark.parametrize(
    "question,expected",
    [
        ("Is the builder running?", set()),
        ("How is my run training going?", {"fitness"}),
        ("How many miles did I run this week?", {"fitness"}),
        ("What tends to stop me exercising?", {"fitness", "work", "family"}),
        ("Am I exercising enough compared with my usual routine?", {"fitness"}),
        ("How could I make time for another run?", {"fitness", "work", "family"}),
        ("What am I spending too much time on?", set(specialists.REGISTRY)),
        ("Am I making progress against my goals?", {"strategy"}),
        (
            "Is all this time developing Aurora worthwhile?",
            {"learning", "engineering", "strategy"},
        ),
        ("What would the board recommend?", set(specialists.REGISTRY)),
        ("Where could I realistically recover two hours?", set(specialists.REGISTRY)),
        ("What does my fitness coach think?", {"fitness"}),
    ],
)
def test_context(conn, question, expected):
    with db.transaction(conn, CFG) as c:
        activities.handle(c, question, NOW, CFG, 1)
        subject = c.execute(
            "SELECT subject FROM conversation_turns WHERE ref='1'"
        ).fetchone()["subject"]
        assert set(subject.get("advisers", [])) == expected
        assert not c.execute("SELECT * FROM activities").fetchone()


def test_mixed_and_overlaps(conn):
    with db.transaction(conn, CFG) as c:
        activities.handle(c, "Spent 45 minutes walking with family", NOW, CFG, 1)
        row = c.execute("SELECT * FROM activities").fetchone()
        assert row["category"] == "Family and relationships"
        assert [r.minutes for r in specialists.samples(c, "exercise", DAY)] == [45]
        for key, value in (
            ("cancelled", True),
            ("source_type", "calendar"),
        ):
            with c.transaction(force_rollback=True):
                c.execute("UPDATE activities SET " + key + "=%s", (value,))
                assert not specialists.samples(c, "exercise", DAY)
        activities.handle(c, "Spent 45 minutes gardening", NOW, CFG, 2)
        c.execute("UPDATE activities SET relation='overlap', related_id=2 WHERE id=1")
        assert not specialists.samples(c, "exercise", DAY)
