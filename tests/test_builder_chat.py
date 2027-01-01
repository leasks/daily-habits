"""No personal configuration, external services, actual exec or account login."""

import json
import os
import socket
import subprocess
import threading
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import Mock

import pytest

from app import builder_chat as chat
from app import builder_client as client
from app import builder_demo as demo
from app import builder_policy as policy
from app import builder_runner as runner
from app import builder_service as service
from app import commission, db
from app import engineering as jobs
from app.config import Settings

CFG = Settings(
    telegram_user_id=1001,
    builder_enabled=True,
    builder_execution_enabled=True,
    builder_auth_mode="chatgpt",
)
NOW = datetime(2026, 3, 28, 18, tzinfo=UTC)


@pytest.fixture
def chat_project(tmp_path, monkeypatch):
    p = demo.project(tmp_path)
    registry = tmp_path / "registry.json"
    registry.write_text(json.dumps([p]))
    monkeypatch.setattr(policy, "REGISTRY", registry)
    home = tmp_path / "identity"
    home.mkdir(mode=0o700)
    cache = home / "auth.json"
    cache.write_text("SYNTHETIC-MARKER")
    cache.chmod(0o600)
    monkeypatch.setattr(chat, "HOME", home)
    monkeypatch.setattr(runner, "gateway", Mock(side_effect=AssertionError))
    monkeypatch.delenv("CREDENTIALS_DIRECTORY", raising=False)
    return p


def approved(c, cfg=CFG):
    row = jobs.draft(c, cfg, NOW, "planner", "PROTOTYPE", "Implement missing")
    state = {}
    review = commission.show(c, cfg, NOW, state, row, "once")
    assert policy.BILLING[cfg.builder_auth_mode] in review
    assert "Approved once" in jobs.approve(c, cfg, NOW, row, state["offer"])
    return row["id"]


def test_defaults():
    cfg = Settings(
        telegram_user_id=1001, builder_enabled=True, builder_execution_enabled=True
    )
    assert not jobs.enabled(cfg) and cfg.builder_auth_mode == "disabled"
    assert (
        cfg.builder_max_concurrent,
        cfg.builder_max_jobs_per_night,
        cfg.builder_monthly_jobs,
        cfg.builder_max_runtime_minutes,
    ) == (1, 1, 10, 30)
    for key, value in [
        ("builder_auth_mode", "auto"),
        ("builder_allow_api_fallback", "true"),
        ("builder_max_concurrent", 2),
    ]:
        with pytest.raises(ValueError):
            Settings(telegram_user_id=1001, **{key: value})


@pytest.mark.parametrize(
    "mode,scheduled", [("disabled", False), ("api_key", False), ("chatgpt", True)]
)
def test_switch_invalidates(conn, chat_project, mode, scheduled):
    with db.transaction(conn, CFG) as c:
        ident = approved(c)
        other = CFG.model_copy(
            update={"builder_auth_mode": mode, "builder_scheduled_enabled": scheduled}
        )
        assert not jobs.claim(c, other, NOW, ident)
        assert not jobs.claim(c, CFG, NOW, ident)
        assert (
            c.execute(
                "SELECT status FROM engineering_jobs WHERE id=%s", (ident,)
            ).fetchone()["status"]
            == "expired"
        )


@pytest.mark.parametrize("scheduled", [True, False])
def test_owner_and_timer_separate(conn, chat_project, scheduled):
    cfg = CFG.model_copy(update={"builder_scheduled_enabled": scheduled})
    with db.transaction(conn, cfg) as c:
        ident = approved(c, cfg)
        assert not jobs.claim(c, cfg, NOW, ident if scheduled else None)
        assert not jobs.claim(c, cfg, NOW, ident + 1)
        row = jobs.claim(c, cfg, NOW, None if scheduled else ident)
        assert row["id"] == ident and jobs.valid(row, cfg, NOW)
        assert not jobs.claim(c, cfg, NOW)
        jobs.finish(
            c, ident, NOW + timedelta(seconds=3), {"status": "subscription exhausted"}
        )
        assert jobs.paused(c, NOW)
        report = jobs.usage(c, NOW)
        assert (
            "chatgpt fixture" in report
            and "subscription exhausted" in report
            and "3s" in report
        )
        assert "No API fallback" in commission.action(c, cfg, NOW, {}, {}, "health")


def test_key_separation(chat_project, monkeypatch, tmp_path):
    assert service.selected_key("chatgpt") is None
    with pytest.raises(runner.Stop):
        service.selected_key("api_key")
    monkeypatch.setenv("CREDENTIALS_DIRECTORY", str(tmp_path))
    (tmp_path / "builder-key").write_text("sk-synthetic-only-0000")
    assert service.selected_key("api_key").startswith("sk-")
    with pytest.raises(runner.Stop):
        service.selected_key("chatgpt")
    for mode in ["disabled", "chatgpt"]:
        with pytest.raises(runner.Stop, match="disabled"):
            runner.execute(
                {"brief": {"minutes": 1, "auth_mode": mode}},
                None,
                None,
                None,
                "synthetic",
                None,
                None,
            )


@pytest.mark.parametrize(
    "bad", ["symlink", "public", "config", "directory", "hardlink"]
)
def test_private_home(chat_project, bad):
    file = chat.HOME / "auth.json"
    with chat.locked(), pytest.raises(runner.Stop, match="busy"), chat.locked():
        pass
    if bad == "public":
        file.chmod(0o644)
    elif bad == "symlink":
        file.rename(chat.HOME / "marker")
        file.symlink_to("marker")
    elif bad == "hardlink":
        os.link(file, chat.HOME / "copy")
    elif bad == "config":
        (chat.HOME / "config.toml").touch()
    else:
        chat.HOME.chmod(0o750)
    with pytest.raises(runner.Stop, match="unsafe"), chat.locked():
        pass


@pytest.mark.parametrize(
    "message,reason",
    [
        (b"Not logged in", "missing credentials"),
        (b"API key configured - masked", "unverified"),
        (b"Logged in using ChatGPT\nextra", "unverified"),
        (b"Logged in using personal access token", "unverified"),
        (b"", "unverified"),
    ],
)
def test_status_fail_closed(
    chat_project, monkeypatch, tmp_path, message, reason, capsys
):
    monkeypatch.setattr(
        runner,
        "command",
        Mock(return_value=(int(message == b"Not logged in"), b"", message)),
    )
    with pytest.raises(runner.Stop, match=reason):
        chat.status("codex", tmp_path, 0, None)
    assert "masked" not in str(capsys.readouterr())


@pytest.fixture
def channel(chat_project, monkeypatch, tmp_path, socket_dir):
    # Real local protocol with temporary mount equivalents and no live client.
    monkeypatch.setattr(client, "boundary", Mock())
    monkeypatch.setattr(client, "IDENTITY", chat.HOME)
    monkeypatch.setattr(client, "CLI", demo.mock_cli(tmp_path))
    monkeypatch.setattr(client, "WORK", tmp_path / "empty-client")
    client.WORK.mkdir()
    monkeypatch.setattr(client, "SCRATCH", tmp_path)
    monkeypatch.setattr(client, "SCHEMA_PATH", tmp_path / "output.json")
    monkeypatch.setattr(client, "SOCKET", str(socket_dir / "client.sock"))
    with socket.socket(socket.AF_UNIX) as listener:
        listener.bind(client.SOCKET)
        listener.listen()
        listener.settimeout(5)

        def accept():
            with listener.accept()[0] as peer:
                client.serve(peer)

        t = threading.Thread(target=accept, daemon=True)
        t.start()
        yield
        t.join(6)
        assert not t.is_alive()


@pytest.mark.parametrize(
    "error,reason",
    [
        (b"token_expired", "authentication expired"),
        (b"Usage limit reached", "subscription exhausted"),
        (b"service unavailable", "provider unavailable"),
        (b"429", "rate limited"),
        (None, None),
    ],
)
def test_subscription_pipeline(
    channel, chat_project, monkeypatch, tmp_path, error, reason
):
    for key in (
        "OPENAI_API_KEY",
        "CODEX_API_KEY",
        "OTHER_API_KEY",
        "GITHUB_TOKEN",
        "HTTPS_PROXY",
        "CODEX_HOME",
    ):
        monkeypatch.setenv(key, "SYNTHETIC-MARKER")
    original = runner.command
    calls = []

    def command(args, cwd, deadline, cancel, input_data=b"", **kw):
        if args[0] != "/usr/bin/bwrap" and not (
            args[0] == client.CLI and "--help" not in args and "--version" not in args
        ):
            return original(args, cwd, deadline, cancel, input_data, **kw)
        assert "SYNTHETIC-MARKER" not in str(
            (args, kw.get("env", runner.ENV), input_data)
        )
        assert "/gateway" not in args and "model_providers." not in str(args)
        if "sandbox" in args:
            assert args[0] == client.CLI and "/usr/bin/bwrap" not in args
            assert kw["env"]["CODEX_HOME"] != str(chat.HOME)
            return 0, b"restricted\n", b""
        if "login" in args:
            assert args[0] == client.CLI and args[-1] == "status"
            return 0, b"", b"Logged in using ChatGPT\n"
        if "exec" in args:
            calls.append(1)
            assert args[0] == client.CLI and "/usr/bin/bwrap" not in args
            assert kw["env"] == client.native_env(chat.HOME)
            assert cwd == client.WORK
            assert (
                'forced_login_method="chatgpt"' in args
                and 'model_provider="openai"' in args
            )
            assert "permissions.job.network.enabled=false" in args
            assert "features.shell_tool=false" in args and "--no-subagents" in args
            assert b"def missing" in input_data and not (cwd / "planner.py").exists()
            if error:
                return (
                    1,
                    json.dumps(
                        {"type": "turn.failed", "error": error.decode()}
                    ).encode(),
                    b"SYNTHETIC-MARKER",
                )
            result = dict.fromkeys(runner.FIELDS, "example")
            result.update(
                status="complete",
                edits=[
                    {
                        "path": "planner.py",
                        "content": "def missing(team, replies): return [p for p in team if p not in replies]\n",
                    }
                ],
            )
            events = [
                {
                    "type": "item.completed",
                    "item": {"type": "agent_message", "text": json.dumps(result)},
                },
                {
                    "type": "turn.completed",
                    "usage": {"input_tokens": 22, "output_tokens": 44},
                },
            ]
            return 0, b"\n".join(json.dumps(e).encode() for e in events), b""
        assert (
            "--share-net" not in args
            and "/identity" not in args
            and "--unshare-all" in args
        )
        assert "--proc" not in args
        assert args[-len(runner.TEST) :] == runner.TEST
        return 0, b"", b"Ran 1 test in 0.1s"

    monkeypatch.setattr(runner, "command", command)
    brief = policy.build(chat_project, "PROTOTYPE", "Implement missing", 1, "chatgpt")
    job = {"id": 12, "revision": 1, "policy": chat_project, "brief": brief}
    assert service.validated(job) == chat_project

    def run():
        return runner.execute(
            job,
            tmp_path / "planner.git/.git",
            tmp_path,
            demo.mock_cli(tmp_path),
            None,
            lambda: False,
            lambda: True,
        )

    if error:
        with pytest.raises(runner.Stop, match=reason):
            run()
        assert not (tmp_path / "12-v1").exists()
    else:
        result = service.check(run(), brief)
        assert result["tokens"] == 66 and result["files"] == ["planner.py"]
        assert "SYNTHETIC-MARKER" not in (tmp_path / "12-v1/result.json").read_text()
    assert calls == [1]
    runner.gateway.assert_not_called()


def test_probe_failure(monkeypatch, tmp_path):
    monkeypatch.setattr(client, "SCRATCH", tmp_path)
    monkeypatch.setattr(runner, "command", Mock(return_value=(1, b"", b"")))
    with pytest.raises(runner.Stop):
        client.native_probe(time.monotonic() + 1, lambda: False)


def test_project_scope(chat_project, tmp_path):
    files = [f"src/item{i}.tsx" for i in range(100)] + [
        "ui.jsx",
        "tsconfig.json",
        "schema.yaml",
        "example.yml",
        "pyproject.toml",
    ]
    for profile in policy.PROFILES:
        policy.validate(
            {**chat_project, "files": files, "write": files[:3], "profile": profile}
        )
    for name in (
        "package.local.json",
        "secrets.yml",
        "private.key.json",
        ".env",
        "data/users.json",
        "src/.codex/config.toml",
        "node_modules/package.json",
        "cache/file.ts",
        "auth.json",
        "prod/settings.yaml",
        "dump.sql",
    ):
        assert not policy.allowed(name)
    with pytest.raises(runner.Stop):
        runner.checked(b'{"password": "sample"}')
    with pytest.raises(runner.Stop):
        chat.apply(
            tmp_path,
            {"writable": ["ui.jsx"]},
            [{"path": "tsconfig.json", "content": "{}"}],
        )
    assert not any("npm" in str(cmd) for cmd in runner.CHECKS.values())
    with pytest.raises(ValueError):
        policy.validate({**chat_project, "files": files * 4})


def test_runtime_and_upgrade(tmp_path):
    assert (
        "LoadCredential" not in Path("builder/aurora-engineering@.service").read_text()
    )
    # Exercise the real comparison loop with synthetic installation paths.
    script = Path("scripts/setup_builder.sh").read_text()
    base = tmp_path / "installed"
    (base / "app").mkdir(parents=True)
    for p in [*Path("app").glob("builder_*.py"), Path("app/version.py")]:
        (base / p).write_bytes(p.read_bytes())
    (base / "codex").write_bytes(demo.mock_cli(tmp_path).read_bytes())
    (base / "codex").chmod(0o755)
    import hashlib

    (base / "codex.sha256").write_text(
        hashlib.sha256((base / "codex").read_bytes()).hexdigest() + "  codex\n"
    )
    script = (
        script.replace('cd "$(dirname "$0")/.."', "true")
        .replace("/opt/aurora-builder", f'"{base}"')
        .replace("/etc/systemd/system/", "builder/")
    )
    home = tmp_path / "state/codex-home"
    home.mkdir(parents=True)
    (home / "auth.json").write_text("preserve")
    script = script.replace("/var/lib/aurora-builder", f'"{tmp_path}/state"')

    script = script.replace(
        "-m app.builder_admin version",
        f"""-c 'from pathlib import Path; from app.builder_runner import discover; discover(Path("{base}/codex"))'""",
    )

    def check():
        return subprocess.run(
            ["bash", "-c", script, "setup", "--check"], capture_output=True, check=False
        )

    assert check().returncode == 0
    (base / "app/version.py").write_text("stale")
    assert check().returncode != 0
    assert (home / "auth.json").read_text() == "preserve"
    assert "codex-home/auth.json" not in script
    assert (
        subprocess.run(
            ["scripts/builder_verify.sh", "smoke"],
            env=runner.ENV,
            capture_output=True,
            check=False,
        ).returncode
        != 0
    )


def test_withdrawal_blocks_subscription(channel, chat_project, tmp_path, monkeypatch):
    work = tmp_path / "planner.git"
    brief = policy.build(chat_project, "INVESTIGATION", "Review planner", 1, "chatgpt")
    monkeypatch.setattr(client, "native_probe", Mock())
    monkeypatch.setattr(runner, "discover", Mock())
    monkeypatch.setattr(client, "verify_login", Mock())
    original = runner.command

    def offline(args, *a, **kw):
        assert args[0] == "/usr/bin/git"
        return original(args, *a, **kw)

    monkeypatch.setattr(runner, "command", offline)
    with pytest.raises(runner.Stop, match="approval withdrawn"):
        chat.execute(
            brief,
            work,
            time.monotonic() + 5,
            lambda: False,
            lambda: False,
        )
    runner.gateway.assert_not_called()


def test_registry_byte_limit_and_forbidden_writes(tmp_path):
    (tmp_path / "ui.tsx").write_text("a" * 256001)
    with pytest.raises(runner.Stop, match="source limit"):
        chat.package({"scope": ["ui.tsx"]}, tmp_path)
    with pytest.raises(runner.Stop, match="out of scope"):
        chat.apply(tmp_path, {"writable": []}, [{"path": "ui.tsx", "content": "x"}])


def test_preserve_login_on_install(tmp_path):
    # Run only the real installer directory-initialisation block on existing state.
    script = Path("scripts/setup_builder.sh").read_text()
    start = script.index('if [[ ! -e "$state/codex-home"')
    block = script[start : script.index('install -m755 "$tmp/codex"', start)]
    home = tmp_path / "codex-home"
    home.mkdir(mode=0o700)
    marker = home / "auth.json"
    marker.write_text("synthetic")
    stat = marker.stat()
    subprocess.run(
        ["bash", "-ec", 'state="$1"\nbase="$1"\n' + block, "setup", str(tmp_path)],
        check=True,
    )
    assert (tmp_path / "client-root/work/.git").is_dir()
    assert (tmp_path / "client-root/.aurora-client-root").is_file()
    assert marker.stat().st_ino == stat.st_ino and marker.read_text() == "synthetic"


def test_host_client_refuses_direct_launch():
    with pytest.raises(runner.Stop, match="client isolation failed"):
        client.boundary()


def test_native_denial_before_authorisation(channel, monkeypatch):
    monkeypatch.setattr(runner, "discover", Mock())
    monkeypatch.setattr(
        runner,
        "command",
        Mock(return_value=(1, b"", b"bwrap: No permissions to create a new namespace")),
    )
    go = Mock()
    with pytest.raises(runner.Stop, match="native namespace denied"):
        client.request(
            time.monotonic() + 10,
            lambda: False,
            model="synthetic",
            data=b"private",
            authorise=go,
        )
    go.assert_not_called()
    runner.gateway.assert_not_called()


def test_diagnostic_does_not_start_turn(channel, monkeypatch):
    monkeypatch.setattr(client, "native_probe", Mock())
    monkeypatch.setattr(client, "turn", Mock(side_effect=AssertionError))
    chat.probe(time.monotonic() + 10, lambda: False)
    client.turn.assert_not_called()


def test_client_rechecks_login(chat_project, monkeypatch):
    monkeypatch.setattr(
        runner, "command", Mock(return_value=(0, b"", b"API key configured - masked"))
    )
    with pytest.raises(runner.Stop, match="unverified login method"):
        client.turn(
            {"model": "test", "deadline": time.monotonic() + 2, "data": "synthetic"},
            lambda: False,
        )
    assert runner.command.call_count == 1


def test_client_confinement():
    unit = Path("builder/aurora-codex@.service").read_text()
    for setting in (
        "RootDirectory=/opt/aurora-builder/client-root",
        "User=aurora-builder",
        "PrivatePIDs=yes",
        "ProtectSystem=strict",
        "NoNewPrivileges=yes",
        "CapabilityBoundingSet=\n",
        "codex-home:/identity",
    ):
        assert setting in unit
    for name in ("LoadCredential", "/results", "/sources", "api-key", "/etc/aurora"):
        assert name not in unit
    assert "SocketMode=0600" in Path("builder/aurora-codex.socket").read_text()


def test_validation_uses_empty_proc(tmp_path):
    args = runner.validation_jail(tmp_path)
    assert "--proc" not in args and "--unshare-all" in args
    assert args[args.index("/proc") - 1] == "--dir"
    assert "/identity" not in args and "/gateway" not in args
    assert "--proc" in chat.client(tmp_path, client.CLI, tmp_path)


def test_tls_bundle_checks(tmp_path):
    bundle = tmp_path / "roots"
    with pytest.raises(runner.Stop, match="missing TLS roots"):
        client.verify_roots(bundle)
    bundle.write_text("invalid")
    with pytest.raises(runner.Stop, match="invalid TLS roots"):
        client.verify_roots(bundle)
    assert client.native_env(tmp_path)["SSL_CERT_FILE"] == "/ca-bundle.crt"
    assert (
        "/etc/ssl/certs/ca-certificates.crt:/ca-bundle.crt"
        in Path("builder/aurora-codex@.service").read_text()
    )


def test_preflight_rejects_wrong_method(channel, monkeypatch):
    monkeypatch.setattr(client, "native_probe", Mock())
    monkeypatch.setattr(runner, "discover", Mock())
    monkeypatch.setattr(
        runner, "command", Mock(return_value=(0, b"", b"API key configured - masked"))
    )
    go = Mock()
    with pytest.raises(runner.Stop, match="unverified login method"):
        client.request(
            time.monotonic() + 10,
            lambda: False,
            model="test",
            data=b"private",
            authorise=go,
        )
    go.assert_not_called()
    assert runner.command.call_count == 1
    runner.gateway.assert_not_called()


def test_proc_error_distinguished(monkeypatch, tmp_path):
    monkeypatch.setattr(client, "SCRATCH", tmp_path)
    monkeypatch.setattr(
        runner,
        "command",
        Mock(
            return_value=(
                1,
                b"",
                b"bwrap: Can't mount proc on /newroot/proc: Operation not permitted",
            )
        ),
    )
    with pytest.raises(runner.Stop, match="native proc mount denied"):
        client.native_probe(time.monotonic() + 5, lambda: False)
