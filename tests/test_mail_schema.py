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


def observed_row(**extra):
    row = message(account, "stable", "Please confirm school arrangements", read=False)
    row["timestamp_received"] = row.pop("date")
    del row["source"]
    return row | extra


opted = settings(
    mailopoly_allowed_accounts=account, mailopoly_email_only_account=account.upper()
)


def test_operator_compatibility():
    row = observed_row()
    envelope = {
        "results": [row],
        "indexed_history_start": day.isoformat(),
        "coverage_note": "Indexed window",
        "total_count": 1,
        "offset": 0,
    }
    both = response(envelope | {"coverage": None, "next_call": None}, envelope)
    data = mail_schema.decode(both)
    report = {}
    messages, count = email_sync.validate(
        data, account, day, day, 0, 1, opted, report=report
    )
    assert count == 1 and messages[0].source == "assumed_email"
    assert messages[0].date == NOW and messages[0].email_id == "stable"
    assert report["Email channel identity"] == "ASSUMED"
    assert report["Timestamp mapping"] == "PASS"
    assert (
        email_sync.normalise(row | {"source": "email"}, account, day, day, cfg).source
        == "email"
    )
    for settings_to_test in (
        cfg,
        opted.model_copy(update={"mailopoly_email_only_account": PERSONAL[1]}),
    ):
        with pytest.raises(mailopoly.CoverageError):
            email_sync.validate(data, account, day, day, 0, 1, settings_to_test)


@pytest.mark.parametrize(
    "extra",
    [
        {"source": None},
        {"source": "teams"},
        {"source": ""},
        {"channel": "whatsapp"},
        {"app_context": {}},
        {"metadata": {"source": "slack"}},
        {"kind": "chat"},
        {"account": PERSONAL[1]},
        {"result_source": "provider"},
        {"is_email": False},
        {"date": None},
        {"date": (NOW + timedelta(minutes=1)).isoformat()},
        {"timestamp_received": "2026-06-12T15:00:00"},
        {"timestamp_received": (NOW - timedelta(days=1)).isoformat()},
    ],
)
def test_operator_exception_rejects_conflict(extra):
    with pytest.raises(mailopoly.CoverageError):
        email_sync.normalise(observed_row(**extra), account, day, day, opted)


@pytest.mark.parametrize(
    "difference",
    [
        {"coverage": {}},
        {"next_call": {}},
        {"other": None},
        {"results": [observed_row(source=None)]},
    ],
)
def test_only_optional_null_envelope_fields(difference):
    page = {"results": [observed_row()]}
    with pytest.raises(mailopoly.CoverageError):
        mail_schema.decode(response(page, page | difference))


async def test_assumed_runtime_deduplication(conn):
    idx = Index([observed_row()])
    await email_sync.sync(conn, opted, NOW, fixture=idx)
    await email_sync.sync(conn, opted, NOW + timedelta(minutes=30), fixture=idx)
    with db.transaction(conn, opted) as c:
        assert len(c.execute("SELECT * FROM email_sources").fetchall()) == 1
