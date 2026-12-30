"""Aggregate health observations only. No log, credential or source access."""

import re
from datetime import timedelta

from . import builder_policy, diagnostics, engineering, memory, portfolio, reasoning

CAUSES = {
    "budget_blocks": "Allowance pressure or outstanding reservations. Inspect /budget before changing limits",
    "aged_holds": "Unknown billing for unfinished requests older than one hour. Keep reservations until verified",
    "invalid_output": "Schema, prompt or application validation mismatch",
    "timeout": "Transport or provider latency",
    "provider_error": "Provider or network rejection",
}
STALE = "Review the current /incidents and specify ID vREV."


def observe(c, cfg, now):
    project = c.execute(
        "SELECT id FROM projects WHERE repository=%s AND state='active' AND name='Aurora' FOR UPDATE",
        (portfolio.REPO,),
    ).fetchone()
    if not project:
        return
    window = {"start": now - timedelta(hours=24), "end": now}
    for symptom in ("invalid_output", "timeout", "provider_error"):
        rows = c.execute(
            """SELECT role,model,count(*) sample,count(*) FILTER(WHERE failure=%(symptom)s) n,
        min(created_at) FILTER(WHERE failure=%(symptom)s) first,
        max(created_at) FILTER(WHERE failure=%(symptom)s) last,
        count(*) FILTER(WHERE validated) good,
        min(created_at) FILTER(WHERE validated) clean_first,max(created_at) FILTER(WHERE validated) clean_last
        FROM ai_usage WHERE created_at BETWEEN %(start)s AND %(end)s AND (validated OR failure IS NOT NULL)
        GROUP BY role,model ORDER BY n DESC,role,model LIMIT 64""",
            window | {"symptom": symptom},
        ).fetchall()
        for r in rows:
            role = r["role"] if r["role"] in diagnostics.ROLES else "other"
            component = f"AI {role} " + reasoning.digest([r["role"], r["model"]])[:12]
            record(c, cfg, project["id"], component, symptom, r)
    for symptom, sql in {
        "budget_blocks": """SELECT stamp t, reason='budget' failed FROM reply_metrics WHERE stamp BETWEEN %(start)s AND %(end)s""",
        "aged_holds": """SELECT created_at t, estimated_usd IS NULL AND NOT provider_completed AND failure IS NULL AND reserved_usd>0 AND created_at<%(end)s - interval '1 hour' failed FROM ai_usage WHERE created_at BETWEEN %(start)s AND %(end)s""",
    }.items():
        r = c.execute(
            f"""SELECT count(*) sample,count(*) FILTER(WHERE failed) n,min(t) FILTER(WHERE failed) first,max(t) FILTER(WHERE failed) last FROM ({sql}) events""",
            window,
        ).fetchone()
        record(c, cfg, project["id"], "Accounting", symptom, r)
    financial(c, cfg, now, project["id"])


def record(c, cfg, project, component, symptom, r):
    from .activities import remember

    key = (project, component, symptom)
    old = c.execute(
        "SELECT * FROM incidents WHERE project_id=%s AND component=%s AND symptom=%s FOR UPDATE",
        key,
    ).fetchone()
    if r["n"] >= cfg.incident_threshold or (
        r["n"] and old and old["status"] == "recovering"
    ):
        if old and r["last"] <= old["last_seen"]:
            return
        if old and old["status"] == "resolved":
            c.execute(
                "DELETE FROM user_preferences WHERE key=ANY(%s)",
                ([f":incident_sample.{old['id']}", f":incident_ack.{old['id']}"],),
            )
            c.execute(
                "UPDATE attention SET status='EXPIRED',revision=revision+1 WHERE source=%s",
                (f"incident:{old['id']}",),
            )
        if old and old["status"] == "resolved" and old["job_id"]:
            name = f"prior_briefs.{old['id']}"
            remember(
                c,
                ":" + name,
                (memory.pref(c, name, "") + " " + str(old["job_id"])).strip(),
            )
        c.execute(
            """INSERT INTO incidents(user_id,project_id,component,symptom,first_seen,last_seen,occurrences,sample)
            VALUES(aurora_uid(),%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT(user_id,project_id,component,symptom) DO UPDATE SET
            last_seen=excluded.last_seen,occurrences=excluded.occurrences,sample=excluded.sample,status='open',
            revision=incidents.revision+1,job_id=CASE WHEN incidents.status<>'resolved' THEN incidents.job_id END
            WHERE excluded.last_seen>incidents.last_seen""",
            (*key, r["first"], r["last"], r["n"], r["sample"]),
        )
    elif (
        old
        and not r["n"]
        and r.get("good", 0) >= cfg.incident_threshold
        and r["clean_last"] - r["clean_first"] >= timedelta(hours=1)
    ):
        c.execute(
            """UPDATE incidents SET status='recovering',revision=revision+1 WHERE id=%s AND status='open' AND last_seen<%s""",
            (old["id"], r["clean_first"]),
        )


def brief(r):
    return (
        f"{r['component']} {r['symptom']} · {r['occurrences']} of {r['sample']} observations in detection window (24h). "
        f"Replies may fail. Possible cause (low confidence): {CAUSES[r['symptom']]}. "
        "Investigate the affected boundary using synthetic HTTP fixtures only. Compare valid and failing responses. "
        "Require accurate receipts, bounded retries, conservative unknown costs and no duplicate writes on replay. "
        "No live data, credentials, network, deployment or permissions changes. Preserve owner isolation. Test prior release rollback. Investigation only."
    )


def command(c, cfg, now, cmd, arg, state):
    if cmd == "/resolveincident":
        observe(c, cfg, now)
    if cmd == "/incidents":
        observe(c, cfg, now)
        rows = c.execute(
            """SELECT * FROM incidents ORDER BY status='resolved',last_seen DESC LIMIT 15"""
        ).fetchall()
        if len(rows) == 1:
            state["incident"] = [rows[0]["id"], rows[0]["revision"]]
        return (
            "\n".join(
                f"R{r['id']} v{r['revision']} · P{r['project_id']} · {r['status']} · {r['component']} {r['symptom']} ×{r['occurrences']} · last {r['last_seen']:%d %b %H:%M} UTC · /brief {r['id']} v{r['revision']}"
                for r in rows
            )
            or "No recorded incidents. Coverage unknown outside retained AI requests. Requires active Aurora bootstrap."
        )
    m = re.fullmatch(r"(\d{1,18}) v(\d{1,9})", arg)
    if not m:
        return STALE
    r = c.execute(
        """SELECT i.*,p.repository,p.name,p.state FROM incidents i JOIN projects p ON p.id=i.project_id
    WHERE i.id=%s AND i.revision=%s FOR UPDATE""",
        m.groups(),
    ).fetchone()
    if not r:
        return STALE
    if cmd == "/ackincident":
        if r["status"] != "open":
            return STALE
        from .activities import remember

        remember(c, f":incident_ack.{r['id']}", str(r["last_seen"]))
        c.execute("UPDATE incidents SET revision=revision+1 WHERE id=%s", (r["id"],))
        c.execute(
            "UPDATE attention SET status='DISMISSED',feedback='acknowledged',revision=revision+1 WHERE source=%s",
            (f"incident:{r['id']}",),
        )
        return "Acknowledged. Incident remains open."
    if cmd == "/brief":
        return (
            f"Draft investigation · {r['name']} · {r['repository']} (metadata)\n"
            + brief(r)
            + "\nPrevious assignment IDs · "
            + memory.pref(c, f"prior_briefs.{r['id']}", "none")
        )
    if cmd == "/resolveincident":
        if r["component"] == "Accounting" and (
            r["name"] != "Aurora"
            or r["state"] != "active"
            or r["repository"] != portfolio.REPO
        ):
            return STALE
        if r["status"] != "recovering":
            return "Insufficient recovery evidence."
        c.execute(
            "UPDATE incidents SET revision=revision+1,status='resolved' WHERE id=%s",
            (r["id"],),
        )
        return "Resolution recorded."
    if r["job_id"]:
        return f"Already linked to assignment {r['job_id']}."
    policies = {
        p["key"]: p
        for p in builder_policy.registry().values()
        if p["repo"] == r["repository"]
    }
    if (
        len(policies) != 1
        or r["repository"] != portfolio.REPO
        or cfg.builder_auth_mode != "chatgpt"
        or cfg.builder_allow_api_fallback
        or cfg.builder_scheduled_enabled
        or r["status"] != "open"
        or r["state"] != "active"
    ):
        return "No draft saved. Check supervised ChatGPT policy and repository association."
    key = next(iter(policies))
    try:
        with c.transaction():
            job = engineering.draft(c, cfg, now, key, "INVESTIGATION", brief(r))
            if job["policy"] != policies[key]:
                raise ValueError
    except ValueError:
        return "No draft saved. Review investigation policy."
    c.execute(
        "UPDATE incidents SET job_id=%s,revision=revision+1 WHERE id=%s",
        (job["id"], r["id"]),
    )
    return (
        f"Draft assignment {job['id']} · review /assignments. No approval or execution."
    )


def financial(c, cfg, now, project):
    """Missing observations never settle a hold. Check every affected role."""
    import json

    from . import activities, ai

    for row in c.execute(
        """SELECT * FROM incidents WHERE project_id=%s AND component='Accounting'
        AND status<>'resolved' FOR UPDATE""",
        (project,),
    ).fetchall():
        name = f"incident_sample.{row['id']}"
        snapshot = json.loads(memory.pref(c, name, "{}"))
        if snapshot.get("last") != str(row["last_seen"]):
            lower = row["last_seen"] - timedelta(hours=24)
            if row["symptom"] == "aged_holds":
                entries = c.execute(
                    """SELECT ref FROM ai_usage WHERE created_at BETWEEN %s AND %s AND estimated_usd IS NULL
                    AND failure IS NULL AND NOT provider_completed AND reserved_usd>0 LIMIT 501""",
                    (lower, row["last_seen"]),
                ).fetchall()
                sample = [e["ref"] for e in entries]
            else:
                entries = c.execute(
                    """SELECT route,count(*) n FROM reply_metrics WHERE stamp BETWEEN %s AND %s
                    AND reason='budget' GROUP BY route LIMIT 32""",
                    (lower, row["last_seen"]),
                ).fetchall()
                sample = {
                    e["route"]: ai.model_for(cfg, e["route"])
                    for e in entries
                    if e["route"] in diagnostics.ROLES
                }
                if (
                    len(sample) != len(entries)
                    or sum(e["n"] for e in entries) < row["occurrences"]
                ):
                    sample = {}
            if (
                not sample
                or len(sample) > 500
                or (isinstance(sample, list) and len(sample) < row["occurrences"])
            ):
                continue
            if isinstance(sample, list):
                sample = sorted(set(sample + snapshot.get("sample", [])))
                if len(sample) > 500:
                    continue
            else:
                sample = snapshot.get("sample", {}) | sample
            snapshot = {"last": str(row["last_seen"]), "sample": sample}
            activities.remember(c, ":" + name, json.dumps(snapshot))
        sample = snapshot["sample"]
        if row["symptom"] == "aged_holds":
            ok = c.execute(
                "SELECT count(*) n FROM ai_usage WHERE ref=ANY(%s) AND estimated_usd IS NOT NULL",
                (sample,),
            ).fetchone()["n"] == len(sample)
            ok = (
                ok
                and not c.execute(
                    """SELECT 1 FROM ai_usage WHERE estimated_usd IS NULL AND reserved_usd>0 AND NOT provider_completed
                AND failure IS NULL AND created_at<%s LIMIT 1""",
                    (now - timedelta(hours=1),),
                ).fetchone()
            )
        else:
            ok = not c.execute(
                "SELECT 1 FROM reply_metrics WHERE reason='budget' AND stamp>%s AND stamp<=%s LIMIT 1",
                (row["last_seen"], now),
            ).fetchone()
            costs = ai.spending(c, as_of=now)
            for role, model in sample.items():
                stats = c.execute(
                    """SELECT count(*) n,max(reserved_usd) hold,max(created_at)-min(created_at) span FROM ai_usage
                WHERE role=%s AND model=%s AND validated AND estimated_usd IS NOT NULL AND created_at>%s AND created_at<=%s""",
                    (
                        role,
                        model,
                        max(row["last_seen"], now - timedelta(hours=24)),
                        now,
                    ),
                ).fetchone()
                ok = (
                    ok
                    and model == ai.model_for(cfg, role)
                    and stats["n"] >= cfg.incident_threshold
                    and stats["span"] >= timedelta(hours=1)
                    and not ai.limiting(
                        costs, cfg, role, max(cfg.request_reserve, stats["hold"])
                    )
                )
        status = "recovering" if ok else "open"
        if status != row["status"]:
            c.execute(
                "UPDATE incidents SET status=%s,revision=revision+1 WHERE id=%s",
                (status, row["id"]),
            )
