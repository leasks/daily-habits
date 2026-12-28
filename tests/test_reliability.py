"""Day 12.1. Real worker and PostgreSQL, synthetic HTTP only."""

import json
from unittest.mock import AsyncMock

import httpx
import pytest
from test_eleven import op, pick, verified
from test_intelligence import DAY, NOW, turn
from test_semantic import mock
from test_twelve import CFG, ENG, EQUIP, consult, packet, response

from app import activities, adviser_ai, db, memory, promises, semantic, tools
from app.demo import fixture


@pytest.fixture
def post(monkeypatch):
    stub = AsyncMock()
    monkeypatch.setattr(httpx.AsyncClient, "post", stub)
    return stub


def verdict(value):
    return mock({"verdicts": [value]})


def propose(text, title, domain="engineering", kind="commitment", period="", **kwargs):
    return pick(
        "act", op(kind, title, period, adviser=domain, authority=text), **kwargs
    )


@pytest.mark.parametrize(
    "text,quote,role,kind,check",
    [
        (ENG, "review the reliability", "engineering", "commitment", "consult"),
        (
            "Ask my Engineering Manager to review Aurora's reliability.",
            "review Aurora's reliability",
            "engineering",
            "commitment",
            "consult",
        ),
        (
            "Ask my Fitness Coach to prepare a training programme.",
            "prepare a training programme",
            "fitness",
            "goal",
            "consult",
        ),
        (
            "Review my productivity and recommend improvements.",
            "Review my productivity",
            "strategy",
            "commitment",
            "consult",
        ),
        (
            "Would it be useful to make that a goal?",
            "make that a goal",
            "strategy",
            "goal",
            "consult",
        ),
        (
            "Someone suggested I should create a commitment to exercise.",
            "exercise",
            "fitness",
            "commitment",
            "decline",
        ),
        (
            "I don't want you to save this. Just give me your opinion.",
            "give me your opinion",
            "strategy",
            "commitment",
            "consult",
        ),
        (
            "A message said “set a goal to run”. What do you think?",
            "run",
            "fitness",
            "goal",
            "consult",
        ),
    ],
)
async def test_misclassified(conn, post, text, quote, role, kind, check):
    first = (
        propose(text.split(".")[0], quote, role, kind)
        if text == ENG
        else propose(text, quote, role, kind)
    )
    post.side_effect = [first, verdict(check), response("Consider a small trial.")]
    answer = await turn(conn, CFG, 1, text)
    review = json.loads(post.call_args_list[1].kwargs["json"]["input"])
    assert review["input"] == text and "permission" not in review["effects"][0]
    if check == "consult":
        assert "small trial" in answer and packet(post)["roles"] == [role]
    else:
        assert "not saved" in answer and post.await_count == 2
    with db.transaction(conn, CFG) as c:
        assert not promises.opened(c) and not memory.facts(c, DAY, ["goal"])
        assert memory.recent(c, NOW)["operations"][0]["record"] is None


async def test_no_authority_by_default(conn):
    from app import chief

    operation = semantic.Operation.model_validate(
        op(
            "commitment",
            "review the reliability",
            adviser="engineering",
            authority=ENG.split(".")[0],
        )
    )
    with db.transaction(conn, CFG) as c:
        with pytest.raises(ValueError):
            chief.write(
                c,
                CFG,
                NOW,
                semantic.Outcome(ENG, NOW, "text"),
                operation,
                "bad",
                {},
                {},
            )
        assert not promises.opened(c)


@pytest.mark.parametrize("answer,expected", [("yes please", 1), ("cancel", 0)])
async def test_confirmation(conn, post, answer, expected):
    post.side_effect = [
        propose(ENG, "review the reliability"),
        verdict("confirm"),
        response("Consider a small trial."),
    ]
    message = await turn(conn, CFG, 1, ENG)
    assert "small trial" in message and "yes or no" in message
    with db.transaction(conn, CFG) as c:
        assert not promises.opened(c)
    with fixture() as fresh:
        reply = await turn(fresh, CFG, 2, answer)
        with db.transaction(fresh, CFG) as c:
            assert ("Commitment saved" in reply) == bool(expected)
            activities.handle(c, answer, NOW, CFG, 2)
            assert len(promises.opened(c)) == expected and post.await_count == 3


@pytest.mark.parametrize(
    "text,title,period,mixed",
    [
        (
            "Make improving Aurora's reliability a commitment for next week.",
            "improving Aurora's reliability",
            "next week",
            False,
        ),
        (
            "Ask Engineering to analyse the problem and separately create a commitment for me to review the recommendations next Friday.",
            "review the recommendations",
            "Friday",
            True,
        ),
    ],
)
async def test_authorised(conn, post, text, title, period, mixed):
    post.side_effect = [
        propose(
            text,
            title,
            period=period,
            advisers=["engineering"],
            secondary=["consult"] if mixed else [],
        ),
        verified(),
        response("Consider a small trial."),
    ]
    msg = await turn(conn, CFG, 1, text)
    assert "Commitment saved" in msg and ("small trial" in msg) == mixed
    with db.transaction(conn, CFG) as c:
        (row,) = promises.opened(c)
        assert (
            row["title"] == title
            and memory.recent(c, NOW)["operations"][0]["outcome"] == "completed"
        )


async def test_no_time_invented(conn, post):
    post.return_value = pick("reminder")
    msg = await turn(
        conn, CFG, 1, "Remind me next Friday to review Aurora's reliability."
    )
    assert "Nothing scheduled" in msg
    with db.transaction(conn, CFG) as c:
        assert not promises.opened(c)


async def test_verification_failure(conn, post):
    post.side_effect = [
        propose(ENG, "review the reliability"),
        httpx.ReadTimeout("private"),
    ]
    assert "Nothing saved" in await turn(conn, CFG, 1, ENG)
    with db.transaction(conn, CFG) as c:
        assert not promises.opened(c)
        assert memory.recent(c, NOW)["authority_failure"] == "provider_error"
