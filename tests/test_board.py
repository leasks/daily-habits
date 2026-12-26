from datetime import UTC, datetime, timedelta

import pytest

from app import activities, board, briefings, db, jobs, menus, specialists
from app.chief_demo import CFG

NOW = datetime(2026, 12, 27, 18, tzinfo=UTC)
DAY = NOW.date()


@pytest.mark.parametrize(
    "question,expected",
    [
        ("How's my running going?", ("fitness",)),
        ("What could I delegate at work?", ("work",)),
        ("What do I need to sort out before the weekend?", ("family",)),
        (
            "Is spending so much time on Aurora worthwhile?",
            ("learning", "engineering", "strategy"),
        ),
        (
            "Why am I finding it difficult to make time for exercise?",
            ("fitness", "family", "work"),
        ),
        ("/workday", ()),
        ("Spent an hour running", ()),
    ],
)
def test_route(question, expected):
    assert specialists.route(question) == expected


def test_review(conn):
    with db.transaction(conn, CFG) as c:
        with pytest.raises(PermissionError):
            specialists.project(c, "fitness", "pipeline", DAY)

        def say(s, i):
            return activities.handle(c, s, NOW, CFG, i)

        say("Spent 45 minutes running", 1)
        say("Spent 60 minutes developing Aurora", 2)
        assert "45 min" in say("/fitness", 3)
        assert "60 min" not in say("/fitness", 4)
        print(say("/board preview", 5))
        assert not board.history(c)
        assert "proposed" in say("/board", 6)
        assert "proposed" in say("/board", 7)
        assert len(board.history(c)) == 1

        def press(ref, action):
            s = c.execute(
                "UPDATE conversation_turns SET sent_ids=ARRAY[33]::bigint[] WHERE ref=%s RETURNING subject",
                (ref,),
            ).fetchone()["subject"]
            ui = s["ui"]
            payload = {
                "callback": f"au:{ui['nonce']}:{ui['actions'].index(action)}",
                "message_id": 33,
            }
            return menus.callback(c, payload, NOW, CFG, 10, {})

        assert "accepted" in press("6", "board accept 1")
        assert "changed" in press("7", "board defer 1")
        assert "Weekly priority" in briefings.render(
            c, CFG, NOW + timedelta(days=1), "morning", {}
        )
        assert "no progress evidence" in activities.handle(
            c, "/board", NOW + timedelta(days=7), CFG, 8
        )
        assert not c.execute("SELECT * FROM commitments").fetchall()


@pytest.mark.parametrize(
    "now",
    [
        NOW,
        datetime(2026, 3, 29, 17, tzinfo=UTC),
        datetime(2026, 10, 25, 18, tzinfo=UTC),
    ],
)
def test_schedule(conn, now):
    cfg = CFG.model_copy(
        update={
            "board_enabled": True,
            "weekly": "off",
            "morning": "off",
            "evening": "off",
            "workday_prompt": "off",
        }
    )
    with db.transaction(conn, cfg) as c:
        jobs.tick(c, cfg, now)
        jobs.tick(c, cfg, now)
        assert [r["turn_ref"] for r in c.execute("select turn_ref from outbox")] == [
            "job:board:" + str(now.date())
        ]
        from app import proactive

        row = c.execute("SELECT * FROM outbox").fetchone()
        assert proactive.valid(c, cfg, row, now)
        assert not proactive.valid(c, CFG, row, now)
