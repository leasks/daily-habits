import json

import pytest
from test_day16 import press
from test_day16 import provider as provider  # noqa: PLC0414
from test_dispatch import CFG, activity, choose, log
from test_intelligence import DAY, turn
from test_semantic import mock

from app import db, memory


def log_result(text, relationship=None):
    return mock(
        {
            "operations": [log(activity(text))],
            "relationships": []
            if not relationship
            else [
                {
                    "reference": "R1",
                    "relationship": relationship,
                    "rationale": "same activity",
                    "confidence": "high",
                    "confirm": False,
                }
            ],
        }
    )


def goal(conn):
    with db.transaction(conn, CFG) as c:
        memory.store(c, "goal", "Learn pottery", DAY)
        c.execute("UPDATE knowledge SET shareable=true")


TEXT = "Spent 20 minutes waiting for a pottery class"


@pytest.mark.parametrize("legacy", [True, False])
async def test_permission(conn, provider, legacy):
    cfg = CFG.model_copy(update={"cos_objective_context": legacy})
    goal(conn)
    provider.return_value = log_result(TEXT)
    await turn(conn, cfg, 1, TEXT)
    assert "Learn pottery" not in json.dumps(provider.await_args.kwargs)
    await turn(conn, cfg, 2, "/privacy objectives")
    assert "updated" in await press(conn, 2, cfg=cfg)
    await turn(conn, cfg, 5, TEXT)
    assert "Learn pottery" in provider.await_args.kwargs["json"]["input"]
    await turn(conn, cfg, 6, "/privacy unlink")
    await turn(conn, cfg, 7, TEXT)
    assert "Learn pottery" not in json.dumps(provider.await_args.kwargs)
    with db.transaction(conn, cfg) as c:
        assert c.execute("SELECT shareable FROM knowledge").fetchone()["shareable"]


async def test_obstacle(conn, provider):
    goal(conn)
    await turn(conn, CFG, 1, "/privacy objectives")
    assert "updated" in await press(conn, 1)
    provider.return_value = log_result(TEXT, "obstacle")
    assert "Logged" in await turn(conn, CFG, 4, TEXT)
    with db.transaction(conn, CFG) as c:
        assert c.execute(
            "SELECT classification,decision FROM objective_links"
        ).fetchone() == {"classification": "friction", "decision": None}


@pytest.mark.parametrize("timing", ["preflight", "delayed"])
async def test_revocation_race(conn, provider, monkeypatch, timing):
    from app import ai, privacy

    goal(conn)
    await turn(conn, CFG, 1, "/privacy objectives")
    await press(conn, 1)

    def unlink():
        with db.transaction(conn, CFG) as c:
            privacy.panel(c, CFG, {}, "unlink")

    if timing == "preflight":
        reserve = ai.reserve_call

        def change(*args, **kwargs):
            result = reserve(*args, **kwargs)
            unlink()
            return result

        monkeypatch.setattr(ai, "reserve_call", change)
    else:

        def change(*args, **kwargs):
            unlink()
            return log_result(TEXT, "progress")

        provider.side_effect = change
    await turn(conn, CFG, 4, TEXT)
    if timing == "preflight":
        provider.assert_not_awaited()
    with db.transaction(conn, CFG) as c:
        assert not c.execute("SELECT 1 FROM objective_links").fetchall()
        if timing == "delayed":
            assert (
                c.execute("SELECT minutes FROM activities").fetchone()["minutes"] == 20
            )


async def test_granular_profile(conn, provider):
    from app import profile

    equipment = "Home: 3kg weights, 16 and 32 pounds bands"
    base = {
        "command": "adviser_memory",
        "adviser": "fitness",
        "field": "equipment",
        "choice": "replace",
        "quote": equipment,
    }
    provider.return_value = choose(base)
    await turn(conn, CFG, 1, "Remember " + equipment)
    assert "local" in await press(conn, 1, 2)

    def check(keys, board=False):
        with db.transaction(conn, CFG) as c:
            assert set(
                profile.approved(c, DAY, ["strategy", "fitness", "planning"])
            ) == set(keys)
            assert bool(profile.approved(c, DAY, ["fitness"], board=True)) == board

    check([])
    keys = []
    for n, scope in [(4, "fitness"), (7, "strategy"), (10, "planning"), (13, "board")]:
        provider.return_value = choose(
            {
                "command": "profile_access",
                "adviser": "fitness",
                "field": "equipment",
                "choice": "also",
                "value": scope,
            }
        )
        assert equipment in await turn(conn, CFG, n, "Share my equipment with " + scope)
        check(keys)
        assert "Approved" in await press(conn, n)
        if scope != "board":
            keys.append(scope)
        check(keys, scope == "board")
    provider.return_value = choose(
        base
        | {
            "command": "correct_weight",
            "choice": "correct",
            "quote": "16lb",
            "value": "18lb",
        }
    )
    await turn(conn, CFG, 16, "Replace 16lb with 18lb")
    assert "18 and 32 pounds" in await press(conn, 16)
    check(["fitness"])
    with db.transaction(conn, CFG) as c:
        assert "16" not in str(profile.approved(c, DAY, ["fitness"]))
        assert profile.corrected("16lb and 16lb", "16lb", "18lb") is None
        assert profile.corrected("16kg", "16", "17kg") is None


@pytest.mark.parametrize(
    "action",
    [
        "confirm",
        "unrelated",
        "cancel",
        "edit",
        "stale",
        "expire",
        "restart",
        "supersede",
    ],
)
async def test_missing_project(conn, provider, action):
    from test_dispatch import capture

    from app import portfolio
    from app.demo import fixture

    with db.transaction(conn, CFG) as c:
        portfolio.register(c, "Aurora", DAY, {})
    idea = "configurable privacy controls"
    provider.return_value = choose(capture(idea, None))
    assert "Which project" in await turn(conn, CFG, 1, "An idea for " + idea)

    def count():
        with db.transaction(conn, CFG) as c:
            return c.execute("SELECT project_id,original FROM ideas").fetchall()

    if action == "unrelated":
        provider.return_value = log_result(TEXT)
        assert "Logged" in await turn(conn, CFG, 2, TEXT)
        await turn(conn, CFG, 3, "Yes")
        assert not count()
        return
    if action == "cancel":
        assert "Discarded" in await turn(conn, CFG, 2, "Cancel.")
        assert not count()
        return
    if action == "supersede":
        await turn(conn, CFG, 2, "Another idea for " + idea)
        with db.transaction(conn, CFG) as c:
            assert not c.execute(
                "SELECT subject ? 'ui' live FROM conversation_turns WHERE ref='1'"
            ).fetchone()["live"]
        assert not count()
        return
    op = {"command": "revise_idea", "choice": "project", "ordinal": 1, "quote": ""}
    if action == "edit":
        idea = "adjustable sharing"
        provider.return_value = choose(op | {"choice": "title", "quote": idea})
        assert idea in await turn(conn, CFG, 2, "Change the title to " + idea)
    provider.return_value = choose(op)
    if action == "restart":
        with fixture() as reopened:
            msg = await turn(reopened, CFG, 3, "Aurora")
    else:
        msg = await turn(conn, CFG, 3, "Aurora")
    assert idea in msg and "Save" in msg, msg
    packet = json.loads(provider.await_args.kwargs["json"]["input"])
    assert packet["pending_idea"]["choices"] == 1 and idea not in str(packet)
    assert not count()
    if action in ("stale", "expire"):
        with db.transaction(conn, CFG) as c:
            if action == "stale":
                c.execute("UPDATE projects SET revision=revision+1")
            else:
                c.execute(
                    "UPDATE conversation_turns SET occurred=occurred-interval '3 hours'"
                )
        await press(conn, 3)
        assert not count()
        return
    await press(conn, 3)
    assert count() == [{"project_id": 1, "original": idea}]


async def test_assessment_packet(conn, provider):
    from datetime import UTC, datetime
    from decimal import Decimal

    from test_objectives import create, proposal
    from test_patch151 import insert

    from app import checkin, portfolio

    now = datetime(2026, 12, 31, 11, 30, tzinfo=UTC)
    cfg = CFG.model_copy(
        update={
            "cos_proactive_ai_enabled": True,
            "cos_proactive_aggregates": True,
            "proactive_daily_cap": Decimal("0.10"),
            "daily_notification_limit": 8,
            "proactive_mode": "proactive",
            "portfolio_attention": True,
        }
    )
    with db.transaction(conn, cfg) as c:
        day = now.date()
        portfolio.register(c, "Aurora", day, {})
        create(
            c,
            proposal(
                "Private engineering target",
                "goal",
                measure="minutes",
                threshold=180,
                evidence="project",
                project_name="Aurora",
                adviser="engineering",
            ),
            day,
        )
        create(c, proposal("Private weekend"), day)
        create(
            c,
            proposal(
                "Private exercise",
                "goal",
                measure="consecutive",
                threshold=2,
                periods=4,
                evidence="strength",
                adviser="fitness",
            ),
            day,
        )
        create(
            c,
            proposal(
                "Private jogging",
                "goal",
                measure="frequency",
                threshold=3,
                evidence="run",
                adviser="fitness",
            ),
            day,
        )
        c.execute("UPDATE knowledge SET shareable=true")
        insert(c, 1, day=day, project="Aurora", minutes=140, effort_kind="other")
        insert(c, 2, day=day)
        options = checkin.observations(c, cfg, day)
        subject = next(
            k for k, v in options.items() if v[0].get("evidence") == "project"
        )
    provider.return_value = mock(
        {
            "decision": "SUGGEST_ACTION",
            "message": "{{"
            + subject
            + ".remaining}} minutes remaining. Could a 25-minute session work tomorrow?",
            "references": [subject],
            "justification": "Progress towards project time.",
            "action": {"tool": "plan", "argument": "tomorrow"},
        }
    )
    await checkin.assess(conn, cfg, now)
    packet = json.loads(provider.await_args.kwargs["json"]["input"])
    assert "Private" not in str(packet) and "Aurora" not in str(packet)
    assert packet["evidence"][subject]["remaining"] == 40
    assert "unknown" in packet["coverage"]
    items = packet["evidence"].values()
    assert any(f.get("periods") == 4 and f["total"] == 1 for f in items)
    assert any(f.get("evidence") == "run" and f["remaining"] == 3 for f in items)
    assert any(f.get("kind") == "weekly" and f["family"] for f in items)
    with db.transaction(conn, cfg) as c:
        body = c.execute("SELECT body FROM outbox").fetchone()["body"]
        assert "40 minutes" in body and "25-minute" in body
        state = c.execute("SELECT subject FROM conversation_turns").fetchone()[
            "subject"
        ]
        preview = {}
        assert "Suggested" in checkin.review(c, cfg, now, state, preview)
        assert preview["plan_day"] == "2027-01-01"
        assert not c.execute("SELECT 1 FROM daily_plans").fetchall()
        assert subject not in checkin.snapshot(c, cfg, day)[0]


@pytest.mark.parametrize("poll", [True, False])
@pytest.mark.parametrize("kind", ["forward", "voice", "hold", "chat"])
async def test_transport(conn, provider, poll, kind):
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from test_intelligence import NOW

    from app import privacy, telegram, worker

    msg = {
        "message_id": 1,
        "from": {"id": 1001},
        "chat": {"id": 1001, "type": "private"},
        "date": int(NOW.timestamp()),
        "voice": {"file_id": "sample", "duration": 1},
    }
    if kind == "forward":
        msg["forward_origin"] = {"type": "user"}
    if kind == "chat":
        msg["chat"]["id"] = 2002
    with db.transaction(conn, CFG) as c:
        if kind == "hold":
            privacy.panel(c, CFG, {}, "next")
        telegram.ingest(c, [{"update_id": 1, "message": msg}], CFG, poll=poll)
    bot = SimpleNamespace(cfg=CFG, call=AsyncMock(), voice=AsyncMock(return_value=TEXT))
    provider.return_value = log_result(TEXT)
    await worker.process(conn, bot)
    assert bot.voice.await_count == provider.await_count == int(kind == "voice")
    with db.transaction(conn, CFG) as c:
        assert not memory.pref(c, "privacy_hold")
        assert not c.execute(
            "SELECT 1 FROM conversation_turns WHERE subject ? 'privacy_offer'"
        ).fetchall()


async def test_feedback_causes(conn, provider):
    from app import portfolio

    with db.transaction(conn, CFG) as c:
        portfolio.register(c, "Aurora", DAY, {})
    for n, kind in [(1, "shared_date"), (5, "obstacle_credit"), (9, "shared_date")]:
        await turn(conn, CFG, n, "/log Spent 20 minutes on fictional moonstone")
        provider.return_value = choose(
            {"command": "diagnose_feedback", "choice": "association", "kind": kind}
        )
        preview = await turn(
            conn, CFG, n + 1, "That was an unrelated objective about moonstone"
        )
        if n < 9:
            assert kind in preview and "moonstone" not in preview
            assert "Captured" in await press(conn, n + 1)
        else:
            assert "Already on" in preview
    with db.transaction(conn, CFG) as c:
        rows = c.execute("SELECT original,source_ref FROM ideas").fetchall()
        assert len(rows) == 2 and len({r["source_ref"] for r in rows}) == 2
        assert "moonstone" not in str(rows) and "0.16.1" in str(rows)
        assert not c.execute("SELECT 1 FROM engineering_jobs").fetchall()


@pytest.mark.parametrize("case", ["edit", "pause", "cancel", "approved"])
async def test_one_use_isolated(conn, provider, case):
    from test_day16 import LEAVE
    from test_eleven import verified

    from app import portfolio, privacy, profile, telegram

    goal(conn)
    with db.transaction(conn, CFG) as c:
        portfolio.register(c, "Aurora", DAY, {})
        memory.store(c, "preference", "Morning practice", DAY)
        profile.respond(c, CFG, DAY, "allow 2 fitness", {})
    await turn(conn, CFG, 1, "/privacy objectives")
    await press(conn, 1)
    await turn(conn, CFG, 4, LEAVE)

    def model(*args, **kwargs):
        if case in ("edit", "pause", "cancel"):
            with db.transaction(conn, CFG) as c:
                if case == "edit":
                    telegram.ingest(
                        c,
                        [
                            {
                                "update_id": 55,
                                "edited_message": {
                                    "message_id": 4,
                                    "chat": {"type": "private", "id": 1001},
                                    "from": {"id": 1001},
                                    "text": "revised",
                                },
                            }
                        ],
                        CFG,
                        poll=False,
                    )
                else:
                    privacy.panel(c, CFG, {}, "pause" if case == "pause" else "local")
        return (
            choose(
                {
                    "command": "commitment",
                    "quote": "arrange leave at work",
                    "adviser": None,
                    "period": "Monday",
                }
            )
            if provider.await_count == 1
            else verified()
        )

    provider.side_effect = model
    await press(conn, 4)
    assert provider.await_count == (2 if case == "approved" else 1)
    for req in provider.await_args_list:
        packet = json.loads(req.kwargs["json"]["input"])
        assert packet["input"] == LEAVE and packet["previous"] == {"advisers": []}
        assert not set(packet) & {
            "objectives",
            "approved_goals",
            "projects",
            "categories",
        }
        assert not any(
            v in str(packet) for v in ["Morning practice", "Learn pottery", "Aurora"]
        )
    with db.transaction(conn, CFG) as c:
        assert len(c.execute("SELECT 1 FROM commitments").fetchall()) == int(
            case == "approved"
        )


@pytest.mark.parametrize("relation", ["obstacle", "support", "progress"])
async def test_performance(conn, provider, relation):
    from test_patch151 import train

    from app import objectives, privacy

    with db.transaction(conn, CFG) as c:
        train(c)
        c.execute("UPDATE knowledge SET shareable=true")
    await turn(conn, CFG, 1, "/privacy objectives")
    await press(conn, 1)
    text = {
        "support": "Spent 20 minutes researching training",
        "obstacle": "Spent 20 minutes waiting for equipment and missed the workout",
        "progress": "Finished 20 minutes of strength training despite frustrating equipment",
    }[relation]
    # Deliberately conflict with a performance label to exercise the exclusion at read time.
    provider.return_value = choose(
        log(
            activity(
                text,
                sport="gym",
                domains=["fitness"],
                category="Health and energy",
                effort="strength",
                frustration=True,
            )
        ),
        relationships=[
            {
                "reference": "R1",
                "relationship": relation,
                "confidence": "high",
                "rationale": "same routine",
                "confirm": False,
            }
        ],
    )
    msg = await turn(conn, CFG, 4, text)
    assert "Logged" in msg and ("1/2" in msg) == (relation == "progress"), msg
    with db.transaction(conn, CFG) as c:
        t = objectives.targets(c, CFG, DAY)[0]
        assert objectives.calculate(c, CFG, t, DAY).total == int(relation == "progress")
        assert c.execute("SELECT frustration FROM activities").fetchone()["frustration"]
        if relation == "obstacle":
            c.execute("UPDATE objective_links SET decision='progress'")
            assert "activity #1" in privacy.panel(c, CFG, {}, "audit")
            assert (
                c.execute("SELECT decision FROM objective_links").fetchone()["decision"]
                == "progress"
            )
        if relation != "progress":
            msg = objectives.review(c, CFG, DAY)
            assert "Progress recorded" not in msg and "Needs confirmation" not in msg


def test_release_configuration(monkeypatch):
    from app import config

    monkeypatch.setattr(config, "load_dotenv", lambda *a, **k: None)
    monkeypatch.setenv("TELEGRAM_USER_ID", "1001")
    for mode in ["local", "ai_first"]:
        for k, v in {
            "AI_PROCESSING_MODE": mode,
            "COS_DISPATCH_MODE": "tools",
            "PRIVACY_MODE": "strict" if mode == "local" else "trusted",
            "PRIVACY_ALLOW_ONE_TIME_OVERRIDE": "true",
            "PRIVACY_OVERRIDE_TIMEOUT_MINUTES": "10",
            "ADVISER_AI_ENABLED": str(mode != "local"),
            "ADVISER_CONTEXT_MODE": "approved_personal",
            "ADVISER_QUESTION_CONTEXT": "screened_personal",
            "BOARD_AI_ENABLED": "false",
            "COS_OBJECTIVE_CONTEXT": "false",
            "COS_PROACTIVE_AI_ENABLED": "false",
            "COS_PROACTIVE_AGGREGATES": "false",
        }.items():
            monkeypatch.setenv(k, v)
        cfg = config.Settings.load()
        assert (
            cfg.ai_processing_mode == mode
            and cfg.cos_dispatch_mode == "tools"
            and cfg.adviser_ai_enabled == (mode != "local")
            and not cfg.board_ai_enabled
            and not cfg.cos_proactive_ai_enabled
        )
    for k, v in {
        "COS_PROACTIVE_AI_ENABLED": "true",
        "COS_PROACTIVE_AGGREGATES": "true",
        "COS_PROACTIVE_AI_TIMES": "11:30,16:30",
        "PROACTIVE_MODE": "proactive",
        "DISCRETIONARY_LIMIT": "2",
    }.items():
        monkeypatch.setenv(k, v)
    cfg = config.Settings.load()
    assert (
        cfg.cos_proactive_aggregates
        and cfg.cos_proactive_ai_enabled
        and cfg.discretionary_limit == 2
        and cfg.proactive_mode == "proactive"
    )
