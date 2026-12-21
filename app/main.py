"""Optional inbound adapter. Run the worker for downstream processing."""

from hmac import compare_digest

from fastapi import FastAPI, HTTPException, Request

from . import db, telegram
from .config import Settings

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/")
def root():
    return {"status": "running"}


@app.post("/webhooks/telegram")
async def webhook(req: Request):
    try:
        cfg = Settings.load()
    except Exception:
        raise HTTPException(503)
    secret = cfg.webhook_secret.get_secret_value()
    if (
        cfg.transport != "webhook"
        or not secret
        or not compare_digest(
            req.headers.get("x-telegram-bot-api-secret-token", "").encode(),
            secret.encode(),
        )
    ):
        raise HTTPException(403)
    try:
        update = await req.json()
        with db.connect() as conn, db.transaction(conn, cfg) as c:
            telegram.ingest(c, [update], cfg, False)
    except Exception:
        raise HTTPException(503)
    return {"ok": True}
