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
