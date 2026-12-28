from test_eleven import verified

"""Real worker and owner database. Only HTTP and Telegram delivery are simulated."""

import json
from unittest.mock import AsyncMock

import httpx
import pytest
from test_eleven import op, pick
from test_intelligence import DAY, NOW, turn
from test_semantic import config, decision, mock, observation

from app import activities, adviser_ai, db, promises, semantic, tools
from app.demo import fixture

BOOK = "I listened to an audiobook book called What If Reform Wins for 25 minutes."
FIT = "Ask my fitness coach for a training program I can start this week that works towards my upper body strength fitness goal."
EQUIP = "Dumbbells and resistance bands."
ENG = "Ask my Engineering Manager to review the reliability of Aurora's AI interactions. We seem to be experiencing a lot of validation failures. What would you recommend changing to improve reliability whilst retaining appropriate safeguards?"
REVIEW = "Was today productive and is there anything I could have spent less or more time on?"
FAMILY = "It will be fun if both of the kids are enjoying themselves and we can combine things outdoors with something sporty"
LEARN = "Learning and creativity"
CFG = config(
    adviser_ai_enabled=True,
    professional_questions=True,
    engineering_diagnostics=True,
    productivity_context=True,
    adviser_question_context="screened_personal",
    daily_budget=10,
    conversation_daily_cap=9,
)


@pytest.fixture
def post(monkeypatch):
    provider = AsyncMock()
    monkeypatch.setattr(httpx.AsyncClient, "post", provider)
    return provider


def book(category=LEARN):
    return observation(
        BOOK,
        category=category,
        topic="learning",
        domains=["learning"],
        minutes=25,
        duration_quote="25 minutes",
    )


def response(answer="", question="", records=()):
    return mock({"answer": answer, "question": question, "records": list(records)})


def consult(key, **kwargs):
    return pick("consult", advisers=[key], **kwargs)


def packet(post):
    return json.loads(post.call_args.kwargs["json"]["input"])


async def test_conversation(conn, post):
    trace = []
    print(
        "\n# Aurora 0.12 · simulated conversation\n\nSynthetic PostgreSQL and mocked HTTP. No live services.\n"
    )

    async def say(text, *responses, connection=conn):
        n = len(trace) + 1
        post.side_effect = responses
        before = post.await_count
        answer = await turn(connection, CFG, n, text)
        with db.transaction(connection, CFG) as c:
            r = c.execute(
                "SELECT subject FROM conversation_turns WHERE ref=%s", (str(n),)
            ).fetchone()["subject"]
            route = c.execute(
                "SELECT route FROM reply_metrics WHERE ref=%s", (str(n),)
            ).fetchone()["route"]
        trace.append(
            [
                n,
                route,
                r.get("semantic_intent", "local"),
                r.get("tool", "—"),
                r.get("advisers", []),
                r.get("operations", r.get("ids", [])),
                post.await_count - before,
            ]
        )
        print(f"**Stephen** · {text}\n\n**Aurora** · {answer}\n")
        assert post.await_count - before == len(responses)
        return answer

    assert "25 minutes" in await say(BOOK, mock(decision(book())))
    with db.transaction(conn, CFG) as c:
        (a,) = activities.history(c, DAY, CFG)
        assert (
            a.title == BOOK
            and a.minutes == 25
            and a.category == LEARN
            and not a.start_at
        )
    assert "25" in await say(
        "How much learning have I done this week?",
        pick(
            "statistics", tool="domain_time", period="this week", advisers=["learning"]
        ),
    )
    # Re-select by logging in a separate test for correction.
    assert "protect" in await say(
        REVIEW,
        consult("strategy", tool="productivity", period="today"),
        response(
            "I’d protect the learning time. The coverage is too thin to judge the whole day. Try comparing tomorrow’s main outcome with the time available."
        ),
    )
    evidence = packet(post)["productivity"]
    assert (
        evidence["dates"] == [str(DAY)] * 2
        and evidence["effort_by_category"] == {LEARN: 25}
        and BOOK not in str(evidence)
    )
    question = "What equipment, if any, do you have at home?"
    assert question in await say(FIT, consult("fitness"), response(question=question))
    with fixture() as restart:
        assert "2 sets" in await say(
            EQUIP,
            consult("fitness", subject="previous"),
            response(
                "Warm up for 3 minutes. Try 2 sets of 8 dumbbell floor presses and band rows. Rest 60 seconds between sets."
            ),
            connection=restart,
        )
    assert (
        packet(post)["previous_question"] == question
        and packet(post)["question"] == EQUIP
        and packet(post)["previous_request"] == FIT
    )
    assert EQUIP in await say(
        "Remember that for next time.",
        pick("profile", subject="previous", profile="preference"),
    )
    assert "Confirmed local" in await say("Yes")
    with db.transaction(conn, CFG) as c:
        assert not c.execute(
            "SELECT shareable FROM knowledge WHERE content=%s", (EQUIP,)
        ).fetchone()["shareable"]
    assert "fun?" in await say(
        "Make Family time a commitment this week",
        pick("act", op("commitment", "Family time", "this week")),
        verified(),
    )
    assert "privately" in await say(FAMILY)
    assert "Saved privately" in await say("Yes")
    assert "sporting" in await say(
        "What have I promised?", pick("read", tool="commitments")
    )
    with db.transaction(conn, CFG) as c:
        c.execute("""INSERT INTO ai_usage(user_id,ref,model,role,completed,validated,failure,reserved_usd,diagnostic)
            SELECT aurora_uid(),'sample'||i,'synthetic','adviser',true,i=6,
            CASE WHEN i<6 THEN 'invalid_output' END,0,
            CASE WHEN i<6 THEN '{"reason":"invalid_evidence","repair":false}'::jsonb END
            FROM generate_series(1,6) i""")
    assert "95%" in await say(
        ENG,
        consult("engineering", tool="diagnostics", period="48 hours"),
        response("Your reminder is in place."),
        response(
            "Test the reference checks first. Separate original requests from repairs and trial a 95% first-pass target before changing models."
        ),
    )
    assert "operation_claim" in post.call_args.kwargs["json"]["instructions"]
    assert any(g["invalid"] == 5 for g in packet(post)["diagnostics"]["groups"])
    assert FAMILY not in str(post.call_args_list)
    assert "0.12.0" in await say("Which release is this?", pick("read", tool="version"))
    with db.transaction(conn, CFG) as c:
        assert len(promises.opened(c)) == 1
        assert not c.execute("SELECT 1 FROM engineering_jobs").fetchone()
    print(
        "## Technical appendix\n\nTime evidence uses screened manual aggregates. Engineering sees grouped usage only. Activity IDs and operations below come from committed turns.\n\nTurn | Route | Intent | Tool | Roles | Receipts or subjects | Mock requests\n---|---|---|---|---|---|---"
    )
    for line in trace:
        print(" | ".join(map(str, line)))
    print("\n<!-- end -->")
    import os

    if os.getenv("AURORA_PRINT_SYNTHETIC_FIXTURES") == "1":
        for call in post.call_args_list:
            body = call.kwargs["json"]
            if "Correct this validation failure" not in body["instructions"]:
                print("FIXTURE", body["input"])


@pytest.mark.parametrize("path", ["natural", "manual", "direct"])
async def test_recover_and_correct(conn, post, path):
    post.return_value = mock(decision(book(LEARN if path == "direct" else None)))
    msg = await turn(conn, CFG, 1, BOOK)
    if path != "direct":
        assert "25 minutes" in msg and "category" in msg
        post.return_value = pick(
            "categorise", subject="previous", pending_category=LEARN
        )
        assert "25 minutes" in await turn(
            conn,
            CFG,
            2,
            "Learning" if path == "natural" else "/interpret 1 category " + LEARN,
        )
    text = "Actually that was for enjoyment."
    post.return_value = mock(
        decision(
            observation(
                text,
                category="Rest and leisure",
                domains=[],
                topic="leisure",
                minutes=None,
                duration_quote=None,
                basis="unknown",
                completion="unknown",
            ),
            intent="correct",
            subject="previous",
            edit=["category", "domains"],
        )
    )
    assert "yes" in await turn(conn, CFG, 3, text)
    await turn(conn, CFG, 4, "yes")
    with db.transaction(conn, CFG) as c:
        (a,) = activities.history(c, DAY, CFG)
        assert (
            a.category == "Rest and leisure"
            and a.title == BOOK
            and a.minutes == 25
            and not a.domains
        )


@pytest.mark.parametrize("failure", [False, True])
async def test_compound(conn, post, failure):
    text = BOOK + (
        " What would my Development Coach recommend?"
        if failure
        else " How much learning this week?"
    )
    post.side_effect = [
        mock(
            decision(
                book(),
                operations=[],
                secondary=["consult" if failure else "statistics"],
                advisers=["learning"],
                tool=None if failure else "domain_time",
                period="this week",
            )
        ),
        httpx.ReadTimeout("private"),
    ]
    reply = await turn(conn, CFG, 1, text)
    assert "Logged" in reply and (
        "unavailable" in reply if failure else reply.count("25 minutes") == 2
    )
    if failure:
        assert packet(post)["evidence"]["learning"]["known_minutes"] == 25
    with db.transaction(conn, CFG) as c:
        activities.handle(c, text, NOW, CFG, 1)
        assert len(activities.history(c, DAY, CFG)) == 1


@pytest.mark.parametrize(
    "permission", ["professional_questions", "engineering_diagnostics"]
)
async def test_denied(conn, post, permission):
    cfg = CFG.model_copy(update={permission: False})
    post.return_value = consult("engineering", tool="diagnostics")
    assert permission.upper() in await turn(conn, cfg, 1, ENG)
    assert post.await_count == 1 and "groups" not in packet(post)


@pytest.mark.parametrize("permission", ["consult", "unclear", "persist"])
async def test_wrong_write(conn, post, permission):
    operation = op("commitment", "review the reliability", adviser="engineering") | {
        "permission": permission,
        "authority": "unrelated" if permission == "persist" else ENG,
    }
    post.side_effect = [
        pick("act", operation, advisers=["engineering"], secondary=["consult"]),
        response("Try a 5% trial."),
    ]
    assert "5%" in await turn(conn, CFG, 1, ENG)
    with db.transaction(conn, CFG) as c:
        assert not promises.opened(c)


@pytest.mark.parametrize(
    "key,text",
    [
        ("version", "Identify this build"),
        ("unplaced", "Anything missing a time?"),
        ("memory", "Tell me what you know about me"),
        ("commitments", "Any promises left?"),
        ("emailstatus", "When did correspondence last sync?"),
        ("assignments", "List engineering work"),
        ("board_review", "What did the board decide?"),
        ("pending", "Which messages need clarification?"),
    ],
)
async def test_views(conn, post, key, text):
    post.return_value = pick("read", tool=key)
    answer = await turn(conn, CFG, 1, text)
    comparison = await turn(conn, CFG, 2, tools.VIEWS[key])
    assert answer == comparison or key == "emailstatus" and "unavailable" in answer


def test_bounds():
    with pytest.raises(ValueError):
        semantic.Decision.model_validate(
            decision(intent="read", tool="/builder approve")
        )
    with pytest.raises(ValueError):
        adviser_ai.direct_contract(
            {"record_options": [], "evidence": {"fitness": {}}}
        ).model_validate(
            {"answer": "Try 2 sets.", "records": ["missing"], "question": ""}
        )


async def test_completion_undo(conn, post):
    post.side_effect = [
        mock(decision(book() | {"completion": "unknown"})),
        pick("act", op("undo_activity", subject="previous", authority="Undo that")),
        verified(),
    ]
    assert "completed?" in await turn(conn, CFG, 1, BOOK)
    assert "25 minutes" in await turn(conn, CFG, 2, "Yes")
    assert "Undid" in await turn(conn, CFG, 3, "Undo that")
    with db.transaction(conn, CFG) as c:
        assert not activities.history(c, DAY, CFG)


async def test_forget(conn, post):
    post.side_effect = [
        pick("profile", profile="preference"),
        pick(
            "act",
            op(
                "forget_preference",
                subject="previous",
                authority="Forget that preference",
            ),
        ),
        verified(),
    ]
    await turn(conn, CFG, 1, "Remember I like working out at home")
    assert "Confirmed" in await turn(conn, CFG, 2, "Yes")
    assert "Remove" in await turn(conn, CFG, 3, "Forget that preference")
    assert "Removed" in await turn(conn, CFG, 4, "Yes")
    with db.transaction(conn, CFG) as c:
        assert not c.execute("SELECT 1 FROM knowledge").fetchone()


@pytest.mark.parametrize(
    "bad,reason",
    [
        ({"answer": "You spent 45 minutes training."}, "personal_claim"),
        ({"records": ["equipment"]}, "invalid_evidence"),
        ({"answer": "Try a dose of 10 mg."}, "unsafe_programme"),
        ({"answer": "x" * 6001}, "item_too_long"),
        ({"incorrect": "value"}, "unexpected_field"),
    ],
)
async def test_repair_details(conn, post, bad, reason):
    raw = {"answer": "Try an easy set.", "question": "", "records": []} | bad
    post.side_effect = [consult("fitness"), mock(raw), response("Try 2 sets.")]
    assert "2 sets" in await turn(conn, CFG, 1, FIT)
    instruction = post.call_args.kwargs["json"]["instructions"]
    assert reason in instruction and "field" in instruction
    assert "45 minutes training" not in instruction and post.await_count == 3


async def test_long_answer(conn, post):
    from app.telegram import next_message

    text = "1. Try 2 sets of 8 and rest 60 seconds.\n" * 130
    post.side_effect = [consult("fitness"), response(text, question="Incomplete")]
    answer = await turn(conn, CFG, 1, FIT, deliver=False)
    assert answer == text.strip() and next_message(answer)[1]
    assert post.await_count == 2


def test_tool_boundaries(conn):
    from app.authorisation import now

    with db.transaction(conn, CFG) as c:
        scope = {"tool": "diagnostics", "until": now().isoformat(), "hours": 48}
        assert tools.evidence(c, CFG, scope, ["fitness"]) is None
        assert tools.evidence(c, CFG, scope, ["strategy", "engineering"]) is None
        assert (
            tools.evidence(
                c,
                CFG.model_copy(update={"engineering_diagnostics": False}),
                scope,
                ["engineering"],
            )
            is None
        )
