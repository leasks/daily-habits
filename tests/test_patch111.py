import json
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import httpx
import pytest
import test_intelligence as tg
from test_eleven import FAMILY, QUESTION, SHORT, advice, op, opinion, pick, verified
from test_semantic import config, decision, mock, observation

from app import (
    activities,
    adviser_ai,
    authorisation,
    board,
    briefings,
    chief,
    db,
    memory,
    model_trial,
    planning,
    promises,
    semantic,
)
from app.demo import fixture
from app.parsing import Activity

CFG = config(
    professional_questions=True,
    planning_ai_enabled=True,
    council_ai_enabled=True,
    adviser_ai_enabled=True,
    board_ai_enabled=True,
    adviser_question_context="screened_personal",
    specialists_disabled="learning,strategy",
    daily_budget=10,
    conversation_daily_cap=9,
)


def plan(text="Arrange a family outing", meeting=False):
    actions = [
        {
            "adviser": "family",
            "outcome": text,
            "reason": "Keep shared time flexible.",
            "success": "An outing together",
            "window": "",
            "minutes": 0,
            "evidence": ["day0"],
        }
    ]
    if meeting:
        actions.append(
            dict(
                actions[0],
                adviser="engineering",
                outcome="Review the weekly report workflow",
                success="Decision on simplification",
                reason="Avoid building too early.",
            )
        )
    return {
        "judgement": "Make room for family before optional development.",
        "defer": "Leave the build until the workload is clearer.",
        "priorities": actions,
        "question": "How should strength work complement running?" if meeting else "",
        "domain": "fitness" if meeting else None,
    }


def contribution(text):
    return mock(
        {
            "recommendation": text,
            "tradeoff": "Protect slack.",
            "abstain": False,
            "question": "",
            "evidence": ["day0"],
        }
    )


def replies():
    return [
        contribution("Defer optional development."),
        contribution("Reserve a family afternoon."),
        contribution("Try a short strength session."),
        mock(plan(meeting=True)),
    ]


async def test_week(conn, monkeypatch):
    cfg = CFG.model_copy(update={"planning_context_mode": "approved_personal"})
    now = datetime(2027, 1, 3, 18, tzinfo=UTC)
    monkeypatch.setattr(authorisation, "now", lambda: now)
    post = AsyncMock()
    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    i = 0
    connection = conn
    count = 0

    async def say(text, *responses):
        nonlocal i, count
        i += 1
        monkeypatch.setattr(tg, "NOW", now)
        post.side_effect = responses
        reply = await tg.turn(connection, cfg, i, text)
        with db.transaction(connection, cfg) as c:
            state = memory.recent(c, now)
            roles = [
                r["role"]
                for r in c.execute("SELECT role FROM ai_usage ORDER BY created_at")
            ]
        print(
            now.strftime("%A"),
            "·",
            text,
            "\nAurora ·",
            reply,
            "\nMock calls ·",
            roles[count:],
            "\nReceipts ·",
            state.get("operations", []),
        )
        count = len(roles)
        return reply

    assert "strength" in await say("/board", *replies())
    await say(
        "Improve upper body strength",
        pick("act", op("answer", "Improve upper body strength")),
        verified(),
    )
    assert "Saved" in await say("Yes")
    assert "Improve upper" in await say("/goals")
    assert "Commitment saved" in await say(
        FAMILY,
        pick(
            "act", op("commitment", "activities that are fun for family", "next week")
        ),
        verified(),
    )
    await say("/profile allow 1 planning")
    await say("/planning family 1")
    await say("/board resume")
    await say(
        "Change the first to Spend an afternoon together",
        pick("act", op("amend_board", "Spend an afternoon together", subject="first")),
        verified(),
    )
    assert "Agreed" in await say(
        "Agree the whole plan",
        pick(
            "act",
            op("agree_board", authority="Agree the whole plan")
            | {"selection": ["whole"]},
        ),
        verified(),
    )
    monday = now + timedelta(hours=14)
    with db.transaction(connection, cfg) as c:
        for n in range(2):
            activities.insert(
                c,
                Activity(
                    title=f"Private meeting {n}",
                    day=monday.date(),
                    source_type="calendar",
                    source_ref=str(n),
                    kind="event",
                    status="PLANNED",
                    start_at=monday + timedelta(hours=2),
                    end_at=monday + timedelta(hours=3),
                ),
            )
    tomorrow = plan("Arrange a family afternoon after checking the clash")
    tomorrow["priorities"][0]["evidence"] = ["day0", "promise0", "goal1"]
    assert "Proposed internal" in await say(
        "What's the plan for tomorrow?", pick("plan", period="tomorrow"), mock(tomorrow)
    )
    packet = json.loads(post.call_args.kwargs["json"]["input"])
    assert "Improve upper" in str(packet["approved"]) and "Protect family time" in str(
        packet["approved"]
    )
    assert "Agreed outcomes" in await say(
        "That sounds good. Let's go with that.",
        pick("act", op("agree_day", authority="That sounds good. Let's go with that.")),
        verified(),
    )
    with fixture() as restored:
        connection = restored
        assert "Arrange a family afternoon" in await say(
            "What did we agree for tomorrow?", pick("agreed_plan", period="tomorrow")
        )
        changed = plan("Check the clash and keep the afternoon free")
        changed["priorities"][0].update(
            reason="Protect unallocated time.",
            success="No additional afternoon commitments.",
        )
        assert "replacement" in await say(
            "Actually, keep the afternoon free.",
            pick("plan", period="tomorrow"),
            mock(changed),
        )
        assert "Agreed outcomes" in await say("Yes")
        with db.transaction(connection, cfg) as c:
            day_plan = planning.get(c, monday.date())
            assert day_plan["accepted"] and day_plan["revision"] == 2
            morning = briefings.render(c, cfg, monday, "morning", {})
            assert day_plan["outcomes"][0]["title"] in morning
            print(
                "Monday briefing verified · revision",
                day_plan["revision"],
                "\n" + morning,
            )
    connection = conn
    now = monday
    reply = await say(
        "Plan today",
        pick("plan", period="today"),
        mock(plan("Check which call can move")),
    )
    assert "Clash" in reply and "Check which" in reply and "Spend an afternoon" in reply
    assert "Private meeting" not in post.call_args.kwargs["json"]["input"]
    now += timedelta(days=1)
    routine = "Warm up for 3 minutes.\n1. Try 2 sets of 8 dumbbell presses.\n2. Alternate with 8 band rows."
    assert routine in await say(QUESTION, advice(), mock(opinion(routine)))
    assert SHORT in await say(
        "Shorter please", advice("previous"), mock(opinion(SHORT))
    )
    now += timedelta(days=1)
    text = "Spent 45 minutes playing family games"
    await say(
        text,
        mock(
            decision(
                observation(
                    text,
                    category="Family and relationships",
                    domains=["family"],
                    topic="family",
                )
            )
        ),
    )
    assert "playing family games" in await say("/progress")
    assert "Progress recorded" in await say(
        "Yes, count that towards the family commitment.",
        pick(
            "act",
            op(
                "progress_yes",
                authority="Yes, count that towards the family commitment.",
            ),
        ),
        verified(),
    )
    now += timedelta(days=1)
    with fixture() as fresh:
        connection = fresh
        await say("/board")
        assert "Deferred" in await say(
            "Defer the second",
            pick(
                "act", op("defer_board", authority="Defer the second", subject="second")
            ),
            verified(),
        )
        now += timedelta(days=1)
        assert "unavailable" in await say(
            "Review progress",
            pick("plan", period="today"),
            httpx.ReadTimeout("fixture"),
        )
        await say(
            "How am I progressing?",
            pick("plan", period="today"),
            mock(
                plan("Check whether the family activity met the objective")
                | {
                    "judgement": "Compare the family activity with the intended outcome. Strength progress is uncertain.",
                    "defer": "",
                }
            ),
        )
        assert any(
            k.startswith("link")
            for k in json.loads(post.call_args.kwargs["json"]["input"])["evidence"]
        )
        assert (
            json.loads(post.call_args.kwargs["json"]["input"])["evidence"][
                "progress_family"
            ][1]
            == 1
        )
        now += timedelta(days=1)
        assert "template" in await say(
            "What could I simplify?",
            pick("advice", advisers=["engineering"]),
            mock(
                opinion(
                    "Try a reusable report template. Measure preparation time before commissioning software."
                )
                | {"order": ["engineering"]}
            ),
        )
        now += timedelta(days=1)
        next_week = replies()
        follow = plan("Review the deferred engineering task before starting new work")
        follow["priorities"][0].update(
            adviser="engineering",
            reason="Check for avoidable admin.",
            success="A simplify or stop decision",
        )
        next_week[-1] = mock(
            follow
            | {
                "judgement": "Check whether the family commitment needs more time.",
                "defer": "Leave implementation open.",
            }
        )
        assert "deferred engineering" in await say("/board", *next_week)
        evidence = json.loads(post.call_args.kwargs["json"]["input"])["evidence"]
        assert any(k.startswith("prior_day") and v[1] == 2 for k, v in evidence.items())
        assert any(k.startswith("link") for k in evidence)
        with db.transaction(connection, cfg) as c:
            assert board.history(c)[1]["choices"][1]["status"] == "deferred"
            assert (
                len(promises.opened(c)) == 1
                and not c.execute("SELECT * FROM engineering_jobs").fetchone()
            )


@pytest.mark.parametrize(
    "subject,selection,count",
    [
        ("previous", [], 0),
        ("none", [], 0),
        ("first", [], 1),
        ("none", ["whole"], 3),
        ("none", ["first", "third"], 2),
    ],
)
def test_scope(conn, subject, selection, count):
    day = tg.DAY
    with db.transaction(conn, CFG) as c:
        m = board.create(c, CFG, day)
        m["choices"] = [
            {"text": "Try " + key, "key": key, "events": [], "status": "proposed"}
            for key in ("family", "fitness", "engineering")
        ]
        board.save(c, m)
        state = {}
        board.render(c, CFG, day, m, state)
        operation = semantic.Operation.model_validate(
            op("agree_board", authority="Accept the first", subject=subject)
            | {"selection": selection}
        )
        if count:
            chief.meeting(c, CFG, day, operation, state, {}, "")
        with pytest.raises(ValueError):
            chief.meeting(c, CFG, day, operation, state, {}, "")
        assert (
            sum(
                p["status"] == "accepted" for p in board.current(c, CFG, day)["choices"]
            )
            == count
        )


@pytest.mark.parametrize(
    "text",
    [
        "Your goal is now on the list.",
        "Consider this on my watchlist.",
        "You managed 5 runs in December.",
    ],
)
def test_claims(text):
    with pytest.raises(ValueError):
        adviser_ai.validate(opinion(text), {"evidence": {"fitness": {"allowed": []}}})


def test_family():
    for text in (
        FAMILY,
        "Next week, please make a commitment to do something fun with the children.",
        "Plan a picnic with my child tomorrow",
    ):
        assert not semantic.restricted(semantic.minimise(text))
    assert semantic.restricted(semantic.minimise("Take my children to school"))
    assert len(list(model_trial.cases("all"))) == 15


def test_overdue_and_private_recovery(conn):
    from app import briefings

    cfg = CFG.model_copy(update={"proactive_mode": "briefings_only"})
    with db.transaction(conn, cfg) as c:
        for n in range(4):
            assert "Commitment saved" in activities.handle(
                c, "/familycommit next week", tg.NOW, cfg, n + 100
            )
        later = tg.NOW + timedelta(days=21)
        state = {}
        briefings.render(c, cfg, later, "evening", state)
        assert len(state["checks"]) == 3
        c.execute(
            "UPDATE commitments SET last_review=%s WHERE activity_id=ANY(%s)",
            (later.date(), [k for k, _ in state["checks"]]),
        )
        state = {}
        briefings.render(c, cfg, later, "evening", state)
        assert len(state["checks"]) == 1
        aid = state["checks"][0][0]
        assert "updated" in activities.handle(
            c, f"/monitor {aid} stop", later, cfg, 200
        )
        state = {}
        briefings.render(c, cfg, later, "evening", state)
        assert not state.get("checks")


@pytest.mark.parametrize(
    "bad", ["question", "collision", "reference", "duration", "clock"]
)
def test_reject_bad_plan(bad):
    from app import council

    packet = {
        "evidence": {"day0": []},
        "domains": ["family", "engineering"],
        "windows": {"w0": ["2027-01-01 09:00", 30]},
        "resolved": [],
    }
    obj = council.Plan.model_validate(plan(meeting=True))
    obj.question = ""
    a, b = obj.priorities
    a.window = "w0"
    a.minutes = 25
    council.verify(obj, packet)
    if bad == "question":
        a.outcome = "Anything to change?"
    if bad == "collision":
        b.window = "w0"
        b.minutes = 10
    if bad == "reference":
        b.evidence = ["no"]
    if bad == "duration":
        a.minutes = 31
    if bad == "clock":
        a.reason = "Try 11:45."
    with pytest.raises(ValueError):
        council.verify(obj, packet)


def test_snapshot(conn):
    with db.transaction(conn, CFG) as c:
        m = board.create(c, CFG, tg.DAY)
        m["choices"] = [
            {"key": k, "text": "Try " + k, "status": "proposed", "events": []}
            for k in ("engineering", "family", "fitness")
        ]
        board.save(c, m)
        state = {}
        board.render(c, CFG, tg.DAY, m, state)
        first = semantic.Operation.model_validate(
            op("agree_board", authority="Accept the first", subject="first")
        )
        hidden = CFG.model_copy(update={"specialists_disabled": "engineering"})
        with pytest.raises(ValueError):
            chief.meeting(c, hidden, tg.DAY, first, state, {}, "")
        m["choices"][0]["text"] = "Changed"
        board.save(c, m)
        with pytest.raises(ValueError):
            chief.meeting(c, CFG, tg.DAY, first, state, {}, "")
        assert "reopen" in board.callback(c, CFG, tg.DAY, state, {}, "accept 1")
        state = {}
        board.render(c, CFG, tg.DAY, m, state)
        state["selected"] = 2
        chief.meeting(
            c,
            CFG,
            tg.DAY,
            semantic.Operation.model_validate(
                op("agree_board", authority="Accept the first", subject="previous")
            ),
            state,
            {},
            "",
        )
        assert [p["status"] for p in board.current(c, CFG, tg.DAY)["choices"]] == [
            "proposed",
            "accepted",
            "proposed",
        ]


async def test_trial_default_off(monkeypatch):
    post = AsyncMock()
    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    await model_trial.run(CFG, "all", False)
    assert CFG.evaluation_max_usd == 0
    post.assert_not_awaited()


async def test_edit_and_pause(conn, monkeypatch):
    monkeypatch.setattr(authorisation, "now", lambda: tg.NOW)
    post = AsyncMock(
        side_effect=[
            pick("act", op("goal", "Learn Spanish", adviser="learning")),
            verified(),
            pick("act", op("amend_goal", "Learn French", subject="first")),
            verified(),
            pick(
                "act", op("pause_goal", authority="Pause that goal", subject="previous")
            ),
            verified(),
            pick(
                "act",
                op("resume_goal", authority="Resume the first goal", subject="first"),
            ),
            verified(),
        ]
    )
    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    cfg = CFG.model_copy(update={"specialists_disabled": ""})
    for i, (text, result) in enumerate(
        [
            ("Make Learn Spanish a goal", "saved"),
            ("/goals", "Spanish"),
            ("Change the first to Learn French", "revised"),
            ("Pause that goal", "paused"),
            ("/goals", "paused"),
            ("Resume the first goal", "resumed"),
        ],
        1,
    ):
        assert result in await tg.turn(conn, cfg, i, text)
    with db.transaction(conn, cfg) as c:
        assert [r["content"] for r in memory.facts(c, tg.DAY, ["goal"])] == [
            "Learn French"
        ]


async def test_repair_and_judgement(conn, monkeypatch):
    monkeypatch.setattr(authorisation, "now", lambda: tg.NOW)
    invalid = plan()
    invalid["priorities"][0].update(window="imaginary", minutes=10)
    post = AsyncMock(
        side_effect=[
            pick("plan", period="tomorrow"),
            mock(invalid),
            mock(plan("Leave the afternoon free")),
        ]
    )
    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    assert "Leave the afternoon free" in await tg.turn(conn, CFG, 1, "Plan tomorrow")
    assert post.await_count == 3
    with db.transaction(conn, CFG) as c:
        assert (
            c.execute(
                "SELECT count(*) n FROM ai_usage WHERE role='planning'"
            ).fetchone()["n"]
            == 2
        )
        assert not promises.opened(c)
