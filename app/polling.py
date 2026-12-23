"""Single-consumer Telegram polling diagnostics. Never format a request or error."""

import json
import logging
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime
from time import monotonic, time

import httpx
import psycopg

from . import db, memory

log = logging.getLogger("aurora")


def client(cfg):
    return httpx.AsyncClient(
        limits=httpx.Limits(
            max_connections=1,
            max_keepalive_connections=int(cfg.telegram_poll_keepalive),
        ),
        timeout=httpx.Timeout(
            connect=cfg.telegram_poll_connect_timeout,
            read=cfg.telegram_poll_read_timeout,
            write=40,
            pool=40,
        ),
    )


CODES = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    409: "conflict_consumer_or_webhook",
    429: "rate_limit",
}
ERRORS = {
    httpx.ReadTimeout: "read_timeout",
    httpx.ConnectTimeout: "connect_timeout",
    httpx.WriteTimeout: "write_timeout",
    httpx.PoolTimeout: "pool_timeout",
    httpx.ConnectError: "connect_error",
    httpx.ReadError: "read_error",
    httpx.WriteError: "write_error",
    httpx.RemoteProtocolError: "remote_protocol_error",
    httpx.CloseError: "transport_error",
    httpx.ProxyError: "transport_error",
    httpx.LocalProtocolError: "transport_error",
    httpx.UnsupportedProtocol: "transport_error",
    httpx.TransportError: "transport_error",
    httpx.DecodingError: "decoding_error",
    httpx.HTTPError: "http_error",
    ValueError: "value_error",
    KeyError: "key_error",
    psycopg.Error: "database_error",
}


class ResponseError(ValueError):
    def __init__(self, category, status, code=None, retry=0):
        super().__init__(category)
        self.category, self.status, self.code, self.retry = (
            category,
            status,
            code,
            retry,
        )


def decode(response):
    status = response.status_code
    try:
        data = response.json()
    except (ValueError, RecursionError) as exc:
        if response.is_success:
            raise ResponseError("invalid_json", status) from exc
        data = {}
    if not isinstance(data, dict):
        if response.is_success:
            raise ResponseError("invalid_response", status)
        data = {}
    code = data.get("error_code")
    if type(code) is not int or not 400 <= code <= 599:
        code = None
    if not response.is_success or data.get("ok") is False:
        effective = code if response.is_success else status
        params = data.get("parameters")
        retry = params.get("retry_after") if isinstance(params, dict) else None
        if effective != 429 or type(retry) is not int or not 0 < retry <= 2**31 - 1:
            retry = 0
        category = CODES.get(
            effective,
            "server_error" if effective and effective >= 500 else "telegram_error",
        )
        raise ResponseError(category, status, code, retry)
    if "ok" not in data or "result" not in data:
        raise ResponseError("missing_field", status)
    if data["ok"] is not True or not isinstance(data["result"], list):
        raise ResponseError("invalid_response", status)
    for item in data["result"]:
        if isinstance(item, dict) and "update_id" not in item:
            raise ResponseError("missing_field", status)
        if (
            not isinstance(item, dict)
            or type(item["update_id"]) is not int
            or not 0 <= item["update_id"] < 2**63 - 1
        ):
            raise ResponseError("invalid_response", status)
    return data["result"]


@dataclass
class Attempt:
    stage: str = "offset"
    started: float = field(default_factory=lambda: monotonic())
    elapsed: float | None = None
    status: int | None = None


@dataclass
class Stats:
    since: float = field(default_factory=lambda: time())
    successes: int = 0
    errors: Counter = field(default_factory=Counter)
    consecutive: int = 0
    between: int = 0
    recoveries: int = 0
    last_category: str = "none"
    last_success: float = 0
    last_receipt: float = 0
    last_delivery: float = 0
    retry: int = 0
    duration: float = 0
    samples: int = 0
    receipt_sum: float = 0
    receipts: int = 0
    last_ok_clock: float | None = None
    interrupted: float = 0
    saved: float | None = None

    def record(self, cfg, attempt, error=None):
        now = monotonic()
        if attempt.elapsed is not None:
            self.duration += attempt.elapsed
            self.samples += 1
        if error is None:
            if not self.successes:
                self.saved = None
            if self.consecutive:
                self.recoveries += 1
                log.info(
                    "Telegram polling recovered failures=%d interruption_seconds=%.2f recovered_at=%s previous_failure=%s",
                    self.consecutive,
                    now - self.interrupted,
                    datetime.now(UTC).isoformat(),
                    self.last_category,
                )
                self.saved = None
            self.last_success = time()
            self.last_ok_clock = now
            self.consecutive = self.retry = 0
            self.successes += 1
            self.between += 1
            return
        code = None
        retry = 0
        kind = next((t for t in ERRORS if isinstance(error, t)), Exception)
        name = kind.__name__
        category = ERRORS.get(kind, "unexpected")
        if isinstance(error, httpx.DecodingError):
            attempt.stage = "decoding"
        if isinstance(error, ResponseError):
            category, attempt.status, code, retry = (
                error.category,
                error.status,
                error.code,
                error.retry,
            )
            name = "ResponseError"
            if category == "invalid_json":
                attempt.stage = "decoding"
                name = (
                    "JSONDecodeError"
                    if isinstance(error.__cause__, json.JSONDecodeError)
                    else "ValueError"
                )
            elif category in ("missing_field", "invalid_response", "telegram_error"):
                attempt.stage = "validation"
        if not self.consecutive:
            self.interrupted = attempt.started
            self.saved = None
        if retry > 60:
            self.saved = None
        self.consecutive += 1
        self.retry = max(retry, min(60, 2 ** min(self.consecutive - 1, 6)))
        self.last_category = category
        self.errors[category] += 1
        age = "-" if self.last_ok_clock is None else f"{now - self.last_ok_clock:.2f}"
        log.warning(
            "Telegram polling failed category=%s exception=%s stage=%s http_status=%s telegram_code=%s elapsed_seconds=%s attempt_seconds=%.2f telegram_timeout=%d http_read_timeout=%d http_connect_timeout=%d http_write_timeout=40 http_pool_timeout=40 consecutive_failures=%d retry_seconds=%d since_success_seconds=%s successful_polls_since_failure=%d keepalive=%s",
            category,
            name,
            attempt.stage,
            attempt.status or "-",
            code or "-",
            "-" if attempt.elapsed is None else f"{attempt.elapsed:.2f}",
            now - attempt.started,
            cfg.telegram_poll_timeout,
            cfg.telegram_poll_read_timeout,
            cfg.telegram_poll_connect_timeout,
            self.consecutive,
            self.retry,
            age,
            self.between,
            str(cfg.telegram_poll_keepalive).lower(),
        )
        self.between = 0

    def save(self, conn, cfg):
        now = monotonic()
        if self.saved is not None and now - self.saved < 60:
            return
        snapshot = dict(vars(self), as_of=time(), keepalive=cfg.telegram_poll_keepalive)
        for key in ("last_ok_clock", "interrupted", "saved"):
            del snapshot[key]
        with db.transaction(conn, cfg) as c:
            c.execute(
                """INSERT INTO user_preferences(user_id,key,value) VALUES(aurora_uid(),':poll_health',%s)
                ON CONFLICT(user_id,key) DO UPDATE SET value=excluded.value""",
                (json.dumps(snapshot),),
            )
        self.saved = now


def status(c, cfg):
    if cfg.transport != "polling":
        return "Telegram polling DISABLED (webhook)"
    raw = memory.pref(c, "poll_health")
    if not raw:
        return f"Telegram polling UNKNOWN · configured keepalive={cfg.telegram_poll_keepalive}"
    try:
        return render(json.loads(raw), cfg)
    except (ValueError, KeyError, TypeError, OverflowError, AttributeError, OSError):
        return "Telegram polling UNKNOWN · invalid snapshot"


def render(s, cfg):
    categories = (
        set(CODES.values())
        | set(ERRORS.values())
        | {
            "unexpected",
            "server_error",
            "invalid_response",
            "missing_field",
            "telegram_error",
            "invalid_json",
        }
    )
    if not set(s["errors"]) <= categories or s["last_category"] not in categories | {
        "none"
    }:
        raise ValueError
    for key in (
        "successes",
        "consecutive",
        "retry",
        "recoveries",
        "receipts",
        "samples",
    ):
        if type(s[key]) is not int:
            raise ValueError
    if type(s["keepalive"]) is not bool or not all(
        type(v) is int for v in s["errors"].values()
    ):
        raise ValueError

    def stamp(t):
        return (
            datetime.fromtimestamp(t, UTC).strftime("%Y-%m-%d %H:%M:%SZ")
            if t
            else "none"
        )

    failed = sum(s["errors"].values())
    total = s["successes"] + failed
    rate = f"{100 * s['successes'] / total:.1f}%" if total else "unknown"
    mean = f"{s['duration'] / s['samples']:.2f}s" if s["samples"] else "-"
    lag = f"{s['receipt_sum'] / s['receipts']:.2f}s" if s["receipts"] else "-"
    age = f"{int(time() - s['last_success'])}s ago" if s["last_success"] else "unknown"
    state = "DEGRADED" if s["consecutive"] else "OK" if total else "STARTING"
    if (
        time() - s["as_of"]
        > 60
        + max(s["retry"], 60)
        + cfg.telegram_poll_read_timeout
        + cfg.telegram_poll_connect_timeout
    ):
        state = "STALE"
    return (
        f"Telegram polling {state} · keepalive={s['keepalive']} · snapshot {stamp(s['as_of'])}\n"
        f"Last success {stamp(s['last_success'])} ({age}) · last failure {s['last_category']} · consecutive {s['consecutive']} · retry {s['retry']}s\n"
        f"Session since {stamp(s['since'])} · successful {s['successes']} · failed {failed} · success {rate} · mean request {mean} · recoveries {s['recoveries']} · categories {dict(s['errors'])}\n"
        f"Last receipt {stamp(s['last_receipt'])} · mean external lag {lag} ({s['receipts']} samples) · last delivery {stamp(s['last_delivery'])}"
    )
