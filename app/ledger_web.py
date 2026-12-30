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
    "Content-Security-Policy": "default-src 'none'; manifest-src 'self'; style-src 'self'; img-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'",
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
    remote = None
    lifetime = LIFETIME
    if demo is None and os.getenv("LEDGER_REMOTE_ENABLED") == "true":
        origin = os.getenv("LEDGER_EXTERNAL_ORIGIN", "")
        label = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
        if not re.fullmatch(rf"https://{label}\.{label}\.ts\.net", origin):
            raise ValueError("Expected one private HTTPS machine origin")
        remote = origin[8:]
        hosts.add(remote)
        lifetime = int(os.getenv("LEDGER_REMOTE_SESSION_MINUTES", "120")) * 60
        if not 300 <= lifetime <= 7200:
            raise ValueError("Expected 5 to 120 minutes")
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
                or len(request.headers.getlist("host")) != 1
                or len(request.headers.getlist("origin")) > 1
                or request.headers.get("sec-fetch-site", "none")
                not in ("none", "same-origin")
                or (origin is not None or request.method == "POST")
                and origin
                != (f"https://{host}" if host == remote else f"http://{host}")
            ):
                response = Response(status_code=403)
            else:
                response = await call_next(request)
        except Exception:
            response = HTMLResponse(
                "Ledger is temporarily unavailable. Check your private connection and the Ledger refresh service.",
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
        host = request.headers["host"]
        ttl = lifetime if host == remote else LIFETIME
        sessions[(host, token)] = now + ttl
        response = RedirectResponse("/", 303)
        response.set_cookie(
            COOKIE,
            token,
            secure=True,
            httponly=True,
            samesite="strict",
            max_age=ttl,
        )
        return response

    @web.post("/logout")
    async def logout(request: Request):
        sessions.pop((request.headers["host"], request.cookies.get(COOKIE)), None)
        response = RedirectResponse("/", 303)
        response.delete_cookie(COOKIE, secure=True, httponly=True, samesite="strict")
        return response

    @web.get("/manifest.webmanifest")
    def manifest():
        return Response(
            json.dumps(
                {
                    "name": "Aurora Ledger",
                    "short_name": "Aurora",
                    "start_url": "/",
                    "display": "standalone",
                    "theme_color": "#103a34",
                    "background_color": "#f6f7f3",
                    "icons": [
                        {
                            "src": f"/aurora{size}.png",
                            "sizes": f"{size}x{size}",
                            "type": "image/png",
                        }
                        for size in (192, 512)
                    ],
                }
            ),
            media_type="application/manifest+json",
        )

    @web.get("/aurora192.png")
    @web.get("/aurora512.png")
    @web.get("/ledger.css")
    @web.get("/landscape.svg")
    def assets(request: Request):
        name = request.scope["route"].path[1:]
        if name.endswith(".png"):
            return Response(
                Path(__file__).with_name(name).read_bytes(), media_type="image/png"
            )
        return Response(
            Path(__file__).with_name(name).read_bytes(),
            media_type="text/css" if name == "ledger.css" else "image/svg+xml",
        )

    @web.get("/")
    @web.get("/{section}")
    async def dashboard(request: Request, section: str = "today"):
        if section not in (
            "today",
            "board",
            "inbox",
            "time",
            "opportunities",
            "portfolio",
            "progress",
            "system",
        ):
            return Response(status_code=404)
        if (
            demo is None
            and sessions.get((request.headers["host"], request.cookies.get(COOKIE)), 0)
            <= time.monotonic()
        ):
            return HTMLResponse(
                login(
                    "Session ended. Sign in again."
                    if request.cookies.get(COOKIE)
                    else ""
                ),
                401,
            )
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
