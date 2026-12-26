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


def test_synthetic_provider():
    from app.fitness import Workout, reconcile

    run = Workout("synthetic:42", DAY, 45, "run")
    assert reconcile([run, run], DAY, DAY) == [run]
    with pytest.raises(ValueError):
        reconcile([run, Workout(run.identity, DAY, 50, "run")], DAY, DAY)
    print(
        "Synthetic Strava example · one 45 minute run after matching two identical copies. No connected account."
    )


def test_personal_week(conn):
    import json

    from app.ledger_demo import CONFIG, NOW, seed, synthetic_board
    from app.ledger_export import collect, encode
    from app.ledger_view import page

    seed(conn)
    synthetic_board(conn)
    with db.transaction(conn, CONFIG) as c:
        meeting = board.history(c)[0]
        print(board.render(c, CONFIG, NOW.date(), meeting))
    data = json.loads(encode(collect(conn, CONFIG, NOW)))
    assert "Accepted" in page(data, "board", {}, True)
    assert "&lt;div" not in page(data, "board", {}, True)
    assert "references" not in str(data["board"])


@pytest.mark.parametrize(
    "verb,status",
    [("defer", "deferred"), ("reject", "rejected"), ("modify", "proposed")],
)
def test_decisions(conn, verb, status):
    with db.transaction(conn, CFG) as c:
        activities.handle(c, "Spent 45 minutes running", NOW, CFG, 1)
        m = board.create(c, CFG, DAY)
        board.callback(c, CFG, DAY, {"meeting": [m["week"], 0]}, {}, verb + " 1")
        choice = board.history(c)[0]["choices"][0]
        assert choice["status"] == status
        assert choice["events"] == [[str(DAY), verb]]
        if verb == "modify":
            assert choice["text"] != m["choices"][0]["text"]


def test_safety(conn):
    with db.transaction(conn, CFG) as c:
        activities.handle(c, "Spent 30 minutes running", NOW, CFG, 1)
        c.execute("UPDATE activities SET status='PLANNED'")
        assert "0 sessions" in board.respond(c, CFG, DAY, "/fitness", {})
        c.execute(
            "INSERT INTO holidays(user_id,first_day,return_day,full_mode,release_hours,late,pause_builder) VALUES(aurora_uid(),%s,%s,true,true,true,true)",
            (DAY, DAY + timedelta(days=2)),
        )
        assert "Work Strategist" not in board.respond(c, CFG, DAY, "/board preview", {})
        assert "disabled" in board.respond(
            c,
            CFG.model_copy(update={"specialists_disabled": "fitness"}),
            DAY,
            "/fitness",
            {},
        )
        assert "check availability" in board.respond(
            c, CFG, DAY, "Help me find three opportunities to exercise next week.", {}
        )


def test_included_call(conn):
    with db.transaction(conn, CFG) as c:
        activities.handle(c, "Spent 60 minutes gardening", NOW, CFG, 1)
        response = activities.handle(
            c,
            "Actually that was closer to an hour and a half and the last 20 minutes were a call.",
            NOW,
            CFG,
            2,
        )
        assert "including" in response
        ui = c.execute(
            "UPDATE conversation_turns SET sent_ids=ARRAY[99]::bigint[] WHERE ref='2' RETURNING subject"
        ).fetchone()["subject"]["ui"]
        payload = {"message_id": 99, "callback": f"au:{ui['nonce']}:0"}
        assert "Updated" in menus.callback(c, payload, NOW, CFG, 3, {})
        assert [r["minutes"] for r in c.execute("SELECT minutes FROM activities")] == [
            90
        ]
        activities.undo(c)
        assert c.execute("SELECT minutes FROM activities").fetchone()["minutes"] == 60


@pytest.mark.parametrize(
    "text,expected",
    [
        ("How's my running going?", "Fitness Coach"),
        ("Which of my objectives am I neglecting?", "Strategy Adviser"),
        ("What should I prioritise next week?", "Fitness Coach"),
        ("Get the board's view on this.", "Engineering Manager"),
        ("Ask the engineering manager what is worth building.", "Engineering Manager"),
        ("What could I delegate at work?", "Work Strategist"),
        ("What do I need to sort out before the weekend?", "Family and Home PA"),
    ],
)
def test_dispatch(conn, text, expected):
    with db.transaction(conn, CFG) as c:
        assert expected in activities.handle(c, text, NOW, CFG, 1)
