"""Only synthetic input and a generated fixture executable. No live API."""

import asyncio
import os
import subprocess
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from . import builder_policy as policy
from . import builder_runner as runner


def project(root):
    src = root / "planner.git"
    src.mkdir()

    def git(*args):
        return (
            subprocess.check_output(
                [
                    "/usr/bin/git",
                    "-c",
                    "user.name=Fixture",
                    "-c",
                    "user.email=fixture@example.invalid",
                    *args,
                ],
                env=runner.ENV,
                cwd=src,
            )
            .decode()
            .strip()
        )

    git("init", "-q", "--template=", "-b", "main")
    (src / "planner.py").write_text("def missing(team, replies):\n    return []\n")
    (src / "test_planner.py").write_text(
        "import unittest, planner\nclass Availability(unittest.TestCase):\n    def test_outstanding(self):\n        self.assertEqual(planner.missing(['A','B'],['B']),['A'])\n"
    )
    git("add", ".")
    git("commit", "-qm", "fixture")
    return {
        "key": "planner",
        "name": "Football Team Planner",
        "aliases": ["football"],
        "repo": "synthetic/planner",
        "base": git("rev-parse", "HEAD"),
        "branch": "main",
        "files": ["planner.py", "test_planner.py", "notes.md"],
        "write": ["planner.py", "notes.md"],
        "types": ["INVESTIGATION", "PROTOTYPE"],
        "profile": "unittest",
        "minutes": 3,
        "model": "fixture",
        "enabled": True,
    }


def mock_cli(root, mode="success"):
    cli = root / "mock-codex"
    cli.write_text(f"""#!/usr/bin/python3
import json, sys, os, time
from pathlib import Path
if '--version' in sys.argv: print('codex-cli {policy.VERSION}')
elif '--help' in sys.argv: print('{" ".join(runner.FLAGS)} --ask-for-approval --device-auth status codex logout')
else:
    assert os.getcwd().endswith('/work') and not os.getenv('OPENAI_API_KEY')
    assert 'objective' in sys.stdin.read() and sys.argv[-1]=='-'
    mode={mode!r}
    if mode=='timeout': time.sleep(12)
    if mode=='invalid': print('unexpected');sys.exit()
    if mode=='escape': Path('notes.md').symlink_to('/etc/passwd')
    elif mode=='secret': Path('notes.md').write_text('password=fiction')
    elif mode=='scope': Path('test_planner.py').write_text('pass')
    elif mode=='flood': print('a'*2100000)
    elif mode!='failed' and 'workspace-write' in sys.argv:
        Path('planner.py').write_text('def missing(team, replies):\\n    return [p for p in team if p not in replies]\\n')
        Path('notes.md').write_text('Draft reminders only.\\n')
    elif mode=='failed': Path('notes.md').write_text('Incomplete')
    response=dict(status="complete",summary="Compare availability locally",assumptions="Synthetic",defects="Unknown",decisions="Review reminders")
    print(json.dumps(dict(type='item.completed',item=dict(type='agent_message',text=json.dumps(response)))))
    print(json.dumps(dict(type='turn.completed',usage=dict(input_tokens=30,output_tokens=10))))
""")
    cli.chmod(0o700)
    return cli


def execute(root, row, mode="success", **kwargs):
    return runner.execute(
        row,
        root / "planner.git" / ".git",
        root,
        mock_cli(root, mode),
        "synthetic",
        kwargs.pop("cancel", lambda: False),
        lambda: True,
        fixture=True,
        **kwargs,
    )


async def demo(root, conn):
    from . import db, engineering
    from .usability_demo import Chat

    p = project(root)
    with patch.object(policy, "registry", return_value={"planner": p}):
        bot = Chat(conn)
        bot.cfg = bot.cfg.model_copy(
            update={
                "builder_enabled": True,
                "builder_execution_enabled": True,
                "builder_auth_mode": "api_key",
                "builder_scheduled_enabled": True,
                "builder_max_jobs_per_night": 2,
            }
        )

        async def say(s):
            result = await bot.turn(s)
            print(s, "→", result)
            return result

        print(
            "SIMULATION · disposable PostgreSQL, private Git fixture, mocked Codex, no paid calls"
        )
        await say("Spent 30 minutes chasing team availability again. Very frustrating")
        await say(
            "Spent 40 minutes collecting team availability. This happens every week"
        )
        await say("/automate")
        await say("/builder opportunities")
        if "Prepare · availability" in bot.options:
            await say(">Prepare · availability")
        else:
            await say("Get Codex to investigate this.")
        await say("planner Compare approaches to collecting team availability")
        await say("/builder opportunities")
        await say(">Prepare · availability")
        await say("/commission planner PROTOTYPE List outstanding responses")
        await say(">Edit brief")
        await say("List outstanding responses. Draft reminders for my approval only.")
        await say(">Schedule tonight")
        data = bot.options["Approve once"]
        mid = bot.mid
        await say(">Approve once")
        assert not await bot.turn(data=data, mid=mid)
        print("Duplicate approval rejected")

        def tx():
            return db.transaction(conn, bot.cfg)

        with tx() as c:
            due = c.execute(
                "SELECT due_at FROM engineering_jobs WHERE status='scheduled'"
            ).fetchone()["due_at"]
            row = engineering.claim(c, bot.cfg, due)
        with tx() as c:
            assert not engineering.claim(c, bot.cfg, due)
            print("Restart · running lease blocks a second claim")
        result = execute(root, row)
        assert result["tests"] == "passed"
        print(result, (root / "3-v2/changes.patch").read_text())
        with tx() as c:
            engineering.finish(c, row["id"], due + timedelta(seconds=5), result)
            print("Morning", engineering.overnight(c, due + timedelta(hours=7)))
        await say("/builder view 3")
        await say(">Request revision")
        await say("Also list the squad size, no sends")
        await say("/builder view 3")
        await say(">Accept result")
        await say(">Adopt & measure")
        await say("I'm off work next week.")
        await say(">Full Holiday Mode")
        await say("/holiday cancel")
        # Exercise failure and rejection paths on synthetic attempts only.
        for i, mode in enumerate(("failed", "timeout", "invalid", "cancel"), 100):
            try:
                print(
                    mode,
                    execute(
                        root,
                        {**row, "id": i},
                        mode,
                        seconds=0.3 if mode == "timeout" else 8,
                        cancel=lambda mode=mode: mode == "cancel",
                    )["status"],
                )
            except runner.Stop as error:
                print(mode, error)
        for path, key in [(root / "missing", "fixture"), (root / "mock-codex", "")]:
            try:
                runner.execute(
                    row,
                    None,
                    root,
                    path,
                    key,
                    lambda: False,
                    lambda: True,
                    fixture=True,
                )
            except runner.Stop as error:
                print(error)
        await say("/builder view 4")
        await say(">Run once")
        bot.cfg = bot.cfg.model_copy(update={"builder_execution_enabled": False})
        await say(">Approve once")
        bot.cfg = bot.cfg.model_copy(update={"builder_execution_enabled": True})
        await say("/builder once 4")
        await say(">Approve once")
        with tx() as c:
            engineering.claim(c, bot.cfg, due + timedelta(days=2))
            print(
                "Expired approval",
                c.execute("SELECT status FROM engineering_jobs WHERE id=4").fetchone(),
            )
        await say("/builder cancel 1")
        await say("/commission planner PROTOTYPE Rehearse rejection")
        await say(">Run once")
        await say(">Approve once")
        with tx() as c:
            job = engineering.claim(c, bot.cfg, datetime.now(UTC))
            assert job["id"] == 5
        report = execute(root, job)
        with tx() as c:
            engineering.finish(c, 5, datetime.now(UTC), report)
        await say("/builder view 5")
        await say(">Reject result")


if __name__ == "__main__":
    from .demo import fixture

    with (
        tempfile.TemporaryDirectory(dir=os.environ["AURORA_FIXTURE"]) as tmp,
        fixture() as conn,
    ):
        asyncio.run(demo(Path(tmp), conn))
