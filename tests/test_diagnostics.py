"""Offline, real usage ledger and mock HTTP only."""

from unittest.mock import AsyncMock

import httpx
import pytest
from test_eleven import CFG, QUESTION, SHORT, advice, opinion
from test_intelligence import turn
from test_semantic import TEXT, decision, mock, observation

from app import adviser_ai, ai, db, intelligence, reasoning
from app import diagnostics as diag


@pytest.fixture
def post(monkeypatch):
    fake = AsyncMock()
    monkeypatch.setattr(httpx.AsyncClient, "post", fake)
    return fake


PRIVATE = "DO_NOT_COPY_923"


def envelope(**changes):
    data = mock(opinion(SHORT)).json()
    data["usage"].update(
        output_tokens_details={"reasoning_tokens": 21},
        input_tokens_details={"cached_tokens": 17},
    )
    return httpx.Response(
        200,
        json=data | changes,
        request=httpx.Request("POST", "https://example.invalid"),
    )


@pytest.mark.parametrize(
    "reply,reason",
    [
        (
            envelope(
                status="incomplete", incomplete_details={"reason": "max_output_tokens"}
            ),
            "max_output_tokens",
        ),
        (
            envelope(output=[{"content": [{"type": "refusal", "refusal": PRIVATE}]}]),
            "refusal",
        ),
        (envelope(output=[]), "missing_content"),
        (envelope(output=[{"content": []}]), "missing_text"),
        (
            envelope(output=[{"content": [{"type": "output_text", "text": PRIVATE}]}]),
            "invalid_json",
        ),
        (mock({}), "missing_field"),
        (mock(opinion(SHORT) | {PRIVATE: PRIVATE}), "unexpected_field"),
        (mock(opinion(SHORT) | {"approach": PRIVATE}), "invalid_choice"),
        (mock(opinion(SHORT) | {"order": PRIVATE}), "incorrect_type"),
        (mock(opinion(SHORT) | {"order": ["family"]}), "invalid_order"),
        (mock(opinion(SHORT) | {"approach": "protect"}), "unsupported_approach"),
        (mock(opinion("Your reminder is in place.")), "operation_claim"),
        (mock(opinion("There are 5 runs in your history.")), "personal_claim"),
        (mock(opinion("https://example.invalid")), "privacy"),
        (mock(opinion("x" * 3201)), "response_too_long"),
        (mock(opinion("x" * 1601)), "item_too_long"),
        (mock(opinion(SHORT) | {"question": "how"}), "invalid_question"),
        (httpx.ReadTimeout(PRIVATE), "timeout"),
        (
            httpx.Response(
                503,
                request=httpx.Request("POST", "https://example.invalid"),
                text=PRIVATE,
            ),
            "http_failure",
        ),
        (envelope(), None),
    ],
)
async def test_provider(conn, post, reply, reason, caplog):
    post.side_effect = [reply]

    async def request():
        return await ai.request(
            conn,
            CFG,
            "adviser:synthetic",
            text=PRIVATE,
            coach=PRIVATE,
            contract=adviser_ai.Opinion,
            validate=lambda out: adviser_ai.validate(
                out,
                {
                    "contract": "perspectives-v3",
                    "evidence": {"fitness": {"allowed": []}},
                },
            ),
        )

    if reason:
        with pytest.raises((httpx.HTTPError, ValueError)):
            await request()
    else:
        assert await request() == await request()
    assert post.await_count == 1
    with db.transaction(conn, CFG) as c:
        r = c.execute("SELECT * FROM ai_usage").fetchone()
        d = r["diagnostic"]
        assert d.get("reason") == reason
        assert r["validated"] == (reason is None)
        assert (r["result"] is None) == bool(reason)
        if reason == "max_output_tokens":
            assert r["provider_completed"] and d["status"] == "incomplete"
            assert d["reasoning_tokens"] == 21 and r["cached_tokens"] == 17
        assert PRIVATE not in str(d) + diag.report(c, reference=d["id"]) + caplog.text


@pytest.mark.parametrize("success", [False, True])
async def test_repair(conn, post, success):
    rejected = mock(opinion("x" * 1847))
    post.side_effect = [
        advice(),
        rejected,
        mock(opinion(SHORT)) if success else rejected,
    ]
    answer = await turn(conn, CFG, 1, QUESTION)
    assert (SHORT in answer) == success
    why = await turn(conn, CFG, 2, "/why")
    with db.transaction(conn, CFG) as c:
        rows = c.execute(
            "SELECT diagnostic FROM ai_usage WHERE role='adviser' ORDER BY created_at"
        ).fetchall()
        first, second = [r["diagnostic"] for r in rows]
        assert first["group"] == second["group"] and second["repair"]
        assert first["id"] in why and second["id"] in why
        assert "1,847" in why and "1,600" in why
        assert ("same reason" in why) != success
        report = diag.report(c, reference=first["id"])
        assert "Combined output_tokens · 80" in report and "xxxx" not in report + why
        print("\nSynthetic · mocked provider\n", why, "\n", report)
    assert post.await_count == 3


@pytest.mark.parametrize(
    "changes,code",
    [
        ({"category": None}, "missing_category"),
        ({"completion": "unknown"}, "unknown_completion"),
        ({"minutes": 30}, "duration_mismatch"),
        (
            {"duration_quote": None, "basis": "unknown", "minutes": None},
            "duration_coverage",
        ),
        ({}, None),
    ],
)
async def test_semantic(conn, post, changes, code):
    post.return_value = mock(decision(observation(**changes)))
    await turn(conn, CFG, 1, TEXT)
    with db.transaction(conn, CFG) as c:
        d = c.execute(
            "SELECT diagnostic FROM ai_usage WHERE role='semantic'"
        ).fetchone()["diagnostic"]
        assert d.get("reason") == code
        if code:
            assert d["id"] in intelligence.explain(c)


@pytest.mark.parametrize(
    "refs,code",
    [
        ([], "missing_reference"),
        (["other"], "invalid_evidence"),
        (["fitness"] * 2, "duplicate_reference"),
    ],
)
def test_refs(refs, code):
    out = opinion(SHORT)
    out["reasoning"][0].update(kind="assessment", references=refs)
    with pytest.raises(ValueError, match=code):
        adviser_ai.validate(out, {"evidence": {"fitness": {"allowed": []}}})


async def test_review(conn, post):
    post.return_value = mock(
        {
            "reply": "Try a pause.",
            "references": ["unknown"],
            "category": "",
            "interpretation": "advice",
        }
    )
    with pytest.raises(ValueError):
        await ai.request(
            conn,
            CFG,
            "review:test",
            text="synthetic",
            coach="review",
            contract=reasoning.Answer,
            validate=lambda raw: reasoning.guard(raw, {"evidence": {}}, CFG),
        )
    with db.transaction(conn, CFG) as c:
        assert "invalid_references" in diag.report(c)


async def test_budget_legacy_and_off(conn, post):
    with pytest.raises(ai.Deferred, match="budget"):
        await ai.request(
            conn,
            CFG.model_copy(update={"daily_budget": 0}),
            "chat:1",
            text="hi",
            coach="hi",
        )
    post.assert_not_called()
    post.return_value = mock({})
    with pytest.raises(ValueError):
        await ai.request(
            conn,
            CFG.model_copy(update={"ai_diagnostics_enabled": False}),
            "adviser:1",
            text="test",
            coach="test",
            contract=adviser_ai.Opinion,
        )
    with db.transaction(conn, CFG) as c:
        assert (
            c.execute("SELECT diagnostic FROM ai_usage").fetchone()["diagnostic"]
            is None
        )
        assert "invalid_output · unavailable" in diag.report(c)


@pytest.fixture
def private_runtime(monkeypatch, tmp_path):
    from app import diagnostic_capture as cap

    tmp_path.chmod(0o700)
    monkeypatch.setattr(cap, "ROOT", tmp_path)
    monkeypatch.setattr("builtins.input", lambda _: "CAPTURE")
    monkeypatch.setattr(cap.sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(cap.sys.stdout, "isatty", lambda: True)
    return cap


async def test_private_probe(conn, post, private_runtime, caplog):
    cap = private_runtime
    assert "Enabled" in cap.command("start")
    rejected = opinion("A sample routine. " * 100)
    post.side_effect = [advice(), mock(rejected), mock(opinion(SHORT))]
    body = await turn(conn, CFG, 1, cap.PROBES["fitness"])
    assert SHORT in body
    with db.transaction(conn, CFG) as c:
        row = c.execute(
            "SELECT * FROM ai_usage WHERE role='adviser' AND failure IS NOT NULL"
        ).fetchone()
        ref = row["diagnostic"]["id"]
        assert "sample routine" not in str(row) + body + caplog.text + diag.report(
            c, reference=ref
        )
    assert "sample routine" in cap.command("show", ref)
    assert (cap.ROOT / ref).stat().st_mode & 0o777 == 0o600
    assert len(list(cap.ROOT.glob("D*"))) == 1
    cap.command("stop")
    assert not list(cap.ROOT.iterdir())


def test_capture_limits(private_runtime, monkeypatch):
    cap = private_runtime
    key = "D000000000000"
    packet = {
        "roles": ["fitness"],
        "question": cap.PROBES["fitness"],
        "evidence": {"fitness": {"allowed": [], "context": "general knowledge only"}},
    }
    cap.save(key, packet, opinion(SHORT))
    assert not list(cap.ROOT.iterdir())
    cap.command("start")
    for value in [
        "email",
        "my children",
        "password",
        "my employer",
        "medical",
        "sk-test",
        "a " * 5000,
        packet["question"],
    ]:
        cap.save(key, packet, opinion(value))
    for change in [
        {"previous_recommendation": PRIVATE},
        {"roles": ["family"]},
        {"preferences": {"fitness": [PRIVATE]}},
        {"question": PRIVATE},
        {"evidence": {"fitness": {"days": 1}}},
    ]:
        cap.save(key, packet | change, opinion(SHORT))
    assert not (cap.ROOT / key).exists()
    for n in range(12):
        cap.save(f"D{n:012X}", packet, opinion(SHORT))
    assert len(list(cap.ROOT.glob("D*"))) == 8
    monkeypatch.setattr(cap.sys.stdout, "isatty", lambda: False)
    assert "interactive" in cap.command("show", key)
    (cap.ROOT / "until").write_text("1")
    cap.cleanup()
    assert not list(cap.ROOT.iterdir())
    assert "Not enabled" in cap.command("start")
    cap.ROOT.chmod(0o755)
    with pytest.raises(PermissionError):
        cap.command("status")


async def test_private_before_send(conn, post):
    await turn(conn, CFG, 1, "Private arrangements with my children")
    with db.transaction(conn, CFG) as c:
        assert "remained restricted" in intelligence.explain(c)
    post.assert_not_called()


async def test_plan_repair(conn, post, monkeypatch):
    from test_eleven import pick
    from test_intelligence import NOW
    from test_patch111 import CFG as config
    from test_patch111 import plan

    from app import authorisation

    monkeypatch.setattr(authorisation, "now", lambda: NOW)
    bad = plan()
    bad["priorities"][0].update(window="unknown", minutes=20)
    post.side_effect = [pick("plan", period="tomorrow"), mock(bad), mock(bad)]
    await turn(conn, config, 1, "Plan tomorrow")
    with db.transaction(conn, config) as c:
        first, last = c.execute(
            "SELECT diagnostic FROM ai_usage WHERE role='planning' ORDER BY created_at"
        ).fetchall()
        assert first["diagnostic"]["reason"] == "unavailable_window"
        assert last["diagnostic"]["group"] == first["diagnostic"]["group"]
        assert "same reason" in intelligence.explain(c)
    assert post.await_count == 3
