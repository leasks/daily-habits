"""Explicit owner decisions and optional, local reviews."""

import re
from calendar import monthrange
from datetime import date

from . import buttons


def respond(c, day, text, s, old, state):
    draft = re.fullmatch(
        r"(?:i've decided to|i have decided to|i want to pause|i'm going to delegate|/decisions add) (.{1,420})",
        s,
    )
    if draft and s != "i've decided to pause that project":
        state["decision_draft"] = text.removeprefix("/decisions add ").strip(" .")
        buttons.add(state, ("Save decision", "journal yes"), ("Cancel", "journal no"))
        return "Record this decision privately? " + state["decision_draft"]
    if old.get("decision_draft") and s in ("yes", "confirm", "no", "cancel"):
        if s in ("no", "cancel"):
            return "Decision discarded."
        value = old["decision_draft"]
        choice, _, reason = value.partition(" because ")
        r = c.execute(
            """INSERT INTO decisions(user_id,day,decision,reason) VALUES(aurora_uid(),%s,%s,%s)
         ON CONFLICT(user_id,day,decision) DO UPDATE SET decision=excluded.decision RETURNING id""",
            (day, choice, reason or None),
        ).fetchone()
        state["decision"] = r["id"]
        return (
            f"Decision D{r['id']} recorded. Say “Remind me to revisit this in a month”."
        )
    if s in ("/decisions", "what decisions have i made recently"):
        rows = c.execute("SELECT * FROM decisions ORDER BY id DESC LIMIT 8").fetchall()
        if len(rows) == 1:
            state["decision"] = rows[0]["id"]
        return (
            "\n".join(
                f"D{r['id']} · {r['day']:%d %b} · {r['decision']} · {r['status']}"
                for r in rows
            )
            or "No recent decisions. Try “I've decided to …”."
        )
    ident = old.get("decision")
    if m := re.fullmatch(r"(?:review my decision about |why did i decide to )(.+)", s):
        terms = set(re.findall(r"\b\w{5,}\b", m[1])) - {"project", "about", "other"}
        matches = [
            r["id"]
            for r in c.execute(
                "SELECT id,decision FROM decisions ORDER BY id DESC LIMIT 50"
            )
            if terms.intersection(r["decision"].lower().split())
        ]
        ident = matches[0] if len(matches) == 1 else None
    elif m := re.fullmatch(
        r"/decisions d?(\d{1,15})(?: (reason|context|alternatives|expected|goal|project|lessons|outcome|review) (.{1,300}))?",
        s,
    ):
        ident = int(m[1])
    elif s not in (
        "that decision worked well",
        "i've changed my mind",
        "remind me to revisit this in a month",
    ):
        return
    if (
        not ident
        or not c.execute(
            "SELECT 1 FROM decisions WHERE id=%s FOR UPDATE", (ident,)
        ).fetchone()
    ):
        return "Which decision? Try /decisions then /decisions D1."
    state["decision"] = ident
    if s.startswith("remind me"):
        month = day.month % 12 + 1
        year = day.year + (month == 1)
        when = date(year, month, min(day.day, monthrange(year, month)[1]))
        c.execute(
            "UPDATE decisions SET review_on=%s WHERE id=%s AND status='active'",
            (when, ident),
        )
    elif s == "i've changed my mind":
        c.execute("UPDATE decisions SET status='reversed' WHERE id=%s", (ident,))
    elif s.startswith("that decision"):
        c.execute(
            "UPDATE decisions SET status='reviewed',outcome='Worked well' WHERE id=%s",
            (ident,),
        )
    elif m and s.startswith("/decisions ") and m[2]:
        from psycopg import sql

        key = m[2]
        value = text.split(maxsplit=3)[3]
        if key == "review":
            from datetime import datetime

            try:
                value = datetime.strptime(value, "%d/%m/%Y").date()
            except ValueError:
                return "Use DD/MM/YYYY."
            key = "review_on"
        c.execute(
            sql.SQL("UPDATE decisions SET {}=%s WHERE id=%s").format(
                sql.Identifier(key)
            ),
            (value, ident),
        )
        if key == "outcome":
            c.execute("UPDATE decisions SET status='reviewed' WHERE id=%s", (ident,))
    row = c.execute("SELECT * FROM decisions WHERE id=%s", (ident,)).fetchone()
    return (
        f"D{ident} · "
        + " · ".join(
            f"{k.replace('_', ' ')} {v:%d %b %Y}" if isinstance(v, date) else f"{k} {v}"
            for k, v in row.items()
            if v and k not in ("id", "user_id")
        )
        + ("" if row["reason"] else " · reason unknown")
    )
