"""A closed vocabulary for AI request diagnostics. Never persist exception prose."""

import hashlib
import re
from collections import Counter

import httpx
from pydantic import ValidationError

FIELDS = frozenset(
    [
        "action",
        "answer",
        "records",
        "activities",
        "adviser",
        "advisers",
        "approach",
        "basis",
        "category",
        "completion",
        "confidence",
        "context",
        "day",
        "defer",
        "domain",
        "domains",
        "duration_quote",
        "edit",
        "end",
        "evidence",
        "intent",
        "judgement",
        "kind",
        "minutes",
        "operations",
        "order",
        "outcome",
        "period",
        "placement",
        "priorities",
        "profile",
        "project",
        "question",
        "quote",
        "reasoning",
        "recommendation",
        "references",
        "reply",
        "secondary",
        "selection",
        "sport",
        "start",
        "subject",
        "success",
        "text",
        "timer_quote",
        "topic",
        "tradeoff",
        "window",
    ]
)
CODES = frozenset(
    [
        "clarification",
        "conflicting_operations",
        "duplicate_reference",
        "duplicate_window",
        "duration_coverage",
        "duration_extraction",
        "duration_mismatch",
        "empty_item",
        "empty_reasoning",
        "evidence_mismatch",
        "excessive_items",
        "excluded_action",
        "invalid_action",
        "invalid_activity",
        "invalid_category",
        "invalid_completion",
        "invalid_context",
        "invalid_duration",
        "invalid_evidence",
        "invalid_interval",
        "invalid_order",
        "invalid_priority",
        "invalid_question",
        "invalid_quote",
        "invalid_references",
        "invalid_text",
        "invalid_timer",
        "invalid_window",
        "item_too_long",
        "missing_adviser",
        "missing_category",
        "missing_content",
        "missing_instruction",
        "missing_reference",
        "missing_text",
        "numerical_content",
        "operation_claim",
        "output_too_long",
        "personal_claim",
        "privacy",
        "question_too_long",
        "response_too_long",
        "restricted_projection",
        "unavailable_window",
        "unknown_completion",
        "unresolved_subject",
        "unsafe_content",
        "unsafe_programme",
        "unsupported_approach",
        "unsupported_attribution",
        "unsupported_format",
        "unsupported_interpretation",
    ]
)
SCHEMA = {
    "json_invalid": "invalid_json",
    "missing": "missing_field",
    "extra_forbidden": "unexpected_field",
    "literal_error": "invalid_choice",
    "enum": "invalid_choice",
    "string_too_long": "field_too_long",
    "too_long": "field_too_long",
    "value_error": "schema_value",
}
STATUS = {"completed", "incomplete", "failed", "cancelled", "in_progress", "queued"}


def identifier(key):
    return "D" + hashlib.sha256(key.encode()).hexdigest()[:12].upper()


def path(loc):
    return ".".join(
        str(x) if type(x) is int and 0 <= x < 10000 or x in FIELDS else "?"
        for x in loc[:6]
    )


class Rejected(ValueError):
    def __init__(self, code, *loc, actual=None, maximum=None):
        super().__init__(code)
        self.info = {"field": path(loc)} if loc else {}
        if maximum is not None:
            self.info.update(actual=actual, maximum=maximum)


def begin(key, parent, body):
    ref = key.rsplit("/", 1)[0]
    origin = parent or ref.removesuffix(":repair")
    return {
        "id": identifier(key),
        "group": identifier(origin),
        "repair": origin != ref,
        "limit": body.get("max_output_tokens") if body else None,
        "received": False,
        "stage": "provider",
        "decoded": False,
        "schema": None,
        "application": None,
    }


def provider(info, data):
    status = data.get("status")
    info["status"] = (
        status if isinstance(status, str) and status in STATUS else "unknown"
    )
    if "status" in data and info["status"] == "unknown":
        info["status"] = "unsupported_format"
    detail = data.get("incomplete_details")
    reason = detail.get("reason") if isinstance(detail, dict) else None
    if reason in ("max_output_tokens", "content_filter"):
        info["incomplete"] = reason
    usage = data.get("usage")
    details = usage.get("output_tokens_details") if isinstance(usage, dict) else None
    n = details.get("reasoning_tokens") if isinstance(details, dict) else None
    if type(n) is int and 0 <= n < 2**31:
        info["reasoning_tokens"] = n

    output = data.get("output")
    if not isinstance(output, list):
        return

    info.update(items=len(output), parts=0, chars=0, refusal=False)
    for item in output:
        if not isinstance(item, dict) or not isinstance(item.get("content"), list):
            continue
        for part in item["content"]:
            if not isinstance(part, dict):
                continue
            if part.get("type") == "refusal":
                info["refusal"] = True
            if part.get("type") == "output_text" and isinstance(part.get("text"), str):
                info["parts"] += 1
                info["chars"] += len(part["text"])


def reject(info, exc):
    if isinstance(exc, (httpx.TimeoutException, TimeoutError)):
        info["reason"] = "timeout"
    elif isinstance(exc, httpx.HTTPError):
        info["reason"] = "http_failure"
    elif info["stage"] == "provider":
        info["reason"] = "invalid_envelope" if info["received"] else "transport_error"
    elif info["stage"] == "decode" and info["limit"] is None:
        info["reason"] = "invalid_transcription"
    elif info["stage"] == "decode" and (
        info.get("status") not in ("completed", "unknown")
        or info.get("refusal")
        or not info.get("parts")
    ):
        info["stage"] = "provider"
        info["reason"] = info.get("incomplete") or (
            "refusal"
            if info.get("refusal")
            else info["status"]
            if info.get("status") not in ("completed", "unknown")
            else "unsupported_format"
            if "items" not in info
            else "missing_content"
            if not info["items"]
            else "missing_text"
        )
    elif isinstance(exc, ValidationError):
        error = exc.errors(include_input=False, include_url=False)[0]
        # Pydantic wraps our own controlled exceptions raised by wire adapters.
        # Never copy context or error messages to the ledger or repair prompt.
        rejected = error.get("ctx", {}).get("error")
        if isinstance(rejected, Rejected):
            info["stage"] = "adviser_validation"
            reject(info, rejected)
            return
        kind = error["type"]
        code = SCHEMA.get(
            kind, "incorrect_type" if kind.endswith("_type") else "schema_mismatch"
        )
        if kind == "json_invalid":
            info["reason"] = code if info.get("chars") else "empty_response"
        else:
            info.update(
                decoded=True,
                schema=False,
                stage="schema",
                reason=code,
                field=path(error["loc"]),
            )
    else:
        code = exc.args[0] if isinstance(exc, ValueError) and exc.args else None
        if type(code) is str and code == "excluded action":
            code = "excluded_action"
        info["reason"] = (
            code
            if type(code) is str and code in CODES
            else "validation_rejected"
            if isinstance(exc, ValueError)
            else "internal_exception"
        )
        if isinstance(exc, Rejected):
            info.update(exc.info)


def model(value):
    return (
        value
        if re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", value)
        and not value.lower().startswith(("sk-", "ghp_"))
        else "withheld"
    )


COLUMNS = """created_at,role,model,failure,validated,input_tokens,output_tokens,cached_tokens,
latency_ms,estimated_usd,reserved_usd,diagnostic"""
ROLES = frozenset(
    [
        "ack",
        "advice",
        "adviser",
        "ask",
        "board",
        "chair",
        "chat",
        "coach",
        "email",
        "legacy",
        "note",
        "opportunity",
        "planning",
        "proactive",
        "review",
        "semantic",
        "voice",
        "work",
    ]
)
WHY = {
    "missing_field": "The response omitted a required field.",
    "unexpected_field": "The response included an unexpected field.",
    "invalid_choice": "The model returned an unsupported choice.",
    "numerical_content": "A number appeared in a section that does not allow it.",
    "unsafe_programme": "A programme section triggered a safety or history restriction.",
    "validated": "Passed validation.",
    "missing_category": "No category was selected for the activity.",
    "unknown_completion": "The model left the activity’s completion state unclear.",
    "duration_coverage": "Some durations or clock times were left unexplained.",
    "duration_mismatch": "The duration evidence did not match the interpretation.",
    "clarification": "The model requested clarification.",
    "unsupported_attribution": "The attributed statement did not match the current message.",
    "missing_reference": "The response omitted required evidence.",
    "timeout": "The provider timed out.",
    "http_failure": "The provider request failed.",
    "personal_claim": "A possible unsupported personal claim was flagged.",
    "operation_claim": "The wording appeared to claim an unverified action.",
    "item_too_long": "One section exceeded the character limit.",
    "response_too_long": "The response exceeded the character limit.",
    "max_output_tokens": "Generation stopped at the output token limit.",
    "invalid_evidence": "An evidence reference was unavailable.",
    "unsafe_content": "The response triggered a content restriction.",
    "privacy": "The response triggered a privacy check.",
}


def why(c, row, subject):
    keys = [f"{role}:{row['ref']}" for role in ("semantic", "ack", row["route"])]
    if subject.get("repair"):
        keys.append(f"semantic:{row['ref']}:repair")
    keys.extend(subject.get("calls", []))
    scope = subject.get("analysis_scope")
    if scope and scope.get("stamp") and scope.get("role") in ("board", "adviser"):
        key = (
            scope["role"]
            + ":"
            + (scope["week"] + ":" if scope["role"] == "board" else "")
            + scope["stamp"]
        )
        keys.extend([key, key + ":repair"])
    rows = c.execute(
        "SELECT "
        + COLUMNS
        + " FROM ai_usage WHERE split_part(ref,'/',1)=ANY(%s) ORDER BY created_at",
        (keys,),
    ).fetchall()
    notes = []
    if subject.get("authority_failure"):
        notes.append("Write verification blocked · " + subject["authority_failure"])
    if row["reason"] in (
        "permission",
        "budget",
        "insufficient",
        "provider_error",
        "private",
    ):
        notes.append(
            {
                "permission": "Permission denied.",
                "budget": "Spending limit reached.",
                "insufficient": "Insufficient eligible evidence.",
                "provider_error": "Provider failure.",
                "private": "Privacy or evidence check blocked sharing.",
            }[row["reason"]]
        )
    if subject.get("tool"):
        notes.append("Selected tool · " + subject["tool"])
    if rows:
        billed = [
            r for r in rows if row["reason"] != "cache" or r["role"] == "semantic"
        ]
        cost = sum(
            r["estimated_usd"]
            if r["estimated_usd"] is not None
            else r["reserved_usd"] or 0
            for r in billed
        )
        notes.append(
            f"Linked requests · {len(billed)} · estimated or held USD {cost} · "
            + ", ".join(sorted({model(r["model"]) for r in rows}))
        )
    if subject.get("screen") in (
        "restricted_input",
        "restricted_taxonomy",
        "protected_context",
    ):
        notes.append(
            {
                "restricted_input": "The wording remained restricted after local screening.",
                "restricted_taxonomy": "A configured category is restricted.",
                "protected_context": "The prior context was protected.",
            }[subject["screen"]]
            + " No interpretation request was sent."
        )
    previous = {}
    for r in rows:
        d = r["diagnostic"] or {}
        if not r["failure"] and not d.get("repair"):
            continue
        if not d:
            notes.append("No detailed diagnostic was stored for this call.")
            continue
        code = d.get("reason", "validated")
        label = "Automatic repair" if d.get("repair") else "Initial " + r["role"]
        explanation = WHY.get(code, code.replace("_", " ").capitalize() + ".")
        if d.get("repair") and previous.get(d.get("group")) == code:
            explanation = "Rejected for the same reason."
        previous[d.get("group")] = code
        field = d.get("field", "")
        if match := re.fullmatch(r"reasoning\.(\d+)\..+", field):
            explanation += f" Section {int(match[1]) + 1}"
        elif field:
            explanation += " Field · " + field
        if d.get("maximum"):
            unit = "items" if code == "excessive_items" else "characters"
            explanation += f" · {d['actual']:,} {unit}, maximum {d['maximum']:,}"
        tokens = r["output_tokens"]
        notes.append(
            f"{label} · {explanation} · {model(r['model'])} · {tokens if tokens is not None else 'unknown'} output tokens · {d.get('id', '—')}"
        )
    return "\n".join(notes[-8:])


def report(c, hours=48, role="", reference="", all_calls=False):
    if reference:
        rows = c.execute(
            "SELECT "
            + COLUMNS
            + """ FROM ai_usage WHERE diagnostic->>'group' IN
        (SELECT diagnostic->>'group' FROM ai_usage WHERE diagnostic->>'id'=%s)
        ORDER BY created_at""",
            (reference,),
        ).fetchall()
    else:
        rows = c.execute(
            "SELECT "
            + COLUMNS
            + """ FROM ai_usage
        WHERE created_at>=now()-%s*interval '1 hour' AND (%s='' OR role=%s)
        AND (%s OR failure IS NOT NULL OR diagnostic->>'repair'='true')
        ORDER BY created_at DESC LIMIT 500""",
            (hours, role, role, all_calls),
        ).fetchall()
    lines = [
        "UTC · ID · role · model · provider · category · stage · reason · attempt · input/output · ms · USD (estimate or hold)"
    ]
    counts = Counter()
    for r in rows:
        d = r["diagnostic"] or {}
        reason = d.get("reason", "validated" if r["validated"] else "unavailable")
        stage = d.get("stage", "unavailable")
        if r["failure"]:
            counts[(stage, reason)] += 1
        role_name = r["role"] if r["role"] in ROLES else "other"
        category = r["failure"] or ("success" if r["validated"] else "pending")
        if category not in (
            "provider_error",
            "timeout",
            "invalid_output",
            "success",
            "pending",
        ):
            category = "other"
        cost = (
            r["estimated_usd"] if r["estimated_usd"] is not None else r["reserved_usd"]
        )
        attempt = "repair" if d.get("repair") else "initial" if d else "unknown"
        lines.append(
            f"{r['created_at']:%Y-%m-%d %H:%M:%S} · {d.get('id', '—')} · {role_name} · {model(r['model'])} · {d.get('status', '—')} · {category} · {stage} · {reason} · {attempt} · {r['input_tokens']}/{r['output_tokens']} · {r['latency_ms']} · {cost}"
        )
        if reference:
            lines.append(
                "  "
                + " ".join(
                    f"{k}={d[k]}"
                    for k in (
                        "group",
                        "field",
                        "actual",
                        "maximum",
                        "received",
                        "http",
                        "incomplete",
                        "refusal",
                        "items",
                        "parts",
                        "chars",
                        "limit",
                        "reasoning_tokens",
                        "decoded",
                        "schema",
                        "application",
                    )
                    if k in d
                )
                + f" cached_input={r['cached_tokens']} reserved={r['reserved_usd']}"
            )
    if not rows:
        lines.append("No matching requests.")
    if reference and rows:
        for key in ("input_tokens", "output_tokens", "reserved_usd", "estimated_usd"):
            total = (
                sum(r[key] for r in rows)
                if all(r[key] is not None for r in rows)
                else "unknown"
            )
            lines.append(f"Combined {key} · {total}")
    else:
        lines.append("Failures by stage and reason · latest 500 matching calls")
        lines.extend(
            f"{stage} · {reason} · {n}" for (stage, reason), n in counts.most_common()
        )
        for item in c.execute(
            """SELECT reason,count(*) n FROM reply_metrics WHERE stamp>=now()-%s*interval '1 hour'
            AND (%s='' OR route=%s) AND reason IN ('budget','duplicate','private','permission','disabled','cache','unpriced','insufficient')
            GROUP BY reason ORDER BY reason""",
            (hours, role, role),
        ):
            lines.append(f"Reply route · {item['reason']} · {item['n']}")
    return "\n".join(lines)


def main():
    import os
    import sys

    from . import db
    from .config import Settings

    hours = os.getenv("HOURS") or "48"
    role = os.getenv("ROLE", "")
    detail = sys.argv[1] == "ai-error"
    reference = os.getenv("ID", "").upper() if detail else ""
    if (
        not re.fullmatch("[0-9]{1,3}", hours)
        or not 1 <= int(hours) <= 720
        or (role and role not in ROLES)
        or (detail and not re.fullmatch("D[A-F0-9]{12}", reference))
    ):
        raise SystemExit(
            "Use HOURS=1–720, ROLE=adviser or ai-error ID=D… from ai-errors."
        )
    try:
        cfg = Settings.load()
        with db.connect() as conn, db.transaction(conn, cfg, readonly=True) as c:
            print(
                report(c, int(hours), role, reference, sys.argv[1] == "ai-diagnostics")
            )
    except Exception:
        raise SystemExit(
            "Diagnostics unavailable. Check the installed schema, owner binding and configuration."
        ) from None


if __name__ == "__main__":
    main()


def repair_instruction(exc, stage):
    """Only disclose fixed codes, schema paths and numeric limits."""
    info = {"stage": stage}
    reject(info, exc)
    return repair_from_metadata(info)


REASONS = (
    CODES
    | set(SCHEMA.values())
    | {
        "invalid_envelope",
        "invalid_transcription",
        "validation_rejected",
        "invalid_json",
        "incorrect_type",
        "schema_mismatch",
        "empty_response",
        "refusal",
        "max_output_tokens",
        "content_filter",
        "timeout",
        "http_failure",
        "transport_error",
        "internal_exception",
    }
)


def repair_from_metadata(meta):
    """Identical bounded feedback after restart, even with no rejected text."""
    stage = meta.get("stage")
    reason = meta.get("reason")
    info = {
        "stage": stage
        if stage
        in {"schema", "decode", "provider"} | {r + "_validation" for r in ROLES}
        else "validation",
        "reason": reason if reason in REASONS else "validation_rejected",
    }
    if field := meta.get("field"):
        info["field"] = path(
            [
                int(x) if x.isdecimal() and len(x) <= 4 else x
                for x in str(field).split(".")
            ]
        )
        if stage == "adviser_validation" and info["field"].startswith("reasoning."):
            info["wire_field"] = (
                "records" if info["field"].endswith("references") else "answer"
            )
    for key in ("maximum", "actual"):
        if type(meta.get(key)) is int and 0 <= meta[key] < 2**31:
            info[key] = meta[key]
    fix = {
        "operation_claim": "Only the application confirms execution. Remove claims of actions or inspection.",
        "unsupported_attribution": "Copy an exact clause of the current question after You reported or omit that attribution.",
        "personal_claim": "Omit observed figures and history. Leave statistics to the local renderer. State proposals as suggestions.",
        "invalid_evidence": "Use only available record_options or omit that record.",
        "unsafe_programme": "Keep general exercises and remove medical or historical assertions.",
    }.get(
        reason,
        "Correct the indicated field to match its required type and permitted values.",
    )
    return (
        "\nCorrect this validation failure "
        + str(info)
        + ". "
        + fix
        + " Preserve useful advice. Use only listed references or omit the unsupported component. "
        "Keep within the specified limits and return the full corrected schema."
    )
