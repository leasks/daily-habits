"""Read-only comparison over the same 56 local dates available in Ledger."""

from collections import Counter
from datetime import UTC, datetime, timedelta

from . import db, review
from .config import Settings
from .ledger_metrics import allocation
from .parsing import Activity


def audit(conn, cfg, day):
    first = day - timedelta(days=55)
    with db.transaction(conn, cfg, readonly=True) as c:
        items = [
            Activity.model_validate(r)
            for r in c.execute(
                """SELECT id,day,'Activity' AS title,source_type,kind,status,start_at,end_at,
        estimate_start,estimate_end,time_window,timing_precision,minutes,confidence,relation,work_subset,work_band,all_day
        FROM activities WHERE NOT cancelled AND topic!='coaching' AND source_type IN ('text','voice','workday','calendar')
        AND (source_type!='workday' OR %s) AND (day BETWEEN %s AND %s OR
        (coalesce(end_at,estimate_end)>%s AND coalesce(start_at,estimate_start)<%s))""",
                (
                    cfg.workday_enabled,
                    first,
                    day,
                    review.bounds(first, cfg.zone),
                    review.bounds(day + timedelta(days=1), cfg.zone),
                ),
            )
        ]
    data = allocation(items, first, day, cfg.zone)
    counts = Counter(
        review.timing_class(a)
        for a in review.evidence(items)
        if a.source_type != "workday"
    )
    return {
        **{
            key: counts[key]
            for key in (
                "Explicit",
                "Relative",
                "Approximate",
                "Duration only",
                "Broad window",
            )
        },
        "Missing duration": data["unknown"],
        "Existing confirmed clock minutes": data["timed"],
        "Existing reported minutes outside firm clock": data["floating"],
        "Recorded effort minutes": data["effort"],
        "Newly recognised effort outside firm intervals": data["unplaced_minutes"]
        + data["classes"]["Approximate"],
        "Estimated effort minutes": data["estimates"],
        "Potential overlap records": len(
            data["overlaps"] | {a.id for a in items if a.relation == "overlap"}
        ),
        "Workday observations": len(data["work"]),
        "Eligible Workday components": data["work_count"],
        "Workday minutes separately": data["professional"],
    }


if __name__ == "__main__":
    try:
        cfg = Settings.load()
        with db.connect() as conn:
            report = audit(conn, cfg, datetime.now(UTC).astimezone(cfg.zone).date())
        print("Last 56 local dates including today")
        for key, n in report.items():
            print(key, n)
    except Exception:
        raise SystemExit(
            "Time audit failed. Check owner binding and database."
        ) from None
