import asyncio
import json
import logging
import subprocess
import sys
from time import time
from unittest.mock import AsyncMock

import httpx
import pytest

from app import db, polling, telegram, worker
from app.config import Settings

cfg = Settings(telegram_user_id=1001, telegram_bot_token="fake-secret")
secret = "https://fake-secret/private?owner=example@invalid.test Authorization: X\nmessage-body"


def test_settings(monkeypatch):
    assert cfg.telegram_poll_timeout == 25 and cfg.telegram_poll_read_timeout == 40
    for values in (
        {"telegram_poll_timeout": 36},
        {"telegram_poll_read_timeout": 29},
        {"telegram_poll_connect_timeout": 0},
        {"telegram_poll_keepalive": "bad"},
    ):
        with pytest.raises(ValueError):
            Settings(telegram_user_id=1, **values)
    monkeypatch.setenv("TELEGRAM_USER_ID", "1001")
    monkeypatch.setenv("TELEGRAM_POLL_KEEPALIVE", "false")
    monkeypatch.setattr("app.config.load_dotenv", lambda *args, **kwargs: None)
    assert not Settings.load().telegram_poll_keepalive


@pytest.mark.parametrize(
    "error,category",
    [
        (httpx.ReadTimeout, "read_timeout"),
        (httpx.ConnectTimeout, "connect_timeout"),
        (httpx.PoolTimeout, "pool_timeout"),
        (httpx.WriteTimeout, "write_timeout"),
        (httpx.ReadError, "read_error"),
        (httpx.WriteError, "write_error"),
        (httpx.ConnectError, "connect_error"),
        (httpx.RemoteProtocolError, "remote_protocol_error"),
        (httpx.ProxyError, "transport_error"),
        (ValueError, "value_error"),
        (KeyError, "key_error"),
    ],
)
def test_transport(error, category, caplog):
    stats = polling.Stats()
    stats.record(cfg, polling.Attempt("request", elapsed=2), error(secret))
    assert stats.last_category == category and stats.retry == 1
    assert "elapsed_seconds=2.00" in caplog.text
    assert not any(word in caplog.text for word in secret.split())


@pytest.mark.parametrize(
    "status,body,category,delay",
    [
        (400, {}, "bad_request", 1),
        (401, {}, "unauthorized", 1),
        (403, {}, "forbidden", 1),
        (409, {}, "conflict_consumer_or_webhook", 1),
        (429, {"parameters": {"retry_after": 91}}, "rate_limit", 91),
        (429, {"parameters": {"retry_after": secret}}, "rate_limit", 1),
        (502, None, "server_error", 1),
        (200, None, "invalid_json", 1),
        (200, {"ok": True}, "missing_field", 1),
        (200, {"ok": True, "result": [{}]}, "missing_field", 1),
        (200, {"ok": True, "result": [{"update_id": True}]}, "invalid_response", 1),
        (200, {"ok": True, "result": {}}, "invalid_response", 1),
        (
            200,
            {"ok": False, "error_code": 429, "parameters": {"retry_after": 7}},
            "rate_limit",
            7,
        ),
    ],
)
async def test_response(conn, status, body, category, delay, caplog):
    if body is not None:
        body.update(description=secret)
        if status >= 400:
            body.update(error_code=status)

    def reply(request):
        return httpx.Response(
            status, content=secret if body is None else json.dumps(body)
        )

    stats = polling.Stats()
    attempt = polling.Attempt()
    async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as client:
        with pytest.raises(polling.ResponseError) as caught:
            await worker.receive(conn, telegram.Bot(cfg, client), attempt=attempt)
    stats.record(cfg, attempt, caught.value)
    assert stats.retry == delay and stats.last_category == category
    assert f"http_status={status}" in caplog.text
    if body and status >= 400:
        assert f"telegram_code={status}" in caplog.text
    assert "fake-secret" not in caplog.text and "message-body" not in caplog.text
    with db.transaction(conn, cfg) as c:
        assert telegram.offset(c) == 0


def test_cli_logging():
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            """
from app.cli import configure_logging
import logging
configure_logging()
for name in ('httpx','httpcore.connection','httpcore.http11','asyncio'):
    logging.getLogger(name).error('fake-secret')
logging.getLogger('aurora').info('safe')
""",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stderr.strip() == "INFO:aurora:safe"


@pytest.mark.parametrize("alternating", [True, False])
async def test_cycles(conn, caplog, monkeypatch, alternating):
    caplog.set_level(logging.INFO, logger="aurora")
    now = 0
    monkeypatch.setattr(polling, "monotonic", lambda: now)
    monkeypatch.setattr(worker, "monotonic", lambda: now)
    stats = polling.Stats()
    warnings = []
    delays = []
    count = 0

    def reply(request):
        nonlocal now, count
        assert json.loads(request.content)["timeout"] == 25
        count += 1
        if alternating and count % 2:
            now += 25
            return httpx.Response(200, json={"ok": True, "result": []})
        now += 40 if alternating else 6
        warnings.append(now)
        raise httpx.ReadTimeout(secret)

    async def sleep(seconds):
        nonlocal now
        delays.append(seconds)
        if len(delays) == 9:
            raise asyncio.CancelledError
        now += seconds

    client = httpx.AsyncClient(transport=httpx.MockTransport(reply))
    monkeypatch.setattr(polling, "client", lambda cfg: client)
    monkeypatch.setattr(worker.asyncio, "sleep", sleep)
    with pytest.raises(asyncio.CancelledError):
        await worker.poll(conn, cfg, stats)
    assert client.is_closed
    assert warnings[-1] - warnings[-2] == 66
    assert "fake-secret" not in caplog.text
    if alternating:
        assert delays == [1] * 9
        assert caplog.text.count("polling recovered") == 8
        assert "interruption_seconds=66.00" in caplog.text
        assert caplog.text.count("successful_polls_since_failure=1") == 9
        assert stats.successes == 9 and stats.recoveries == 8
    else:
        assert delays == [1, 2, 4, 8, 16, 32, 60, 60, 60]
        assert "consecutive_failures=9 retry_seconds=60" in caplog.text
        assert "successful_polls_since_failure=0" in caplog.text
        assert not stats.recoveries and not stats.successes


async def test_shutdown_and_outbound(conn, monkeypatch):
    stop = asyncio.Event()
    blocked = asyncio.Event()

    async def hang(request):
        blocked.set()
        await asyncio.Future()

    client = httpx.AsyncClient(transport=httpx.MockTransport(hang))
    monkeypatch.setattr(polling, "client", lambda cfg: client)
    bot = telegram.Bot(cfg, None)
    bot.call = AsyncMock(return_value={"message_id": 1})
    with db.transaction(conn, cfg) as c:
        db.queue(c, "private")
    job = asyncio.create_task(worker.session(conn, bot, stop))
    await asyncio.wait_for(blocked.wait(), 2)
    stop.set()
    await asyncio.wait_for(job, 2)
    assert client.is_closed and bot.call.await_count == 1


async def test_backoff_delivery(conn, monkeypatch):
    failed = asyncio.Event()
    stop = asyncio.Event()

    async def fail(request):
        failed.set()
        raise httpx.ConnectError(secret)

    client = httpx.AsyncClient(transport=httpx.MockTransport(fail))
    monkeypatch.setattr(polling, "client", lambda cfg: client)
    bot = telegram.Bot(cfg, None)

    async def send(method, **kwargs):
        await failed.wait()
        assert method == "sendMessage"
        stop.set()

    bot.call = send
    with db.transaction(conn, cfg) as c:
        db.queue(c, "private")
    await asyncio.wait_for(worker.session(conn, bot, stop), 2)
    with db.transaction(conn, cfg) as c:
        assert c.execute("SELECT sent_at FROM outbox").fetchone()["sent_at"]
        assert "DEGRADED" in polling.status(c, cfg)
    assert client.is_closed


async def test_health_latency_and_replay(conn, caplog, monkeypatch):
    caplog.set_level(logging.INFO, logger="aurora")
    stats = polling.Stats()
    update = {
        "update_id": 14,
        "message": {
            "text": "/version",
            "date": int(time()) - 30,
            "from": {"id": 1001},
            "chat": {"id": 1001, "type": "private"},
        },
    }
    bot = telegram.Bot(cfg, None)
    bot.call = AsyncMock(return_value=[update])
    for _ in range(2):
        await worker.receive(conn, bot, stats=stats)
    assert stats.receipts == 1 and stats.receipt_sum >= 30
    assert bot.call.call_args.kwargs["offset"] == 15
    assert await worker.process(conn, bot)
    assert await worker.deliver(conn, bot, stats)
    assert not await worker.process(conn, bot)
    for key in (
        "external_lag",
        "ingest",
        "ready_wait",
        "processing",
        "outbox_age",
        "delivery",
        "external_total",
    ):
        assert key + "_seconds=" in caplog.text
    assert "/version" not in caplog.text
    stats.record(cfg, polling.Attempt(elapsed=40), httpx.ReadTimeout(secret))
    stats.save(conn, cfg)
    stats.record(cfg, polling.Attempt(elapsed=25))
    stats.save(conn, cfg)
    with db.transaction(conn, cfg) as c:
        assert telegram.offset(c) == 15
        summary = polling.status(c, cfg)
        assert (
            "OK" in summary and "50.0%" in summary and "mean request 32.50s" in summary
        )
        assert "recoveries 1" in summary and "last delivery none" not in summary
        assert "DISABLED" in polling.status(
            c, cfg.model_copy(update={"transport": "webhook"})
        )
        monkeypatch.setattr(polling, "time", lambda: time() + 1000)
        assert "STALE" in polling.status(c, cfg)


@pytest.mark.parametrize("reuse", [True, False])
async def test_stale_socket(reuse, monkeypatch):
    # Simulate a peer that drops a second request on the same TCP connection.
    monkeypatch.setenv("NO_PROXY", "*")
    connections = []

    async def peer(reader, writer):
        connections.append(writer)
        try:
            await reader.readuntil(b"\r\n\r\n")
            writer.write(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\n[]")
            await writer.drain()
            await reader.read(4096)
        finally:
            writer.close()
            await writer.wait_closed()

    config = cfg.model_copy(
        update={"telegram_poll_keepalive": reuse, "telegram_poll_connect_timeout": 10}
    )
    async with (
        await asyncio.start_server(peer, "127.0.0.1", 0) as server,
        polling.client(config) as client,
    ):
        url = f"http://127.0.0.1:{server.sockets[0].getsockname()[1]}/"
        assert client.timeout == httpx.Timeout(connect=10, read=40, write=40, pool=40)
        assert (await client.get(url)).json() == []
        if reuse:
            with pytest.raises(httpx.RemoteProtocolError):
                await client.get(url)
        assert (await client.get(url)).json() == []
        assert len(connections) == 2
    assert client.is_closed


async def test_ingestion_rollback_and_redaction(conn, caplog, monkeypatch):
    def fail(c, updates, cfg):
        c.execute(
            "INSERT INTO integration_sync_state(user_id,name,cursor_value) VALUES(aurora_uid(),'poll',99)"
        )
        raise KeyError(secret)

    monkeypatch.setattr(telegram, "ingest", fail)
    bot = telegram.Bot(cfg, None)
    bot.call = AsyncMock(return_value=[{"update_id": 98}])
    attempt = polling.Attempt()
    with pytest.raises(KeyError) as caught:
        await worker.receive(conn, bot, attempt=attempt)
    polling.Stats().record(cfg, attempt, caught.value)
    assert "stage=ingestion" in caplog.text and "http_status=200" in caplog.text
    assert "example@" not in caplog.text
    with db.transaction(conn, cfg) as c:
        assert telegram.offset(c) == 0


def test_periodic_health(conn, monkeypatch):
    now = 0
    monkeypatch.setattr(polling, "monotonic", lambda: now)
    stats = polling.Stats()
    stats.save(conn, cfg)
    for now in range(1, 61):
        stats.record(cfg, polling.Attempt(elapsed=1))
        stats.save(conn, cfg)
    with db.transaction(conn, cfg) as c:
        assert "successful 1 " in polling.status(c, cfg)
    now += 1
    stats.save(conn, cfg)
    with db.transaction(conn, cfg) as c:
        assert "successful 60 " in polling.status(c, cfg)
        c.execute(
            "UPDATE user_preferences SET value=%s WHERE key=':poll_health'", (secret,)
        )
        assert "invalid snapshot" in polling.status(c, cfg)


async def test_multiple_errors_one_recovery(caplog):
    caplog.set_level(logging.INFO, logger="aurora")
    stats = polling.Stats()
    for error in [
        httpx.ReadTimeout(secret),
        httpx.ConnectTimeout(secret),
        None,
        None,
        httpx.ReadTimeout(secret),
    ]:
        stats.record(cfg, polling.Attempt("request", elapsed=1), error)
    assert stats.retry == 1 and stats.consecutive == 1
    assert caplog.text.count("polling recovered") == 1
    assert "failures=2 interruption_seconds=" in caplog.text
    assert "previous_failure=connect_timeout" in caplog.text
    assert "successful_polls_since_failure=2" in caplog.text


async def test_webhook_does_not_poll(conn, monkeypatch):
    def forbidden(*args):
        pytest.fail("unexpected poller")

    monkeypatch.setattr(polling, "client", forbidden)
    bot = telegram.Bot(cfg.model_copy(update={"transport": "webhook"}), None)
    stop = asyncio.Event()
    stop.set()
    await worker.session(conn, bot, stop)


async def test_loop_delay(monkeypatch, caplog):
    clock = iter([0, 3.5, 4])
    monkeypatch.setattr(worker, "monotonic", lambda: next(clock))
    monkeypatch.setattr(
        worker.asyncio, "sleep", AsyncMock(side_effect=[None, asyncio.CancelledError])
    )
    with pytest.raises(asyncio.CancelledError):
        await worker.monitor_loop()
    assert "lag_seconds=2.50" in caplog.text
