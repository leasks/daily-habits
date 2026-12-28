"""Synthetic, paid-transport-free Chief of Staff acceptance and transcript."""

from datetime import date, timedelta
from unittest.mock import AsyncMock

import httpx
import psycopg
import pytest
from test_intelligence import DAY, NOW, turn
from test_semantic import config, decision, mock

from app import activities, adviser_ai, board, chief, db, memory, promises, semantic
from app.demo import fixture
from app.parsing import Activity

FAMILY = "For next week i want to make sure i do activities that are fun for my children as my wife is away. Mark that as a commitment to monitor"
FUN = "activities that are fun for family"
QUESTION = "Ask the fitness coach for some exercises I can do for arms and chest body strength which would only use dumbbells and resistance bands or own body weight"
ROUTINE = "Warm up for 3 minutes. Try 2 sets of 8 dumbbell floor presses, band rows and curls. Rest 60 seconds between sets."
SHORT = "Try 1 set of 8 floor presses and 8 band curls after warming up."
CFG = config(adviser_ai_enabled=True, adviser_question_context="screened_personal")


@pytest.fixture
def post(monkeypatch):
    provider = AsyncMock()
    monkeypatch.setattr(httpx.AsyncClient, "post", provider)
    return provider


def op(kind, quote="", period="", subject="none", adviser="family", authority=None):
    return {
        "kind": kind,
        "permission": "persist",
        "authority": quote if authority is None else authority,
        "quote": quote,
        "period": period,
        "subject": subject,
        "adviser": adviser,
    }


def pick(intent, *ops, period="", **kwargs):
    return mock(decision(intent=intent, operations=list(ops), period=period, **kwargs))


def advice(subject="none"):
    return pick("advice", advisers=["fitness"], subject=subject)


def opinion(text):
    return {
        "order": ["fitness"],
        "approach": "original",
        "reasoning": [{"kind": "programme", "text": text, "references": []}],
        "question": "",
    }


def verified(count=1):
    return mock({"verdicts": ["allow"] * count})


def family():
    return pick("act", op("commitment", FUN, "next week"))


def diary(c, day=DAY + timedelta(days=1)):
    start = NOW.replace(hour=10, minute=0, second=0) + timedelta(days=1)
    for n, title in enumerate(["School concert", "Call"]):
        activities.insert(
            c,
            Activity(
                day=day,
                title=title,
                status="PLANNED",
                source_type="calendar",
                source_ref=str(n),
                kind="event",
                start_at=start,
                end_at=start + timedelta(hours=1),
            ),
        )


async def test_transcript(conn, post):
    post.side_effect = [
        advice(),
        mock(opinion(ROUTINE)),
        advice("previous"),
        mock(opinion(SHORT)),
        pick(
            "act",
            op(
                "goal",
                authority="Make that my goal",
                subject="previous",
                adviser="fitness",
            ),
        ),
        verified(),
        family(),
        verified(),
        pick("plan", period="tomorrow"),
        pick("meeting_review"),
        pick(
            "act",
            op(
                "amend_board",
                "Protect family time before optional training",
                subject="first",
            ),
        ),
        verified(),
        pick(
            "act", op("agree_board", authority="Let's agree the plan", subject="first")
        ),
        verified(),
        pick("plan", period="this week"),
    ]

    async def say(n, text, roles, connection=conn):
        reply = await turn(connection, CFG, n, text)
        print(f"\nStephen · {text}\nAurora [{roles}] · {reply}")
        return reply

    reply = await say(1, QUESTION, "semantic + Fitness Coach")
    assert ROUTINE in reply and "Strava" not in reply
    assert QUESTION in post.call_args.kwargs["json"]["input"]
    assert SHORT in await say(2, "Can we make it shorter?", "semantic + Fitness Coach")
    assert ROUTINE in post.call_args.kwargs["json"]["input"]
    assert "Goal saved" in await say(3, "Make that my goal", "semantic + local write")
    assert "Commitment saved" in await say(4, FAMILY, "semantic + local write")
    packet = post.call_args.kwargs["json"]["input"]
    assert "children" not in packet and "wife" not in packet
    with db.transaction(conn, CFG) as c:
        assert memory.facts(c, DAY, ["goal"])[0]["content"] == SHORT
        rows = promises.opened(c)
        assert len(rows) == 1 and rows[0]["adviser"] == "family"
        first, last = chief.window("next week", DAY)
        assert (rows[0]["window_start"], rows[0]["review_on"]) == (first, last)
        diary(c)
        print(
            "Verified in PostgreSQL · confirmed goal, one commitment, review",
            last,
            "and two imported appointments",
        )
    assert FUN in await say(5, "/commitments", "local")
    assert FUN in await say(6, "/plan next week", "local")
    plan = await say(7, "What's the plan for tomorrow", "semantic + local calendar")
    assert (
        "School concert" in plan
        and "Clash" in plan
        and SHORT in plan
        and "#" not in plan
    )
    assert "Weekly board" in await say(
        8,
        "What do the other advisers recommend?",
        "semantic + local chair and advisers",
    )
    assert "Revised proposal" in await say(
        9,
        "Change the first one to Protect family time before optional training",
        "semantic + board revision",
    )
    assert "Agreed" in await say(
        10, "Let's agree the plan", "semantic + board agreement"
    )
    assert "Protect family" in await say(11, "/board review", "local")
    with fixture() as restart:
        assert "Protect family" in await say(
            12,
            "What have I agreed this week?",
            "semantic + local after restart",
            restart,
        )
        with db.transaction(restart, CFG) as c:
            assert board.current(c, CFG, DAY)["choices"][0]["status"] == "accepted"
            print("Verified after reconnect · accepted weekly action persisted")
    print("Disabled AI ·", await turn(conn, config(openai_api_key=""), 13, QUESTION))


@pytest.mark.parametrize(
    "text",
    [
        "my child Jamie",
        "my children Jamie",
        "my children have a medical appointment",
        "employer data",
    ],
)
async def test_restricted(conn, post, text):
    assert "private" in await turn(conn, CFG, 1, text)
    assert not post.called


async def test_false_claim(conn, post):
    post.side_effect = [
        pick("chat"),
        mock(
            {
                "reply": "Understood; I'll treat that as a commitment to monitor.",
                "references": ["question"],
            }
        ),
    ]
    assert "Nothing saved" in await turn(conn, CFG, 1, "Make a commitment")
    with db.transaction(conn, CFG) as c:
        assert not promises.opened(c)


async def test_partial_and_followup(conn, post):
    post.side_effect = [
        pick(
            "act", op("commitment", "Visit park", "tomorrow"), op("goal", "fabrication")
        ),
        verified(),
        pick(
            "act",
            op(
                "move",
                authority="Move that to next week",
                period="next week",
                subject="previous",
            ),
        ),
        verified(),
        pick("act", op("complete", authority="Mark it done", subject="previous")),
        verified(),
    ]
    reply = await turn(conn, CFG, 1, "Visit park tomorrow and set a goal")
    assert "Commitment saved" in reply and "not saved" in reply
    assert "Moved" in await turn(conn, CFG, 2, "Move that to next week")
    assert "Completed" in await turn(conn, CFG, 3, "Mark it done")
    with db.transaction(conn, CFG) as c:
        assert not promises.opened(c)
        activities.undo(c)
        assert len(promises.opened(c)) == 1


async def test_failed_write(conn, post, monkeypatch):
    def fail(*args):
        raise psycopg.IntegrityError()

    monkeypatch.setattr(activities, "insert", fail)
    post.side_effect = [family(), verified()]
    assert "not saved" in await turn(conn, CFG, 1, FAMILY)


async def test_repair_cache(conn, post):
    post.side_effect = [
        advice(),
        mock({}),
        mock(opinion(SHORT)),
        advice(),
        advice(),
        httpx.ReadTimeout("private"),
    ]
    assert SHORT in await turn(conn, CFG, 1, QUESTION)
    assert SHORT in await turn(conn, CFG, 2, QUESTION)
    assert "unavailable" in await turn(conn, CFG, 3, "Which band exercise?")
    assert post.await_count == 6
    with db.transaction(conn, CFG) as c:
        assert (
            c.execute(
                "SELECT count(*) n FROM ai_usage WHERE role='adviser'"
            ).fetchone()["n"]
            == 3
        )


@pytest.mark.parametrize(
    "text",
    [
        "You completed 3 sessions last week.",
        "Your heart rate is 120.",
        "I saved your goal.",
        "Take a dose of 8 mg.",
    ],
)
def test_invalid_claim(text):
    with pytest.raises(ValueError):
        adviser_ai.validate(opinion(text), {"evidence": {"fitness": {"allowed": []}}})


@pytest.mark.parametrize("day", [date(2027, 3, 27), date(2027, 10, 30)])
def test_dates(day):
    assert chief.window("tomorrow", day)[0] == day + timedelta(days=1)
    assert chief.window("next week", day)[0].weekday() == 0
    assert semantic.restricted("my children")
    assert not semantic.restricted(semantic.minimise(FAMILY))


@pytest.mark.parametrize(
    "age,status", [(0, "recent sync"), (8, "stale sync"), (None, "partial coverage")]
)
def test_coverage(conn, age, status):
    cfg = config(calendar_include="Home")
    with db.transaction(conn, cfg) as c:
        c.execute(
            """INSERT INTO integration_sync_state(user_id,name,updated_at,coverage_from,coverage_until,selection_hash)
         VALUES(aurora_uid(),'calendar:iCloud',%s,%s,%s,%s)""",
            (
                NOW - timedelta(hours=age or 0),
                DAY if age is not None else None,
                DAY + timedelta(days=2),
                chief.selection(cfg, "iCloud"),
            ),
        )
        reply = chief.agenda(c, cfg, NOW, DAY, DAY, {})
        assert status in reply and "unconfirmed" in reply
        assert "unknown" in chief.coverage(
            c, config(calendar_include="New"), NOW, DAY, DAY
        )


async def test_discovery(conn, post):
    reply = await turn(conn, CFG, 1, "/board")
    assert "achieve" in reply
    with fixture() as restart:
        assert "achieve" in await turn(restart, CFG, 2, "/board resume")
        post.side_effect = [pick("act", op("answer", "Protect evenings")), verified()]
        assert "Protect evenings" in await turn(restart, CFG, 3, "Protect evenings")
        with db.transaction(restart, CFG) as c:
            assert not board.objective(c, "strategy")
            assert board.current(c, CFG, DAY)["resolved"] == "answer"
            draft = memory.recent(c, NOW)
            assert "Saved" in board.callback(c, CFG, DAY, draft, {}, "goal")
            assert board.objective(c, "strategy") == "Protect evenings"
    assert "achieve in strategy" not in await turn(conn, CFG, 4, "/board")


async def test_dismiss(conn, post):
    await turn(conn, CFG, 1, "/board")
    post.side_effect = [
        pick("act", op("dismiss", authority="Dismiss that")),
        verified(),
    ]
    assert "set aside" in await turn(conn, CFG, 2, "Dismiss that")
    with db.transaction(conn, CFG) as c:
        assert memory.pref(c, "discovery:strategy") == "dismiss"


async def test_multi(conn, post):
    post.side_effect = [
        pick("act", op("commitment", "Visit park"), op("commitment", "Walk home")),
        verified(2),
        pick("act", op("cancel", authority="Cancel that", subject="previous")),
        verified(),
        pick(
            "act",
            op("complete", authority="Mark the second one done", subject="second"),
        ),
        verified(),
    ]
    reply = await turn(conn, CFG, 1, "Visit park then Walk home")
    assert reply.count("Commitment saved") == 2
    assert "not saved" in await turn(conn, CFG, 2, "Cancel that")
    await turn(conn, CFG, 3, "/commitments")
    assert "Completed" in await turn(conn, CFG, 4, "Mark the second one done")
    with db.transaction(conn, CFG) as c:
        assert [r["title"] for r in promises.opened(c)] == ["Visit park"]


async def test_reminder(conn, post):
    cfg = config(daily_notification_limit=3)
    post.side_effect = [
        family(),
        verified(),
        pick("act", op("remind", "12:30", "tomorrow", "previous")),
        verified(),
    ]
    await turn(conn, cfg, 1, FAMILY)
    assert "Reminder set" in await turn(conn, cfg, 2, "Remind me tomorrow at 12:30")
    with db.transaction(conn, cfg) as c:
        assert promises.opened(c)[0]["reminder_at"].astimezone(cfg.zone).hour == 12


async def test_combined_timeout(conn, post):
    post.side_effect = [
        pick(
            "act",
            op("commitment", "Visit park"),
            secondary=["advice"],
            advisers=["family"],
        ),
        verified(),
        httpx.ReadTimeout("canary"),
    ]
    message = await turn(conn, CFG, 1, "Visit park and suggest an activity")
    assert (
        "Commitment saved" in message
        and "canary" not in message
        and "unavailable" in message
    )
    with db.transaction(conn, CFG) as c:
        assert len(promises.opened(c)) == 1
        assert activities.handle(
            c, "Visit park and suggest an activity", NOW, CFG, 1
        ).startswith("Commitment saved")
        assert len(promises.opened(c)) == 1


async def test_stale(conn, post):
    post.side_effect = [
        family(),
        verified(),
        pick("act", op("cancel", authority="Cancel that", subject="previous")),
        verified(),
    ]
    await turn(conn, CFG, 1, FAMILY)
    with db.transaction(conn, CFG) as c:
        c.execute("UPDATE commitments SET waiting=true")
    assert "not saved" in await turn(conn, CFG, 2, "Cancel that")
    with db.transaction(conn, CFG) as c:
        assert promises.opened(c)[0]["waiting"]


@pytest.mark.parametrize(
    "kind,result",
    [
        ("pause_goal", "paused"),
        ("achieve_goal", "achieved"),
        ("abandon_goal", "abandoned"),
    ],
)
async def test_outcome(conn, post, kind, result):
    post.side_effect = [
        pick("act", op("goal", "More time outside")),
        verified(),
        pick("act", op(kind, subject="previous", authority="Mark that " + result)),
        verified(),
    ]
    assert "Goal saved" in await turn(conn, CFG, 1, "Make More time outside my goal")
    assert result in await turn(conn, CFG, 2, "Mark that " + result)
    with db.transaction(conn, CFG) as c:
        assert not memory.facts(c, DAY, ["goal"])
        assert (
            c.execute(
                "SELECT goal_outcome FROM knowledge WHERE NOT active AND NOT shareable"
            ).fetchone()["goal_outcome"]
            == result
        )
