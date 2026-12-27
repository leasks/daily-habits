"""Synthetic ingress to Telegram delivery, including the exported Ledger snapshot."""

import json
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import httpx
import pytest
from test_intelligence import DAY, NOW, turn
from test_intelligence import config as base

from app import (
    activities,
    adviser_ai,
    ai,
    authorisation,
    db,
    ledger_export,
    memory,
    review,
    semantic,
    specialists,
)

TEXT = "Spent 45 minutes running."
SOFT = "Software development"
FAMILY = "Family and relationships"


def config(**options):
    return base(**({"ai_processing_mode": "ai_first"} | options))


def observation(text=TEXT, **kw):
    return {
        "quote": text,
        "opportunity": "UNKNOWN",
        "category": SOFT,
        "kind": "activity",
        "topic": "development",
        "project": None,
        "domains": ["engineering"],
        "sport": "none",
        "completion": "completed",
        "minutes": 45,
        "duration_quote": "45 minutes",
        "basis": "explicit",
        "day": "today",
        "placement": "unplaced",
        "start": None,
        "end": None,
        "relation": None,
        "enjoyment": None,
        "frustration": None,
        "energy": None,
        "automation": None,
        "delegation": None,
        "protect": False,
    } | kw


def decision(*rows, intent="log", **kw):
    return {
        "intent": intent,
        "context": [],
        "edit": [],
        "timer_quote": None,
        "secondary": [],
        "advisers": [],
        "subject": "none",
        "profile": None,
        "feedback": None,
        "activities": list(rows),
    } | kw


def mock(data):
    return httpx.Response(
        200,
        request=httpx.Request("POST", "https://example.invalid"),
        json={
            "status": "completed",
            "usage": {"input_tokens": 120, "output_tokens": 40},
            "output": [
                {"content": [{"type": "output_text", "text": json.dumps(data)}]}
            ],
        },
    )


@pytest.fixture
def post(monkeypatch):
    f = AsyncMock(return_value=mock(decision(observation())))
    monkeypatch.setattr(httpx.AsyncClient, "post", f)
    return f


@pytest.mark.parametrize("mode", ["ai_first", "smart", "local"])
async def test_demo_modes(conn, post, mode):
    cfg = config(ai_processing_mode=mode)
    msg = await turn(conn, cfg, 1, TEXT)
    why = await turn(conn, cfg, 2, "/why")
    with db.transaction(conn, cfg) as c:
        a = activities.history(c, DAY, cfg)[0]
        fit = specialists.samples(c, "exercise", DAY)
        total = review.account([a], DAY, DAY, cfg.zone)["effort"]
        metric = c.execute("SELECT route FROM reply_metrics WHERE ref='1'").fetchone()
    ledger = ledger_export.collect(conn, cfg, NOW)["rows"][0]
    print(
        f"\nSynthetic {mode} · {TEXT} · route {metric['route']} · mock calls {post.await_count}\n{msg}\n{why}\nStored {a.category}, domains {a.domains}, sport {a.participation}, {a.timing_precision}, effort {total} min, Fitness Coach sessions {len(fit)}, Ledger {ledger['category']}"
    )
    assert a.category == ledger["category"] and total == 45
    if mode == "ai_first":
        assert (
            a.category == SOFT
            and a.participation == "none"
            and not fit
            and a.taxonomy
            and "source ai" in why
        )
        assert post.await_count == 1
        await ai.interpret(conn, cfg)
        assert post.await_count == 1
        assert SOFT in await turn(conn, cfg, 3, "/today")
    else:
        assert not post.called and fit and a.mapping_source == "local"


async def test_demo_failure(conn, post):
    cfg = config()
    post.side_effect = httpx.ReadTimeout("test")
    msg = await turn(conn, cfg, 1, TEXT)
    print("\nSynthetic timeout ·", msg)
    assert "timeout" in msg and "#1" in await turn(conn, cfg, 2, "/pending")
    with db.transaction(conn, cfg) as c:
        assert (
            not activities.history(c, DAY, cfg)
            and semantic.pending(c, "1")["message"] == TEXT
        )
    post.side_effect = None
    assert SOFT in await turn(conn, cfg, 3, "/interpret 1 retry")
    await turn(conn, cfg, 4, "/interpret 1 retry")
    with db.transaction(conn, cfg) as c:
        assert len(activities.history(c, DAY, cfg)) == 1 and post.await_count == 2
        assert "semantic 2" in usage_report(c, cfg)


def usage_report(c, cfg):
    return activities.handle(c, "/aiusage", NOW, cfg, 99)


@pytest.mark.parametrize(
    "reason,options",
    [
        ("disabled", {"openai_api_key": ""}),
        ("budget", {"daily_budget": 0}),
        ("unpriced", {"input_usd_per_million": None}),
    ],
)
async def test_denied(conn, post, reason, options):
    cfg = config(**options)
    assert reason in await turn(conn, cfg, 1, TEXT)
    await turn(conn, cfg, 2, "/interpret 1 category Administration")
    with db.transaction(conn, cfg) as c:
        a = activities.history(c, DAY, cfg)[0]
        assert a.mapping_source == "owner" and not post.called and a.minutes is None


@pytest.mark.parametrize(
    "data",
    [
        decision(observation(category="not configured")),
        decision(observation(minutes=40)),
        decision(observation(minutes=True)),
        decision(observation(extra="run")),
        decision(observation(category=None)),
        decision(intent="clarify"),
        {},
    ],
)
async def test_invalid(conn, post, data):
    cfg = config()
    post.return_value = mock(data)
    assert "pending" in await turn(conn, cfg, 1, TEXT)
    with db.transaction(conn, cfg) as c:
        assert not activities.history(c, DAY, cfg)
    assert "Dismissed" in await turn(conn, cfg, 2, "/interpret 1 dismiss")


@pytest.mark.parametrize(
    "text",
    [
        "Runna and Strava",
        "workday summary",
        "password is confidential",
        "email body contents",
        "my client has a deadline",
        "raw health data",
    ],
)
async def test_restricted(conn, post, text):
    cfg = config()
    assert "private" in await turn(conn, cfg, 1, text)
    await turn(conn, cfg, 2, "/interpret 1 retry")
    assert not post.called


async def test_multidomain(conn, post):
    cfg = config()
    text = "Walked with family for 45 minutes"
    post.return_value = mock(
        decision(
            observation(
                text,
                category=FAMILY,
                sport="walk",
                topic="family",
                domains=["fitness", "family"],
            )
        )
    )
    await turn(conn, cfg, 1, text)
    with db.transaction(conn, cfg) as c:
        rows = activities.history(c, DAY, cfg)
        assert (
            rows[0].category == FAMILY
            and review.account(rows, DAY, DAY, cfg.zone)["effort"] == 45
        )
        assert len(specialists.samples(c, "exercise", DAY)) == 1
        assert "1" in specialists.consult(c, cfg, DAY, ["family"])[0].observation
    await turn(conn, cfg, 2, "/correct 1 Administration")
    with db.transaction(conn, cfg) as c:
        assert activities.history(c, DAY, cfg)[0].mapping_source == "owner"
    await turn(conn, cfg, 3, "/undo")
    with db.transaction(conn, cfg) as c:
        a = activities.history(c, DAY, cfg)[0]
        assert (
            a.category == FAMILY
            and a.mapping_source == "ai"
            and a.participation == "walk"
        )


async def test_dynamic(conn, post):
    cfg = config(categories="Garden,Studio")
    post.return_value = mock(decision(observation(category="Studio")))
    with db.transaction(conn, cfg) as c:
        activities.remember(c, "development", "Garden")
    assert "Studio" in await turn(conn, cfg, 1, TEXT)
    schema = post.call_args.kwargs["json"]["text"]["format"]["schema"]
    assert "Garden" in str(schema) and "Software development" not in str(schema)
    assert len(await turn(conn, cfg, 2, "/week")) and post.await_count == 1


async def test_split(conn, post):
    cfg = config()
    b = "including about 20 minutes reading"
    post.return_value = mock(
        decision(
            observation(),
            observation(
                b,
                minutes=20,
                basis="estimated",
                duration_quote="20 minutes",
                relation="inside",
                domains=["learning"],
            ),
        )
    )
    assert "estimated" in await turn(conn, cfg, 1, TEXT + " " + b)
    with db.transaction(conn, cfg) as c:
        rows = activities.history(c, DAY, cfg)
        assert len(rows) == 2 and sum(bool(r.related_id) for r in rows) == 1
        assert review.account(rows, DAY, DAY, cfg.zone)["effort"] == 45


async def test_profile(conn, post):
    cfg = config()
    post.return_value = mock(decision(intent="profile", profile="preference"))
    assert "yes" in await turn(conn, cfg, 1, "I prefer early runs.")
    with db.transaction(conn, cfg) as c:
        assert not memory.facts(c, DAY)
    await turn(conn, cfg, 2, "yes")
    post.return_value = mock(
        decision(intent="profile", profile="preference", subject="previous")
    )
    assert "replace" in await turn(conn, cfg, 3, "Actually evenings suit me better.")
    await turn(conn, cfg, 4, "replace")
    with db.transaction(conn, cfg) as c:
        facts = memory.facts(c, DAY)
        assert (
            len(facts) == 1
            and "evenings" in facts[0]["content"]
            and not facts[0]["shareable"]
            and post.await_count == 2
        )


async def test_duration_edit(conn, post):
    cfg = config()
    await turn(conn, cfg, 1, TEXT)
    text = "Actually it was 30 minutes"
    post.return_value = mock(
        decision(
            observation(text, minutes=30, duration_quote="30 minutes"),
            intent="correct",
            subject="previous",
        )
    )
    assert "Change #1" in await turn(conn, cfg, 2, text)
    await turn(conn, cfg, 3, "yes")
    with db.transaction(conn, cfg) as c:
        a = activities.history(c, DAY, cfg)[0]
        assert a.category == SOFT and a.minutes == 30 and post.await_count == 2


@pytest.mark.parametrize(
    "phrase",
    [
        "Try a fixed exercise window.",
        "Consider a shared routine.",
        "Try a run before you start work.",
        "Protect time for a relaxed run.",
        "Compare the two options.",
    ],
)
def test_language(phrase):
    adviser_ai.validate(
        {
            "order": ["fitness"],
            "question": "",
            "approach": "consistency",
            "reasoning": [
                {"kind": "action", "text": phrase, "references": ["fitness"]}
            ],
        },
        {"evidence": {"fitness": {"allowed": ["consistency"]}}},
    )


@pytest.mark.parametrize("change", ["expiry", "revoke", "edit", "delete", "mode"])
async def test_demo_expiry(conn, post, monkeypatch, change):
    cfg = config(
        ai_processing_mode="smart",
        adviser_ai_enabled=True,
        adviser_context_mode="approved_personal",
    )
    now = datetime(2026, 3, 29, 22, 59, tzinfo=UTC)
    day = now.date()
    monkeypatch.setattr(authorisation, "now", lambda: now)
    with db.transaction(conn, cfg) as c:
        activities.handle(c, "/log Spent 30 minutes running", now, cfg, 1)
        memory.store(c, "goal", "Run regularly", day)
        activities.handle(c, "/profile until 1 2026-03-29", now, cfg, 2)
        assert "Approved" in activities.handle(
            c, "/profile allow 1 fitness", now, cfg, 3
        )
        state = {"advisers": ["fitness"]}
        adviser_ai.stage(c, cfg, day, state, "adviser", "advice")
        assert "Run regularly" in str(
            adviser_ai.prepare(c, cfg, day, state["analysis_scope"])
        )
        memory.record(c, 4, now, "Question", "Review", state)
        if change == "expiry":
            now += timedelta(minutes=2)
        else:
            activities.handle(
                c,
                {
                    "revoke": "/private 1",
                    "edit": "/remember 1 Run slowly",
                    "delete": "/forget 1",
                    "mode": "/ai local",
                }[change],
                now,
                cfg,
                5,
            )
            if change == "delete":
                activities.handle(c, "yes", now, cfg, 6)
    result = await adviser_ai.complete(conn, cfg, 4, "Review")
    print(f"\nSynthetic {change} · {result[0]} · external calls {post.await_count}")
    assert not post.called and result[1] == "private"


@pytest.mark.parametrize("mode", ["intent_only", "screened_personal"])
async def test_reasoning(conn, post, mode):
    cfg = config(adviser_ai_enabled=True, adviser_question_context=mode)
    text = "Why is it hard to make time for daylight exercise?"
    opinion = {
        "order": ["fitness"],
        "question": "",
        "approach": "consistency",
        "reasoning": [
            {
                "kind": "action",
                "text": "Try a fixed exercise window.",
                "references": ["fitness"],
            }
        ],
    }
    post.side_effect = [
        mock(
            decision(
                observation(
                    sport="run", category="Health and energy", domains=["fitness"]
                )
            )
        ),
        mock(decision(intent="advice", advisers=["fitness", "family"])),
        mock(opinion),
    ]
    await turn(conn, cfg, 1, TEXT)
    answer = await turn(conn, cfg, 2, text)
    assert "fixed exercise" in answer and post.await_count == 3
    packet = json.loads(post.call_args.kwargs["json"]["input"])
    assert (packet.get("question") == text) == (mode == "screened_personal")
    assert TEXT not in str(packet)


async def test_scope_inflight(conn, post):
    cfg = config()
    await turn(conn, cfg, 1, TEXT)

    async def change(*args, **kwargs):
        with db.transaction(conn, cfg) as c:
            activities.handle(c, "/correct 1 Administration", NOW, cfg, 10)
        return mock(
            decision(
                observation(
                    "Actually 30 minutes",
                    minutes=30,
                    duration_quote="30 minutes",
                    category=None,
                ),
                intent="correct",
                subject="previous",
            )
        )

    post.side_effect = change
    await turn(conn, cfg, 2, "Actually 30 minutes")
    with db.transaction(conn, cfg) as c:
        a = activities.history(c, DAY, cfg)[0]
        assert (
            a.mapping_source == "owner"
            and a.category == "Administration"
            and a.minutes == 45
        )


async def test_category_confirmation(conn, post):
    cfg = config()
    await turn(conn, cfg, 1, TEXT)
    text = "Actually file that under admin"
    post.return_value = mock(
        decision(
            observation(
                text,
                category="Administration",
                minutes=None,
                basis="unknown",
                duration_quote=None,
            ),
            intent="correct",
            subject="previous",
        )
    )
    assert "Administration?" in await turn(conn, cfg, 2, text)
    await turn(conn, cfg, 3, "yes")
    with db.transaction(conn, cfg) as c:
        a = activities.history(c, DAY, cfg)[0]
        assert (
            a.mapping_source == "owner"
            and a.category == "Administration"
            and a.minutes == 45
            and post.await_count == 2
        )


async def test_placement(conn, post):
    cfg = config()
    text = "I just finished a 45 minutes session"
    post.return_value = mock(decision(observation(text, placement="just_finished")))
    await turn(conn, cfg, 1, text)
    with db.transaction(conn, cfg) as c:
        a = activities.history(c, DAY, cfg)[0]
        assert a.end_at == NOW and a.start_at == NOW - timedelta(minutes=45)


async def test_planned(conn, post):
    cfg = config()
    text = "Tomorrow I will walk for 45 minutes"
    post.return_value = mock(
        decision(
            observation(text, category=FAMILY, day="tomorrow", completion="planned")
        )
    )
    assert "planned" in await turn(conn, cfg, 1, text)
    with db.transaction(conn, cfg) as c:
        assert not specialists.samples(c, "exercise", DAY + timedelta(days=1))


async def test_explicit_local(conn, post):
    cfg = config(daily_budget=0)
    await turn(conn, cfg, 1, TEXT)
    await turn(conn, cfg, 2, "/interpret 1 local")
    with db.transaction(conn, cfg) as c:
        assert c.execute("SELECT ai_excluded FROM activities").fetchone()["ai_excluded"]
        assert not semantic.pending(c, "1") and not post.called


async def test_sport_undo(conn, post):
    cfg = config()
    await turn(conn, cfg, 1, TEXT)
    assert "sport run" in await turn(conn, cfg, 2, "/correct 1 sport run")
    with db.transaction(conn, cfg) as c:
        a = activities.history(c, DAY, cfg)[0]
        assert (
            a.mapping_source == "owner"
            and a.category == SOFT
            and "fitness" in a.domains
        )
        assert len(specialists.samples(c, "exercise", DAY)) == 1
    await turn(conn, cfg, 3, "/undo")
    with db.transaction(conn, cfg) as c:
        assert not specialists.samples(c, "exercise", DAY)
        assert activities.history(c, DAY, cfg)[0].mapping_source == "ai"
    assert post.await_count == 1


async def test_show_pending(conn, post):
    cfg = config(daily_budget=0)
    await turn(conn, cfg, 1, TEXT)
    assert TEXT in await turn(conn, cfg, 2, "/interpret 1 show")
    await turn(conn, cfg, 3, "private canary")
    assert "canary" not in await turn(conn, cfg, 4, "/interpret 3 show")
    assert not post.called


async def test_profile_older_goal(conn, post):
    cfg = config(adviser_context_mode="approved_personal", adviser_ai_enabled=True)
    with db.transaction(conn, cfg) as c:
        memory.store(c, "goal", "Prioritise practice", DAY)
        activities.handle(c, "/profile allow 1 strategy", NOW, cfg, 1)
        for i in range(40):
            memory.store(c, "interest", f"Interest {i}", DAY)
        state = {"advisers": ["strategy"]}
        adviser_ai.stage(c, cfg, DAY, state, "adviser", "advice")
        assert "Prioritise practice" in str(
            adviser_ai.prepare(c, cfg, DAY, state["analysis_scope"])
        )
        activities.handle(c, "/private 1", NOW, cfg, 2)
        assert not adviser_ai.valid(c, cfg, state["analysis_scope"])


@pytest.mark.parametrize(
    "text",
    [
        "Spent 45 minutes running with my Apple Watch.",
        "Took a 45 minutes walk with my coach.",
        "Spent 45 minutes jogging alongside a trainer.",
    ],
)
async def test_participation_authoritative(conn, post, text):
    cfg = config()
    post.return_value = mock(
        decision(
            observation(
                text, category=FAMILY, sport="run", domains=["family", "fitness"]
            )
        )
    )
    await turn(conn, cfg, 1, text)
    with db.transaction(conn, cfg) as c:
        assert specialists.samples(c, "exercise", DAY)[0].kind == "run"
        assert activities.history(c, DAY, cfg)[0].category == FAMILY
    assert post.await_count == 1
