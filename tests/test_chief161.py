"""Real consent, provider boundary, persistence and delivery with synthetic evidence."""

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from test_day16 import press
from test_dispatch import provider as provider  # noqa: PLC0414
from test_intelligence import DAY, NOW, turn
from test_patch151 import insert
from test_pilot161 import scheduled_settings
from test_semantic import mock

from app import checkin, checkin_context, db, memory, planning, portfolio, worker


async def allow(conn, cfg, n, group, expected):
    preview = await turn(conn, cfg, n, "/privacy assessment " + group)
    assert expected in preview
    assert "Approved for scheduled AI" in await press(conn, n, cfg=cfg)


def recommendation(refs, message):
    return {
        "decision": "SUGGEST_ACTION",
        "references": refs,
        "message": message,
        "action": None,
        "justification": "Combining these priorities could protect time.",
    }


@pytest.mark.parametrize(
    "case,description,other,message",
    [
        (
            "walking",
            "Prepare for a walking holiday",
            "Gentle hill walks",
            "Could a 25-minute hill walk at 10:30 double as a footwear trial for your walking holiday?",
        ),
        (
            "investment",
            "Start a wildlife photography project",
            "Aurora",
            "Could you pause Aurora for an evening to give wildlife photography some space?",
        ),
        (
            "automation",
            "Limit new maintenance obligations",
            "Print labels",
            "Would automating label printing really repay a 120-minute build and ongoing maintenance?",
        ),
    ],
)
async def test_unanticipated_advice(conn, provider, case, description, other, message):
    cfg = scheduled_settings()
    with db.transaction(conn, cfg) as c:
        memory.store(c, "preference", "Unapproved violet", DAY)
        memory.store(c, "ambition", description, DAY)
    await allow(conn, cfg, 1, "memory", description)
    with db.transaction(conn, cfg) as c:
        if case == "walking":
            memory.store(c, "preference", other, DAY)
            group = "memory"
        elif case == "investment":
            portfolio.register(c, other, DAY, {})
            insert(c, 18, project=other, minutes=210, effort_kind="other")
            group = "projects"
        else:
            insert(
                c,
                18,
                title=other,
                opportunity="AUTOMATE",
                frustration=True,
                minutes=3,
                effort_kind="other",
            )
            group = "activities"
    await allow(conn, cfg, 4, group, other)

    async def respond(*args, **kwargs):
        data = json.loads(kwargs["json"]["input"])
        refs = [k for k, v in data["evidence"].items() if k != "today"]
        return mock(recommendation(refs, message))

    provider.side_effect = respond
    await checkin.assess(conn, cfg, NOW)
    provider.assert_awaited_once()
    request = provider.await_args.kwargs["json"]
    assert checkin.PROMPT in str(request.get("instructions"))
    packet = json.loads(request["input"])
    assert "options" not in packet and "Unapproved violet" not in str(request)
    assert {"plan", "friction", "objectives"} <= packet["tools"].keys()
    evidence = packet["evidence"]
    items = list(evidence.values())
    assert {f["description"] for f in items if "description" in f} == {
        description,
        other,
    }
    if case == "investment":
        act = next(f for f in items if f.get("kind") == "activity")
        assert (
            act["minutes"] == 210 and evidence[act["project"]]["description"] == other
        )
    if case == "automation":
        assert any(
            f.get("opportunity") == "AUTOMATE" and f["minutes"] == 3 for f in items
        )
    bot = SimpleNamespace(cfg=cfg, call=AsyncMock(return_value={"message_id": 123}))
    assert await worker.deliver(conn, bot)
    assert bot.call.await_args.kwargs["text"] == message
    with db.transaction(conn, cfg) as c:
        r = c.execute(
            "SELECT subject FROM conversation_turns WHERE ref LIKE 'job:attention:checkin:%%'"
        ).fetchone()["subject"]
        assert r["proposed_action"] is None and len(r["support"]) >= 2
        assert "Review now" not in str(r)
        assert not c.execute("SELECT 1 FROM daily_plans").fetchone()
        usage = c.execute(
            "SELECT result,input_tokens,estimated_usd FROM ai_usage WHERE ref LIKE 'proactive:checkin:%%'"
        ).fetchone()
        assert (
            usage["result"] is None
            and usage["input_tokens"]
            and usage["estimated_usd"] > 0
        )


@pytest.mark.parametrize("when", ["before", "during", "queued"])
async def test_scheduled_access_revocation(conn, provider, when):
    cfg = scheduled_settings()
    text = "Rest by the lake"
    with db.transaction(conn, cfg) as c:
        memory.store(c, "ambition", text, DAY)
    await allow(conn, cfg, 1, "memory", text)
    if when == "before":
        await turn(conn, cfg, 4, "/privacy unassess")

    async def respond(*args, **kwargs):
        if when == "during":
            with db.transaction(conn, cfg) as c:
                checkin_context.reset(c)
        return mock(recommendation(["today"], "Could a short breather help?"))

    provider.side_effect = respond
    await checkin.assess(conn, cfg, NOW)
    provider.assert_awaited_once()
    assert (text in provider.await_args.kwargs["json"]["input"]) == (when != "before")
    with db.transaction(conn, cfg) as c:
        result = c.execute("SELECT result FROM proactive_runs").fetchone()["result"]
        if when == "during":
            assert result == "suppressed"
            assert not c.execute(
                "SELECT 1 FROM outbox WHERE turn_ref LIKE 'job:%%'"
            ).fetchone()
            return
        assert result == "queued"
        if when == "queued":
            checkin_context.reset(c)
    bot = SimpleNamespace(cfg=cfg, call=AsyncMock(return_value={"message_id": 123}))
    await worker.deliver(conn, bot)
    assert bot.call.await_count == int(when == "before")


async def test_daily_title_needs_two_permissions(conn, provider):
    cfg = scheduled_settings()
    text = "Practise hill climbing"
    with db.transaction(conn, cfg) as c:
        planning.save(c, DAY, [planning.outcome(text)], "", True)
    await turn(conn, cfg, 1, "/privacy objectives")
    assert "updated" in await press(conn, 1, cfg=cfg)
    with db.transaction(conn, cfg) as c:
        assert text not in str(checkin.packet(c, cfg, DAY, "11:30"))
    await allow(conn, cfg, 4, "objectives", text)
    with db.transaction(conn, cfg) as c:
        assert text in str(checkin.packet(c, cfg, DAY, "11:30"))
    await turn(conn, cfg, 7, "/privacy unlink")
    await turn(conn, cfg, 8, "/privacy objectives")
    assert "updated" in await press(conn, 8, cfg=cfg)
    provider.return_value = mock(
        {
            "decision": "SILENT",
            "references": [],
            "message": "",
            "action": None,
            "justification": "",
        }
    )
    await checkin.assess(conn, cfg, NOW)
    assert text not in provider.await_args.kwargs["json"]["input"]


async def test_protected_family_time_is_a_veto(conn, provider):
    cfg = scheduled_settings()
    with db.transaction(conn, cfg) as c:
        memory.store(c, "boundary", "Every day is protected for family", DAY)
    await checkin.assess(conn, cfg, NOW)
    provider.assert_not_awaited()
    with db.transaction(conn, cfg) as c:
        assert (
            c.execute("SELECT result FROM proactive_runs").fetchone()["result"]
            == "suppressed"
        )


def test_grounding_and_advice_are_distinct():
    packet = {"evidence": {"A": {"remaining": 40}, "B": {"remaining": 50}}, "tools": {}}
    msg = "You have {{A.remaining}} minutes remaining. Could a 25-minute walk help?"
    assert checkin.validate(recommendation(["A"], msg), packet) == msg.replace(
        "{{A.remaining}}", "40"
    )
    for text in (
        "You have 99 minutes remaining.",
        "99 minutes remaining.",
        "Tomorrow is definitely free.",
        "{{B.remaining}} minutes",
        "{{A.description}}",
        "I saved your plan.",
        "/new",
    ):
        with pytest.raises(ValueError):
            checkin.validate(recommendation(["A"], text), packet)
    with pytest.raises(ValueError):
        checkin.validate(recommendation(["X"], "Could we take a break?"), packet)
    with pytest.raises(ValueError):
        checkin.validate(
            recommendation(["A"], msg)
            | {"action": {"tool": "plan", "argument": "today"}},
            packet,
        )


async def test_revoked_between_reservation_and_transmission(
    conn, provider, monkeypatch
):
    from app import ai

    cfg = scheduled_settings()
    with db.transaction(conn, cfg) as c:
        memory.store(c, "ambition", "Tour the coast", DAY)
    await allow(conn, cfg, 1, "memory", "Tour the coast")
    reserve = ai.reserve_call

    def revoke(*a, **kw):
        result = reserve(*a, **kw)
        with db.transaction(conn, cfg) as c:
            checkin_context.reset(c)
        return result

    monkeypatch.setattr(ai, "reserve_call", revoke)
    await checkin.assess(conn, cfg, NOW)
    provider.assert_not_awaited()
    with db.transaction(conn, cfg) as c:
        assert not c.execute("SELECT 1 FROM ai_usage WHERE role='proactive'").fetchone()
        assert (
            c.execute("SELECT result FROM proactive_runs").fetchone()["result"]
            == "withheld"
        )


def test_invalid_optional_advice_preserves_evening_briefing(conn):
    from app import activities, briefings, jobs

    cfg = scheduled_settings()
    with db.transaction(conn, cfg) as c:
        normal = briefings.render(c, cfg, NOW, "evening", {})
        activities.remember(c, ":checkin.brief", "broken")
        assert briefings.render(c, cfg, NOW, "evening", {}) == normal
        assert memory.pref(c, "jobs.failure.deferred-advice")
        jobs.tick(c, cfg, NOW)
        assert not memory.pref(c, "checkin.brief")
