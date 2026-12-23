from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from itertools import count

import pytest

from app import (
    activities,
    attention,
    capacity,
    db,
    jobs,
    memory,
    planning,
    proactive,
    reasoning,
)
from app.config import Settings
from app.demo import fixture
from app.parsing import Activity
from app.usability_demo import Chat

NOW = datetime(2026, 6, 8, 10, tzinfo=UTC)
DAY = NOW.date()
HOUR = timedelta(hours=1)
CFG = Settings(
    telegram_user_id=1001,
    morning="off",
    evening="off",
    weekly="off",
    proactive_mode="balanced",
)


def talk(c, cfg=CFG):
    seq = count(1)
    return lambda text, t=NOW: activities.handle(c, text, t, cfg, next(seq))


def meeting(c, title, start=NOW + HOUR):
    return activities.insert(
        c,
        Activity(
            day=start.date(),
            start_at=start,
            end_at=start + HOUR,
            source_type="calendar",
            source_ref=title,
            status="PLANNED",
            title=title,
        ),
    )


def test_lifecycle(conn):
    with db.transaction(conn, CFG) as c:
        say = talk(c)
        say("I promised to call today")
        assert "Due" in say("/attention")
        assert "snoozed" in say("/attention A1 snooze")
        attention.refresh(c, CFG, NOW)
        assert not attention.ranked(c)
        attention.refresh(c, CFG, NOW + HOUR)
        (row,) = attention.ranked(c)
        assert row["deadline_at"] is None and row["band"] == "TODAY"
        say("/attention 1 dismiss", NOW + HOUR)
        attention.refresh(c, CFG, NOW + 2 * HOUR)
        assert not attention.ranked(c)
        say("/due 1 09/06/2026 10:00", NOW + 2 * HOUR)
        attention.refresh(c, CFG, NOW + 2 * HOUR)
        (row,) = attention.ranked(c)
        assert row["id"] == 1 and row["deadline_at"].astimezone(UTC).hour == 9
        say("/done 1", NOW + 2 * HOUR)
        assert "Nothing actionable" in say("/attention", NOW + 2 * HOUR)
        assert (
            c.execute("SELECT status FROM attention").fetchone()["status"] == "RESOLVED"
        )


def test_promises(conn):
    with db.transaction(conn, CFG) as c:
        say = talk(c)
        say("I promised to call today")
        assert "Overdue" not in say("What is overdue?")
        assert "Overdue" in say("What is overdue?", NOW + 24 * HOUR)
        assert "Updated" in say("I'm waiting for someone else.", NOW + 24 * HOUR)
        assert "call" in say("Who am I waiting for?", NOW + 24 * HOUR)
        assert "Updated" in say("That's done.", NOW + 24 * HOUR)
        assert not activities.promises(c)
        say("/undo", NOW + 24 * HOUR)
        say("/undo", NOW + 24 * HOUR)
        assert not c.execute("SELECT waiting FROM commitments").fetchone()["waiting"]


def test_calendar_change(conn):
    with db.transaction(conn, CFG) as c:
        a = meeting(c, "Football fixture")
        meeting(c, "Family lunch", NOW + 1.5 * HOUR)
        say = talk(c)
        assert "Clash" in say("Do I have any clashes today?")
        assert "90 scheduled" in say("What's my busiest day this week?")
        assert "Scheduled" in say("/prepare")
        assert len(attention.ranked(c)) == 3
        c.execute("UPDATE activities SET cancelled=true WHERE id=%s", (a,))
        assert "Clash" not in say("/attention")
        attention.refresh(c, CFG, NOW + 2 * HOUR)
        assert not attention.ranked(c)
        assert c.execute("SELECT 1 FROM attention WHERE status='EXPIRED'").fetchone()


def test_tight_transitions(conn):
    with db.transaction(conn, CFG) as c:
        meeting(c, "First")
        meeting(c, "Second", NOW + 2.25 * HOUR)
        assert "Tight" in talk(c)("Any clashes?")
        assert not list(
            capacity.clashes(
                capacity.events(c, CFG, DAY),
                CFG.model_copy(
                    update={"transition_minutes": 0, "preparation_minutes": 0}
                ),
            )
        )


def test_capacity(conn):
    with db.transaction(conn, CFG) as c:
        say = talk(c)
        assert "17:00" in say("Find me an hour to work on Aurora.")
        memory.store(c, "boundary", "Protect Monday evenings for family", DAY)
        assert "No clear" in say("When could I fit in some exercise tonight?")
        holiday = CFG.model_copy(update={"workday_exclude": str(DAY)})
        assert "11:00" in capacity.suggestion(c, holiday, DAY, NOW)
        say("/workday off")
        assert capacity.working(c, CFG, DAY)
        activities.handle(
            c, "Day off", NOW, CFG.model_copy(update={"workday_enabled": True}), 99
        )
        assert not capacity.working(c, CFG, DAY)


def test_plan(conn):
    with db.transaction(conn, CFG) as c:
        say = talk(c)
        assert "Suggested" in say("My main priority today is Aurora.")
        say("Add priority exercise")
        say("Drop the second priority")
        assert "Accepted" in say("Accept plan.")
        say("/plan partial 1")
        assert "partial" in say("/review")
        say("/plan")
        assert "deferred" in say("Move that to tomorrow.")
        assert "Aurora" in say("Help me plan tomorrow.")
        assert "football" in say("Replace that with football planning.")
        assert "Accepted" in say("Accept tomorrow's priorities.")
        assert "done" in say("I finished the first one.")
        assert planning.get(c, DAY)["accepted"]
        assert not c.execute("SELECT 1 FROM commitments").fetchone()


async def test_button_versions(conn):
    bot = Chat(conn)
    await bot.turn("My main priority today is Aurora.")
    stale, mid = bot.options["Accept plan"], bot.mid
    await bot.turn("Replace that with family lunch.")
    good, second = bot.options["Accept plan"], bot.mid
    assert "changed" in await bot.turn(data=stale, mid=mid)
    assert not await bot.turn(data=good, mid=mid)
    assert "Accepted" in await bot.turn(data=good, mid=second)
    assert not await bot.turn(data=good, mid=second)


async def test_decision_buttons(conn):
    bot = Chat(conn)
    await bot.turn("I've decided to delegate reporting because it takes too long.")
    assert "D1" in await bot.turn(">Save decision")
    assert "review on" in await bot.turn("Remind me to revisit this in a month.")
    assert "too long" in await bot.turn("Review my decision about reporting.")
    assert "reviewed" in await bot.turn("That decision worked well.")


def test_decision_draft_and_review(conn):
    with db.transaction(conn, CFG) as c:
        say = talk(c)
        for answer in ("no", "yes", "yes"):
            say("I want to pause my other software projects.")
            say(answer)
        assert len(c.execute("SELECT * FROM decisions").fetchall()) == 1
        say("/decisions D1 review 08/06/2026")
        assert "Review due" in say("/attention")
        say("/decisions D1")
        say("I've changed my mind.")
        say("/attention")
        assert not attention.ranked(c)
        assert "software" not in str(
            reasoning.packet(c, CFG, NOW, "brief", "review", 9)
        )


@pytest.mark.parametrize(
    "updates,why",
    [
        ({}, "queued"),
        ({"proactive_mode": "off"}, "off"),
        ({"proactive_mode": "briefings_only"}, "mode"),
        ({"workday_exclude": "2026-06-08"}, "leave"),
        ({"daily_notification_limit": 1}, "cap"),
        ({"quiet_start": "21:00", "quiet_end": "12:00"}, "quiet"),
        ({"response_mode": "quiet"}, "quiet"),
        ({"evening": "11:25"}, "briefing"),
    ],
)
def test_policy(conn, updates, why):
    cfg = CFG.model_copy(update=updates)
    with db.transaction(conn, cfg) as c:
        say = talk(c, cfg)
        say("I promised to renew today by 12:00")
        say("I will collect tickets today by 12:15")
        assert proactive.cycle(c, cfg, NOW) == why
        if why == "queued":
            (row,) = c.execute("SELECT * FROM outbox").fetchall()
            assert "renew" in row["body"] and "tickets" in row["body"]
            assert proactive.valid(c, cfg, row, NOW)
            assert proactive.cycle(c, cfg, NOW + HOUR / 4) == "cooldown"
            proactive.delivered(c, row["turn_ref"], NOW)
            assert not attention.ranked(c, True)
            assert not proactive.valid(c, cfg, row, NOW + HOUR)


def test_concurrent_jobs_restart_and_stale(conn):
    with db.transaction(conn, CFG) as c:
        talk(c)("I promised to call today by 12:00")

    def tick(_):
        with fixture() as other, db.transaction(other, CFG) as c:
            jobs.tick(c, CFG, NOW)

    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(tick, range(3)))
    with db.transaction(conn, CFG) as c:
        (row,) = c.execute("SELECT * FROM outbox").fetchall()
        assert proactive.valid(c, CFG, row, NOW)
        activities.handle(c, "/done 1", NOW, CFG, 2)
        assert not proactive.valid(c, CFG, row, NOW)


def test_changed_profile(conn):
    cfg = CFG.model_copy(update={"morning": "11:00"})
    with db.transaction(conn, cfg) as c:
        memory.store(c, "priority", "Original", DAY)
        jobs.tick(c, cfg, NOW)
        (row,) = c.execute("SELECT * FROM outbox").fetchall()
        assert "Original" in row["body"] and row["keyboard"]
        assert proactive.valid(c, cfg, row, NOW)
        c.execute("UPDATE knowledge SET active=false")
        assert not proactive.valid(c, cfg, row, NOW)


@pytest.mark.parametrize("month,day", [(3, 29), (10, 25)])
def test_dst_once(conn, month, day):
    cfg = CFG.model_copy(update={"morning": "01:30"})
    with db.transaction(conn, cfg) as c:
        for hour in (0, 1, 2):
            jobs.tick(c, cfg, datetime(2026, month, day, hour, 30, tzinfo=UTC))
        assert len(c.execute("SELECT * FROM scheduled_job_runs").fetchall()) == 1


def test_experiment_measurement(conn):
    with db.transaction(conn, CFG) as c:
        say = talk(c)
        for n in [3, 2, 1]:
            say("Spent 45 minutes preparing reports", NOW - n * capacity.DAY)
        assert "Started" in say("/insights experiment 1")
        assert "Insufficient" in say("/experiments measure 1 1,2,3 10 5")
        say("Spent 20 minutes preparing reports")
        later = NOW + capacity.DAY
        say("Spent 30 minutes preparing reports", later)
        assert "Insufficient" in say("/experiments measure 1 1,2,3,4,4 10 5", later)
        result = say("/experiments measure 1 1,2,3,4,5 10 5", later)
        assert "gross 40" in result and "Estimated net 25" in result
        assert "Owner-verified net 25" in say("/experiments verify 1", later)
        say("/correct 5 40 minutes", later)
        assert "needs review" in say("/experiments", later)


def test_feedback_and_prompt(conn):
    from app import briefings

    cfg = CFG.model_copy(update={"workday_enabled": True})
    with db.transaction(conn, cfg) as c:
        say = talk(c, cfg)
        say("/workday 45 minutes reporting, really frustrating", NOW - capacity.DAY)
        say("/workday 40 minutes reporting, really frustrating")
        assert "reporting" in briefings.debrief(c, cfg, DAY + capacity.DAY).lower()
        assert "reporting" in say("/insights")
        assert "saved" in say("/insights inaccurate 1")
        assert "reporting" not in say("/insights")
        assert "reporting" not in say("/attention")
        assert (
            "aggregates"
            not in reasoning.packet(c, cfg, NOW, "review", "review", "r")["evidence"]
        )


@pytest.mark.parametrize("cost,attempts", [(0, 0), (0.01, 0), (0.1, 1)])
async def test_selective_synthesis(conn, monkeypatch, cost, attempts):
    import json
    from unittest.mock import AsyncMock

    import httpx

    from app import worker
    from app.intelligence import report

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return NOW

    monkeypatch.setattr(worker, "datetime", Clock)
    mock = AsyncMock(
        return_value=httpx.Response(
            200,
            request=httpx.Request("POST", "https://example.invalid"),
            json={
                "output": [
                    {
                        "content": [
                            {
                                "type": "output_text",
                                "text": json.dumps(
                                    {
                                        "interpretation": "advice",
                                        "references": ["promise1"],
                                        "category": "",
                                        "reply": "Check the collection deadline first.",
                                    }
                                ),
                            }
                        ]
                    }
                ]
            },
        )
    )
    monkeypatch.setattr(httpx.AsyncClient, "post", mock)
    cfg = Settings(
        telegram_user_id=1001,
        ai_processing_mode="smart",
        briefing_ai_enabled=True,
        proactive_daily_cap=cost,
        openai_api_key="offline",
        daily_budget=1,
        proactive_mode="balanced",
    )
    with db.transaction(conn, cfg) as c:
        say = talk(c, cfg)
        say("I promised to collect tickets today by 12:00")
        say("I promised to pay today by 12:15")
        meeting(c, "PRIVATE_CALENDAR", NOW + 3 * HOUR)
        say("/people PRIVATE_PROFILE")
        jobs.tick(c, cfg, NOW)
        (row,) = c.execute("SELECT * FROM outbox").fetchall()
        assert not mock.called
    await worker.synthesise(conn, cfg, row)
    assert mock.await_count == attempts
    with db.transaction(conn, cfg) as c:
        assert proactive.valid(c, cfg, row, NOW)
        assert "Proactive AI" in report(c, cfg, NOW)
        if attempts:
            assert "PRIVATE" not in mock.call_args.kwargs["json"]["input"]
            assert "collection deadline" in row["body"]
            say("/ai local")
            assert not proactive.valid(c, cfg, row, NOW)


def test_rejected_attention_button(conn):
    from app import menus

    with db.transaction(conn, CFG) as c:
        say = talk(c)
        say("I will call today")
        say("/attention")
        row = c.execute(
            "UPDATE conversation_turns SET sent_ids=ARRAY[101]::bigint[] WHERE ref='2' RETURNING subject"
        ).fetchone()
        payload = {
            "message_id": 101,
            "callback": row["subject"]["keyboard"]["inline_keyboard"][0][1][
                "callback_data"
            ],
        }
        say("/due 1 tomorrow")
        assert menus.callback(c, payload, NOW, CFG, 4, {})
        assert attention.ranked(c)[0]["status"] == "READY"
        assert not menus.callback(c, payload, NOW, CFG, 5, {})


def test_dismissal_and_day_only(conn):
    with db.transaction(conn, CFG) as c:
        say = talk(c)
        say("I promised to call on Friday or Saturday")
        assert c.execute("SELECT due FROM commitments").fetchone()["due"] is None
        say("/due 1 today")
        assert proactive.cycle(c, CFG, NOW) == "idle"
        say("/attention 1 too frequent")
        assert "Nothing actionable" in say("/attention")
        assert "1 items with feedback" in say("/intelligence")


def test_suppress_already_requested(conn):
    with db.transaction(conn, CFG) as c:
        say = talk(c)
        say("I promised to call today by 12:15")
        say("/remind 1")
        jobs.tick(c, CFG, NOW)
        jobs.tick(c, CFG, NOW + HOUR)
        (row,) = c.execute("SELECT * FROM outbox").fetchall()
        assert row["turn_ref"].startswith("job:remind:")
        assert proactive.valid(c, CFG, row, NOW + HOUR)
        say("/done 1", NOW + HOUR)
        assert not proactive.valid(c, CFG, row, NOW + HOUR)


def test_changed_day_and_stale_plan(conn):
    from app import menus

    with db.transaction(conn, CFG) as c:
        say = talk(c)
        say("I promised to renew today by 12:00")
        say("/plan")
        data = c.execute(
            "UPDATE conversation_turns SET sent_ids=ARRAY[110]::bigint[] WHERE ref='2' RETURNING subject"
        ).fetchone()["subject"]
        say("/due 1 tomorrow 19:00")
        assert "12:00" not in say("/attention")
        assert "19:00" in say("/commitments")
        result = menus.callback(
            c,
            {
                "callback": data["keyboard"]["inline_keyboard"][0][0]["callback_data"],
                "message_id": 110,
            },
            NOW,
            CFG,
            6,
            {},
        )
        assert "changed" in result and not planning.get(c, DAY)


def test_leave_workday_and_proactive_mode(conn):
    with db.transaction(conn, CFG) as c:
        say = talk(c)
        meeting(c, "First appointment")
        meeting(c, "Second appointment", NOW + 1.5 * HOUR)
        assert proactive.cycle(c, CFG, NOW) == "idle"
        say("/proactive proactive")
        assert proactive.cycle(c, CFG, NOW + HOUR / 4) == "queued"
        (row,) = c.execute("SELECT * FROM outbox").fetchall()
        say("/proactive off")
        assert not proactive.valid(c, CFG, row, NOW + HOUR / 4)


def test_recurring_calendar_owner_preparation(conn):
    from app import calendar_sync

    with db.transaction(conn, CFG) as c:
        data = b"""BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
UID:training-01
DTSTART:20260608T180000Z
DTEND:20260608T190000Z
RRULE:FREQ=DAILY;COUNT=2
SUMMARY:Football training
END:VEVENT
END:VCALENDAR"""
        for _ in range(2):
            calendar_sync.store(
                c,
                calendar_sync.expand(data, "fixture", DAY, DAY + 2 * capacity.DAY, CFG),
            )
            attention.refresh(c, CFG, NOW)
        first, second = attention.ranked(c)
        assert first["id"] != second["id"]
        say = talk(c)
        say("/attention 1 prepared")
        say("/prepare")
        assert [r["id"] for r in attention.ranked(c)] == [2]


def test_no_cross_owner(conn):
    import psycopg

    with (
        pytest.raises(psycopg.errors.InsufficientPrivilege),
        db.transaction(conn, CFG) as c,
    ):
        c.execute(
            "INSERT INTO daily_plans(user_id,day,outcomes) VALUES(2,current_date,'[]')"
        )
    with (
        pytest.raises(psycopg.errors.InsufficientPrivilege),
        db.transaction(conn, CFG) as c,
    ):
        c.execute(
            "INSERT INTO attention(user_id,source,evidence,title,reason,action,band,confidence,status,created_at,updated_at) VALUES(2,'s','{}','t','r','a','TODAY','test','READY',now(),now())"
        )
