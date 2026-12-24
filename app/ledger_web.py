"""Loopback-only HTTP. No provider, database, subprocess or owner settings imports."""

import hashlib
import json
import os
import re
import secrets
import time
from collections import deque
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from .ledger_view import login, page

COOKIE = "__Host-ledger"
LIFETIME = 1800
REPORT = Path("/run/aurora-ledger/report.json")
HEADERS = {
    "Cache-Control": "private, no-store",
    "Pragma": "no-cache",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Content-Security-Policy": "default-src 'none'; style-src 'self'; img-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'",
}


def read_report():
    data = json.loads(REPORT.read_bytes())
    if not 0 <= time.time() - datetime.fromisoformat(data["stamp"]).timestamp() <= 300:
        raise ValueError
    return data


def application(port, digest=None, demo=None):
    if demo is None and not re.fullmatch("[a-f0-9]{64}", digest or ""):
        raise ValueError("Missing authentication")
    hosts = {f"localhost:{port}", f"127.0.0.1:{port}"}
    web = FastAPI(
        docs_url=None, redoc_url=None, openapi_url=None, redirect_slashes=False
    )
    sessions = {}
    failures = deque(maxlen=8)

    @web.middleware("http")
    async def protect(request: Request, call_next):
        host = request.headers.get("host")
        origin = request.headers.get("origin")
        try:
            if (
                host not in hosts
                or request.headers.get("sec-fetch-site", "none")
                not in ("none", "same-origin")
                or (origin or request.method == "POST")
                and origin != f"http://{host}"
            ):
                response = Response(status_code=403)
            else:
                response = await call_next(request)
        except Exception:
            response = HTMLResponse(
                "Ledger is temporarily unavailable. Check the local refresh service.",
                503,
            )
        response.headers.update(HEADERS)
        return response

    @web.post("/login")
    async def authenticate(request: Request):
        now = time.monotonic()
        if len(failures) == 8 and now - failures[0] < 60:
            return HTMLResponse(login("Try again in one minute."), 429)
        if (
            demo is not None
            or request.url.query
            or request.headers.get("content-type")
            != "application/x-www-form-urlencoded"
            or not 0 < int(request.headers.get("content-length", 0)) <= 256
        ):
            return Response(status_code=400)
        body = bytearray()
        async for part in request.stream():
            if len(body) + len(part) > 256:
                return Response(status_code=400)
            body.extend(part)
        key = parse_qs(body.decode("utf-8", "replace")).get("key", [""])[0]
        if not secrets.compare_digest(hashlib.sha256(key.encode()).hexdigest(), digest):
            failures.append(now)
            return HTMLResponse(login("Sign-in failed."), 401)
        failures.clear()
        token = secrets.token_urlsafe(32)
        if len(sessions) >= 8:
            del sessions[next(iter(sessions))]
        sessions[token] = now + LIFETIME
        response = RedirectResponse("/", 303)
        response.set_cookie(
            COOKIE,
            token,
            secure=True,
            httponly=True,
            samesite="strict",
            max_age=LIFETIME,
        )
        return response

    @web.post("/logout")
    async def logout(request: Request):
        sessions.pop(request.cookies.get(COOKIE), None)
        response = RedirectResponse("/", 303)
        response.delete_cookie(COOKIE, secure=True, httponly=True, samesite="strict")
        return response

    @web.get("/ledger.css")
    @web.get("/landscape.svg")
    def assets(request: Request):
        name = request.url.path[1:]
        return Response(
            Path(__file__).with_name(name).read_bytes(),
            media_type="text/css" if name == "ledger.css" else "image/svg+xml",
        )

    @web.get("/")
    @web.get("/{section}")
    async def dashboard(request: Request, section: str = "today"):
        if section not in (
            "today",
            "inbox",
            "time",
            "opportunities",
            "progress",
            "system",
        ):
            return Response(status_code=404)
        if (
            demo is None
            and sessions.get(request.cookies.get(COOKIE), 0) <= time.monotonic()
        ):
            return HTMLResponse(login(), 401)
        data = demo if demo is not None else read_report()
        try:
            return HTMLResponse(
                page(data, section, request.query_params, demo is not None)
            )
        except ValueError:
            return HTMLResponse(
                "Choose dates within the last 56 days. <a href='/time'>Back to Time</a>",
                400,
            )

    return web


def serve(demo=None):
    port = 8787
    digest = None
    if demo is None:
        if (
            os.getenv("LEDGER_ENABLED") != "true"
            or os.getenv("LEDGER_HOST", "127.0.0.1") != "127.0.0.1"
        ):
            raise SystemExit("Ledger disabled or invalid bind address")
        port = int(os.getenv("LEDGER_PORT", "8787"))
        digest = (
            (Path(os.environ["CREDENTIALS_DIRECTORY"]) / "digest").read_text().strip()
        )
    if not 1024 <= port <= 65535:
        raise SystemExit("Invalid port")
    uvicorn.run(
        application(port, digest, demo),
        host="127.0.0.1",
        port=port,
        proxy_headers=False,
        access_log=False,
        log_level="critical",
        server_header=False,
        ws="none",
        limit_concurrency=24,
    )


if __name__ == "__main__":
    serve()
