"""Day 12.1. Real worker and PostgreSQL, synthetic HTTP only."""

import json
from unittest.mock import AsyncMock

import httpx
import pytest
from test_eleven import op, pick, verified
from test_intelligence import DAY, NOW, turn
from test_semantic import mock
from test_twelve import CFG, ENG, consult, packet, response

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


def direct(text, statement="5 failures in 6 adviser requests.", role="engineering"):
    data = {
        "contract": "direct-v1",
        "question": statement,
        "evidence": {role: {}},
        "record_options": [],
    }
    result = adviser_ai.direct_contract(data).model_validate(
        {"answer": text, "question": "", "records": []}
    )
    return adviser_ai.validate(result.model_dump(), data)


@pytest.mark.parametrize(
    "role", ["engineering", "family", "work", "fitness", "strategy", "learning"]
)
def test_proposals(role):
    for text in (
        "Try 3 sets of 8 reps.",
        "There are 3 changes worth trying.",
        "You could try 2 sessions of twenty minutes each.",
        "You reported 5 failures in 6 adviser requests.",
        "1. Compare v0.12.1 with v0.12.0.\n2. Aim for 95% over a hundred requests.",
        "Rest for ninety seconds. Allow half an hour in total.",
        "If 5 of 10 calls fail, try a shorter response.",
    ):
        assert direct(text, role=role)


@pytest.mark.parametrize(
    "text",
    [
        "Aurora rejected 97 of 100 adviser requests yesterday.",
        "Your failure rate is 93%.",
        "Yesterday's run lasted 75 minutes.",
        "You reported 6 failures in 5 adviser requests.",
        "You reported 5 failures in 6 calls.",
        "I inspected your source code.",
        "I reviewed the logs.",
        "The commitment was saved.",
        "12 failures across 20 calls.",
        "Try again, but your validation rate is 98%.",
        "Your run was thirty minutes.",
        "You usually exercise twice a week.",
        "Aurora has saved it.",
        "I checked your records.",
    ],
)
def test_unsupported(text):
    with pytest.raises(ValueError):
        direct(text)


async def test_repair_restart(conn, post, monkeypatch):
    from types import SimpleNamespace

    from app import ai, worker

    class Interrupted(BaseException):
        pass

    request = ai.request

    async def stop(conn, cfg, key, **kwargs):
        if key.endswith(":repair"):
            raise Interrupted
        return await request(conn, cfg, key, **kwargs)

    post.side_effect = [
        consult("engineering"),
        response("Your failure rate is 93%."),
        response("Try a 95% target."),
    ]
    with monkeypatch.context() as m:
        m.setattr(ai, "request", stop)
        with pytest.raises(Interrupted):
            await turn(conn, CFG, 1, ENG)
    with fixture() as fresh:
        with db.transaction(fresh, CFG) as c:
            c.execute("UPDATE personal_logs SET retry_at=now()")
            row = c.execute(
                "SELECT result,diagnostic FROM ai_usage WHERE role='adviser'"
            ).fetchone()
            assert row["result"] is None and "93" not in str(
                row["diagnostic"].get("field")
            )
        assert await worker.process(fresh, SimpleNamespace(cfg=CFG))
        with db.transaction(fresh, CFG) as c:
            assert (
                "95%"
                in c.execute("SELECT body FROM outbox WHERE turn_ref='1'").fetchone()[
                    "body"
                ]
            )
            assert c.execute("SELECT count(*) n FROM ai_usage").fetchone()["n"] == 3
        why = await turn(fresh, CFG, 2, "/why", deliver=False)
        assert "Initial adviser" in why and "Automatic repair" in why
    prompt = post.call_args.kwargs["json"]["instructions"]
    assert "personal_claim" in prompt and "wire_field" in prompt and "93%" not in prompt
    assert post.await_count == 3


async def test_metrics(conn, post):
    from app import authorisation

    with db.transaction(conn, CFG) as c:
        c.execute("""INSERT INTO ai_usage(user_id,ref,model,role,completed,provider_completed,validated,failure,reserved_usd,estimated_usd,diagnostic)
            SELECT aurora_uid(),'fixture'||i,'m'||i,'adviser',i<=41,i<=45,i<=41,
            CASE WHEN i>45 THEN 'timeout' WHEN i>41 THEN 'invalid_output' END,0,CASE WHEN i<46 THEN 0.01 END,
            CASE WHEN i<>1 THEN jsonb_build_object('repair',i in (2,3,43,46),'reason',CASE WHEN i BETWEEN 42 AND 45 THEN 'invalid_evidence' ELSE 'private-text' END) END
            FROM generate_series(1,46) i""")
        info = tools.diagnostic_summary(c, authorisation.now(), 48)
        assert info["truncated"] and "private-text" not in str(info)
        assert (
            info["initial"] == 41
            and info["unknown_attempt"] == 1
            and info["repairs"] == 4
        )
        assert (
            info["repair_valid_percent"] == 50
            and info["roles"]["adviser"]["validated_percent_of_completed"] == 91.1
        )
        assert (
            info["totals"]["unknown_cost"] == 1 and float(info["estimated_usd"]) == 0.45
        )
    post.side_effect = [
        consult("engineering", tool="diagnostics", period="48 hours"),
        response("Aurora rejected 97 of 100 requests."),
        response("Try a 95% target."),
    ]
    answer = await turn(
        conn, CFG, 1, "Ask Engineering to review AI failures for the past 48 hours."
    )
    assert (
        "95%" in answer
        and "97" not in answer
        and "adviser 41/45" in answer
        and "2 validated · 2 failed" in answer
    )
    assert packet(post)["diagnostics"]["totals"]["invalid"] == 4


@pytest.mark.parametrize(
    "note",
    [
        "Both children would enjoy doing something outdoors and sporty.",
        "They would enjoy baking cakes together.",
        "Something quiet at home because the weather is poor.",
        "I'd like to take them to a museum.",
    ],
)
async def test_local_family(conn, post, note):
    post.side_effect = [
        pick("act", op("commitment", "Family time", "this week")),
        verified(),
    ]
    assert "fun?" in await turn(conn, CFG, 1, "Make Family time a commitment this week")
    answer = await turn(conn, CFG, 2, note)
    assert "privately" in answer and "outdoor" not in answer.lower()
    with db.transaction(conn, CFG) as c:
        assert not memory.pref(c, "family_note:1")
    with fixture() as restart:
        assert "Saved privately" in await turn(restart, CFG, 3, "yes please")
        assert note in await turn(restart, CFG, 4, "/commitments")
        await turn(restart, CFG, 5, "change the note")
        await turn(restart, CFG, 6, "Painting instead.")
        await turn(restart, CFG, 7, "yes")
        changed = await turn(restart, CFG, 8, "/commitments")
        assert note not in changed and "Painting instead." in changed
        await turn(restart, CFG, 9, "remove the note")
        assert "Painting" not in await turn(restart, CFG, 10, "/commitments")
        with db.transaction(restart, CFG) as c:
            assert len(promises.opened(c)) == 1 and not memory.pref(c, "family_note:1")
    assert post.await_count == 2 and note not in str(post.call_args_list)


@pytest.mark.parametrize("choice", ["cancel", "stale", "decline"])
async def test_no_family_note(conn, post, choice):
    await turn(conn, CFG, 1, "/familycommit next week")
    answer = await turn(
        conn,
        CFG,
        2,
        "I don't want to share any further details."
        if choice == "decline"
        else "Baking.",
    )
    if choice == "stale":
        with db.transaction(conn, CFG) as c:
            c.execute("UPDATE commitments SET waiting=true")
        assert "changed" in await turn(conn, CFG, 3, "yes")
    elif choice == "cancel":
        await turn(conn, CFG, 3, "cancel")
    else:
        assert "No new note" in answer
    with db.transaction(conn, CFG) as c:
        assert not memory.pref(c, "family_note:1") and len(promises.opened(c)) == 1
    assert not post.await_count


async def test_continuity(conn, post):
    from test_twelve import EQUIP

    text = "Ask my Fitness Coach for a programme to improve my upper body strength."
    question = "What equipment do you have available?"
    post.side_effect = [
        consult("fitness"),
        response(question=question),
        consult("fitness", subject="previous"),
        response("Try 3 sets of 8 dumbbell presses and band rows."),
        consult("fitness", subject="previous"),
        response("Try 2 sets of 8 dumbbell presses and band rows."),
        pick("profile", subject="previous", profile="preference"),
    ]
    assert question in await turn(conn, CFG, 1, text)
    assert "3 sets" in await turn(conn, CFG, 2, EQUIP)
    with fixture() as fresh:
        assert "2 sets" in await turn(
            fresh, CFG, 3, "Make that a little shorter so I can fit it around running."
        )
        evidence = packet(post)
        assert (
            evidence["previous_request"] == EQUIP
            and evidence["original_request"] == text
        )
        assert (
            evidence["original_question"] == question
            and "3 sets" in evidence["previous_recommendation"]
        )
        assert EQUIP in await turn(
            fresh, CFG, 4, "Remember that equipment for next time."
        )
        await turn(fresh, CFG, 5, "yes")
        with db.transaction(fresh, CFG) as c:
            (fact,) = memory.facts(c, DAY, ["preference"])
            assert fact["content"] == EQUIP and not fact["shareable"]
            assert not promises.opened(c) and not activities.history(c, DAY, CFG)


def exercise(start, minutes, *, aid=1, domains=("fitness",), title="Walk", **kwargs):
    from datetime import timedelta

    from app import review
    from app.parsing import Activity

    first = review.bounds(DAY, CFG.zone) + timedelta(minutes=start)
    return Activity(
        id=aid,
        title=title,
        day=DAY,
        domains=list(domains),
        start_at=first,
        end_at=first + timedelta(minutes=minutes),
        minutes=minutes,
        **kwargs,
    )


@pytest.mark.parametrize(
    "offset,relation,total,overlap",
    [(0, "overlap", 40, 40), (25, "overlap", 65, 15), (40, "after", 80, 0)],
)
def test_domain_clock(offset, relation, total, overlap):
    from app import review

    walk = exercise(0, 40)
    call = exercise(
        offset,
        40,
        aid=2,
        domains=["work"],
        title="Phone call",
        related_id=1,
        relation=relation,
    )
    rows = [walk, call]
    assert review.account(rows, DAY, DAY, CFG.zone)["firm"] == total
    result = review.participation([*rows, call], DAY, DAY, CFG.zone)
    assert all(
        r["other_overlap"] == overlap and r["effort"] == 40 for r in result.values()
    )
    call.domains = ["fitness"]
    shared = review.participation(rows, DAY, DAY, CFG.zone)["fitness"]
    assert shared["firm"] == total and shared["internal_overlap"] == overlap


def test_estimates_cross_day():
    from datetime import timedelta

    from app import review

    tomorrow = DAY + timedelta(days=1)
    ride = exercise(1420, 40, title="Family cycle", domains=["fitness", "family"])
    follow = exercise(
        1435, 25, aid=2, confidence="estimated", timing_precision="estimated"
    )
    for day in (DAY, tomorrow):
        d = review.participation([ride, follow], day, day, CFG.zone)
        assert d["fitness"]["firm"] == d["family"]["shared_effort"] == 20
        assert d["fitness"]["incremental"] == 0
    follow.end_at += timedelta(minutes=10)
    follow.minutes += 10
    metrics = review.participation([ride, follow], DAY, tomorrow, CFG.zone)
    assert (
        metrics["fitness"]["incremental"] == 10
        and metrics["fitness"]["estimated_subset"] == 35
    )
    assert review.account([ride, follow], DAY, tomorrow, CFG.zone)["firm"] == 40


def test_revise_parent():
    from app import review
    from app.parsing import Activity

    a = exercise(0, 40)
    b = Activity(
        id=2,
        day=DAY,
        title="Listen",
        minutes=25,
        domains=["learning"],
        related_id=1,
        relation="inside",
        confidence="estimated",
    )

    def check():
        return review.participation([a, b], DAY, DAY, CFG.zone)["learning"]

    assert (
        check()["linked_effort"]
        == check()["unplaced"]
        == check()["estimated_subset"]
        == 25
    )
    a = exercise(0, 10)
    assert check()["unverified_links"] == 1 and check()["effort"] == 25
    a.cancelled = True
    assert check()["unverified_links"] == 1 and not check()["linked_effort"]
    b.minutes = None
    assert check()["unknown_entries"] == 1
    b.cancelled = True
    assert not review.participation([a, b], DAY, DAY, CFG.zone)


RUN = "I've just finished a 40-minute run."
LISTEN = "I also listened to 25 minutes of my audiobook whilst running."
BOTH = f"{RUN} {LISTEN} Log both, tell me how I'm progressing against my fitness goal and ask the Fitness Coach whether I should do strength training tomorrow."


def log_both():
    from test_semantic import decision, observation

    return mock(
        decision(
            observation(
                RUN,
                topic="exercise",
                sport="run",
                domains=["fitness"],
                category="Health and energy",
                placement="just_finished",
                minutes=40,
                duration_quote="40-minute",
            ),
            observation(
                LISTEN,
                topic="learning",
                domains=["learning"],
                category="Learning and creativity",
                relation="inside",
                minutes=25,
                duration_quote="25 minutes",
            ),
            advisers=["fitness"],
            secondary=["progress", "consult"],
        )
    )


@pytest.mark.parametrize("failure", [False, True])
async def test_combined(conn, post, failure):
    from datetime import timedelta

    with db.transaction(conn, CFG) as c:
        memory.store(c, "goal", "Build fitness", DAY)
        c.execute("UPDATE knowledge SET adviser='fitness',confidence='confirmed'")
    post.side_effect = [
        log_both(),
        httpx.ReadTimeout("canary")
        if failure
        else response("Try a short session if rested."),
        pick(
            "statistics", tool="domain_time", advisers=["learning"], period="this week"
        ),
    ]
    reply = await turn(conn, CFG, 1, BOTH)
    assert "40 minutes" in reply and "25 minutes" in reply and "Build fitness" in reply
    assert ("unavailable" if failure else "short session") in reply
    data = packet(post)
    assert data["roles"] == ["fitness"] and set(data["participation_minutes"]) == {
        "fitness"
    }
    assert "Build fitness" not in str(data)
    with fixture() as fresh:
        with db.transaction(fresh, CFG) as c:
            activities.handle(c, BOTH, NOW, CFG, 1)
            assert c.execute("SELECT count(*) n FROM activities").fetchone()["n"] == 2
            assert not promises.opened(c)
            a = tools.time_evidence(c, CFG, DAY - timedelta(days=1), DAY, True)
            d = a["domain_participation"]
            assert a["confirmed_clock"] == 40 and a["recorded_effort"] == 40
            assert d["learning"]["effort"] == 25 and d["fitness"]["effort"] == 40
        answer = await turn(fresh, CFG, 2, "How much learning have I done this week?")
        assert "25 minutes" in answer and "overlap" in answer
        with db.transaction(fresh, CFG) as c:
            c.execute("UPDATE activities SET ai_excluded=true WHERE relation='inside'")
            assert (
                "learning"
                not in tools.time_evidence(c, CFG, DAY - timedelta(days=1), DAY, True)[
                    "domain_participation"
                ]
            )


async def test_demo(conn, post):
    post.side_effect = [
        propose(ENG.split(".")[0], "review the reliability"),
        verdict("consult"),
        response("Your failure rate is 93%."),
        response(
            "Test the validator against a small synthetic sample. Try a 95% first-pass target."
        ),
        log_both(),
        response("Try 2 sets of 8 wall press-ups tomorrow if rested."),
        pick(
            "statistics",
            tool="domain_time",
            advisers=["learning"],
            period="rolling seven days",
        ),
    ]
    with db.transaction(conn, CFG) as c:
        memory.store(c, "goal", "Build fitness", DAY)
        c.execute("UPDATE knowledge SET adviser='fitness',confidence='confirmed'")
    for i, text in enumerate(
        (ENG, BOTH, "How much learning in the last seven days?"), 1
    ):
        answer = await turn(conn, CFG, i, text)
        print(f"\nStephen · {text}\nAurora · {answer}")
        assert "93%" not in answer
        with db.transaction(conn, CFG) as c:
            rows = c.execute(
                "SELECT minutes,relation FROM activities ORDER BY id"
            ).fetchall()
            print("PostgreSQL ·", rows, "· open commitments", len(promises.opened(c)))
            assert not promises.opened(c)
            if i > 1:
                assert [r["minutes"] for r in rows] == [40, 25] and rows[1][
                    "relation"
                ] == "inside"
            else:
                assert not rows and "95%" in answer
    import os

    if os.getenv("AURORA_PRINT_SYNTHETIC_FIXTURES") == "1":
        for call in post.call_args_list:
            body = call.kwargs["json"]
            if "Correct this validation failure" not in body["instructions"]:
                print("FIXTURE", body["input"])


async def test_family_consult(conn, post):
    text = "Can my Family Adviser suggest activities for the children?"
    post.side_effect = [consult("family"), response("Try a picnic or a board game.")]
    assert "picnic" in await turn(conn, CFG, 1, text)
    assert "children" not in str(post.call_args_list) and packet(post)["roles"] == [
        "family"
    ]
    with db.transaction(conn, CFG) as c:
        assert not promises.opened(c) and not memory.recent(c, NOW).get("operations")


async def test_competing_question(conn, post):
    post.side_effect = [
        propose(ENG, "review the reliability"),
        verdict("confirm"),
        response("Test a synthetic sample.", "Would you like a larger sample?"),
    ]
    msg = await turn(conn, CFG, 1, ENG)
    assert "larger sample" in msg and "save" not in msg
    with db.transaction(conn, CFG) as c:
        assert not memory.recent(c, NOW).get("write_offer") and not promises.opened(c)


async def test_approval_after_revoke(conn, post):
    post.side_effect = [
        propose(ENG, "review the reliability"),
        verdict("confirm"),
        response("Consider a trial."),
    ]
    await turn(conn, CFG, 1, ENG, deliver=False)
    with db.transaction(conn, CFG) as c:
        # A partially delivered multi-part response is not an approval prompt.
        c.execute("UPDATE conversation_turns SET sent_ids=ARRAY[100]::bigint[]")
        assert "expired" in activities.handle(c, "Yes", NOW, CFG, 2)
        assert not promises.opened(c)


async def test_diagnostic_revoke(conn, post):
    from types import SimpleNamespace

    from app import worker

    post.side_effect = [
        consult("engineering", tool="diagnostics", period="48 hours"),
        response("97% valid."),
        response("Test repairs separately."),
    ]
    assert "Test repairs" in await turn(conn, CFG, 1, ENG, deliver=False)
    bot = SimpleNamespace(
        cfg=CFG.model_copy(update={"engineering_diagnostics": False}), call=AsyncMock()
    )
    assert await worker.deliver(conn, bot)
    assert not bot.call.await_count and post.await_count == 3


async def test_attribution_worker(conn, post):
    text = "I saw 5 failures in 6 adviser requests. What would Engineering change?"
    post.side_effect = [
        consult("engineering"),
        response("You reported 5 failures in 6 adviser requests. Try a larger sample."),
    ]
    assert "You reported" in await turn(conn, CFG, 1, text)
    assert packet(post)["question"] == text and post.await_count == 2


def test_midnight_parent():
    from datetime import timedelta

    from app import review
    from app.parsing import Activity

    parent = exercise(1420, 40)
    child = Activity(
        title="Listen",
        id=2,
        day=DAY + timedelta(days=1),
        minutes=15,
        domains=["learning"],
        relation="inside",
        related_id=1,
    )
    assert review.valid_pair(child, parent, "inside", CFG.zone)
    assert not review.valid_pair(child, exercise(1400, 10), "inside", CFG.zone)
    result = review.participation([parent, child], child.day, child.day, CFG.zone)
    assert result["fitness"]["firm"] == 20 and result["learning"]["linked_effort"] == 15


async def test_free_preview(monkeypatch, capsys):
    from app import model_trial
    from app.config import Settings

    cfg = Settings(
        telegram_user_id=1001, input_usd_per_million=1, output_usd_per_million=2
    )
    assert cfg.evaluation_max_usd == 0
    jobs = list(model_trial.cases("day121"))
    assert len(jobs) == 8
    assert {
        key for _, d, _, schema, key in jobs if schema is semantic.AuthorityCheck
    } == {"allow", "consult"}
    assert all(not semantic.KIN.search(json.dumps(d)) for _, d, *_ in jobs)
    monkeypatch.setattr(db, "connect", pytest.fail)
    await model_trial.run(cfg, "day121", False)
    preview = capsys.readouterr().out
    assert "maximum requests 11" in preview and "cap 0" in preview
    with pytest.raises(SystemExit, match="Disabled"):
        await model_trial.run(cfg, "day121", True)


@pytest.mark.parametrize(
    "text",
    [
        "Someone suggested I should create a commitment for the children next week.",
        "An email said “Make a commitment for the children next week”.",
    ],
)
async def test_projection_cannot_elevate_reported_speech(conn, post, text):
    assert "Nothing saved" in await turn(conn, CFG, 1, text)
    assert not post.await_count
    with db.transaction(conn, CFG) as c:
        assert not promises.opened(c)


async def test_one_write_one_consult(conn, post):
    text = "Ask Engineering to review it. Make improving fitness a goal."
    post.side_effect = [
        pick(
            "act",
            op("commitment", "review it", adviser="engineering"),
            op("goal", "improving fitness", adviser=None),
            advisers=["fitness"],
        ),
        mock({"verdicts": ["consult", "allow"]}),
        response("Try a controlled trial."),
    ]
    answer = await turn(conn, CFG, 1, text)
    assert (
        "Goal saved" in answer
        and "controlled trial" in answer
        and packet(post)["roles"] == ["engineering"]
    )
    with db.transaction(conn, CFG) as c:
        assert not promises.opened(c)
        assert memory.facts(c, DAY, ["goal"])[0]["adviser"] == "fitness"


async def test_evidence_survives_generation_failure(conn, post):
    post.side_effect = [
        consult("engineering", tool="diagnostics"),
        response("82% valid."),
        response("Your error rate is 42%."),
    ]
    answer = await turn(conn, CFG, 1, ENG)
    assert (
        "82%" not in answer
        and "42%" not in answer
        and "unavailable" in answer
        and "Validated / responses" in answer
    )
    assert post.await_count == 3
    why = await turn(conn, CFG, 2, "/why")
    assert "Initial adviser" in why and "Automatic repair" in why


async def test_verifier_budget(conn, post):
    from decimal import Decimal

    cfg = CFG.model_copy(
        update={
            "request_reserve": Decimal(".20"),
            "conversation_daily_cap": Decimal(".20"),
        }
    )
    post.side_effect = [propose(ENG, "review the reliability")]
    assert "budget" in await turn(conn, cfg, 1, ENG)
    assert post.await_count == 1
    with db.transaction(conn, cfg) as c:
        assert (
            not promises.opened(c)
            and memory.recent(c, NOW)["authority_failure"] == "budget"
        )
