"""Optional current-turn commentary. Only the application renders the receipt."""

import json
import re

from pydantic import BaseModel, ConfigDict

from . import ai, buttons, claims, db, intelligence, memory, reasoning, semantic

PROMPT = """You are the owner's Chief of Staff. The application already supplies the verified receipt. Write one short, warm sentence in natural British English alongside it. Respond to the supplied context only. Respect protected time, empathise with frustration, or offer a practical next step when useful. Do not repeat the log, praise routinely, ask questions routinely, invent progress or recurrence, use figures, claim actions or describe records. Return an empty comment if nothing useful comes to mind."""


class Wording(BaseModel):
    model_config = ConfigDict(extra="forbid")
    comment: str


def validate(data):
    s = data["comment"]
    if not s:
        return
    claims.proposed(s, limit=140, statement="")
    if (
        not s.isprintable()
        or claims.QUANTITY.search(s)
        or reasoning.operational(s)
        or re.search(
            r"[/@]|\b(?:I|we|Aurora|saved|logged|scheduled|flagged|sent|booked|added|completed|achieved|updated|cancelled|referred|again|always|every|third|usually)\b",
            s,
            re.IGNORECASE,
        )
    ):
        raise ValueError("operation_claim")


def packet(c, cfg, ref):
    if (
        cfg.cos_acknowledgement_mode == "local"
        or intelligence.mode(c, cfg) != "ai_first"
    ):
        return None
    r = c.execute(
        """SELECT a.id,a.project IS NOT NULL project,a.frustration,a.perceived_value,a.opportunity,a.enjoyment,a.title,t.subject,t.message,a.domains,a.category,a.topic,a.day
    FROM activities a JOIN conversation_turns t ON t.ref=%s
    WHERE a.source_ref=t.ref||':0' AND a.kind='activity' AND a.status='CONFIRMED'
    AND a.source_type IN ('text','voice') AND NOT a.cancelled AND NOT a.ai_excluded
    AND t.occurred BETWEEN now()-interval '15 minutes' AND now()+interval '1 minute'
    AND a.mapping_source='ai' AND a.minutes>0 AND t.subject->>'ack'='eligible'""",
        (str(ref),),
    ).fetchone()
    if (
        not r
        or memory.mode(c, cfg, r["day"]) == "quiet"
        or not buttons.current(c, r["subject"])
        or set(r["domains"]) & {"work", "family"}
        or r["topic"] == "family"
        or r["category"] in ("Family and relationships", "Career and leadership")
        or any(
            semantic.restricted(v) for v in [r["title"], r["message"], r["category"]]
        )
    ):
        return None
    data = {
        "project_activity": r["project"],
        "frustration": bool(r["frustration"]),
        "protected": r["perceived_value"] == "protected"
        or r["opportunity"] == "PROTECT",
        "enjoyed": bool(r["enjoyment"]),
    }
    return (
        data if cfg.cos_acknowledgement_mode == "always" or any(data.values()) else None
    )


async def compose(conn, cfg, ref):
    try:
        with db.transaction(conn, cfg) as c:
            data = packet(c, cfg, ref)
        if data is None:
            return "", "local_or_private"
        if not cfg.input_usd_per_million or not cfg.output_usd_per_million:
            return "", "unpriced"
        result = await ai.request(
            conn,
            cfg,
            "ack:" + str(ref),
            text=json.dumps(data),
            coach=PROMPT,
            contract=Wording,
            validate=validate,
            authorise=lambda c: packet(c, cfg, ref) == data,
        )
        comment = result["comment"].strip()
        return comment, "generated" if comment else "brief"
    except ai.Deferred as exc:
        return "", str(exc) if str(exc) in {
            "disabled",
            "budget",
            "duplicate",
            "private",
        } else "unavailable"
    except ValueError:
        return "", "invalid_output"
    except Exception:
        return "", "unavailable"


def status(c, cfg):
    r = c.execute("""SELECT count(*) n,coalesce(sum(coalesce(estimated_usd,reserved_usd)),0) cost
    FROM ai_usage WHERE role='ack' AND created_at>=date_trunc('day',now())""").fetchone()
    return f"Acknowledgements · {cfg.cos_acknowledgement_mode} · {r['n']} calls · USD {r['cost']} accounted / {cfg.cos_acknowledgement_daily_cap} UTC today"
