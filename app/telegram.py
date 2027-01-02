import re
from datetime import UTC, datetime
from urllib.parse import urlsplit

from psycopg.types.json import Jsonb

from . import ai, polling


class Bot:
    def __init__(self, cfg, client):
        token = cfg.telegram_bot_token.get_secret_value()
        if not token:
            raise ValueError("Missing bot credential")
        self.api = "https://api.telegram.org/bot" + token + "/"
        self.files = "https://api.telegram.org/file/bot" + token + "/"
        self.client = client
        self.cfg = cfg

    async def call(self, method, **payload):
        if method == "getUpdates":
            return polling.decode(
                await self.client.post(self.api + method, json=payload)
            )
        response = await self.client.post(self.api + method, json=payload, timeout=40)
        data = response.raise_for_status().json()
        if not data.get("ok"):
            raise ValueError("Telegram failure")
        return data["result"]

    async def status(self):
        data = await self.call("getWebhookInfo")
        host = urlsplit(data.get("url", "")).hostname or ""
        if not re.fullmatch(r"[a-zA-Z0-9.-]*", host) or len(host) > 253:
            host = "redacted"
        return f"Webhook active={bool(data.get('url'))} hostname={host or '-'} pending={int(data.get('pending_update_count', 0))} error_recorded={bool(data.get('last_error_date'))}"

    async def voice(self, conn, ref, file_id):
        if not self.cfg.voice_enabled:
            return None
        info = await self.call("getFile", file_id=file_id)
        path = info["file_path"]
        if (
            not re.fullmatch(r"voice/[\w-]+\.(oga|ogg)", path)
            or info.get("file_size", 0) > self.cfg.voice_bytes
        ):
            raise ValueError
        buf = bytearray()
        async with self.client.stream("GET", self.files + path, timeout=25) as resp:
            resp.raise_for_status()
            async for chunk in resp.aiter_bytes(65536):
                if len(buf) + len(chunk) > self.cfg.voice_bytes:
                    raise ValueError
                buf.extend(chunk)
        audio = await ai.convert(bytes(buf), self.cfg.voice_seconds)
        return (await ai.request(conn, self.cfg, f"voice:{ref}", audio=audio))["text"]


def allowed(update, cfg):
    cb = update.get("callback_query")
    if cb is not None and not isinstance(cb, dict):
        return None
    msg = cb.get("message") if cb is not None else update.get("message")
    if not isinstance(msg, dict):
        return None
    chat, sender = msg.get("chat"), (cb if cb is not None else msg).get("from")
    if not isinstance(chat, dict) or not isinstance(sender, dict):
        return None
    if (
        chat.get("type") != "private"
        or sender.get("is_bot")
        or not all(
            type(x) is int and x == cfg.telegram_user_id
            for x in (chat.get("id"), sender.get("id"))
        )
    ):
        return None
    if cb is not None:
        if (
            isinstance(cb.get("data"), str)
            and (
                cfg.workday_enabled
                and re.fullmatch(r"wd:\d{4}-\d\d-\d\d:[a-f0-9]{16}:\d{1,2}", cb["data"])
                or re.fullmatch(r"au:[a-f0-9]{24}:[0-9]{1,2}", cb["data"])
                and type(msg.get("message_id")) is int
                and 0 < msg["message_id"] < 2**63
            )
            and isinstance(cb.get("id"), str)
            and re.fullmatch(r"[\w-]{1,128}", cb["id"])
        ):
            if cb["data"].startswith("au:"):
                return {
                    "callback": cb["data"],
                    "callback_id": cb["id"],
                    "message_id": msg["message_id"],
                }
            return {"callback": cb["data"], "callback_id": cb["id"]}
        return None
    if (
        isinstance(msg.get("text"), str)
        and 0 < len(msg["text"]) <= 4096
        and "\x00" not in msg["text"]
    ):
        return {"text": msg["text"]}
    v = msg.get("voice")
    if (
        isinstance(v, dict)
        and isinstance(v.get("file_id"), str)
        and re.fullmatch("[a-zA-Z0-9_-]{1,512}", v["file_id"])
        and type(v.get("duration")) is int
        and 0 < v["duration"] <= cfg.voice_seconds
        and type(v.get("file_size", 0)) is int
        and 0 <= v.get("file_size", 0) <= cfg.voice_bytes
    ):
        return {"voice": v["file_id"]}
    return {"unsupported": True}


def ingest(c, updates, cfg, poll=True):
    inserted = []
    for u in updates:
        if not isinstance(u, dict) or type(u.get("update_id")) is not int:
            continue
        uid = u["update_id"]
        if "edited_message" in u and allowed({"message": u["edited_message"]}, cfg):
            mid = u["edited_message"].get("message_id")
            if type(mid) is int:
                c.execute(
                    """UPDATE conversation_turns SET subject=subject-'ui'-'keyboard'-'idea_draft'-'draft_info'-'privacy_offer'-'profile_draft' WHERE incoming_id=%s AND subject ?| array['idea_draft','profile_draft']""",
                    (mid,),
                )
                c.execute(
                    """UPDATE personal_logs SET payload=payload || '{"edited":true}' WHERE payload->>'incoming'=%s""",
                    (str(mid),),
                )
            payload = None
        else:
            payload = allowed(u, cfg)
        if payload:
            msg = u.get("message", {}) if "callback" not in payload else {}
            if any(
                k in msg
                for k in ("forward_origin", "forward_date", "via_bot", "external_reply")
            ):
                payload["imported"] = True
            for key, value in [
                ("incoming", msg.get("message_id")),
                (
                    "reply",
                    (msg.get("reply_to_message") or {}).get("message_id")
                    if isinstance(msg.get("reply_to_message"), dict)
                    else None,
                ),
            ]:
                if type(value) is int and 0 < value < 2**63:
                    payload[key] = value
            try:
                stamp = datetime.fromtimestamp(msg["date"], UTC)
            except (ValueError, OverflowError, KeyError, TypeError, OSError):
                stamp = datetime.now(UTC)
                payload["missing_stamp"] = True
            result = c.execute(
                """INSERT INTO personal_logs(user_id,update_id,payload,received)
                VALUES(aurora_uid(),%s,%s,%s) ON CONFLICT DO NOTHING""",
                (uid, Jsonb(payload), stamp),
            )
            if result.rowcount:
                inserted.append(
                    None if payload.get("missing_stamp") else stamp.timestamp()
                )
        if poll:
            c.execute(
                """INSERT INTO integration_sync_state(user_id,name,cursor_value)
              VALUES(aurora_uid(),'poll',%s) ON CONFLICT(user_id,name) DO UPDATE SET
              cursor_value=CASE WHEN integration_sync_state.updated_at <= now()-interval '6 days' THEN excluded.cursor_value ELSE greatest(integration_sync_state.cursor_value,excluded.cursor_value) END,updated_at=now()""",
                (uid + 1,),
            )

    return inserted


def offset(c):
    row = c.execute(
        "SELECT cursor_value FROM integration_sync_state WHERE name='poll' AND updated_at>now()-interval '6 days'"
    ).fetchone()
    return row["cursor_value"] if row else 0


def next_message(body: str) -> tuple[str, str]:
    """Take one plain-text message, counting supplementary characters as two units."""
    units = 0
    for end, char in enumerate(body):
        units += 2 if ord(char) > 0xFFFF else 1
        if units > 4096:
            break
    else:
        return body, ""

    # Prefer paragraphs, lines and words without producing tiny fragments.
    for separator in ("\n\n", "\n", " "):
        boundary = body.rfind(separator, end // 2, end)
        if boundary != -1:
            end = boundary + len(separator)
            break
    return body[:end], body[end:]
