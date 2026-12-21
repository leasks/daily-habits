from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app import activities, db, jobs, memory, telegram, workday, worker
from app.config import Settings
from app.review import totals

cfg = Settings(telegram_user_id=1001, workday_enabled=True)
now = datetime(2026, 6, 12, 16, 30, tzinfo=UTC)
day = now.date()
example = (
    "Pretty meeting-heavy today. Around five hours of meetings, probably two hours that were really useful. "
    "Spent another hour pulling together reports, 45 minutes dealing with an unexpected issue and half an hour working on strategy. "
    "Definitely doing too much reporting myself."
)


def test_work_example(conn):
    with db.transaction(conn, cfg) as c:
        result = activities.handle(c, example, now, cfg, 1)
        assert (
            "approximately 7h 15m" in result
            and "2h useful" in result
            and "delegation" in result
            and result.count("?") == 1
        )
        assert "6h 15m" in activities.handle(
            c, "Actually the reporting was part of the meetings.", now, cfg, 2
        )
        assert "4h 15m" in activities.handle(
            c, "Only three hours of meetings in the end.", now, cfg, 3
        )
        assert "Friction" not in activities.handle(
            c, "Nothing particularly frustrating today.", now, cfg, 4
        )
        assert "delegation" in activities.handle(
            c, "Reporting is the main thing I want to delegate.", now, cfg, 5
        )
        activities.handle(c, "That was yesterday.", now, cfg, 6)
        assert not workday.entries(c, day, day)
        assert "4h 15m" in activities.handle(c, "/yesterday", now, cfg, 7)
        assert "DELEGATE" in activities.handle(c, "/week", now, cfg, 8)
        assert "Meeting" not in memory.context(c, cfg, now, "Meeting")
        assert not c.execute("SELECT * FROM interpretation_queue").fetchall()


@pytest.mark.parametrize(
    "text,minutes,band",
    [
        ("two hours strategy meeting", 120, None),
        ("strategy meeting", None, None),
        ("2–4 hours of meetings", None, "2–4 hours"),
    ],
)
def test_format(text, minutes, band):
    (a,) = workday.parse_work(text, day, cfg)
    assert a.work_format == "Meeting" and a.minutes == minutes and a.work_band == band
    if "strategy" in text:
        assert a.category == "Strategic leadership"
    assert not any(totals([a], day, day, cfg.zone))


@pytest.mark.parametrize(
    "opts,stamp,expected",
    [
        ({}, now, True),
        ({}, now + timedelta(days=1), False),
        ({"workday_enabled": False}, now, False),
        ({"workday_exclude": str(day)}, now, False),
        ({"workday_include": "2026-06-13"}, now + timedelta(days=1), True),
        ({"quiet_start": "17:00", "quiet_end": "07:00"}, now, False),
        ({}, now + timedelta(hours=2), False),
        ({}, datetime(2026, 1, 5, 17, 30, tzinfo=UTC), True),
        ({}, datetime(2026, 1, 5, 16, 30, tzinfo=UTC), False),
    ],
)
def test_schedule(opts, stamp, expected):
    assert (
        "workday_prompt" in jobs.due(cfg.model_copy(update=opts), stamp)
    ) == expected


def test_skip_and_limits(conn):
    with db.transaction(conn, cfg) as c:
        jobs.tick(c, cfg.model_copy(update={"daily_notification_limit": 0}), now)
        assert not c.execute("SELECT * FROM outbox").fetchall()
        activities.handle(c, "/workday skip", now, cfg, 1)
        jobs.tick(c, cfg, now)
        assert not c.execute("SELECT * FROM outbox").fetchall()


def button(state, label):
    return next(
        b["callback_data"]
        for row in state["keyboard"]["inline_keyboard"]
        for b in row
        if b["text"] == label
    )


def test_flow(conn):
    with db.transaction(conn, cfg) as c:
        jobs.tick(c, cfg, now)
        jobs.tick(c, cfg, now)
        (state,) = c.execute("SELECT keyboard FROM outbox").fetchall()
        for i, label in enumerate(
            [
                "Quick check-in",
                "2–4 hours",
                "Reporting",
                "Strategic leadership",
                "Continue",
                "Drained",
                "Delegate",
            ]
        ):
            data = button(state, label)
            assert "expired" in workday.callback(
                c, data, now + timedelta(days=1), cfg, i, {}
            )
            state = {}
            result = workday.callback(c, data, now, cfg, i, state)
            assert "expired" in workday.callback(c, data, now, cfg, i, {})
        assert (
            "total unknown" in result
            and "Drained" in result
            and "Reporting" in result
            and "Strategic" in result
        )
        assert all(a.minutes is None for a in workday.entries(c, day, day))
        assert "2–4 hours" in activities.report(c, day, cfg, "week")
        assert "Too few" in activities.report(c, day, cfg, "week")


async def test_button_transport(conn):
    stamp = datetime.now(UTC)
    bot = SimpleNamespace(cfg=cfg, call=AsyncMock(return_value={"message_id": 77}))
    with db.transaction(conn, cfg) as c:
        state = {}
        workday.buttons(c, stamp.astimezone(cfg.zone).date(), "prompt", state, cfg)
        cb = {
            "from": {"id": 2002},
            "message": {"chat": {"type": "private", "id": 1001}},
            "id": "abc",
            "data": button(state, "Quick check-in"),
        }
        update = {"update_id": 44, "callback_query": cb}
        assert telegram.allowed(update, cfg) is None
        cb["from"]["id"] = 1001
        telegram.ingest(c, [update, update], cfg)
    assert await worker.process(conn, bot)
    assert not await worker.process(conn, bot)
    assert await worker.deliver(conn, bot)
    assert "reply_markup" in bot.call.call_args.kwargs


async def test_voice_and_review(conn):
    with db.transaction(conn, cfg) as c:
        telegram.ingest(
            c,
            [
                {
                    "update_id": 44,
                    "message": {
                        "chat": {"type": "private", "id": 1001},
                        "from": {"id": 1001},
                        "date": now.timestamp(),
                        "voice": {"duration": 25, "file_id": "test"},
                    },
                }
            ],
            cfg,
        )
    assert await worker.process(
        conn, SimpleNamespace(cfg=cfg, voice=AsyncMock(return_value=example))
    )
    with db.transaction(conn, cfg) as c:
        jobs.tick(c, cfg, now)
        assert not c.execute(
            "SELECT * FROM outbox WHERE keyboard IS NOT NULL"
        ).fetchall()
        assert "7h 15m" in activities.report(c, day, cfg, "evening")
        assert "5h" in activities.handle(
            c, "How much time is spent in meetings?", now, cfg, 2
        )
        assert "No reports" in activities.handle(
            c, "How does this week compare with last week?", now, cfg, 3
        )
