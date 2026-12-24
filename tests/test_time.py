from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app import (
    activities,
    db,
    ledger_export,
    ledger_metrics,
    measurement,
    menus,
    review,
    telegram,
    workday,
    worker,
)
from app.config import Settings
from app.demo import fixture
from app.parsing import Activity, parse

cfg = Settings(telegram_user_id=1001, workday_enabled=True, projects="Aurora")
now = datetime(2026, 12, 23, 14, 30, tzinfo=UTC)
day = now.date()
minute = timedelta(minutes=1)
D = timedelta(days=1)


@pytest.mark.parametrize(
    "text,n,offset",
    [
        ("Just finished 45 minutes of reporting", 45, 0),
        ("I’ve just spent an hour at the gym!", 60, 0),
        ("Just done 20 minutes of admin", 20, 0),
        ("Been working on Aurora for the last two hours", 120, 0),
        ("I've just finished working on Aurora for 90 minutes", 90, 0),
        ("Spent the last half an hour reading", 30, 0),
        ("Just finished a two-hour meeting", 120, 0),
        ("That's another 30 minutes on emails just finished", 30, 0),
        ("Started gardening at 13:00 and just finished", 90, 0),
        ("Finished my meeting at 14:00, lasted 45 minutes", 45, 30),
        ("Finished my meeting 15 minutes ago, lasted an hour", 60, 15),
        ("Started work two hours ago and just finished", 120, 0),
        ("Just completed a quarter of an hour reading", 15, 0),
        ("ALL DONE WITH forty-five minutes on emails.", 45, 0),
        ("Wrapped up a two-hour call", 120, 0),
        ("Been doing admin for the past thirty minutes", 30, 0),
        ("Finished now, twenty minutes gardening", 20, 0),
    ],
)
def test_recent(text, n, offset):
    (a,) = parse(text, now, cfg)
    assert (a.minutes, a.end_at, a.start_at) == (
        n,
        now - offset * minute,
        now - (offset + n) * minute,
    )


@pytest.mark.parametrize(
    "text",
    [
        "I should spend an hour reporting tomorrow.",
        "I might go to the gym for an hour.",
        "Did I spend two hours reporting yesterday?",
        "I didn't finish the report.",
        "Just finished planning a two-hour meeting for next week.",
        "I've been meaning to spend an hour on this.",
        "Cancelled a 30 minute meeting",
        "I would spend thirty minutes reading",
    ],
)
def test_negative(text):
    assert all(
        a.status != "CONFIRMED" and a.kind != "running" for a in parse(text, now, cfg)
    )


@pytest.mark.parametrize(
    "text,n,window,when,estimated",
    [
        ("Probably spent two hours doing Christmas shopping", 120, None, day, True),
        ("Roughly an hour in the gym this morning", 60, "morning", day, True),
        ("About 45 minutes on reporting earlier", 45, None, day, True),
        ("Spent 45 minutes on emails today", 45, None, day, False),
        ("An hour of admin this morning", 60, "morning", day, False),
        ("Yesterday I spent two hours working on Aurora", 120, None, day - D, False),
        ("Had a 30 minute catch-up after lunch", 30, "after lunch", day, False),
    ],
)
def test_floating(text, n, window, when, estimated):
    (a,) = parse(text, now, cfg)
    assert (a.minutes, a.time_window, a.day, review.uncertain(a)) == (
        n,
        window,
        when,
        estimated,
    )
    assert review.endpoints(a) == (None, None)
    assert review.account([a], when, when, cfg.zone)["effort"] == n


@pytest.mark.parametrize(
    "message",
    [
        "Just back from a 45 minute walk",
        "Just got back from a 45 minute walk",
        "Just come back from a 45 minute walk",
        "Just finished about 45 minutes of email",
    ],
)
def test_approx(message):
    (a,) = parse(message, now, cfg)
    assert (
        a.estimate_end == now
        and a.estimate_start == now - 45 * minute
        and not a.start_at
    )


def test_multiple():
    a, b = parse(
        "Just finished an hour of admin followed by 30 minutes of emails", now, cfg
    )
    assert (
        a.start_at == now - 90 * minute
        and a.end_at == b.start_at == now - 30 * minute
        and b.end_at == now
    )
    a, b = parse("Spent an hour reading and 45 minutes gardening today", now, cfg)
    assert not a.start_at and not b.start_at and a.minutes + b.minutes == 105


def send(conn, text, i, stamp=now):
    with db.transaction(conn, cfg) as c:
        return activities.handle(c, text, stamp, cfg, i)


def rows(conn):
    with db.transaction(conn, cfg) as c:
        return activities.history(c, day + D, cfg)


def test_a_to_d(conn):
    for i, text in enumerate(
        [
            "Reporting from 09:00 to 10:00",
            "Just done 30 minutes of admin",
            "Just finished about 45 minutes reading",
            "Spent 20 minutes on emails",
        ]
    ):
        send(conn, text, i)
    assert "Recorded effort 155m" in send(conn, "/today", 5)
    assert "Recorded effort 155m" in send(conn, "/timeline", 6)
    data = ledger_export.collect(conn, cfg, now)
    actual = ledger_metrics.allocation(
        [Activity.model_validate(r) for r in data["rows"]], day, day, cfg.zone
    )
    assert actual["effort"] == sum(actual["effort_categories"].values()) == 155
    assert actual["classes"] == {
        "Explicit": 60,
        "Relative": 30,
        "Approximate": 45,
        "Duration only": 20,
    }
    a = rows(conn)[0]
    for estimate in (False, True):
        (b,) = parse(
            "Admin " + ("about " if estimate else "") + "09:30 to 10:30", now, cfg
        )
        r = review.account([a, b], day, day, cfg.zone)
        assert r["firm"] == (60 if estimate else 90) and r["incremental"] == (
            30 if estimate else 0
        )
        assert r["overlap"] == 30 and r["effort"] == 120
    for status in ("PLANNED", "CONFIRMED"):
        cal = a.model_copy(
            update={"id": 99, "source_type": "calendar", "status": status}
        )
        assert review.account([a, cal], day, day, cfg.zone)["effort"] == 60


def test_e_subsets_and_ranges(conn):
    send(conn, "Spent two hours travelling including 30 minutes of calls", 1)
    a, b = rows(conn)
    assert b.related_id == a.id and b.relation == "inside"
    assert review.account([a, b], day, day, cfg.zone)["effort"] == 120
    parts = workday.parse_work(
        "Two hours reporting including one hour of meetings, of which 30 minutes useful",
        day,
        cfg,
    )
    assert review.account(parts, day, day, cfg.zone)["professional"] == 120
    assert not any(
        review.eligible(a)
        for a in workday.parse_work("Reporting between two and four hours", day, cfg)
    )


@pytest.mark.parametrize("work,count,expected", [(True, 3, 34), (False, 5, 56)])
def test_f_workday(conn, work, count, expected):
    for i in range(count):
        send(
            conn,
            ("/workday " if work else "Spent ") + "45 minutes reporting, automate this",
            i,
            now - i * D,
        )
    records = rows(conn)
    assert all(a.status == ("OBSERVED" if work else "CONFIRMED") for a in records)
    (p,) = ledger_export.collect(conn, cfg, now)["options"]
    assert (p["minutes"], p["weekly"], p["average"]) == (45 * count, expected, 45)
    assert f"{expected}m/week" in send(conn, "/week", 10)
    assert not ledger_metrics.rank(
        records, day, cfg, {"reporting": {"status": "DISMISSED"}}, set()
    )
    records[0].confidence = "estimated"
    assert review.opportunities(records, day, cfg)[0]["confidence"] == "low"


def test_g_correction(conn):
    send(conn, "Just finished about an hour of reading", 1)
    send(conn, "/correct 1 45 minutes", 2)
    assert review.account(rows(conn), day, day, cfg.zone)["effort"] == 45
    assert "Recorded effort 45m" in send(conn, "/week", 3)
    send(conn, "/undo", 4)
    assert rows(conn)[0].minutes == 60


@pytest.mark.parametrize("voice", [False, True])
async def test_h_delay(conn, voice):
    s = "Just finished an hour of reporting."
    bot = SimpleNamespace(cfg=cfg, voice=AsyncMock(return_value=s))
    msg = {
        "from": {"id": 1001},
        "chat": {"id": 1001, "type": "private"},
        "date": int(now.timestamp()),
        **(
            {"voice": {"file_id": "synthetic", "duration": 1}} if voice else {"text": s}
        ),
    }
    update = {"update_id": 123, "message": msg}
    with db.transaction(conn, cfg) as c:
        telegram.ingest(c, [update, update], cfg)
    assert await worker.process(conn, bot)
    assert not await worker.process(conn, bot)
    (a,) = rows(conn)
    assert a.end_at == now and a.start_at == now - 60 * minute


def test_restart_and_undo(conn):
    assert "14:30" in send(conn, "Starting to work on Aurora.", 1)
    assert not review.account(rows(conn), day, day, cfg.zone)["effort"]
    with fixture() as other:
        reply = send(other, "Just finished.", 2, now + 80 * minute)
        assert "14:30–15:50" in reply
        assert send(other, "Just finished.", 2, now + 90 * minute) == reply
    send(conn, "Actually I finished at 15:20.", 3, now + 90 * minute)
    assert rows(conn)[0].minutes == 50
    for i in [4, 5]:
        send(conn, "/undo", i, now + 91 * minute)
    (a,) = rows(conn)
    assert a.kind == "running" and not a.end_at
    send(conn, "Finished 15 minutes ago", 6, now + 100 * minute)
    assert rows(conn)[0].minutes == 85
    send(conn, "Cancel that activity", 7, now + 101 * minute)
    assert not rows(conn)


def test_multiple_stale(conn):
    send(conn, "Started gardening at 13:00", 1)
    send(conn, "Just starting work on Aurora", 2)
    assert "Which session" in send(conn, "All done", 3, now + 20 * minute)
    send(conn, "Finished the gardening", 4, now + 30 * minute)
    assert rows(conn)[0].minutes == 120
    assert "check" in send(conn, "Finishing now", 5, now + D)
    assert rows(conn)[1].kind == "running"


@pytest.mark.parametrize("button", [True, False])
def test_no_start(conn, button):
    assert "How long" in send(conn, "Just finished gardening", 1)
    if button:
        with db.transaction(conn, cfg) as c:
            old = c.execute(
                "UPDATE conversation_turns SET sent_ids='{99}' RETURNING subject"
            ).fetchone()["subject"]
            data = old["keyboard"]["inline_keyboard"][1][0]
            payload = {"message_id": 99, "callback": data["callback_data"]}
            assert "45 minutes" in menus.callback(c, payload, now + minute, cfg, 2, {})
            assert not menus.callback(c, payload, now + minute, cfg, 3, {})
    else:
        send(conn, "45 minutes", 2, now + minute)
    (a,) = rows(conn)
    assert a.minutes == 45 and a.end_at == now


@pytest.mark.parametrize(
    "stamp",
    [
        datetime(2026, 3, 29, 2, tzinfo=UTC),
        datetime(2026, 10, 25, 2, tzinfo=UTC),
        now.replace(hour=0, minute=15),
    ],
)
def test_elapsed(conn, stamp):
    send(conn, "Starting gardening", 1, stamp - 120 * minute)
    send(conn, "Finished that", 2, stamp)
    with db.transaction(conn, cfg) as c:
        (a,) = activities.history(c, stamp.date(), cfg)
        assert a.minutes == 120
        assert (
            sum(
                review.account([a], d, d, cfg.zone)["firm"]
                for d in (stamp.date() - D, stamp.date())
            )
            == 120
        )


def test_trial(conn):
    for i in range(5):
        send(
            conn,
            "Spent " + ("about " if i == 2 else "") + "45 minutes reporting",
            i,
            now - i * D,
        )
    with db.transaction(conn, cfg) as c:
        assert not measurement.observations(
            c, {"started": day - D}, [1, 2, 3, 4, 5], day
        )


def test_legacy_audit_and_snapshot(conn, tmp_path):
    import json

    from app.time_audit import audit

    with db.transaction(conn, cfg) as c:
        for i in range(3):
            activities.insert(
                c,
                Activity(
                    title="private sample",
                    source_ref=str(i),
                    day=day,
                    minutes=45,
                    confidence="estimated",
                    time_window="morning" if i else None,
                ),
            )
    before = rows(conn)
    report = audit(conn, cfg, day)
    assert report[
        "Newly recognised effort outside firm intervals"
    ] == 135 and "private" not in str(report)
    path = tmp_path / "report.json"
    ledger_export.publish(ledger_export.collect(conn, cfg, now), path)
    assert len(json.loads(path.read_text())["rows"]) == 3 and rows(conn) == before
    with pytest.raises(PermissionError):
        audit(conn, Settings(telegram_user_id=9090), day)


def test_unknown_expiry_and_stale_buttons(conn):
    send(conn, "Finished gardening", 1)
    with db.transaction(conn, cfg) as c:
        old = c.execute(
            "UPDATE conversation_turns SET sent_ids='{88}' RETURNING subject"
        ).fetchone()["subject"]
        payload = {
            "message_id": 88,
            "callback": old["keyboard"]["inline_keyboard"][0][0]["callback_data"],
        }
        assert not menus.callback(c, payload, now + 3 * 60 * minute, cfg, 2, {})
        activities.correct(c, "/correct 1 45 minutes", cfg)
        assert "changed" in menus.callback(c, payload, now + minute, cfg, 3, {})
    assert rows(conn)[0].minutes == 45


def test_daily_lower_bound():
    a = Activity(title="Reporting", id=1, day=day, minutes=45, topic="reporting")
    b = a.model_copy(update={"id": 2, "minutes": 30})
    assert review.account([a, b], day, day, cfg.zone)["effort"] == 75
    assert review.conservative([a, b], day, day, cfg.zone) == 45
    b.relation, b.related_id = "after", 1
    assert review.conservative([a, b], day, day, cfg.zone) == 75
    assert review.account([a, a], day, day, cfg.zone)["effort"] == 45
