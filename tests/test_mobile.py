import hashlib

import pytest
from fastapi.testclient import TestClient

from app import ledger_web as web

ORIGIN = "https://mini.example.ts.net"
KEY = hashlib.sha256(b"fixture").hexdigest()


@pytest.mark.parametrize(
    "bad",
    [
        "http://mini.example.ts.net",
        "https://*.example.ts.net",
        ORIGIN + "/",
        ORIGIN + ".com",
        ORIGIN + ":443",
    ],
)
def test_invalid(monkeypatch, bad):
    monkeypatch.setenv("LEDGER_REMOTE_ENABLED", "true")
    monkeypatch.setenv("LEDGER_EXTERNAL_ORIGIN", bad)
    with pytest.raises(ValueError):
        web.application(8787, KEY)


def test_mobile(monkeypatch):
    assert (
        TestClient(web.application(8787, KEY), base_url=ORIGIN).get("/").status_code
        == 403
    )
    monkeypatch.setenv("LEDGER_REMOTE_ENABLED", "true")
    monkeypatch.setenv("LEDGER_EXTERNAL_ORIGIN", ORIGIN)
    client = TestClient(
        web.application(8787, KEY), base_url=ORIGIN, follow_redirects=False
    )
    assert (
        client.get(
            "/",
            headers={"X-Forwarded-Host": "localhost", "Tailscale-User-Login": "fake"},
        ).status_code
        == 401
    )
    assert (
        client.get(
            "/", headers={"host": "evil", "X-Forwarded-Host": ORIGIN[8:]}
        ).status_code
        == 403
    )
    for origin in ("null", "http://localhost:8787", ORIGIN + ".com"):
        assert (
            client.post(
                "/login", headers={"Origin": origin}, data={"key": "fixture"}
            ).status_code
            == 403
        )
    h = {"Origin": ORIGIN}
    r = client.post("/login", headers=h, data={"key": "fixture"})
    assert r.status_code == 303 and "Max-Age=7200" in r.headers["set-cookie"]
    assert client.get("/board").status_code == 503
    assert client.get("/manifest.webmanifest").json()["display"] == "standalone"
    assert client.get("/aurora192.png").headers["content-type"] == "image/png"
    assert client.post("/logout", headers=h).status_code == 303
    assert client.get("/board").status_code == 401
