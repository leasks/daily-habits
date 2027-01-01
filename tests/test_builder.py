import json
import socket
import subprocess
import threading
import time
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock, patch

import psycopg
import pytest

from app import briefings, commission, db, holidays
from app import builder_demo as demo
from app import builder_policy as policy
from app import builder_proxy as proxy
from app import builder_runner as runner
from app import builder_service as service
from app import engineering as jobs
from app.config import Settings
from app.usability_demo import Chat

CFG = Settings(
    telegram_user_id=1001,
    builder_enabled=True,
    builder_execution_enabled=True,
    builder_auth_mode="api_key",
    builder_scheduled_enabled=True,
)
NOW = datetime(2026, 3, 28, 18, tzinfo=UTC)


@pytest.fixture
def project(tmp_path, monkeypatch):
    p = demo.project(tmp_path)
    path = tmp_path / "approved.json"
    path.write_text(json.dumps([p]))
    monkeypatch.setattr(policy, "REGISTRY", path)
    return p


def request(p):
    return {
        "id": 123,
        "revision": 1,
        "policy": p,
        "brief": policy.build(
            p, "PROTOTYPE", "Show missing replies", 1, "api_key", "scheduled"
        ),
    }


def schedule(c, now=NOW, cfg=CFG):
    r = jobs.draft(c, cfg, now, "football", "PROTOTYPE", "Summarise availability")
    state = {}
    commission.show(c, cfg, now, state, r, "once")
    assert "Approved once" in jobs.approve(c, cfg, now, r, state["offer"])
    return r


def test_dst_and_overnight():
    for day, hours in ((NOW, 4), (datetime(2026, 10, 24, 22, tzinfo=UTC), 6)):
        a, b = jobs.window(CFG, day, "tonight")
        assert b - a == timedelta(hours=hours)
    cfg = Settings(
        telegram_user_id=1, builder_window_start="23:00", builder_window_end="04:00"
    )
    a, b = jobs.window(cfg, NOW, "28/03/2026")
    assert b - a == timedelta(hours=4)
    with pytest.raises(ValueError):
        jobs.window(
            Settings(telegram_user_id=1, builder_window_start="01:30"), NOW, "tonight"
        )
    with pytest.raises(ValueError):
        jobs.window(cfg, NOW, "01/01/2027")


@pytest.mark.parametrize(
    "field,value",
    [
        ("files", ["../a.py"]),
        ("files", [".env"]),
        ("write", ["key.py"]),
        ("key", "../../here"),
        ("branch", "--help"),
        ("model", "-m"),
        ("repo", "https://example.org/abc"),
        ("types", ["PUBLISH"]),
        ("minutes", True),
        ("profile", "curl"),
    ],
)
def test_registry(project, field, value):
    assert policy.registry()["football"] == project
    with pytest.raises(ValueError):
        policy.validate({**project, field: value})


@pytest.mark.parametrize(
    "case",
    [
        "wrong owner",
        "stale",
        "expired",
        "disabled",
        "defer",
        "revise",
        "replay",
        "cancel",
        "holiday",
        "base",
        "paused",
        "emergency",
        "mutation",
    ],
)
def test_approval_binding(conn, project, case):
    with db.transaction(conn, CFG) as c:
        row = jobs.draft(c, CFG, NOW, "planner", "PROTOTYPE", "Show availability")
        state = {}
        commission.show(c, CFG, NOW, state, row, "once")
        assert "Approve once" in str(state)
        assert "Approved once" not in commission.action(
            c, CFG, NOW, state, {}, "approve"
        )
        if case == "wrong owner":
            assert (
                jobs.approve(
                    c,
                    CFG.model_copy(update={"telegram_user_id": 55}),
                    NOW,
                    row,
                    state["offer"],
                )
                == jobs.STALE
            )
        elif case == "stale":
            assert (
                jobs.approve(c, CFG, NOW, {**row, "revision": 2}, state["offer"])
                == jobs.STALE
            )
        elif case == "disabled":
            assert "disabled" in jobs.approve(
                c, Settings(telegram_user_id=1001), NOW, row, state["offer"]
            )
        elif case == "defer":
            commission.action(c, CFG, NOW, state, {}, "defer")
        else:
            assert "Approved once" in jobs.approve(c, CFG, NOW, row, state["offer"])
            if case == "replay":
                assert jobs.approve(c, CFG, NOW, row, state["offer"]) == jobs.STALE
                assert jobs.claim(c, CFG, NOW)
            if case == "revise":
                revised = jobs.draft(
                    c, CFG, NOW, "planner", "PROTOTYPE", "Different", parent=row
                )
                assert revised["revision"] == 2 and not revised["approval"]
            if case == "cancel":
                commission.action(c, CFG, NOW, state, {}, "cancel")
            if case == "holiday":
                holidays.choose(
                    c, NOW.date(), {}, {"leave": ["2026-03-28", "2026-03-30"]}, "full"
                )
            if case == "base":
                policy.REGISTRY.write_text(json.dumps([{**project, "base": "a" * 40}]))
            if case == "mutation":
                c.execute(
                    'UPDATE engineering_jobs SET brief=brief||\'{"objective":"Changed"}\''
                )
            if case in ("paused", "emergency"):
                commission.action(
                    c, CFG, NOW, state, {}, "pause" if case == "paused" else "stop"
                )
        assert not jobs.claim(
            c, CFG, NOW + timedelta(minutes=15 if case == "expired" else 0)
        )


def test_role_isolation(conn):
    with (
        pytest.raises(PermissionError),
        db.transaction(conn, CFG.model_copy(update={"telegram_user_id": 2002})),
    ):
        pass
    with (
        pytest.raises(psycopg.errors.InsufficientPrivilege),
        db.transaction(conn, CFG) as c,
    ):
        c.execute(
            "INSERT INTO engineering_jobs(user_id,brief,policy,created_at) VALUES(2,'{}','{}',now())"
        )


def test_limit_and_lost_worker(conn, project):
    cfg = CFG.model_copy(update={"builder_monthly_jobs": 1})
    with db.transaction(conn, cfg) as c:
        schedule(c, cfg=cfg)
        schedule(c, cfg=cfg)
        assert jobs.claim(c, cfg, NOW)
    with db.transaction(conn, cfg) as c:
        assert not jobs.claim(c, cfg, NOW)
        later = NOW + timedelta(minutes=5)
        assert not jobs.claim(c, cfg, later)
        assert not jobs.claim(c, cfg, later)
        assert "failed 1" in jobs.usage(c, later)
        assert "lease expired" in jobs.overnight(c, later)


async def test_private_callbacks(conn, project):
    chat = Chat(conn)
    chat.cfg = CFG
    await chat.turn("/commission planner PROTOTYPE List waiting responses")
    await chat.turn(">Run once")
    approval, mid = chat.options["Approve once"], chat.mid
    await chat.turn("/builder revise 1")
    await chat.turn("No reminders.")
    assert "changed" in await chat.turn(data=approval, mid=mid)
    await chat.turn("/builder once 2")
    data, mid = chat.options["Approve once"], chat.mid
    assert not await chat.turn(data=data, mid=mid + 2)
    assert "Approved once" in await chat.turn(data=data, mid=mid)
    assert not await chat.turn(data=data, mid=mid)
    assert "Cancelled" in await chat.turn("Cancel that assignment.")


def test_runner_patch_no_publish(tmp_path, project, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "fake")
    job = request(project)
    result = demo.execute(tmp_path, job)
    assert service.check(result, job["brief"])["tests"] == "passed"
    folder = tmp_path / "123-v1"
    assert "new file mode" in (folder / "changes.patch").read_text()
    assert json.loads((folder / "result.json").read_text())["base"] == project["base"]
    subprocess.run(
        ["git", "apply", "--check", folder / "changes.patch"],
        cwd=tmp_path / "planner.git",
        check=True,
    )
    assert not (tmp_path / "planner.git/notes.md").exists()
    argv = runner.arguments("/codex", job["brief"], "/schema")
    assert (
        argv[-1] == "-"
        and "workspace-write" in argv
        and "Show missing replies" not in str(argv)
    )
    assert all(
        x not in str(argv)
        for x in ("bypass", "danger-full-access", "--full-auto", "--trust", "--search")
    )
    assert "read-only" in runner.arguments(
        "/codex", policy.build(project, "INVESTIGATION", "Compare options", 1), "schema"
    )


@pytest.mark.parametrize(
    "mode,reason",
    [
        ("scope", "out of scope"),
        ("secret", "unsafe content"),
        ("escape", "out of scope"),
        ("timeout", "timeout"),
        ("invalid", "invalid result"),
        ("flood", "output limit"),
    ],
)
def test_reject(tmp_path, project, mode, reason):
    with pytest.raises(runner.Stop, match=reason):
        demo.execute(
            tmp_path, request(project), mode, seconds=1 if mode == "timeout" else 10
        )
    assert not list(tmp_path.glob("*/changes.patch"))


def test_failed_tests(tmp_path, project):
    assert (
        demo.execute(tmp_path, request(project), "failed")["status"] == "tests failed"
    )


def test_cli_auth_base(tmp_path, project):
    job = request(project)
    cli = demo.mock_cli(tmp_path)
    runner.discover(cli)
    with pytest.raises(runner.Stop, match="unsupported CLI"):
        runner.discover(type(cli)("/usr/bin/true"))
    with pytest.raises(runner.Stop, match="missing CLI"):
        runner.discover(tmp_path / "missing")
    with pytest.raises(runner.Stop, match="missing credentials"):
        runner.execute(job, None, tmp_path, cli, "", lambda: False, lambda: True)
    with pytest.raises(runner.Stop, match="base changed"):
        demo.execute(tmp_path, request({**project, "base": "a" * 40}))
    with pytest.raises(ValueError):
        policy.build(project, "PROTOTYPE", "password=fixture", 1)


def test_cancel_tree(tmp_path):
    start = time.monotonic()
    with pytest.raises(runner.Stop, match="cancelled"):
        runner.command(
            ["/bin/sh", "-c", "sleep 2; touch escaped"],
            tmp_path,
            start + 5,
            lambda: time.monotonic() > start + 0.1,
        )
    assert time.monotonic() - start < 1.5
    assert not (tmp_path / "escaped").exists()


def test_handoff_and_review(conn, project):
    now = datetime.now(UTC)
    with db.transaction(conn, CFG) as c:
        schedule(c, now)
        row = jobs.claim(c, CFG, now)

    def worker(peer):
        with peer:
            packet = service.receive(peer)
            assert service.validated(packet) == project
            service.send(peer, "ready")
            assert service.receive(peer) == "go"
            service.send(
                peer,
                {
                    "status": "complete",
                    "tests": "passed",
                    "files": ["planner.py"],
                    "tokens": 20,
                },
            )

    a, b = socket.socketpair()
    thread = threading.Thread(target=worker, args=(a,))
    thread.start()
    with b:
        result = service.dispatch(conn, CFG, row, b)
    thread.join()
    with db.transaction(conn, CFG) as c:
        jobs.finish(c, 1, now, result)
        assert not c.execute("SELECT 1 FROM outbox").fetchone()
        assert "tests passed" in briefings.render(c, CFG, now, "morning", {})
        assert "Nothing pushed" not in commission.action(
            c, CFG, now, {}, {}, "publish 1"
        )
        commission.action(c, CFG, now, {}, {}, "accept 1", button=True)
        assert "Nothing pushed" in commission.action(c, CFG, now, {}, {}, "publish 1")
        assert "No saving" in commission.action(
            c, CFG, now, {}, {}, "adopt 1", button=True
        )
        assert "changed" in commission.action(
            c, CFG, now, {}, {}, "adopt 1", button=True
        )
        assert (
            c.execute("SELECT measurement FROM experiments").fetchone()["measurement"]
            is None
        )


@pytest.mark.parametrize(
    "result",
    [
        {"status": "complete"},
        {"status": "complete", "tests": "passed", "files": ["elsewhere"]},
        {"status": "error", "text": "secret"},
        {"status": "complete", "tests": "failed"},
        {"status": "complete", "tokens": -5},
    ],
)
def test_untrusted_results(project, result):
    with pytest.raises(ValueError):
        service.check(result, request(project)["brief"])


def test_relay(socket_dir):
    path = socket_dir / "gw"
    with (
        patch("http.client.HTTPSConnection") as provider,
        proxy.gateway(path, "synthetic-private", "fixture"),
    ):
        provider.return_value.getresponse.return_value = Mock(status=401)
        for model, status in (("wrong", 403), ("fixture", 401)):
            with socket.socket(socket.AF_UNIX) as client:
                client.settimeout(3)
                client.connect(str(path))
                body = json.dumps({"model": model}).encode()
                client.sendall(
                    f"POST /v1/responses HTTP/1.0\r\nContent-Length: {len(body)}\r\n\r\n".encode()
                    + body
                )
                data = client.recv(4096)
                assert str(status).encode() in data and b"synthetic-private" not in data
        provider.assert_called_once_with("api.openai.com", timeout=90)


async def test_football_dialogue(conn, project):
    bot = Chat(conn)
    bot.cfg = CFG
    assert "investigation" in await bot.turn(
        "I waste too much time coordinating football availability."
    )
    assert "drafts only" in await bot.turn("Yes")
    assert "Do not send" in await bot.turn("Just prepare reminders for my approval")
    with db.transaction(conn, CFG) as c:
        assert not jobs.claim(c, CFG, datetime.now(UTC))
        assert (
            c.execute("SELECT brief FROM engineering_jobs").fetchone()["brief"][
                "writable"
            ]
            == []
        )


async def test_payback_is_local(conn, project):
    bot = Chat(conn)
    bot.cfg = CFG
    await bot.turn(
        "Spent 40 minutes collecting team availability. This happens every week"
    )
    await bot.turn("Spent 30 minutes checking team availability")
    await bot.turn("/automate")
    result = await bot.turn(
        "/builder case availability | 60 | 4 | private process | compare two forms | less chasing"
    )
    assert "10.0 weeks" in result
    await bot.turn(">Investigate")
    brief = await bot.turn("planner Compare two forms")
    assert "private process" not in brief and "Linked opportunity" in brief


def test_permission_profile_and_disabled():
    assert not jobs.enabled(Settings(telegram_user_id=1001))
    with pytest.raises(ValueError):
        Settings(telegram_user_id=1001, builder_window_start="20:00+05:00")
    assert "/etc/aurora" not in runner.jail(policy.ROOT)
