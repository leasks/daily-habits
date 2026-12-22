"""Mailopoly wire evidence. Only fixed classifications and safe schema labels leave here."""

import json
import re
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime


def vocabulary(words: str) -> frozenset[str]:
    return frozenset(words.split())


DATES = vocabulary(
    """date timestamp_received received_at received received_date received_datetime received_time sent_at sent
sent_date sent_datetime message_date email_date created_at updated_at date_time
datetime timestamp internal_date internalDate date_received date_sent time
timestamp_ms sent_time receivedAt sentAt dateTime receivedDateTime sentDateTime"""
)
CHANNELS = vocabulary(
    """source source_type message_source message_type channel channel_type provider
account_type mailbox_type type kind is_email app_context result_source"""
)
GROUPS = {
    "Timestamp candidates": DATES,
    "Channel candidates": CHANNELS,
    "Account identity": vocabulary(
        """account mailbox account_email email_account account_id mailbox_id"""
    ),
    "Direction": vocabulary(
        """direction from to sender_email sent_by_user email_type is_sent is_inbound is_outbound"""
    ),
    "Pagination": vocabulary(
        """offset total_count count limit cursor next_cursor has_more page"""
    ),
    "Coverage": vocabulary(
        """coverage coverage_note indexed_history_start incomplete partial complete
coverage_complete next_call ignored_filters ignored_operators untrusted truncated
provider_error"""
    ),
}
KNOWN = vocabulary(
    """results data metadata message email email_id id sender_name subject snippet preview
body_preview folder answered thread_id read unread is_read categories needs_reply
error error_code attachments headers envelope status"""
).union(*GROUPS.values())
# Separate opt-in vocabulary for previously unseen combinations, never a general
# identifier regex (a personal name or credential could pass that test).
WORDS = vocabulary(
    """mail email message msg local utc unix creation create delivery delivered origin
original received receive sent send arrival arrive indexed updated date time
timestamp ms epoch seconds millis milliseconds iso header metadata meta details
channel provider source kind type account mailbox folder direction incoming outgoing
is has flags status read attachment attachments count list label labels category
classification preview summary body format text size total page next index offset
start end history coverage result results thread conversation data info sort order"""
)


def safe_name(name, extra):
    if name in KNOWN:
        return name
    if extra and isinstance(name, str) and re.fullmatch(r"[a-z][a-zA-Z_]{1,39}", name):
        words = re.sub(r"([A-Z])", r"_\1", name).lower().split("_")
        if len(words) <= 4 and set(words) <= WORDS:
            return name
    return "[redacted]"


def timestamp(value):
    """No unit guessing for short numbers, no local-time defaults."""
    try:
        if type(value) is int and len(str(abs(value))) in (10, 13):
            unit = "seconds" if abs(value) < 10**10 else "milliseconds"
            return datetime(1970, 1, 1, tzinfo=UTC) + timedelta(
                **{unit: value}
            ), "Unix " + unit + " candidate · UTC"
        if isinstance(value, str):
            if re.fullmatch(
                r"\d{4}-\d\d-\d\d[Tt ]\d\d:\d\d(?::\d\d(?:\.\d{1,6})?)?(?:Z|[+-](?:[01]\d|2[0-3]):?[0-5]\d)?",
                value,
            ):
                dt = datetime.fromisoformat(value)
                label = "ISO 8601"
            elif re.fullmatch(
                r"(?:[A-Za-z]{3}, )?\d{1,2} [A-Za-z]{3} \d{4} \d\d:\d\d(?::\d\d)? (?:[+-](?:[01]\d|2[0-3])[0-5]\d|GMT|UTC)",
                value,
            ):
                dt = parsedate_to_datetime(value)
                label = "RFC 2822"
            else:
                return None, "unsupported format"
            if dt.tzinfo is None or value.endswith(("-0000", "-00:00")):
                return None, label + " · unknown zone"
            return dt.astimezone(UTC), label + " · aware"
    except (TypeError, ValueError, OverflowError):
        pass
    return None, "invalid or unsupported"


def describe(data, extra=False, *, advertised=False):
    """Bounded walk. Never render schema descriptions, enum values, examples or refs."""
    budget = 100

    def visit(value, path, depth, key=""):
        nonlocal budget
        if depth > 5 or budget <= 0:
            return
        budget -= 1
        if advertised:
            if not isinstance(value, dict):
                return
            kind = value.get("type")
            if kind not in (
                "string",
                "boolean",
                "object",
                "array",
                "number",
                "integer",
                "null",
            ):
                kind = "unspecified"
            print(path, kind)
            props = value.get("properties")
            for tag in ("items", "anyOf", "oneOf", "allOf"):
                child = value.get(tag)
                if child:
                    for option in child[:4] if isinstance(child, list) else [child]:
                        visit(option, path + "[]", depth + 1)
            if "$ref" in value:
                print(path, "reference withheld")
            defs = value.get("$defs", value.get("definitions"))
            if isinstance(defs, dict):
                for definition in list(defs.values())[:8]:
                    visit(definition, "definition", depth + 1)
        else:
            detail = ""
            if key in DATES:
                detail = timestamp(value)[1]
            elif key == "source":
                detail = "explicit email" if value == "email" else "not confirmed email"
            elif key in CHANNELS:
                detail = "candidate only"
            elif (
                key not in KNOWN
                and isinstance(value, (str, int))
                and timestamp(value)[0]
            ):
                detail = "unmapped " + timestamp(value)[1]
            print(path, type(value).__name__, detail)
            props = value
            if isinstance(value, list) and value:
                visit(value[0], path + "[]", depth + 1)
        if isinstance(props, dict):
            for name, child in props.items():
                if budget <= 0:
                    break
                visit(child, path + "." + safe_name(name, extra), depth + 1, name)

    visit(data, "root", 0)
    if not budget:
        print("Schema display truncated")
    if not advertised and isinstance(data, dict):
        rows = data.get("results")
        row = (
            rows[0]
            if isinstance(rows, list) and rows and isinstance(rows[0], dict)
            else {}
        )
        for title, group in GROUPS.items():
            print(
                title,
                "·",
                ", ".join(sorted(group.intersection(data.keys() | row.keys())))
                or "absent",
            )
        if "timestamp_received" in row or "source" not in row:
            print("Fallback fields are assessed separately during message validation.")
        print(
            "Missing required row fields ·",
            ", ".join(
                sorted(
                    {"email_id", "account", "source", "date", "subject", "sender_email"}
                    - row.keys()
                    - ({"date"} if "timestamp_received" in row else set())
                )
            )
            or "none",
        )


def shape(value):
    if isinstance(value, dict):
        return {k: shape(v) for k, v in value.items()}
    if isinstance(value, list):
        return [shape(v) for v in value]
    return type(value).__name__


def advertised_schema(schema, extra=False):
    print("Advertised outputSchema ·", "present" if schema is not None else "absent")
    if schema is not None:
        describe(schema, extra, advertised=True)


def comparable(data):
    """Only these optional search envelope properties may be omitted when null."""
    if not isinstance(data, dict) or "results" not in data:
        return data
    return {
        k: v
        for k, v in data.items()
        if v is not None or k not in ("coverage", "next_call")
    }


def conflict(left, right):
    left, right = comparable(left), comparable(right)
    return left != right or shape(left) != shape(right)


def inspect_result(schema, structured, texts, extra=False):
    print("structuredContent present ·", structured is not None)
    if structured is not None:
        describe(structured, extra)
    print("Textual JSON present ·", bool(texts))
    for value in texts[:2]:
        describe(value, extra)
    # Compare direct properties only. Never fetch external schema references.
    props = schema.get("properties") if isinstance(schema, dict) else None
    results = props.get("results") if isinstance(props, dict) else None
    items = results.get("items") if isinstance(results, dict) else None
    declared = items.get("properties") if isinstance(items, dict) else None
    if isinstance(declared, dict) and declared:
        for label, obj in (
            ("structured", structured),
            ("text", texts[0] if texts else None),
        ):
            rows = obj.get("results") if isinstance(obj, dict) else None
            if isinstance(rows, list) and rows and isinstance(rows[0], dict):
                print(
                    "Advertised row field set matches",
                    label,
                    "·",
                    declared.keys() == rows[0].keys(),
                )
    else:
        print("Direct advertised row properties · unavailable")
    if structured is not None and texts:
        print("Schemas differ ·", any(shape(v) != shape(structured) for v in texts))
        print(
            "Representations conflict ·",
            any(conflict(v, structured) for v in texts),
        )
    else:
        print("Schema comparison · unavailable")


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError
    return obj


def decode(result, observer=None):
    """Accept one unambiguous JSON object. Never splice partial records together."""
    from .mailopoly import CoverageError

    structured = result.structuredContent
    blocks = getattr(result, "content", []) or []
    texts = []
    for block in blocks:
        if block.type == "text":
            try:
                texts.append(json.loads(block.text, object_pairs_hook=unique))
            except ValueError:
                if structured is None or block.text.lstrip().startswith(("{", "[")):
                    raise CoverageError from None
    if observer:
        observer(structured, texts)
    if len(texts) > 1 or (structured is None and (len(blocks) != 1 or not texts)):
        raise CoverageError
    if structured is not None and texts and (conflict(structured, texts[0])):
        raise CoverageError
    data = structured if structured is not None else texts[0]
    if not isinstance(data, dict) or data.get("error") or data.get("error_code"):
        raise CoverageError
    return data
