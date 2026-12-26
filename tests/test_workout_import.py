import json
import sys
from datetime import datetime
from pathlib import Path

import pytest

from app import activities, db
from app import workout_import as w
from app.config import Settings

EXAMPLE = Path("examples/workout.json")
ROW = json.loads(EXAMPLE.read_text())["workouts"][0]


@pytest.mark.parametrize(
    "changes",
    [
        {"start": "2025-12-20"},
        {"end": "2025-09-01T10:30:00Z"},
        {"unit": "ft"},
        {"unit": None},
        {"gps": [1, 2]},
        {"heart_rate": 102},
        {"distance": float("nan")},
        {"source": "strava"},
        {"end": "2025-10-26T01:20:00"},
        {"distance": True},
    ],
)
def test_invalid(changes):
    with pytest.raises(ValueError):
        w.Record.model_validate(ROW | changes)


def test_reconcile(conn):
    row = w.read(EXAMPLE)[0]
    assert "30 min elapsed · 3.11 mi" in row.describe("mi")
    later = w.Record.model_validate(
        ROW
        | {
            "identifier": None,
            "distance": None,
            "unit": None,
            "start": "2025-10-26T06:00:00Z",
            "end": "2025-10-26T06:30:00Z",
        }
    )
    other = w.Record.model_validate(ROW | {"source": "apple-health"})
    corrected = w.Record.model_validate(ROW | {"distance": 5.2})
    assert w.reconcile([row], [row, later, other, corrected]) == (
        [row, later],
        ["replay", "new", "review overlap", "review identity"],
    )
    assert w.reconcile([row], [corrected], replace=row.key) == (
        [corrected],
        ["correction"],
    )
    cfg = Settings(telegram_user_id=1001)
    day = datetime.fromisoformat(row.start)
    with db.transaction(conn, cfg) as c:
        activities.handle(c, "Spent 30 minutes running", day, cfg, 1)
        manual = w.manual(c, cfg, day.date())
        assert w.reconcile([], [row], manual)[1] == ["review manual"]
        assert "1 imports withheld" in w.summary([row], day.date(), cfg.zone, manual)
        assert not c.execute("select * from ai_usage").fetchall()


def test_transfer(monkeypatch, tmp_path):
    path = tmp_path / "store.json"

    def invoke(*args):
        monkeypatch.setattr(
            sys, "argv", ["workout", *map(str, args), "--store", str(path)]
        )
        w.main()

    invoke("preview", EXAMPLE)
    assert not path.exists()
    with pytest.raises(SystemExit):
        invoke("import", EXAMPLE)
    invoke("import", EXAMPLE, "--confirm")
    invoke("import", EXAMPLE, "--confirm")
    [row] = w.read(path)
    assert path.stat().st_mode & 0o077 == 0
    invoke("list", "--units", "mi")
    invoke("remove", "--key", row.key, "--confirm")
    assert not w.read(path)
