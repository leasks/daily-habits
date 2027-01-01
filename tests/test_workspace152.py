"""No host volume manipulation. Adversarial inputs stay inside pytest's private fixture."""

import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts import test_workspace as ws


@pytest.fixture
def root(tmp_path, monkeypatch):
    # Distinct test marker so these nested synthetic roots don't claim a real run.
    monkeypatch.setattr(ws, "MARK", ".synthetic-workspace")
    monkeypatch.delenv("AURORA_TEST_RUN", raising=False)
    path = tmp_path / "Storage with spaces"
    monkeypatch.setenv("AURORA_TEST_ROOT", str(path))
    return ws.root_path(True)


def test_real_temp_paths(tmp_path, setup):
    area = Path(os.environ["AURORA_TEST_RUN"])
    assert tmp_path.is_relative_to(area / "pytest")
    assert tempfile.gettempdir() == str(area)
    with tempfile.NamedTemporaryFile() as f:
        assert Path(f.name).parent == area
    assert Path(subprocess.check_output(["mktemp"], text=True).strip()).parent == area
    assert len(os.fsencode(os.environ["PGHOST"] + "/.s.PGSQL.55741")) < 104
    assert Path(setup.execute("SHOW data_directory").fetchone()[0]).is_relative_to(area)
    assert setup.execute("SHOW fsync").fetchone()[0] == "on"
    assert setup.execute("SHOW wal_level").fetchone()[0] == "minimal"


@pytest.mark.parametrize("exit_code", [0, 1, 17])
def test_lifecycle(root, exit_code, capsys):
    with ws.workspace() as path:
        assert path.parent == root
        with ws.workspace() as inner:
            assert inner == path
        assert (
            ws.run_child(
                path,
                [sys.executable, "-c", f"raise SystemExit({exit_code})"],
                os.environ,
                [],
                True,
            )
            == exit_code
        )
    assert "remaining run storage 0" in capsys.readouterr().out
    assert not list(root.iterdir())


@pytest.mark.parametrize("phase", ["initdb", "postgres"])
def test_start_failure(root, monkeypatch, phase):
    tools = root.parent / "bin"
    tools.mkdir()
    for name in ("initdb", "postgres", "pg_isready"):
        script = tools / name
        script.write_text(
            "#!/bin/sh\nexit "
            + ("0" if name == "initdb" and phase == "postgres" else "9")
        )
        script.chmod(0o700)
    monkeypatch.setenv("PATH", str(tools))
    if phase == "initdb":
        with ws.workspace() as path:
            assert ws.cluster(path, "test", ["false"], []) == 9
    else:
        with pytest.raises(RuntimeError, match="startup"), ws.workspace() as path:
            ws.cluster(path, "test", ["false"], [])
    assert not list(root.iterdir())


@pytest.mark.parametrize("sig", [signal.SIGINT, signal.SIGTERM])
def test_interrupt(root, sig):
    with ws.workspace() as path:
        assert (
            ws.run_child(path, ["sleep", "30"], os.environ, [sig], False) == 128 + sig
        )
    assert not list(root.iterdir())


def test_stale_only(root, monkeypatch, capsys):
    active = ws.create_run(root)
    unrelated = root / "run-unknown"
    unrelated.mkdir()
    target = unrelated / "preserve"
    target.write_text("not a fixture")
    with monkeypatch.context() as m:
        m.setattr(ws, "BOOT", "0" * 36)
        old = ws.create_run(root)
        (old / "symlink").symlink_to(target)
    ws.runs(root, "preview")
    assert "eligible" in capsys.readouterr().out and old.is_dir()
    with ws.locked(old, shared=True):
        ws.runs(root, "cleanup")
        assert old.exists()
    ws.runs(root, "cleanup")
    assert (
        active.exists() and not old.exists() and target.read_text() == "not a fixture"
    )


def test_concurrency(root):
    with ws.locked(root), pytest.raises(BlockingIOError), ws.workspace():
        pytest.fail("Second run admitted")


@pytest.mark.parametrize("marker", ["postmaster.pid", ".retain", ws.MARK])
def test_preserved(root, marker):
    path = ws.create_run(root)
    if marker == ".aurora-disposable-v1":
        (path / ws.MARK).write_text("{}")
    else:
        (path / marker).touch()
    with pytest.raises((KeyError, RuntimeError)):
        ws.remove(path, owner=True)
    assert path.exists()


@pytest.mark.parametrize(
    "invalid",
    [
        "relative",
        "/tmp/test-root",
        "/opt/aurora/test",
        "/var/backups/aurora",
        "/var/lib/postgresql/data",
    ],
)
def test_unsafe_paths(monkeypatch, invalid):
    monkeypatch.setenv("AURORA_TEST_ROOT", invalid)
    with pytest.raises(RuntimeError):
        ws.root_path()


def test_symlink_and_permissions(root, monkeypatch):
    link = root.parent / "link"
    link.symlink_to(root)
    monkeypatch.setenv("AURORA_TEST_ROOT", str(link))
    with pytest.raises(RuntimeError):
        ws.root_path()
    monkeypatch.setenv("AURORA_TEST_ROOT", str(root))
    root.chmod(0o755)
    with pytest.raises(RuntimeError):
        ws.root_path()
    root.chmod(0o700)


@pytest.mark.parametrize("space,nodes", [(1, 999999), (99999, 0)])
def test_resource_check(root, monkeypatch, space, nodes):
    v = SimpleNamespace(
        f_bavail=space, f_frsize=ws.MIB, f_files=1000000, f_favail=nodes
    )
    monkeypatch.setattr(ws.os, "statvfs", lambda path: v)
    with pytest.raises(RuntimeError, match="Insufficient"):
        ws.capacity(root, True)
    v.f_files = 0
    v.f_bavail = 99999
    ws.capacity(root, True)


def test_running_limit(root, monkeypatch):
    with ws.workspace() as path:

        def low(*args):
            raise RuntimeError("Insufficient free space")

        monkeypatch.setattr(ws, "capacity", low)
        with pytest.raises(RuntimeError, match="Insufficient"):
            ws.run_child(path, ["sleep", "15"], os.environ, [], False)
    assert not list(root.iterdir())


def test_measure(root):
    path = root / "pg-restore" / "cluster" / "pg_wal"
    path.mkdir(parents=True)
    (path / "wal").write_bytes(b"x" * 4096)
    observed = ws.usage(root)
    assert observed["total"] >= observed["postgres"] >= observed["wal"] >= 4096
    assert observed["restore"] == observed["postgres"]


def test_mandatory_release_gate(root, monkeypatch):
    monkeypatch.setenv("MAKEFLAGS", "n")
    with ws.workspace() as path:
        (path / "Makefile").write_text("test:\n\texit 7\ntest-fast:\n\ttrue\n")
        with pytest.raises(RuntimeError, match="Mandatory make test failed"):
            ws.full_gate(path, path)


def test_timeout(root, monkeypatch):
    monkeypatch.setenv("AURORA_TEST_TIMEOUT_SECONDS", "1")
    with ws.workspace() as path:
        assert ws.run_child(path, ["sleep", "30"], os.environ, [], False) == 124


def test_restricted_proc_cwd_does_not_block_repeat_restore(root, monkeypatch):
    original = os.readlink
    calls = []

    def restricted(link, *args, **kwargs):
        if str(link) == f"/proc/{os.getpid()}/cwd":
            calls.append(link)
            raise PermissionError(13, "Permission denied", str(link))
        return original(link, *args, **kwargs)

    monkeypatch.setattr(os, "readlink", restricted)
    with ws.workspace() as path:
        for _ in range(2):
            assert ws.cluster(path, "restore", ["true"], []) == 0
            assert not (path / "pg-restore").exists()
    assert calls and not path.exists()


def test_visible_process_cwd_still_blocks_cleanup(root, monkeypatch):
    path = ws.create_run(root)
    with monkeypatch.context() as m:
        m.chdir(path)
        with pytest.raises(RuntimeError, match="Process still using"):
            ws.remove(path, owner=True)
    assert path.is_dir()
