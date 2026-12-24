import hashlib
import json
import shutil
import subprocess
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from unittest.mock import Mock

import psycopg
import pytest
from fastapi.testclient import TestClient

from app import activities, db, review
from app import ledger_web as web
from app.ledger_demo import CONFIG, NOW, seed
from app.ledger_export import collect, encode, publish
from app.ledger_metrics import PERIODS, allocation, dividend, period, rank
from app.ledger_view import VIEWS, page
from app.parsing import Activity
from scripts import ledger_key, release

BASE = "http://localhost:8787"
HEAD = {"origin": BASE}
KEY = "synthetic"
DIGEST = hashlib.sha256(KEY.encode()).hexdigest()


def client():
    return TestClient(
        web.application(8787, DIGEST), base_url=BASE, follow_redirects=False
    )


def signin(browser):
    response = browser.post("/login", data={"key": KEY}, headers=HEAD)
    assert response.status_code == 303 and response.headers["location"] == "/"
    cookie = response.headers["set-cookie"]
    assert all(
        x in cookie
        for x in [
            "Secure",
            "SameSite=strict",
            "HttpOnly",
            f"Max-Age={web.LIFETIME}",
            "Path=/",
        ]
    )
    return {"cookie": cookie.split(";")[0]}


@pytest.mark.parametrize("view", VIEWS)
def test_private_and_empty(conn, view):
    data = json.loads(encode(collect(conn, CONFIG, NOW)))
    assert not data["rows"] and not data["todo"]
    r = client().get("/" + view)
    assert r.status_code == 401 and "Stephen" not in r.text
    assert (
        "no-store" in r.headers["cache-control"]
        and "default-src 'none'" in r.headers["content-security-policy"]
    )
    demo = TestClient(web.application(8787, demo=data), base_url=BASE)
    response = demo.get("/" + view)
    assert response.status_code == 200 and "Synthetic demo" in response.text
    assert "http://" not in response.text and "<script" not in response.text


def test_access_and_expiry(conn, monkeypatch):
    data = json.loads(encode(collect(conn, CONFIG, NOW)))
    monkeypatch.setattr(web, "read_report", lambda: data)
    b = client()
    assert b.get("/", headers={"host": "other.invalid"}).status_code == 403
    assert b.get("/", headers={"sec-fetch-site": "cross-site"}).status_code == 403
    assert b.post("/login", data={"key": KEY}).status_code == 403
    assert (
        b.post(
            "/login", headers={"origin": "http://localhost:9999"}, data={"key": KEY}
        ).status_code
        == 403
    )
    assert b.post("/login", headers=HEAD, data={"key": "bad"}).status_code == 401
    assert b.get("/", headers={"cookie": web.COOKIE + "=forged"}).status_code == 401
    headers = signin(b)
    assert b.get("/", headers=headers).status_code == 200
    for path in ("/today", "/time", "/approve", "/builder", "/docs", "/openapi.json"):
        assert b.post(path, headers=HEAD).status_code in (404, 405)
    b.post("/logout", headers={**headers, **HEAD})
    assert b.get("/", headers=headers).status_code == 401
    headers = signin(b)
    monkeypatch.setattr(web, "LIFETIME", 0)
    expired = signin(b)
    assert b.get("/", headers=expired).status_code == 401
    assert client().get("/", headers=headers).status_code == 401


def test_unavailable_and_throttle(monkeypatch):
    b = client()

    def fail():
        raise RuntimeError("very private")

    monkeypatch.setattr(web, "read_report", fail)
    response = b.get("/", headers=signin(b))
    assert response.status_code == 503 and "very private" not in response.text
    for _ in range(8):
        assert b.post("/login", data={"key": "wrong"}, headers=HEAD).status_code == 401
    assert b.post("/login", data={"key": KEY}, headers=HEAD).status_code == 429


def test_local_only(monkeypatch):
    monkeypatch.setenv("LEDGER_ENABLED", "false")
    with pytest.raises(SystemExit):
        web.serve()
    monkeypatch.setenv("LEDGER_ENABLED", "true")
    monkeypatch.setenv("LEDGER_HOST", "0.0.0.0")
    with pytest.raises(SystemExit):
        web.serve()
    with pytest.raises(ValueError):
        web.application(8787)


def test_atomic_and_stale(tmp_path, monkeypatch):
    digest = tmp_path / "ledger.digest"
    key = ledger_key.generate(tmp_path)
    assert digest.stat().st_mode & 0o777 == 0o600
    assert digest.read_text() == hashlib.sha256(key.encode()).hexdigest()
    path = tmp_path / "report"
    monkeypatch.setattr(web, "REPORT", path)
    publish({"stamp": datetime.now(UTC)}, path)
    assert path.stat().st_mode & 0o777 == 0o640 and web.read_report()
    publish({"stamp": datetime.now(UTC) - timedelta(seconds=301)}, path)
    with pytest.raises(ValueError):
        web.read_report()


def test_owner_readonly_and_html(conn, monkeypatch):
    seed(conn)
    with db.transaction(conn, CONFIG) as c:
        c.execute("""UPDATE activities SET original_text='forbidden',description='forbidden',
          title='<script>alert(1)</script>' WHERE source_type='calendar'""")
        c.execute("UPDATE activities SET title='forbidden' WHERE source_type='workday'")
        c.execute(
            'UPDATE engineering_jobs SET result=\'{"patch":"forbidden","tests":"forbidden"}\''
        )
        c.execute('UPDATE ai_usage SET result=\'{"answer":"forbidden"}\'')
    with psycopg.connect() as admin:
        admin.execute(
            """INSERT INTO activities(user_id,source_type,source_ref,day,title,kind,topic,category,status)
        VALUES(2,'text','1',%s,'forbidden','activity','forbidden','Other','CONFIRMED')""",
            (NOW.date(),),
        )
    with pytest.raises(PermissionError):
        collect(conn, CONFIG.model_copy(update={"telegram_user_id": 2002}), NOW)
    with (
        pytest.raises(psycopg.errors.ReadOnlySqlTransaction),
        db.transaction(conn, CONFIG, readonly=True) as c,
    ):
        c.execute("UPDATE activities SET minutes=12")
    with db.transaction(conn, CONFIG) as c:
        baseline = c.execute("SELECT sum(minutes) n FROM activities").fetchone()
    text = encode(collect(conn, CONFIG, NOW))
    assert "forbidden" not in text and "telegram_user_id" not in text
    data = json.loads(text)
    assert data["system"]["builder"] == "Disabled"
    b = client()
    monkeypatch.setattr(web, "read_report", lambda: data)
    monkeypatch.setattr(db, "connect", Mock(side_effect=AssertionError))
    monkeypatch.setattr(subprocess, "run", Mock(side_effect=AssertionError))
    headers = signin(b)
    for key in VIEWS:
        r = b.get("/" + key, headers=headers)
        assert (
            r.status_code == 200
            and "Synthetic demo" not in r.text
            and "<script>" not in r.text
        )
        if key == "today":
            assert "&lt;script&gt;" in r.text
    with db.transaction(conn, CONFIG) as c:
        assert c.execute("SELECT sum(minutes) n FROM activities").fetchone() == baseline
        assert c.execute("SELECT count(*) n FROM outbox").fetchone()["n"] == 0
        assert activities.handle(c, "/version", NOW, CONFIG, 500)


def test_holiday_and_corrections(conn):
    seed(conn)
    with db.transaction(conn, CONFIG) as c:
        c.execute(
            "UPDATE holidays SET return_day=%s", (NOW.date() + timedelta(days=1),)
        )
        c.execute("UPDATE activities SET cancelled=true WHERE topic='receipts'")
    data = json.loads(encode(collect(conn, CONFIG, NOW)))
    assert data["away"] and not data["working"]
    html = page(data, "today", {}, True)
    assert "on holiday" in html and "Needs attention" not in html
    assert dividend(data["trials"])["net"] == -5
    assert "Evidence changed" in page(data, "progress", {}, True)
    assert "project board" not in [p["topic"] for p in data["options"]]


def test_double_trial_excluded():
    t = {"verified": True, "ids": [1, 2, 3], "gross": 30, "cost": 10}
    assert dividend([t, t])["net"] is None
    assert dividend([dict(t, verified=False)])["net"] is None


@pytest.mark.parametrize(
    "day,expected", [(date(2026, 3, 29), 1380), (date(2026, 10, 25), 1500)]
)
def test_clock_and_overlap(day, expected):
    start = review.bounds(day, CONFIG.zone) - timedelta(hours=1)
    end = review.bounds(day + timedelta(days=1), CONFIG.zone) + timedelta(hours=2)
    a = Activity(id=1, title="test", day=day, start_at=start, end_at=end)
    event = a.model_copy(
        update={"status": "PLANNED", "source_type": "calendar", "id": 2}
    )
    items = [
        a,
        a.model_copy(update={"id": 3}),
        event,
        event,
        Activity(title="loose", day=day, minutes=50),
        Activity(title="unknown", day=day),
        Activity(title="removed", day=day, minutes=50, cancelled=True),
        Activity(title="nested", day=day, minutes=25, relation="inside"),
        Activity(
            title="work",
            day=day,
            source_type="workday",
            status="OBSERVED",
            minutes=30,
            work_format="Meeting",
            useful_minutes=10,
        ),
        Activity(
            title="subset",
            day=day,
            source_type="workday",
            status="OBSERVED",
            minutes=20,
            work_subset="included",
        ),
        Activity(
            title="range",
            day=day,
            source_type="workday",
            status="OBSERVED",
            work_band="2–4 hours",
        ),
    ]
    result = allocation(items, day, day, CONFIG.zone)
    assert result["timed"] == result["scheduled"] == expected
    assert result["reported"] == result["meetings"] == 30 and result["useful"] == 10
    assert (
        result["overlaps"] == {1, 3}
        and result["floating"] == 50
        and result["unknown"] == 1
    )


def test_rank_and_protect():
    day = NOW.date()
    rows = [
        Activity(
            id=i,
            day=day,
            title=topic,
            topic=topic,
            category=category,
            minutes=60,
            automation=True,
        )
        for i, (topic, category) in enumerate(
            [
                ("family", "Family and relationships"),
                ("a", "Other"),
                ("b", "Other"),
                ("c", "Other"),
            ]
            * 3
        )
    ]
    ranked = rank(
        rows,
        day,
        CONFIG,
        {"c": {"status": "DEFERRED"}, "a": {"build": 120, "maintenance": 30}},
        set(),
    )
    assert ranked[0]["topic"] == "b" and len(ranked) == 3
    assert next(p for p in ranked if p["topic"] == "family")["action"] == "PROTECT"
    assert next(p for p in ranked if p["topic"] == "a")["score"] < 0


@pytest.mark.parametrize("key", PERIODS)
def test_dates(key):
    first, last = period(NOW.date(), {"period": key})
    assert first <= last <= NOW.date()
    with pytest.raises(ValueError):
        period(
            NOW.date(), {"period": "custom", "from": "1999-01-01", "to": "2000-01-01"}
        )


def test_ledger_files_rotate_independently(tmp_path, monkeypatch):
    old = tmp_path / "old"
    live = tmp_path / "live"
    release.copy_release(Path.cwd(), old)
    for name in release.files(old):
        if "ledger" in name or "landscape" in name:
            (old / name).unlink()
    release.copy_release(old, live)
    units = tmp_path / "units"
    shutil.copytree(live / "systemd", units)
    monkeypatch.setattr(release, "LIVE", live)
    monkeypatch.setattr(release, "UNITS", units)
    monkeypatch.setattr(release, "run", Mock())
    release.install(Path.cwd())
    assert (live / "app/ledger.css").is_file() and (
        live / "ledger/aurora-ledger.service"
    ).is_file()
    assert not list(units.glob("*ledger*"))
    release.install(old)
    assert release.files(old) == release.files(live)
    assert not (live / "app/ledger.css").exists()


def test_projection(conn):
    seed(conn)
    s = json.loads(encode(collect(conn, CONFIG, NOW)))
    assert dividend(s["trials"])["net"] == 75
    assert s["options"][0]["topic"] == "reporting"


def test_install_in_temporary_layout(tmp_path):
    live = tmp_path / "installed"
    release.copy_release(Path.cwd(), live)
    config = tmp_path / "config"
    units = tmp_path / "units"
    units.mkdir()
    script = live / "scripts/ledger_install.sh"
    # Model root-only host operations behind local stubs, run actual template installation.
    script.write_text(
        script.read_text()
        .replace("/etc/aurora-ledger", str(config))
        .replace("/etc/systemd/system", str(units))
        .replace("/opt/aurora", str(live))
        .replace("-o root -g root ", "")
    )
    (live / "scripts/common.sh").write_text("""
dry=false
root(){ return 0; }
managed(){ return 0; }
verify_managed_database(){ return 0; }
fail(){ exit 1; }
groupadd(){ touch group-created; }
getent(){ [[ $1 == group && -e group-created ]] && echo aurora-report:x:950:; }
systemctl(){ [[ $1 == daemon-reload ]] && touch reloaded; }
""")
    subprocess.run([script], cwd=live, check=True)
    assert (live / "reloaded").exists()
    env = config / "ledger.env"
    assert "LEDGER_ENABLED=false" in env.read_text()
    assert env.stat().st_mode & 0o777 == 0o600
    env.write_text("LEDGER_ENABLED=false\nLEDGER_PORT=9876\n")
    subprocess.run([script], cwd=live, check=True)
    assert "9876" in env.read_text()
    unit = units / "aurora-ledger.service"
    assert "DynamicUser=yes" in unit.read_text()
    assert "/etc/aurora/aurora.env" not in unit.read_text()
    unit.write_text("unmanaged")
    assert subprocess.run([script], cwd=live, check=False).returncode != 0
    assert unit.read_text() == "unmanaged"


def test_cost_and_date_selection(conn):
    seed(conn)
    data = json.loads(encode(collect(conn, CONFIG, NOW)))
    assert float(data["system"]["spent"]["month"]) == pytest.approx(0.276)
    assert float(data["system"]["spent"]["today"]) == pytest.approx(0.012)
    assert "4h 15m" in page(data, "time", {}, True)
    custom = {"period": "custom", "from": "2026-06-24", "to": "2026-06-25"}
    report = page(data, "time", custom, True)
    assert "Overlap" in report and "2–4 hours" in report
    assert "Overdue" not in page({**data, "away": True}, "today", {}, True)
