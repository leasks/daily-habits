"""Day 13.3 synthetic Telegram conversations and persisted evidence."""

import json
from decimal import Decimal

import httpx
import pytest
from test_experience import CFG, DAY, NOW, say, seed
from test_semantic import (
    decision,
    mock,
    observation,
)

from app import db, friction, owner_controls, parsing, quantity, semantic


@pytest.fixture
def post(monkeypatch):
    from unittest.mock import AsyncMock

    provider = AsyncMock()
    monkeypatch.setattr(httpx.AsyncClient, "post", provider)
    return provider


MATRIX = [
    ("Twenty-five more minutes on Aurora.", 25),
    ("Twenty five minutes reading.", 25),
    ("Thirty-five minutes on administration.", 35),
    ("Fifty five minutes in meetings.", 55),
    ("Sixty minutes walking.", 60),
    ("Seventy-five minutes coaching.", 75),
    ("One hundred and twenty minutes working.", 120),
    ("1.5 more hours on Aurora.", 90),
    ("0.5 more hours reading.", 30),
    ("2.25 more hours on the project.", 135),
    ("Another half an hour.", 30),
    ("An additional quarter of an hour.", 15),
    ("An hour and twenty-five minutes.", 85),
    ("Two hours and thirty minutes.", 150),
    ("About twenty-five more minutes.", 25),
    ("Spent another 10 minutes working on Aurora.", 10),
    ("1.125 more hours", 68),
]


def packet(text, n, **kw):
    (match,) = quantity.EXPRESSION.finditer(text)
    return decision(
        observation(
            text,
            minutes=n,
            duration_quote=match[0],
            basis="estimated" if text.startswith("About") else "explicit",
            **kw,
        )
    )


@pytest.mark.parametrize("text,n", MATRIX)
def test_duration(text, n):
    data = packet(text, n)
    quote = data["activities"][0]["duration_quote"]
    assert quantity.quantity(quote) == parsing.duration(text) == n
    (row,) = semantic.records(semantic.Decision.model_validate(data), text, NOW, CFG)
    assert row.minutes == n


async def test_matrix(conn, post):
    for i, (text, n) in enumerate(MATRIX, 1):
        post.return_value = mock(
            packet(text, n, project="Aurora" if "Aurora" in text else None)
        )
        assert f"{n} minutes" in await say(conn, i, text)
    with db.transaction(conn, CFG) as c:
        assert [
            r["minutes"]
            for r in c.execute("SELECT minutes FROM activities ORDER BY id")
        ] == [n for _, n in MATRIX]
        print("Verified minutes", [n for _, n in MATRIX])


@pytest.mark.parametrize(
    "text,quote,n",
    [
        ("Twenty-five minutes reading", "five minutes", 5),
        ("Twenty five minutes reading", "Twenty five minutes", 5),
        ("1.5 more hours coding", "1.5 more hours", 60),
        ("1.5 more hours coding", "5 more hours", 300),
        ("My target was twenty minutes", "twenty minutes", 20),
        ("One thousand five minutes", "five minutes", 5),
    ],
)
async def test_bad(conn, post, text, quote, n):
    post.return_value = mock(
        decision(observation(text, minutes=n, duration_quote=quote))
    )
    assert "pending" in await say(conn, 1, text)
    with db.transaction(conn, CFG) as c:
        assert not c.execute("SELECT id FROM activities").fetchone()


@pytest.mark.parametrize("repeat", [True, False])
def test_swapped(repeat):
    a = "Spent 25 minutes reading"
    b = "and 35 minutes walking"
    data = decision(
        observation(
            a,
            minutes=25 if repeat else 35,
            duration_quote="25 minutes" if repeat else "35 minutes",
        ),
        observation(b, minutes=25, duration_quote="25 minutes", relation="overlap"),
    )
    with pytest.raises(ValueError):
        semantic.records(semantic.Decision.model_validate(data), a + " " + b, NOW, CFG)


@pytest.mark.parametrize(
    "case", ["ok", "timeout", "claim", "private", "budget", "trivial", "off"]
)
async def test_ack(conn, post, case):
    cfg = CFG.model_copy(
        update={
            "cos_acknowledgement_mode": "local" if case == "off" else "selective",
            "cos_acknowledgement_daily_cap": Decimal(
                "0.0001" if case == "budget" else "0.25"
            ),
        }
    )
    text = (
        "Spent 25 minutes coding."
        if case == "trivial"
        else "Spent 25 minutes coding. Frustrating."
    )
    result = "A short break might help."

    async def provider(*args, **kwargs):
        if post.await_count == 1:
            return mock(
                packet(
                    text,
                    25,
                    frustration=case != "trivial",
                    domains=["work"] if case == "private" else ["engineering"],
                )
            )
        with db.transaction(conn, cfg) as c:
            assert (
                c.execute("SELECT minutes FROM activities").fetchone()["minutes"] == 25
            )
        if case == "timeout":
            raise httpx.ReadTimeout("offline")
        return mock(
            {"comment": "I've scheduled a reminder." if case == "claim" else result}
        )

    post.side_effect = provider
    reply = await say(conn, 1, text, cfg)
    assert (
        "25 minutes" in reply
        and "scheduled" not in reply
        and (result in reply) == (case == "ok")
    )
    called = case in ("ok", "timeout", "claim")
    assert post.await_count == 1 + int(called)
    if called:
        assert set(json.loads(post.call_args.kwargs["json"]["input"])) == {
            "project_activity",
            "protected",
            "frustration",
            "enjoyed",
        }
    with db.transaction(conn, cfg) as c:
        assert c.execute("SELECT minutes FROM activities").fetchall() == [
            {"minutes": 25}
        ]
        assert c.execute("SELECT count(*) n FROM ai_usage WHERE role='ack'").fetchone()[
            "n"
        ] == int(called)
        assert c.execute("SELECT count(*) n FROM outbox").fetchone()["n"] == 1
        print("DB · one saved log and one reply")


async def test_reports(conn, post):
    for i in range(1, 5):
        text = [
            "Spent 20 minutes correcting reports during leave.",
            "Another 20 minutes correcting reports during leave.",
            "Spent 20 minutes sorting files.",
            "Spent 20 minutes coaching. Annoying but worth protecting.",
        ][i - 1]
        post.return_value = mock(
            packet(
                text,
                20,
                topic="administration",
                signals=["avoidable interruption", "leave interrupted", "unresolved"]
                if i < 3
                else [],
                frustration=True,
                delegation=True,
                protect=i == 4,
            )
        )
        answer = await say(conn, i, text)
        if i == 2:
            assert "2 similar" in answer
        if i == 4:
            assert "protected" in answer
    post.return_value = mock(
        decision(intent="read", tool="friction", friction_filter="leave")
    )
    answer = await say(conn, 5, "What work interrupted my holiday?")
    assert "2 observations" in answer and "#3 " not in answer and "40 min" in answer
    assert "2 observations" in await say(conn, 6, "/friction report repeated today")
    assert "3 observations" in await say(conn, 7, "/friction report delegate this week")
    with db.transaction(conn, CFG) as c:
        c.execute("UPDATE activities SET cancelled=true WHERE id=1")
        c.execute("UPDATE activities SET minutes=15 WHERE id=2")
        assert "15 min" in friction.query(c, DAY, "leave", "today", "")
        assert "No matching" in friction.query(c, DAY, "repeated", "today", "")


async def test_import(conn, post):
    with db.transaction(conn, CFG) as c:
        seed(c)
        c.execute("UPDATE activities SET source_type='calendar'")
    assert "excluded" in await say(conn, 1, "/timerdiagnostics")
    text = "Start timing my coding now."
    post.return_value = mock(
        decision(
            observation(
                text,
                minutes=None,
                basis="unknown",
                completion="ongoing",
                duration_quote=None,
            ),
            intent="start",
            timing_requested=True,
        )
    )
    assert "Started" in await say(conn, 2, text)
    assert "Discard timer #2" in await say(conn, 3, "/canceltimer")
    with db.transaction(conn, CFG) as c:
        assert owner_controls.timers(c, CFG, NOW, {}, "discard", 1).startswith(
            "Timer changed"
        )
        assert not c.execute("SELECT cancelled FROM activities WHERE id=1").fetchone()[
            "cancelled"
        ]


@pytest.mark.parametrize("field", ["minutes=5", "end_at=now()", "start_at=NULL"])
def test_malformed(conn, field):
    with db.transaction(conn, CFG) as c:
        seed(c)
        c.execute("UPDATE activities SET " + field)
        assert "unchanged" in owner_controls.timers(c, CFG, NOW, {}, "finish")
        assert "Discard" in owner_controls.timers(c, CFG, NOW, {}, "confirm")
        assert "Cancelled" in owner_controls.timers(c, CFG, NOW, {}, "discard")


def test_all_words():
    small = [
        "zero",
        "one",
        "two",
        "three",
        "four",
        "five",
        "six",
        "seven",
        "eight",
        "nine",
        "ten",
        "eleven",
        "twelve",
        "thirteen",
        "fourteen",
        "fifteen",
        "sixteen",
        "seventeen",
        "eighteen",
        "nineteen",
    ]
    tens = [
        "zero",
        "ten",
        "twenty",
        "thirty",
        "forty",
        "fifty",
        "sixty",
        "seventy",
        "eighty",
        "ninety",
    ]
    for n in range(1, 121):
        rem = n % 100
        words = "one hundred" + (" and " if rem else "") if n >= 100 else ""
        if rem:
            words += (
                small[rem]
                if rem < 20
                else tens[rem // 10] + (" " + small[rem % 10] if rem % 10 else "")
            )
        for phrase in {words, words.replace(" ", "-")}:
            text = phrase + " minutes"
            assert quantity.EXPRESSION.fullmatch(text)
            assert quantity.quantity(text) == parsing.duration(text) == n


@pytest.mark.parametrize("arg,n", [("1.5 more hours", 90), ("twenty-five minutes", 25)])
def test_timer_amount(conn, arg, n):
    with db.transaction(conn, CFG) as c:
        seed(c)
        assert "Finished" in owner_controls.command(c, CFG, NOW, "/stop " + arg, {}, {})
        assert c.execute("SELECT minutes FROM activities").fetchone()["minutes"] == n


def test_dates(conn):
    from datetime import date

    day = date(2026, 6, 10)
    with db.transaction(conn, CFG) as c:
        c.execute(
            """INSERT INTO activities(user_id,source_type,source_ref,title,day,topic,status,kind,category,minutes,frustration,automation,opportunity)
        SELECT aurora_uid(),'text','seed'||i,'Admin',%s::date-i,'administration','CONFIRMED','activity','Administration',10,true,true,'SIMPLIFY' FROM generate_series(0,9)i""",
            (day,),
        )
        for period, n in [
            ("today", 1),
            ("this week", 3),
            ("last week", 7),
            ("rolling seven days", 7),
            ("2026-06-05 to 2026-06-08", 4),
        ]:
            for kind in ("automate", "simplify", "frustrated"):
                assert f"{n} observations" in friction.query(
                    c, day, kind, period, period
                )
        assert "No matching" in friction.query(c, day, "leave", "", "")


async def test_ack_always(conn, post):
    cfg = CFG.model_copy(
        update={
            "cos_acknowledgement_mode": "always",
            "cos_acknowledgement_daily_cap": Decimal("0.25"),
        }
    )
    text = "Spent ten minutes coding"
    post.side_effect = [mock(packet(text, 10)), mock({"comment": ""})]
    assert "Logged 10 minutes" in await say(conn, 1, text, cfg)
    assert post.await_count == 2
    assert "1 calls" in await say(conn, 2, "/ai", cfg)
