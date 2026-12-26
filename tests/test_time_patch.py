"""Day 7.1.1 independent review regressions."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app import (
    activities,
    db,
    ledger_export,
    ledger_metrics,
    review,
    telegram,
    workday,
    worker,
)
from app.config import Settings
from app.parsing import Activity, duration, parse

CFG = Settings(telegram_user_id=1001, projects="Aurora", workday_enabled=True)
NOW = datetime(2026, 12, 23, 14, 30, tzinfo=UTC)
DAY = NOW.date()
MIN = timedelta(minutes=1)
DATE = timedelta(days=1)


def say(conn, text, ref=1, when=NOW):
    with db.transaction(conn, CFG) as c:
        return activities.handle(c, text, when, CFG, ref)


def history(conn):
    with db.transaction(conn, CFG) as c:
        return activities.history(c, DAY, CFG)


@pytest.mark.parametrize(
    "amount,n",
    [
        ("0.25 hours", 15),
        ("0.5 hours", 30),
        ("0.75 hours", 45),
        ("1.25 hours", 75),
        ("1.5 hours", 90),
        ("1.75 hours", 105),
        ("2.5 hours", 150),
        ("1.5 hrs", 90),
        ("1.5h", 90),
        ("half an hour", 30),
        ("quarter of an hour", 15),
        ("Three quarters of an hour", 45),
        ("An hour and a half", 90),
        ("One and a half hours", 90),
        ("Two and a half hours", 150),
        ("1½ hours", 90),
        ("2½ hours", 150),
        ("1 hour 30 minutes", 90),
        ("1h 30m", 90),
        ("1hr 30mins", 90),
        ("1 hour and 30 minutes", 90),
        ("1 hour 15 minutes", 75),
        ("1 hr 45 mins", 105),
        ("1h15m", 75),
        ("1h 45m", 105),
        ("2 hours 10 minutes", 130),
        ("2 hours and 15 minutes", 135),
        ("An hour and twenty minutes", 80),
        ("One hour thirty minutes", 90),
        ("Two hours and a quarter", 135),
        ("About 1 hour 30 minutes", 90),
        ("Roughly 2h 15m", 135),
        ("1.125 hours", 68),
        ("1 hour, 30 minutes", 90),
    ],
)
def test_units(amount, n):
    text = f"Just finished {amount} of reporting."
    (a,) = parse(text, NOW, CFG)
    (w,) = workday.parse_work(text, DAY, CFG)
    assert a.minutes == w.minutes == n
    assert review.endpoints(a) == (NOW - n * MIN, NOW)
    assert (
        review.uncertain(a)
        == review.uncertain(w)
        == amount.startswith(("About", "Roughly"))
    )


def test_compound_boundaries():
    assert duration("tomorrow at 9 am") is None
    for parser, d in [(parse, NOW), (workday.parse_work, DAY)]:
        assert [
            a.minutes
            for a in parser("Spent an hour reading and 30 minutes gardening", d, CFG)
        ] == [60, 30]
        assert [
            a.minutes for a in parser("Spent an hour and 30 minutes reading", d, CFG)
        ] == [90]
        assert [
            a.minutes for a in parser("Between 1 and 2 hours reporting", d, CFG)
        ] == [None]
        assert [
            a.minutes
            for a in parser(
                "Spent 1.5 hours reading. Spent 0.5 hours gardening.", d, CFG
            )
        ] == [90, 30]
    (a,) = parse(
        "Finished my meeting 15 minutes ago, lasted 1 hour 30 minutes", NOW, CFG
    )
    assert (a.start_at, a.end_at) == (NOW - 105 * MIN, NOW - 15 * MIN)
    (a,) = parse("Spent the last 1h 30m working on Aurora", NOW, CFG)
    assert a.minutes == 90 and a.end_at == NOW
    (a,) = parse("1.5 hours reading this morning", NOW, CFG)
    assert a.time_window == "morning" and not a.start_at
    a, b = parse("Spent 2 hours travelling including 30 minutes of calls", NOW, CFG)
    assert (
        b.relation == "inside"
        and review.account([a, b], DAY, DAY, CFG.zone)["effort"] == 120
    )


def test_bad_input(conn):
    for i, token in enumerate(
        [
            "1..5 hours",
            "1.5.5 hours",
            "1h 90m",
            "-1.5 hours",
            "1. hours",
            "1,5h",
            ".5 hours",
        ]
    ):
        assert "check the duration" in say(
            conn, "Just finished " + token + " reporting", i
        )
        assert "check the duration" in say(
            conn, "/workday " + token + " reporting", i + 10
        )
    assert not history(conn)


@pytest.mark.parametrize("voice", [True, False])
async def test_capture_to_week(conn, voice):
    text = "I’ve just finished 1.5 hours reporting."
    bot = SimpleNamespace(cfg=CFG, voice=AsyncMock(return_value=text))
    payload = (
        {"voice": {"file_id": "sample", "duration": 4}} if voice else {"text": text}
    )
    update = {
        "update_id": 11,
        "message": {
            "chat": {"type": "private", "id": 1001},
            "from": {"id": 1001},
            "date": int(NOW.timestamp()),
            **payload,
        },
    }
    with db.transaction(conn, CFG) as c:
        telegram.ingest(c, [update, update], CFG)
    assert await worker.process(conn, bot)
    assert not await worker.process(conn, bot)
    with db.transaction(conn, CFG) as c:
        reply = c.execute("SELECT body FROM outbox WHERE turn_ref='11'").fetchone()[
            "body"
        ]
        assert "1 hour 30 minutes" in reply and "13:00–14:30" in reply
    (a,) = history(conn)
    assert (a.minutes, a.end_at, a.start_at) == (90, NOW, NOW - 90 * MIN)
    data = ledger_export.collect(conn, CFG, NOW)
    view = ledger_metrics.allocation(
        [Activity.model_validate(r) for r in data["rows"]], DAY, DAY, CFG.zone
    )
    assert view["effort"] == view["firm"] == 90
    assert "Recorded effort 90m" in say(conn, "/week", 12)
    say(conn, "/correct 1 1h15m", 13)
    assert history(conn)[0].minutes == 75
    say(conn, "/undo", 14)
    assert history(conn)[0].minutes == 90


@pytest.mark.parametrize(
    "reply", ["1.5h", "1 hour and 30 minutes", "one and a half hours"]
)
def test_follow_and_session(conn, reply):
    assert "How long" in say(conn, "Just finished gardening")
    say(conn, reply, 2, NOW + MIN)
    (a,) = history(conn)
    assert a.minutes == 90 and a.end_at == NOW
    say(conn, "Actually it was 1.25 hrs", 3, NOW + 2 * MIN)
    assert history(conn)[0].minutes == 75
    say(conn, "Starting to work on Aurora", 4, NOW + 3 * MIN)
    assert "Which duration" in say(
        conn, "Just finished " + reply + " on Aurora.", 5, NOW + 33 * MIN
    )
    assert history(conn)[1].kind == "running"
    assert "1 hour 30 minutes" in say(
        conn, "Just finished " + reply + " on Aurora.", 6, NOW + 93 * MIN
    )
    a, b = history(conn)
    assert b.minutes == 90 and b.kind == "activity"
    say(conn, "/undo", 7, NOW + 94 * MIN)
    assert history(conn)[1].kind == "running"


def test_work_correction(conn):
    say(conn, "/workday 1.5h reporting")
    say(conn, "/workday correct today reporting 1h15m", 2)
    assert history(conn)[0].minutes == 75
    say(conn, "/undo", 3)
    assert history(conn)[0].minutes == 90


@pytest.mark.parametrize(
    "signal,auto,delegate",
    [
        ("Do not automate this.", False, None),
        ("Don’t automate this.", False, None),
        ("I don't want to automate reporting.", False, None),
        ("This should never be automated.", False, None),
        ("Not suitable for automation.", False, None),
        ("I don't think this should be delegated.", None, False),
        ("Do not delegate this.", None, False),
        ("I don't want to delegate", None, False),
        ("I want to keep doing this myself.", False, False),
        ("I actually enjoy doing this.", None, None),
        ("This is something I want to protect.", False, False),
        ("Automation is not appropriate here.", False, None),
        ("Don't automate this, but I could delegate it.", False, True),
        ("Don't delegate it, automate it instead.", True, False),
        ("Reporting is not difficult but I want to automate it.", True, None),
        ("Not difficult and I want to automate it.", True, None),
        ("Maybe automate it", None, None),
    ],
)
def test_scoped_intent(signal, auto, delegate):
    for f, d in [(parse, NOW), (workday.parse_work, DAY)]:
        (a,) = f("45 minutes reporting " + signal, d, CFG)
        assert (a.automation, a.delegation) == (auto, delegate)
        assert a.minutes == 45 and review.eligible(a)
        results = review.opportunities([a], DAY, CFG)
        if "enjoy" in signal or "protect" in signal or "myself" in signal:
            assert results[0]["action"] == "PROTECT"
        elif auto or delegate:
            assert results[0]["action"] == ("AUTOMATE" if auto else "DELEGATE")
        else:
            assert not any(p["action"] in ("AUTOMATE", "DELEGATE") for p in results)


@pytest.mark.parametrize("work", [True, False])
@pytest.mark.parametrize(
    "last,action",
    [
        ("do not automate this", "INVESTIGATE"),
        ("I don't want to delegate", "INVESTIGATE"),
        ("Don't automate this, but I could delegate it", "DELEGATE"),
        ("Don't delegate it, automate it instead", "AUTOMATE"),
        ("I actually enjoy doing this", "PROTECT"),
        ("automate this", "AUTOMATE"),
    ],
)
def test_three_dates(conn, work, last, action):
    prefix = "/workday " if work else ""
    previous = "delegate this" if "don't want to delegate" in last else "automate this"
    for i, intent in enumerate([previous, previous, last]):
        response = say(
            conn, prefix + "45 minutes of reporting " + intent, i, NOW - (2 - i) * DATE
        )
    rows = history(conn)
    assert len(rows) == 3
    assert (
        review.account(rows, DAY - 2 * DATE, DAY, CFG.zone)[
            "professional" if work else "effort"
        ]
        == 135
    )
    data = ledger_export.collect(conn, CFG, NOW)
    (option,) = data["options"]
    assert option["action"] == action
    assert option["average"] == 45
    week = say(conn, "/week", 4)
    if action in ("DELEGATE", "AUTOMATE"):
        assert option["score"] > 0 and option["weekly"] == 34
        assert action + " · reporting" in week
    else:
        assert option["score"] <= 0
    if action != "AUTOMATE":
        assert "AUTOMATE · reporting" not in week and "Possible automation" not in week
        assert "Prototype one reusable" not in say(conn, "/opportunities", 5)
    if action != "DELEGATE":
        assert "DELEGATE · reporting" not in week and "Possible delegation" not in week
        assert "handover could help" not in response


@pytest.mark.parametrize("work", [True, False])
def test_estimated_compound(conn, work):
    for i in range(3):
        say(
            conn,
            ("/workday " if work else "") + "Roughly 1h 30m reporting, automate this",
            i,
            NOW - (2 - i) * DATE,
        )
    (p,) = ledger_export.collect(conn, CFG, NOW)["options"]
    assert (p["minutes"], p["weekly"], p["confidence"]) == (270, 68, "low")


def test_reply_preference(conn):
    say(conn, "45 minutes reporting automate this")
    say(conn, "Don't automate this, but I could delegate it.", 2)
    (a,) = history(conn)
    assert a.automation is False and a.delegation is True
    assert "DELEGATE · reporting" in say(conn, "/week", 3)
    say(conn, "/undo", 4)
    (a,) = history(conn)
    assert a.automation is True and a.delegation is None
    assert "Which activity" in say(conn, "Do not automate this.", 5, NOW + 180 * MIN)
    assert history(conn)[0].automation is True


def test_work_follow_preference(conn):
    say(conn, "/workday 1 hour and 30 minutes reporting, delegate this")
    say(conn, "I don’t think this should be delegated.", 2)
    (a,) = history(conn)
    assert a.delegation is False and a.minutes == 90
    assert "DELEGATE · reporting" not in say(conn, "/week", 3)


def test_five_floating(conn):
    for i in range(5):
        say(conn, "0.75h reporting", i, NOW - i * DATE)
    (p,) = ledger_export.collect(conn, CFG, NOW)["options"]
    assert (p["minutes"], p["weekly"], p["average"]) == (225, 56, 45)


def test_refusal_retires_cached_action_only(conn):
    for i in range(2):
        say(conn, "45 minutes reporting, automate this", i, NOW - (2 - i) * DATE)
    assert "AUTOMATE" in say(conn, "/week", 3, NOW - MIN)
    say(conn, "/workday 45 minutes reporting, don't automate this", 4)
    assert "Prototype" not in say(conn, "/opportunities", 5)
    assert "AUTOMATE" not in say(conn, "/week", 6)
    with db.transaction(conn, CFG) as c:
        assert not c.execute(
            "SELECT * FROM user_preferences WHERE key LIKE ':pattern.%'"
        ).fetchall()
    (email,) = parse("45 minutes on email, automate this", NOW, CFG)
    assert (
        next(
            p
            for p in review.opportunities(history(conn) + [email], DAY, CFG)
            if p["topic"] == "email"
        )["action"]
        == "AUTOMATE"
    )


def test_sentence_preference_and_elapsed_meeting():
    for f, d in [(parse, NOW), (workday.parse_work, DAY)]:
        (a,) = f("45 minutes of reporting. I don’t want to delegate this.", d, CFG)
        assert a.minutes == 45 and a.delegation is False
        (b,) = f("Finished my meeting 15 minutes ago, lasted 1 hour 30 minutes", d, CFG)
        assert b.minutes == 90


@pytest.mark.parametrize(
    "phrase,expected",
    [
        ("Between 1.5 and 2 hours", "90–120 minutes"),
        ("Between 1.5 and 2.5 hours", "90–150 minutes"),
        ("Between 1 and 1.5 hours", "60–90 minutes"),
        ("1.5–2 hours", "90–120 minutes"),
        ("1.5-2.5 hours", "90–150 minutes"),
        ("1 to 1.5 hours", "60–90 minutes"),
    ],
)
def test_decimal_band(phrase, expected):
    for func, when in [(parse, NOW), (workday.parse_work, DAY)]:
        (a,) = func(phrase + " reporting", when, CFG)
        assert a.work_band == expected and a.minutes is None
        assert not review.account([a], DAY, DAY, CFG.zone)["effort"]


@pytest.mark.parametrize(
    "refusal",
    ["This is too sensitive to automate.", "I hate the idea of automating this."],
)
def test_sensitive_refusal(refusal):
    for func, when in [(parse, NOW), (workday.parse_work, DAY)]:
        (a,) = func("45 minutes reporting. " + refusal, when, CFG)
        assert a.minutes == 45 and a.automation is False
