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
    (repo / "Makefile").write_text("test:\n\ttest ! -e secret.env\n")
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
    monkeypatch.setattr(release, "psql", lambda _: "14")
    with pytest.raises(RuntimeError, match="Unexpected database schema"):
        release.rotate("new", "old", ["aurora.service"], True)
    install.assert_called_once_with("new")


@pytest.mark.parametrize(
    "schema,required", [(8, None), (9, None), (10, 10), (11, 11), (12, 12), (13, 13)]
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
