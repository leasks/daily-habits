import json
from datetime import timedelta
from email.utils import format_datetime
from types import SimpleNamespace

import pytest

from app import db, email_sync, mail_schema, mailopoly
from app.passive_demo import NOW, PERSONAL, Index, message, settings

account = PERSONAL[0]
cfg = settings(mailopoly_allowed_accounts=account)
day = NOW.date()


def normal(**patch):
    row = message(account, "stable", "private") | patch
    return email_sync.normalise(row, account, day, day, cfg)


@pytest.mark.parametrize(
    "stamp",
    [
        NOW.isoformat(),
        NOW.isoformat().replace("+00:00", "Z"),
        "2026-06-12T17:30:00+01:00",
        format_datetime(NOW),
        int(NOW.timestamp()),
        int(NOW.timestamp() * 1000),
    ],
)
def test_formats(stamp):
    msg = normal(date=stamp, extra={"unknown": True})
    assert msg.date == NOW and msg.email_id == "stable" and msg.source == "email"


@pytest.mark.parametrize(
    "value",
    [
        None,
        True,
        0,
        12345678901,
        1.1,
        "2026-06-12",
        "2026-06-12T16:30:00",
        "2026-06-12T16:30:00-00:00",
        "2026-02-30T16:30:00Z",
        "12 Jun 2026 16:30:00 -0000",
        "bad",
        {},
        (NOW - timedelta(days=1)).isoformat(),
    ],
)
def test_ambiguous_or_invalid(value):
    with pytest.raises(mailopoly.CoverageError):
        normal(date=value, received_at=NOW.isoformat(), updated_at=NOW.isoformat())


@pytest.mark.parametrize(
    "patch",
    [
        {"source": None, "channel": "email"},
        {"source": None, "metadata": {"source": "email"}},
        {"channel": "slack"},
        {"source": "whatsapp"},
        {"source": "teams"},
        {"app_context": {}},
        {"account": PERSONAL[1]},
        {"email_id": " "},
        {"is_email": False},
        {"result_source": "provider"},
    ],
)
def test_no_implicit_channel_or_account(patch):
    with pytest.raises(mailopoly.CoverageError):
        normal(**patch)


def response(structured, text):
    return SimpleNamespace(
        structuredContent=structured,
        content=[SimpleNamespace(type="text", text=json.dumps(text))],
    )


@pytest.mark.parametrize(
    "change",
    [
        {"email_id": "another"},
        {"received_at": NOW.isoformat()},
        {"read": 1},
        {"source": "teams"},
    ],
)
def test_conflict(change, capsys):
    row = message(account, "private", "private", read=True)
    result = response({"results": [row]}, {"results": [row | change]})
    with pytest.raises(mailopoly.CoverageError):
        mail_schema.decode(
            result, lambda obj, texts: mail_schema.inspect_result(None, obj, texts)
        )
    out = capsys.readouterr().out
    assert "Representations conflict · True" in out
    assert "another" not in out and "private" not in out and account not in out
    assert "Schemas differ · " + str("received_at" in change or "read" in change) in out


@pytest.mark.parametrize("extra", [False, True])
def test_diagnostic_privacy(extra, capsys):
    malicious = [
        "Jane_Smith",
        "jane@example.invalid",
        "token_private",
        "KEY123",
        "https://private.invalid",
        "a\nPASS",
        "deadbeefdeadbeef",
        "123456789",
        "private_name",
    ]
    obj = {
        "total_count": 1,
        "indexed_history_start": "private",
        "results": [
            {
                "metadata": {
                    "delivery_timestamp": NOW.isoformat(),
                    "internalDate": NOW.isoformat(),
                    "channel": "private",
                },
                "source": "email",
                "snippet": "private",
                "to": account,
                **dict.fromkeys(malicious, "private"),
            }
        ],
    }
    schema = {
        "properties": {
            "results": {
                "items": {
                    "properties": {
                        "source": {
                            "type": "string",
                            "description": "private",
                            "examples": [account],
                        },
                        "Jane_Smith": {"type": "private"},
                    }
                }
            }
        }
    }
    mail_schema.advertised_schema(schema, extra)
    assert (
        mail_schema.decode(
            response(obj, obj),
            lambda obj, texts: mail_schema.inspect_result(schema, obj, texts, extra),
        )
        == obj
    )
    assert mail_schema.decode(response(None, obj)) == obj
    out = capsys.readouterr().out
    for v in malicious + ["private", account, NOW.isoformat()]:
        assert v not in out
    assert ("delivery_timestamp" in out) == extra
    assert "metadata.internalDate str ISO 8601 · aware" in out
    assert "explicit email" in out and "Textual JSON present · True" in out
    assert "Advertised row field set matches structured · False" in out


def test_duplicate_json_key():
    result = response(None, {})
    result.content[0].text = '{"source":"slack","source":"email"}'
    with pytest.raises(mailopoly.CoverageError):
        mail_schema.decode(result)


async def test_rejected_page_preserves_checkpoint(conn):
    idx = Index([message(account, "stable", "Please confirm school arrangements")])
    await email_sync.sync(conn, cfg, NOW, fixture=idx)
    with db.transaction(conn, cfg) as c:
        before = email_sync.progress(c, account)
        assert before["checkpoint"] == NOW
    idx.rows.append(message(account, "bad", "School", source=None, date=None))
    with pytest.raises(mailopoly.CoverageError):
        await email_sync.sync(conn, cfg, NOW + timedelta(minutes=30), fixture=idx)
    with db.transaction(conn, cfg) as c:
        after = email_sync.progress(c, account)
        assert (
            after["checkpoint"] == before["checkpoint"]
            and after["page_offset"] == before["page_offset"]
        )
        assert len(c.execute("SELECT * FROM email_sources").fetchall()) == 1
