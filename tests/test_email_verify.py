from contextlib import asynccontextmanager
from datetime import timedelta
from types import SimpleNamespace

import pytest

from app import db, email_verify, mailopoly
from app.passive_demo import NOW, PERSONAL, message, settings

a = PERSONAL[0]


@pytest.mark.parametrize("key", ["", "Bearer x", "bearer x", "abc\n", " abc", "a b"])
def test_header(key):
    assert mailopoly.header(settings()) == {"Authorization": "Bearer offline-fixture"}
    with pytest.raises(ValueError):
        mailopoly.header(settings(mailopoly_api_key=key))


def mock_index(monkeypatch, cfg, change=None, bad=False):
    pytest.importorskip("mcp")
    calls = []

    async def tool(name, args):
        calls.append(name)
        if name == mailopoly.ACCOUNTS:
            data = {"accounts": [{"kind": "mailbox", "status": "active", "email": a}]}
        else:
            offset = args["offset"]
            assert args["account"] == a and args["limit"] == 1 and offset in (0, 1)
            row = message(
                a,
                offset,
                "Private subject",
                date=(NOW + timedelta(minutes=offset)).isoformat(),
                **{"hidden-identifier": "private-token"},
            )
            if change:
                change(row)
            data = {
                "offset": offset,
                "total_count": 2,
                "indexed_history_start": "2024-01-01",
                "results": [row],
            }
        return SimpleNamespace(isError=False, structuredContent=data)

    @asynccontextmanager
    async def connect(_):
        api = mailopoly.Mailopoly(cfg, SimpleNamespace(call_tool=tool))
        for name in mailopoly.ALLOWED:
            props = (
                {key: {} for key in mailopoly.FIELDS}
                if name == mailopoly.SEARCH and not bad
                else {}
            )
            api.tools[name] = SimpleNamespace(
                name=name,
                annotations=None,
                inputSchema={"type": "object", "properties": props},
            )
        yield api

    monkeypatch.setattr(mailopoly, "connect", connect)
    return calls


def answers(*strings):
    it = iter(strings)
    return lambda _: next(it)


@pytest.mark.parametrize(
    "stage,confirm,n",
    [
        ("local", False, 0),
        ("discover", False, 1),
        ("search", False, 1),
        ("search", True, 4),
    ],
)
async def test_verify(conn, monkeypatch, capsys, stage, confirm, n):
    cfg = settings(mailopoly_allowed_accounts=a, mailopoly_search_verified=False)
    calls = mock_index(monkeypatch, cfg)
    report = await email_verify.verify(
        cfg,
        stage,
        NOW,
        answers(
            "READ ONLY",
            "SEARCH SYNTHETIC" if confirm else "cancel",
            "MATCH",
            "UNCHANGED",
        ),
    )
    assert (
        len(calls) == n
        and not cfg.mailopoly_search_verified
        and not cfg.mailopoly_scheduled
    )
    assert report["Scheduled sync"] == ("WARN" if confirm else "NOT VERIFIED")
    assert report["Unread preservation"] == (
        "PASS (operator)" if confirm else "NOT VERIFIED"
    )
    with db.transaction(conn, cfg) as c:
        for table in ("email_sources", "email_progress", "follow_ups"):
            assert not c.execute("SELECT 1 FROM " + table).fetchall()
    out = capsys.readouterr().out
    for v in (
        a,
        "hidden-identifier",
        "Private subject",
        "private-token",
        "offline-fixture",
    ):
        assert v not in out


@pytest.mark.parametrize(
    "change",
    [
        lambda r: r.pop("account"),
        lambda r: r.update(account=PERSONAL[1]),
        lambda r: r.update(source="app"),
        lambda r: r.update(date="2026-06-12"),
    ],
)
async def test_probe_rejects(monkeypatch, change):
    cfg = settings(mailopoly_allowed_accounts=a, mailopoly_search_verified=False)
    calls = mock_index(monkeypatch, cfg, change)
    report = await email_verify.verify(
        cfg, "search", NOW, answers("READ ONLY", "SEARCH SYNTHETIC")
    )
    assert len(calls) == 2 and report["Message schema"] == "FAIL"


async def test_unsupported(monkeypatch):
    cfg = settings(mailopoly_allowed_accounts=a, mailopoly_search_verified=False)
    calls = mock_index(monkeypatch, cfg, bad=True)
    report = await email_verify.verify(cfg, "search", NOW, answers("READ ONLY"))
    assert calls == [mailopoly.ACCOUNTS] and report["Account filtering"] == "FAIL"


def observed(row):
    row.clear()
    row.update(
        account=a,
        answered=False,
        email_id="id-private",
        folder="private-folder",
        read=False,
        sender_email="contact@example.invalid",
        sender_name="Private sender",
        subject="Private subject",
        to="private-recipient",
        synthetic_001=1,
        synthetic_002=2,
        synthetic_003=3,
        synthetic_004=4,
    )


@pytest.mark.parametrize("stage", ["schema", "schema-local", "search"])
async def test_live_shape(conn, stage, monkeypatch, capsys):
    cfg = settings(mailopoly_allowed_accounts=a, mailopoly_search_verified=False)
    calls = mock_index(monkeypatch, cfg, observed)
    confirm = ["READ ONLY"]
    if stage == "schema-local":
        confirm.append("LOCAL NAMES")
    report = await email_verify.verify(
        cfg, stage, NOW, answers(*confirm, "SEARCH SYNTHETIC")
    )
    assert calls == [mailopoly.ACCOUNTS, mailopoly.SEARCH]
    for name in (
        "Authentication",
        "Mailbox discovery",
        "Selected account match",
        "Search request",
        "Message identifier",
        "Account filtering",
        "Unread indicator present",
    ):
        assert report[name] == "PASS"
    for name in ("Timestamp mapping", "Email channel identity", "Message schema"):
        assert report[name] == "FAIL"
    assert report["Pagination"] == report["Scheduled sync"] == "BLOCKED"
    output = capsys.readouterr().out
    if stage != "search":
        assert "Missing required row fields · date, source" in output
        assert "root.results[].to str" in output
    assert not any(
        item in output
        for item in (
            "private",
            "Private",
            "example.invalid",
            "synthetic_00",
            "offline-fixture",
        )
    )
    with db.transaction(conn, cfg) as c:
        for table in ("email_sources", "follow_ups", "email_progress"):
            assert not c.execute("SELECT 1 FROM " + table).fetchone()


@pytest.mark.parametrize(
    "options",
    [
        {"mailopoly_scheduled": True},
        {"mailopoly_search_verified": True},
        {"mailopoly_allowed_accounts": ""},
        {"mailopoly_allowed_accounts": ",".join(PERSONAL)},
    ],
)
async def test_schema_gate(monkeypatch, options):
    cfg = settings(
        **(
            {"mailopoly_allowed_accounts": a, "mailopoly_search_verified": False}
            | options
        )
    )
    calls = mock_index(monkeypatch, cfg)
    await email_verify.verify(cfg, "schema", NOW, answers())
    assert not calls


@pytest.mark.parametrize(
    "stage,consent", [("schema", "no"), ("schema-local", "SEARCH SYNTHETIC")]
)
async def test_schema_consent(monkeypatch, stage, consent):
    cfg = settings(mailopoly_allowed_accounts=a, mailopoly_search_verified=False)
    calls = mock_index(monkeypatch, cfg)
    await email_verify.verify(cfg, stage, NOW, answers("READ ONLY", consent))
    assert calls == [mailopoly.ACCOUNTS]


async def test_assumption_visible_in_full_verification(monkeypatch):
    cfg = settings(
        mailopoly_allowed_accounts=a,
        mailopoly_search_verified=False,
        mailopoly_email_only_account=a,
    )

    def adapt(row):
        row["timestamp_received"] = row.pop("date")
        del row["source"]

    calls = mock_index(monkeypatch, cfg, adapt)
    report = await email_verify.verify(
        cfg,
        "search",
        NOW,
        answers("READ ONLY", "SEARCH SYNTHETIC", "MATCH", "UNCHANGED"),
    )
    assert len(calls) == 4
    assert report["Email channel identity"] == "ASSUMED"
    assert "timestamp_received" in report["Time basis"]
    assert report["Message schema"] == "PASS"
    assert report["Scheduled sync"] == "WARN"
