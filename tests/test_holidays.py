from datetime import UTC, date, datetime, timedelta

from app import activities, buttons, capacity, holidays, jobs, menus, proactive
from app.config import Settings
from app.db import transaction

cfg = Settings(
    telegram_user_id=1001,
    workday_enabled=True,
    workday_include="2026-06-05",
    workday_exclude="2026-06-08",
)
now = datetime(2026, 6, 5, 16, 30, tzinfo=UTC)


def test_workday_override_and_stale_delivery(conn):
    with transaction(conn, cfg) as c:
        jobs.tick(c, cfg, now)
        row = c.execute(
            "SELECT * FROM outbox WHERE turn_ref LIKE 'job:workday_prompt:%'"
        ).fetchone()
        assert proactive.valid(c, cfg, row, now)
        answer = activities.handle(c, "I'm on holiday until 4 January.", now, cfg, 100)
        assert "04 January 2027" in answer
        assert not holidays.active(c, now.date())["away"]
        activities.handle(c, "Yes", now, cfg, 101)
        subject = c.execute(
            "UPDATE conversation_turns SET sent_ids=ARRAY[1]::bigint[] WHERE ref='101' RETURNING subject"
        ).fetchone()["subject"]
        cb = {
            "callback": subject["keyboard"]["inline_keyboard"][0][0]["callback_data"],
            "message_id": 1,
        }
        assert "Workday only" in menus.callback(c, cb, now, cfg, 102, {})
        assert not buttons.consume(c, cb, now)
        assert not proactive.valid(c, cfg, row, now)
        assert capacity.working(c, cfg, now.date())
        assert not holidays.active(c, date(2027, 1, 4))["away"]
        activities.handle(c, "I'm back at work", now, cfg, 103)
        assert proactive.valid(c, cfg, row, now)


def test_full_and_overlap(conn):
    with transaction(conn, cfg) as c:
        for i, phrase in enumerate(
            (
                "I'm taking Friday off",
                "I'm off work next week",
                "/holiday 05/06/2026 10/06/2026",
            )
        ):
            state = {}
            assert "returning" in holidays.respond(
                c, now.date(), phrase.lower(), {}, state
            )
            holidays.choose(c, now.date(), {}, state, "late")
        assert not capacity.working(c, cfg, now.date())
        assert holidays.active(c, now.date())["pause"]
        assert "09:00" == holidays.effective(c, cfg, now.date()).morning
        jobs.tick(c, cfg, now)
        assert not c.execute("SELECT * FROM outbox").fetchone()
        holidays.respond(c, now.date(), "/holiday cancel 3", {}, {})
        assert capacity.working(c, cfg, now.date())
        assert holidays.active(c, now.date() + timedelta(days=4))["away"]
        holidays.respond(c, now.date(), "/holiday cancel", {}, {})
        assert cfg.morning == "06:45"
        assert not capacity.working(c, cfg, date(2026, 6, 8))
        assert not holidays.active(c, date(2026, 6, 9))["away"]
