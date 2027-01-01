from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest

from app import activities, board, db, job_health, jobs, specialists
from app.config import Settings
from app.demo import fixture
from app.specialists import DAY, Sample, assess

NOW = datetime(2026, 12, 27, 18, tzinfo=UTC)
TODAY = NOW.date()
CFG = Settings(
    telegram_user_id=1001,
    workday_enabled=True,
    board_enabled=True,
    weekly="18:00",
    weekly_day=6,
    morning="off",
    evening="off",
    workday_prompt="off",
    daily_notification_limit=1,
)


def test_candidates():
    sample = Sample(1, TODAY, 30, "run", False, False, False)
    fitness = assess("fitness", TODAY, {"exercise": [sample], "fitness goals": []})
    engineering = assess(
        "engineering", TODAY, {"pipeline": ({"cases": 1, "jobs": 0}, None)}
    )
    learning = assess(
        "learning",
        TODAY,
        {"learning": [sample._replace(kind="learning", enjoyed=True)]},
    )
    family = assess(
        "family",
        TODAY,
        {
            "plans": [
                {
                    "id": 2,
                    "start_at": None,
                    "end_at": None,
                    "day": TODAY + DAY,
                    "deadline": True,
                }
            ]
        },
    )
    reports = [fitness, engineering, learning, family]
    ranked = board.rank(reports, [], {})
    assert ranked == board.rank(reversed(reports), [], {})
    assert [p["key"] for p in ranked] == [
        "family",
        "engineering",
        "learning",
        "fitness",
    ]
    assert ranked[2]["text"].startswith("Keep")
    assert (
        board.rank(reports, [], {"fitness": "Maintain running"})[1]["key"] == "fitness"
    )
    ranked[3]["status"] = "rejected"
    assert not board.rank([fitness], [{"choices": ranked}], {})
    assert board.rank([fitness], [{"choices": ranked}], {"fitness": "New goal"})
    assert not board.rank([assess("learning", TODAY, {"learning": []})], [], {})


def test_follow_through(conn):
    with db.transaction(conn, CFG) as c:
        activities.handle(c, "Spent 45 minutes running", NOW, CFG, 1)
        g = {}
        board.respond(c, CFG, TODAY, "I would like to run three times a week.", g)
        assert not board.objective(c, "fitness")
        board.callback(c, CFG, TODAY, g, {}, "goal")
        assert "recorded runs 1 · target three" in board.respond(
            c, CFG, TODAY, "/fitness", {}
        )
        before = {}
        board.respond(c, CFG, TODAY, "/board", before)
        draft = {}
        board.respond(
            c,
            CFG,
            TODAY,
            "Make that two runs rather than three, and review it in a fortnight.",
            draft,
            before,
        )
        after = {}
        board.callback(c, CFG, TODAY, draft, after, "revise 1")
        p = board.history(c)[0]["choices"][0]
        assert (
            p["status"] == "proposed"
            and p["review"] == str(TODAY + 14 * DAY)
            and p["text"] == "Plan two runs."
        )
        assert "changed" in board.callback(c, CFG, TODAY, draft, {}, "revise 1")
        accepted = {}
        board.callback(c, CFG, TODAY, after, accepted, "accept 1")
        assert not c.execute("SELECT * FROM commitments").fetchone()
        activities.handle(c, "Spent 30 minutes gardening", NOW, CFG, 2)
        c.execute("INSERT INTO commitments(user_id,activity_id) VALUES(aurora_uid(),2)")
        draft = {}
        board.respond(c, CFG, TODAY, "/board link 1 #2", draft, accepted)
        board.callback(c, CFG, TODAY, draft, {}, "link 1")
        assert board.history(c)[0]["choices"][0]["link"] == 2
        assert c.execute("SELECT count(*) n FROM commitments").fetchone()["n"] == 1
        week = TODAY + 7 * DAY
        assert not board.create(c, CFG, week)["choices"]
        review = {}
        board.respond(c, CFG, week, "/board previous", review)
        started = {}
        board.callback(c, CFG, week, review, started, "start 1")
        assert board.history(c)[1]["choices"][0]["status"] == "in progress"
        board.callback(c, CFG, week, started, {}, "complete 1")
        assert board.history(c)[1]["choices"][0]["status"] == "completed"
        assert not c.execute("SELECT * FROM experiments").fetchone()


@pytest.mark.parametrize("mode", ["manual", "quiet", "preview", "disabled", "failed"])
def test_slots(conn, monkeypatch, mode):
    cfg = CFG.model_copy(update={"board_enabled": mode != "disabled"})
    with db.transaction(conn, cfg) as c:
        if mode == "manual":
            board.respond(c, cfg, TODAY, "/board", {})
        if mode == "preview":
            board.respond(c, cfg, TODAY, "/board preview", {})
            assert not board.history(c)
        if mode == "quiet":
            activities.remember(c, ":quiet_date", str(TODAY))
        if mode == "failed":

            def fail(*args):
                raise ValueError

            with monkeypatch.context() as patch:
                patch.setattr(board, "render", fail)
                # The stage rolls back its own reservation. Other jobs may commit.
                assert not jobs.tick(c, cfg, NOW)
                assert "jobs" not in job_health.stamps(c)
                assert (
                    job_health.read(c, "jobs.last.essential")["error"] == "ValueError"
                )
            assert (
                not board.history(c)
                and not c.execute("SELECT * FROM scheduled_job_runs").fetchone()
            )
        jobs.tick(c, cfg, NOW)
        jobs.tick(c, cfg, NOW)
        runs = c.execute("SELECT * FROM scheduled_job_runs").fetchall()
        sent = c.execute("SELECT turn_ref FROM outbox").fetchall()
        if mode in ("quiet", "manual"):
            assert not runs and not sent
        else:
            assert len(runs) == len(sent) == 1
            assert sent[0]["turn_ref"].startswith(
                "job:weekly:" if mode == "disabled" else "job:board:"
            )


def test_concurrent(conn):
    def tick(_):
        with fixture() as other, db.transaction(other, CFG) as c:
            jobs.tick(c, CFG, NOW)

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(tick, range(2)))
    with db.transaction(conn, CFG) as c:
        assert len(board.history(c)) == 1
        assert c.execute("SELECT count(*) n FROM outbox").fetchone()["n"] == 1
        assert (
            c.execute("SELECT count(*) n FROM scheduled_job_runs").fetchone()["n"] == 1
        )


def test_excluded_day_and_leave(conn):
    cfg = CFG.model_copy(
        update={
            "workday_prompt": "18:00",
            "workday_days": "6",
            "workday_exclude": str(TODAY),
        }
    )
    with db.transaction(conn, cfg) as c:
        for i in range(3):
            activities.handle(
                c,
                "/workday 45 minutes reporting",
                NOW - timedelta(days=i + 1),
                cfg,
                i + 1,
            )
        assert "workday_prompt" not in jobs.due(cfg, NOW)
        assert specialists.consult(c, cfg, TODAY, ["work"])[0].metrics["minutes"] == 135
        c.execute(
            "INSERT INTO holidays(user_id,first_day,return_day,full_mode,release_hours,late,pause_builder) VALUES(aurora_uid(),%s,%s,true,true,true,true)",
            (TODAY, TODAY + DAY),
        )
        assert not specialists.consult(c, cfg, TODAY, ["work"])
        assert "135 min" in board.respond(c, cfg, TODAY, "/work", {})
