"""Compare explicit observations, never the absence of reporting."""

import re
from statistics import mean

from psycopg.types.json import Jsonb


def observations(c, trial, ids, day, *, lock=True):
    rows = c.execute(
        """SELECT id,day,topic,minutes FROM activities WHERE id=ANY(%s) AND NOT cancelled
        AND source_type IN ('text','voice','workday') AND status IN ('CONFIRMED','OBSERVED')
        AND minutes>0 AND day<=%s AND work_band IS NULL AND work_subset IS NULL
        AND relation IS NULL AND estimate_start IS NULL
        AND timing_precision IS DISTINCT FROM 'estimated' AND confidence IS DISTINCT FROM 'estimated'
        AND (status='CONFIRMED' OR source_type='workday') AND kind!='running' ORDER BY day,id"""
        + (" FOR SHARE" if lock else ""),
        (ids, day),
    ).fetchall()
    if (
        len(rows) != len(ids)
        or len({r["topic"] for r in rows}) != 1
        or len({r["day"] for r in rows}) != len(ids)
    ):
        return
    before = [r["minutes"] for r in rows if r["day"] < trial["started"]]
    after = [r["minutes"] for r in rows if r["day"] >= trial["started"]]
    if len(before) < 3 or len(after) < 2:
        return
    return {
        "ids": ids,
        "before": before,
        "after": after,
        "topic": rows[0]["topic"],
        "dates": [str(r["day"]) for r in rows],
    }


def effort(m):
    gross = (mean(m["before"]) - mean(m["after"])) * len(m["after"])
    return gross, m["setup"] + m["maintenance"] + m.get("review", 0)


def summary(m):
    gross, cost = effort(m)
    net = gross - cost
    status = "Owner-verified net" if m["verified"] else "Estimated net"
    return (
        f"{m['topic']} · {len(m['before'])} baseline observations averaging {mean(m['before']):g} min → "
        f"{len(m['after'])} after averaging {mean(m['after']):g} min. Estimated gross {gross:g} min. "
        f"Setup {m['setup']} min · review {m.get('review', 0)} min · maintenance {m['maintenance']} min. {status} {net:g} min over recorded runs."
    )


def measure(c, day, arg):
    m = re.fullmatch(
        r"(measure|verify) (\d{1,12})(?: ([\d,]{1,240}) (\d{1,5}) (\d{1,5})(?: (\d{1,5}))?)?",
        arg,
    )
    usage = "Use /experiments measure ID 1,2,3,4,5 setupMinutes maintenanceMinutes."
    if not m:
        return usage
    trial = c.execute(
        "SELECT * FROM experiments WHERE id=%s FOR UPDATE", (int(m[2]),)
    ).fetchone()
    if not trial or trial["status"] != "active":
        return "Choose an active trial."
    prior = trial["measurement"]
    if m[1] == "verify":
        if not prior or m[3]:
            return usage
        fresh = observations(c, trial, prior["ids"], day)
        if not fresh or any(prior[k] != v for k, v in fresh.items()):
            return "Evidence changed. Measure again."
        result = {**prior, "verified": True}
    else:
        if not m[3] or not re.fullmatch(r"\d{1,18}(?:,\d{1,18})*", m[3]):
            return usage
        data = observations(c, trial, list(map(int, m[3].split(","))), day)
        if not data:
            return "Insufficient evidence. Choose one topic on distinct days, three runs before and two or more after the change. Missing logs cannot count as savings."
        result = {
            **data,
            "setup": int(m[4]),
            "maintenance": int(m[5]),
            "review": int(m[6] or 0),
            "verified": False,
        }
    c.execute(
        "UPDATE experiments SET measurement=%s WHERE id=%s",
        (Jsonb(result), trial["id"]),
    )
    return summary(result) + (
        ""
        if result["verified"]
        else f" Only if scope, effort and actual time returned are comparable and correct, send /experiments verify {trial['id']}."
    )


def current(c, trial, day):
    prior = trial["measurement"]
    if not prior:
        return ""
    fresh = observations(c, trial, prior["ids"], day)
    if not fresh or any(prior[k] != v for k, v in fresh.items()):
        return " · measurement needs review"
    return " · " + summary(prior)
