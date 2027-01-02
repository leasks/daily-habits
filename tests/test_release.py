import os
import shutil
import subprocess
from pathlib import Path
from unittest.mock import Mock

import pytest

from scripts import release


def test_manual_snapshot(tmp_path, monkeypatch):
    live = tmp_path / "installed"
    live.mkdir()
    release.copy_release(Path.cwd(), live)
    for name in ["app/version.py", "scripts/release.py"]:
        (live / name).unlink()
    (live / ".env").write_text("fixture")
    (live / "app/local.env").write_text("fixture")
    snapshot = tmp_path / "previous"
    release.copy_release(live, snapshot)
    assert "manual" in release.version(live)
    assert (
        not (snapshot / ".env").exists() and not (snapshot / "app/local.env").exists()
    )
    monkeypatch.setattr(release, "LIVE", live)
    units = tmp_path / "units"
    shutil.copytree(live / "systemd", units)
    monkeypatch.setattr(release, "UNITS", units)
    monkeypatch.setattr(release, "run", Mock())
    timer = units / "aurora-jobs.timer"
    timer.write_text("custom schedule")
    release.install(Path.cwd())
    assert (live / "app/version.py").exists()
    release.install(snapshot)
    assert not (live / "app/version.py").exists()
    assert timer.read_text() == "custom schedule"
    assert (live / ".env").read_text() == "fixture"


@pytest.mark.parametrize("phase", ["backup", "migration", "health"])
def test_recovery(phase, monkeypatch):
    events = []

    def run(*cmd, **kwargs):
        events.append(cmd)
        if (phase == "backup" and str(cmd[-1]).endswith("backup.sh")) or (
            phase == "migration" and cmd[-1] == "sql/migrate.sql"
        ):
            raise RuntimeError

    install = Mock()
    monkeypatch.setattr(release, "active", lambda _: False)
    monkeypatch.setattr(release, "rollback_compatible", lambda: True)
    monkeypatch.setattr(release, "run", run)
    monkeypatch.setattr(release, "install", install)
    monkeypatch.setattr(release, "health", Mock(side_effect=[RuntimeError, None]))
    with pytest.raises(RuntimeError):
        release.rotate("new", "old", ["aurora.service"], True)
    assert events[-1] == ("systemctl", "start", "aurora.service")
    assert [call.args[0] for call in install.call_args_list] == (
        ["new", "old"] if phase == "health" else []
    )
    assert "pg_restore" not in str(events)


def test_version_tracks_selected_installation(tmp_path, monkeypatch):
    installed = tmp_path / "installed"
    installed.mkdir()
    marker = "c3f3b6e67c57245056766fbf1201d6f521d28db4 0.2.0"
    (installed / "DEPLOYED").write_text(marker + "\n")
    monkeypatch.setattr(release, "LIVE", installed)
    assert release.version() == marker
    monkeypatch.setattr(release, "LIVE", tmp_path / "absent")
    assert release.version() == "no deployment"
    assert release.version(installed) == marker


def test_real_git_dry_run(tmp_path, monkeypatch, capsys):
    # Exercise fetch and archive using only a local fixture origin.
    repo = tmp_path / "repository"
    release.copy_release(Path.cwd(), repo)
    (repo / "Makefile").write_text(
        'test:\n\ttest ! -e secret.env\n\tcase "$$PWD" in "$$AURORA_TEST_RUN"/extract-*/candidate) true ;; *) exit 1 ;; esac\n'
    )
    (repo / ".gitignore").write_text(".venv\n*.env\n")
    (repo / ".venv").symlink_to(Path.cwd() / ".venv")
    (repo / "secret.env").write_text("ignored")
    monkeypatch.chdir(repo)

    def git(*args):
        subprocess.run(["git", *args], check=True)

    git("init", "-b", "candidate")
    git("add", ".")
    git(
        "-c",
        "user.name=Fixture",
        "-c",
        "user.email=test@example.invalid",
        "commit",
        "-m",
        "Synthetic",
    )
    git("remote", "add", "origin", str(repo))
    with pytest.raises(RuntimeError, match="origin"):
        release.pin("candidate")
    monkeypatch.setattr(release, "REMOTES", {str(repo)})
    monkeypatch.setattr(release, "LIVE", tmp_path / "absent")
    monkeypatch.syspath_prepend(str(Path(release.__file__).parent))
    import test_workspace

    with monkeypatch.context() as patch:
        gate = Mock(side_effect=AssertionError("Preview must not run the suite"))
        patch.setattr(test_workspace, "full_gate", gate)
        release.plan("upgrade-preview", "candidate")
        assert "Preview only" in capsys.readouterr().out
        gate.assert_not_called()
    release.plan("upgrade-plan", "candidate")
    assert "Installed no deployment" in capsys.readouterr().out
    (repo / "app/worker.py").write_text("edited")
    with pytest.raises(RuntimeError, match="local changes"):
        release.pin("candidate")


def test_incompatible_schema_stops_recovery(monkeypatch):
    install = Mock()
    monkeypatch.setattr(release, "active", lambda _: False)
    monkeypatch.setattr(release, "run", Mock())
    monkeypatch.setattr(release, "install", install)
    monkeypatch.setattr(release, "health", Mock(side_effect=RuntimeError))
    monkeypatch.setattr(release, "psql", lambda _: "23")
    with pytest.raises(RuntimeError, match="Unexpected database schema"):
        release.rotate("new", "old", ["aurora.service"], True)
    install.assert_called_once_with("new")


@pytest.mark.parametrize(
    "schema,required",
    [
        (8, None),
        (9, None),
        (10, 10),
        (11, 11),
        (12, 12),
        (13, 13),
        (14, 14),
        (15, 15),
        (16, 16),
        (17, 17),
        (18, 18),
        (19, 19),
        (20, 20),
        (21, 21),
        (22, 22),
    ],
)
def test_release_health_for_compatible_snapshot(
    tmp_path, monkeypatch, schema, required
):
    (tmp_path / "app").mkdir()
    (tmp_path / "app/version.py").write_text(f"SCHEMA = {schema}\n")
    monkeypatch.setattr(release, "LIVE", tmp_path)
    monkeypatch.setattr(release, "active", lambda _: False)
    monkeypatch.setattr(release, "run", Mock())
    check = Mock()
    monkeypatch.setattr(release, "checks", check)
    release.health([])
    check.assert_called_once_with(tmp_path, required)
    monkeypatch.setattr(release, "psql", lambda _: "13")
    assert release.rollback_compatible()


@pytest.mark.parametrize("installed", [True, False])
@pytest.mark.parametrize(
    "base",
    [
        "0.7.0",
        "0.7.1",
        "0.7.1.1",
        "0.8.0",
        "0.8.1",
        "0.9.0",
        "0.9.1",
        "0.10.0",
        "0.10.1",
        "0.10.2",
        "0.11.0",
        "0.11.2",
        "0.11.2.1",
        "0.12.0",
        "0.12.1",
        "0.13.0",
        "0.13.1",
        "0.13.2",
        "0.13.3",
        "0.14.0",
        "0.15.0",
        "0.15.1",
    ],
)
def test_day_seven_rotation(tmp_path, monkeypatch, installed, base):
    """Run the driver's staging and rotation with synthetic host boundaries."""
    root = Path.cwd()
    live = tmp_path / "live"
    release.copy_release(root, live)
    schema = (
        22
        if base == "0.15.1"
        else 21
        if base == "0.15.0"
        else 20
        if base in ("0.13.0", "0.13.1", "0.13.2", "0.13.3", "0.14.0")
        else 19
        if base in ("0.11.2.1", "0.12.0", "0.12.1")
        else 18
        if base == "0.11.2"
        else 17
        if base == "0.11.0"
        else 16
        if base == "0.10.2"
        else 15
        if base == "0.10.1"
        else 14
        if base in ("0.8.0", "0.8.1", "0.9.0", "0.9.1", "0.10.0")
        else 13
    )
    (live / "app/version.py").write_text(f'VERSION = "{base}"\nSCHEMA = {schema}\n')
    if base == "0.7.0":
        (live / "app/time_audit.py").unlink()
    for module in () if schema >= 14 else ("durations", "signals"):
        (live / f"app/{module}.py").unlink()
    (live / "DEPLOYED").write_text("fixture " + base)
    units = tmp_path / "units"
    shutil.copytree(live / "systemd", units)
    env = tmp_path / "aurora.env"
    env.write_text("BUILDER_ENABLED=false")
    if installed:
        shutil.copytree(live / "ledger", units, dirs_exist_ok=True)
        (tmp_path / "ledger.env").write_text("LEDGER_ENABLED=true")
        (tmp_path / "ledger.digest").write_text("synthetic digest")
    before = {p: p.read_bytes() for p in tmp_path.iterdir() if p.is_file()}
    prior = release.files(live)
    for name, value in {
        "LIVE": live,
        "STORE": tmp_path / "store",
        "UNITS": units,
        "run": Mock(),
        "checks": lambda _: schema,
        "health": Mock(),
    }.items():
        monkeypatch.setattr(release, name, value)
    monkeypatch.chdir(live)
    args = (
        str(root),
        "f" * 40,
        release.digest(release.files(root)),
        release.digest(prior),
    )
    running = {"aurora.service"}
    monkeypatch.setattr(release, "active", running.__contains__)
    mask = os.umask(0o022)
    try:
        if installed:
            for unit in (live / "ledger").iterdir():
                running.add(unit.name)
                with pytest.raises(RuntimeError, match="Stop the optional"):
                    release.apply(args)
                running.remove(unit.name)
                assert release.files(live) == prior
        release.apply(args)
        assert release.files(live) == release.files(root)
        assert release.version().split()[1] == "0.16.1"
        monkeypatch.setattr(release, "checks", lambda _: 22)
        release.apply([])
        assert prior == release.files(live)
        assert release.version().split()[1] == base
        assert before == {p: p.read_bytes() for p in before}
        assert bool(list(units.glob("aurora-ledger*"))) == installed
    finally:
        os.umask(mask)


@pytest.mark.parametrize(
    "active",
    [
        [],
        ["aurora-ledger.service", "aurora-ledger-refresh.timer"],
        ["aurora-codex.socket"],
        ["aurora-engineering.socket", "aurora-codex.socket"],
    ],
)
def test_optional_preservation(tmp_path, monkeypatch, active):
    from copy import deepcopy

    from scripts import maintenance as m

    units = {
        u: {
            "LoadState": "loaded",
            "ActiveState": "active" if u in active or u in m.CORE else "inactive",
            "UnitFileState": "disabled",
        }
        for u in m.UNITS
    }
    if not active:
        units[m.WEB]["LoadState"] = "not-found"
    monkeypatch.setattr(m, "snapshot", lambda: deepcopy(units))
    monkeypatch.setattr(
        m,
        "system",
        lambda op, *args: {"list-units": "", "show": "success", "is-active": "active"}[
            op
        ],
    )
    calls = []

    def control(command, unit):
        calls.append((command, unit))
        if unit != m.REFRESH:
            units[unit]["ActiveState"] = "active" if command == "start" else "inactive"

    monkeypatch.setattr(m, "control", control)
    path = tmp_path / "state"
    m.run("record", path)
    path.chmod(0o600)
    m.run("pause", path)
    assert all(units[u]["ActiveState"] == "inactive" for u in m.STOP)
    m.run("ledger", path)
    m.run("sockets", path)
    assert {u for op, u in calls if op == "start" and u != m.REFRESH} == set(active)
    assert all(u != m.AUTONOMOUS for op, u in calls)
    units[m.AUTONOMOUS]["UnitFileState"] = "enabled"
    with pytest.raises(SystemExit):
        m.run("pause", path)
