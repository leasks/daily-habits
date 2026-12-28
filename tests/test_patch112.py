import json
from datetime import timedelta
from unittest.mock import AsyncMock

import httpx
import pytest
import test_intelligence as tg
from test_eleven import op, opinion, pick, verified
from test_patch111 import CFG, plan, replies
from test_semantic import mock

from app import (
    adviser_ai,
    authorisation,
    board,
    briefings,
    db,
    memory,
    menus,
    planning,
)
from app.demo import fixture


@pytest.fixture
def provider(monkeypatch):
    post = AsyncMock()
    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    monkeypatch.setattr(authorisation, "now", lambda: tg.NOW)
    return post


@pytest.mark.parametrize(
    "text",
    [
        "Plan a picnic with jamie and the children tomorrow",
        "Jamie will look after the children tomorrow",
        "Go to 12 oak lane with my children tomorrow",
        "Tomorrow suggest ideas for my child Jamie, at Oak School",
        "Suggest a picnic for Jamie and my kids tomorrow!",
        "Private arrangements for my children with jamie",
        "My child Jamie needs medical help",
    ],
)
async def test_payload(conn, provider, text):
    provider.side_effect = [
        pick("advice", advisers=["family"]),
        mock(opinion("Try a picnic.") | {"order": ["family"]}),
    ]
    await tg.turn(conn, CFG, 1, text)
    provider.side_effect = [pick("plan", period="today"), mock(plan())]
    await tg.turn(conn, CFG, 2, "Plan today")
    for call in provider.call_args_list:
        payload = json.dumps(call.kwargs["json"]).lower()
        assert not any(
            x in payload
            for x in (
                "jamie",
                "oak lane",
                "oak school",
                "private arrangements",
                "medical help",
            )
        )


@pytest.mark.parametrize(
    "text",
    [
        "There are 5 runs in your history.",
        "Your reminder is in place.",
        "Your next appointment has been arranged.",
    ],
)
def test_unverified(text):
    with pytest.raises(ValueError):
        adviser_ai.validate(
            opinion(text),
            {"contract": "perspectives-v3", "evidence": {"fitness": {"allowed": []}}},
        )


async def test_daily(conn, provider):
    provider.side_effect = [
        *replies(),
        pick("plan", period="tomorrow"),
        mock(plan("Make a picnic together")),
        pick("act", op("agree_day", authority="That sounds good. Let's go with that.")),
        verified(),
    ]
    await tg.turn(conn, CFG, 1, "/board")
    assert "Make a picnic" in await tg.turn(
        conn, CFG, 2, "What's the plan for tomorrow?"
    )
    d = tg.DAY + timedelta(days=1)
    with db.transaction(conn, CFG) as c:
        original = planning.active_offer(c, d)
        assert not planning.get(c, d)
    assert "Agreed outcomes" in await tg.turn(
        conn, CFG, 3, "That sounds good. Let's go with that."
    )
    with fixture() as fresh:
        with db.transaction(fresh, CFG) as c:
            assert planning.get(c, d)["outcomes"] == original["plan_values"]
            assert all(
                p["status"] == "proposed" for p in board.history(c)[0]["choices"]
            )
            assert "Make a picnic" in briefings.render(
                c, CFG, tg.NOW + timedelta(days=1), "morning", {}
            )
        provider.side_effect = [
            pick("agreed_plan", period="tomorrow"),
            pick("plan", period="tomorrow"),
            mock(plan("Keep the afternoon free")),
        ]
        assert "Make a picnic" in await tg.turn(
            fresh, CFG, 4, "What did we agree for tomorrow?"
        )
        assert "replacement" in await tg.turn(
            fresh, CFG, 5, "Actually keep tomorrow afternoon free"
        )
        with db.transaction(fresh, CFG) as c:
            assert planning.get(c, d)["outcomes"] == original["plan_values"]
        assert "Agreed outcomes" in await tg.turn(fresh, CFG, 6, "Yes")
        with db.transaction(fresh, CFG) as c:
            assert planning.get(c, d)["revision"] == 2


@pytest.mark.parametrize("action", ["accept", "reject", "stale", "calendar"])
async def test_button(conn, provider, action):
    provider.side_effect = [pick("plan", period="tomorrow"), mock(plan())]
    await tg.turn(conn, CFG, 1, "Plan tomorrow")
    d = tg.DAY + timedelta(days=1)
    with db.transaction(conn, CFG) as c:
        snapshot = planning.active_offer(c, d)
        if action == "stale":
            memory.store(c, "goal", "Try a walk", tg.DAY)
            c.execute("UPDATE knowledge SET adviser='family',confidence='confirmed'")
        if action == "calendar":
            from test_eleven import diary

            diary(c, d)
        payload = {
            "message_id": 101,
            "callback": "au:"
            + snapshot["ui"]["nonce"]
            + ":"
            + str(int(action == "reject")),
        }
        result = menus.callback(c, payload, tg.NOW, CFG, 2, {})
        assert ("Agreed" in result) == (action == "accept")
        assert bool(planning.get(c, d)) == (action == "accept")
        assert not menus.callback(c, payload, tg.NOW, CFG, 3, {})


async def test_context_and_revocation(conn, provider):
    from test_eleven import FAMILY, family

    from app import council

    cfg = CFG.model_copy(update={"planning_context_mode": "approved_personal"})
    provider.side_effect = [
        family(),
        verified(),
        pick("act", op("goal", "Improve swimming", adviser="fitness")),
        verified(),
    ]
    await tg.turn(conn, cfg, 1, FAMILY)
    await tg.turn(conn, cfg, 2, "Set Improve swimming as a goal")
    await tg.turn(conn, cfg, 3, "/profile allow 1 planning")
    await tg.turn(conn, cfg, 4, "/planning family 1")
    with db.transaction(conn, cfg) as c:
        state = {}
        assert council.stage(
            c, cfg, tg.NOW, state, tg.DAY, tg.DAY + timedelta(days=7), "Plan my week"
        )
        brief = state["brief"]
        data, _, stamp = council.context(c, cfg, brief)
        assert "Improve swimming" in str(
            data["approved"]
        ) and "Protect family time" in str(data["approved"])
        assert "activities that are fun" not in str(data)
        assert not council.context(c, CFG, brief)[0]["approved"]
        assert not council.context(c, cfg, [*brief[:3], True, brief[4]])[0]["approved"]
    await tg.turn(conn, cfg, 5, "/private 1")
    await tg.turn(conn, cfg, 6, "/planning revoke 1")
    with db.transaction(conn, cfg) as c:
        assert not council.current(c, cfg, brief, stamp)
        assert not council.context(c, cfg, brief)[0]["approved"]


async def test_reconsider(conn, provider):
    provider.side_effect = [
        *replies(),
        pick("act", op("agree_board", authority="Accept the first", subject="first")),
        verified(),
        pick("reconsider"),
        *replies()[:-1],
        mock(plan("Keep a free afternoon")),
    ]
    await tg.turn(conn, CFG, 1, "/board")
    assert "Agreed" in await tg.turn(conn, CFG, 2, "Accept the first")
    msg = await tg.turn(conn, CFG, 3, "Ask the board to review priorities again")
    assert "Keep a free afternoon" in msg
    with db.transaction(conn, CFG) as c:
        current = board.history(c)[0]
        assert current["choices"][0] == current["history"][-1]["choices"][0]
        assert current["choices"][0]["status"] == "accepted"
        assert current["question"] == "How should strength work complement running?"


@pytest.mark.parametrize("choice", ["yes", "partial", "no", "stop"])
async def test_progress(conn, provider, choice):
    from test_semantic import decision, observation

    from app import followthrough, promises

    title = "Spent 45 minutes playing family games"
    provider.side_effect = [
        pick("act", op("commitment", "Family time", "today")),
        verified(),
        mock(
            decision(
                observation(
                    title,
                    category="Family and relationships",
                    domains=["family"],
                    topic="family",
                )
            )
        ),
    ]
    await tg.turn(conn, CFG, 1, "Family time commitment today")
    await tg.turn(conn, CFG, 2, title)
    assert title in await tg.turn(conn, CFG, 3, "/progress")
    with db.transaction(conn, CFG) as c:
        old = memory.recent(c, tg.NOW)
        followthrough.resolve(c, CFG, tg.DAY, old, {}, choice)
        assert bool(followthrough.evidence(c, CFG, tg.DAY)) == (
            choice in ("yes", "partial")
        )
        assert len(promises.opened(c)) == 1
        with pytest.raises(ValueError):
            followthrough.resolve(c, CFG, tg.DAY, old, {}, choice)
        c.execute("UPDATE activities SET cancelled=true WHERE title=%s", (title,))
        assert not followthrough.evidence(c, CFG, tg.DAY)


async def test_range_no_approval(conn, provider):
    provider.side_effect = [pick("plan", period="next week"), mock(plan())]
    await tg.turn(conn, CFG, 1, "What should I prioritise next week?")
    with db.transaction(conn, CFG) as c:
        assert not memory.recent(c, tg.NOW).get("day_offer")


def test_record_component():
    data = {"evidence": {"fitness": {"entries": 2, "allowed": []}}}
    result = opinion("entries")
    result["reasoning"][0].update(kind="record", references=["fitness"])
    item = adviser_ai.validate(result, data).reasoning[0]
    assert "2 recorded entries" in adviser_ai.component(item, data)
    result["reasoning"][0]["text"] = "five runs"
    with pytest.raises(ValueError):
        adviser_ai.validate(result, data)


async def test_different_scopes(conn, provider):
    cfg = CFG.model_copy(update={"planning_context_mode": "approved_personal"})
    provider.side_effect = [
        *replies(),
        pick("act", op("agree_board", authority="Accept the first", subject="first")),
        verified(),
        pick("plan", period="tomorrow"),
        mock(plan("Keep some slack")),
    ]
    await tg.turn(conn, cfg, 1, "/board")
    await tg.turn(conn, cfg, 2, "Accept the first proposal")
    await tg.turn(conn, cfg, 3, "/board resume")
    assert "Approved" in await tg.turn(conn, cfg, 4, "/planning weekly 1")
    assert "Keep some slack" in await tg.turn(conn, cfg, 5, "Plan tomorrow")
    data = json.loads(provider.call_args.kwargs["json"]["input"])
    assert data["approved"]["agreed_weekly"] == "Arrange a family outing"
    answer = await tg.turn(conn, cfg, 6, "Yes")
    assert "Agreed outcomes" in answer
    with db.transaction(conn, cfg) as c:
        statuses = [p["status"] for p in board.history(c)[0]["choices"]]
        assert statuses == ["accepted", "proposed"]
        print(
            "Scope check · weekly statuses before and after daily Yes",
            statuses,
            "· daily receipt",
            answer,
        )


async def test_direct_reply_stale_and_current(conn, provider):
    from app import activities

    provider.side_effect = [
        pick("plan", period="today"),
        mock(plan("Take a walk")),
        pick("plan", period="today"),
        mock(plan("Try a game")),
    ]
    await tg.turn(conn, CFG, 1, "Plan today")
    await tg.turn(conn, CFG, 2, "Give me another plan for today")
    with db.transaction(conn, CFG) as c:
        assert "No change" in activities.handle(c, "Yes", tg.NOW, CFG, 3, reply=101)
        assert not planning.get(c, tg.DAY)
        assert "Try a game" in activities.handle(c, "Yes", tg.NOW, CFG, 4, reply=102)
        assert "No change" in activities.handle(c, "Yes", tg.NOW, CFG, 5, reply=102)
        assert planning.get(c, tg.DAY)["revision"] == 1


async def test_revoke_before_delivery(conn, provider):
    from types import SimpleNamespace

    from app import worker

    cfg = CFG.model_copy(update={"planning_context_mode": "approved_personal"})
    provider.side_effect = [
        pick("act", op("goal", "Improve swimming", adviser="fitness")),
        verified(),
        pick("plan", period="today"),
        mock(plan("Try a swim")),
    ]
    await tg.turn(conn, cfg, 1, "Set Improve swimming as a goal")
    await tg.turn(conn, cfg, 2, "/profile allow 1 planning")
    await tg.turn(conn, cfg, 3, "Plan today", deliver=False)
    with db.transaction(conn, cfg) as c:
        c.execute("DELETE FROM user_preferences WHERE key=':context.1'")
    bot = SimpleNamespace(cfg=cfg, call=AsyncMock())
    await worker.deliver(conn, bot)
    bot.call.assert_not_awaited()
    with db.transaction(conn, cfg) as c:
        assert not planning.get(c, tg.DAY)


async def test_voice_projection(conn, provider):
    from app import semantic

    provider.side_effect = [pick("advice", advisers=["family"])]
    out = await semantic.interpret(
        conn,
        CFG,
        "Plan a picnic with jamie and my children, tomorrow!",
        tg.NOW,
        1,
        "voice",
        None,
    )
    assert (
        out.minimised
        and "jamie" not in json.dumps(provider.call_args.kwargs["json"]).lower()
    )


async def test_grant_expires_or_changes(conn, provider):
    from app import council

    cfg = CFG.model_copy(update={"planning_context_mode": "approved_personal"})
    provider.side_effect = [
        pick("act", op("goal", "Improve swimming", adviser="fitness")),
        verified(),
    ]
    await tg.turn(conn, cfg, 1, "Set Improve swimming as a goal")
    await tg.turn(conn, cfg, 2, "/profile allow 1 planning")
    with db.transaction(conn, cfg) as c:
        state = {}
        assert council.stage(c, cfg, tg.NOW, state, tg.DAY, tg.DAY, "Plan today")
        assert council.context(c, cfg, state["brief"])[0]["approved"]
        c.execute("UPDATE knowledge SET expires=%s", (tg.DAY - timedelta(days=1),))
        assert not council.context(c, cfg, state["brief"])[0]["approved"]
        c.execute(
            "UPDATE knowledge SET expires=NULL,revision=revision+1,content='Changed goal'"
        )
        assert not council.context(c, cfg, state["brief"])[0]["approved"]


def test_evaluation_contracts():
    from app import model_trial

    assert len(list(model_trial.cases("smoke"))) == 1
    assert "jamie" not in str(list(model_trial.cases("privacy"))).lower()
    plans = [
        data for role, data, *_ in model_trial.cases("planning") if role == "planning"
    ]
    assert (
        not plans[0]["approved"]
        and plans[1]["approved"]
        and plans[0]["evidence"]["day0"][-1] == 1
    )


@pytest.mark.parametrize("mutation", ["withdraw", "board", "ambiguous", "expired"])
async def test_evidence_changes(conn, provider, mutation):
    from app import semantic_dispatch

    provider.side_effect = [
        *replies(),
        pick("act", op("commitment", "Family time", "today")),
        verified(),
        pick("plan", period="today"),
        mock(plan()),
    ]
    await tg.turn(conn, CFG, 1, "/board")
    await tg.turn(conn, CFG, 2, "Make Family time a commitment today")
    await tg.turn(conn, CFG, 3, "What is the plan today?")
    with db.transaction(conn, CFG) as c:
        old = memory.recent(c, tg.NOW)
        assert old.get("day_offer")
        stamp = tg.NOW
        if mutation == "withdraw":
            c.execute("UPDATE commitments SET done=true")
        if mutation == "board":
            m = board.history(c)[0]
            m["revision"] += 1
            board.save(c, m)
        if mutation == "expired":
            stamp += timedelta(hours=3)
        if mutation == "ambiguous":
            old["goal_draft"] = ["fitness", "", "Another goal"]
        result = semantic_dispatch.controls(
            c, CFG, "Yes", old, {}, tg.DAY, ref=4, now=stamp
        )
        assert "Agreed" not in result
        assert not planning.get(c, tg.DAY)


async def test_local_button_after_timeout(conn, provider):
    provider.side_effect = [
        pick("plan", period="today"),
        mock(plan()),
        httpx.ReadTimeout("fixture"),
    ]
    await tg.turn(conn, CFG, 1, "Plan today")
    await tg.turn(conn, CFG, 2, "Sounds good. Let's go with that.")
    with fixture() as fresh, db.transaction(fresh, CFG) as c:
        snapshot = planning.active_offer(c, tg.DAY)
        key = {"message_id": 101, "callback": "au:" + snapshot["ui"]["nonce"] + ":0"}
        assert "Agreed" in menus.callback(c, key, tg.NOW, CFG, 3, {})
        assert planning.get(c, tg.DAY)["outcomes"] == snapshot["plan_values"]
    assert provider.await_count == 3
