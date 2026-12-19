"""Treat calendar data strictly as planned observations. No writes to CalDAV."""

import json
from collections.abc import Iterable
from datetime import UTC, date, datetime, time, timedelta
from typing import Protocol

import recurring_ical_events
from icalendar import Calendar

from .activities import event, insert, update
from .parsing import Activity
from .review import bounds


class ReadOnlySource(Protocol):
    """Future adapters (e.g. Gmail) may yield observations but never commands."""

    def observations(self, first: date, last: date) -> Iterable[Activity]: ...


def instant(value, zone):
    if not isinstance(value, datetime):
        value = datetime.combine(value, time.min)
    if not value.tzinfo:
        value = value.replace(tzinfo=zone)
    return value.astimezone(UTC)


def expand(data, name, first, last, cfg):
    if len(data) > 5000000:
        raise ValueError("Calendar too large")
    cal = Calendar.from_ical(data)
    zone = cfg.zone
    result = {}
    recurring = set()
    cancellations = []
    for e in cal.walk("VEVENT"):
        if "RRULE" in e:
            if e["RRULE"]["FREQ"][0] not in ["DAILY", "WEEKLY", "MONTHLY", "YEARLY"]:
                raise ValueError("Unsupported recurrence")
            recurring.add(str(e["UID"]))
        if "RDATE" in e or "RECURRENCE-ID" in e:
            recurring.add(str(e["UID"]))
        if e.get("STATUS") == "CANCELLED":
            cancellations.append(e)
            if "DTSTART" not in e:
                e.add(
                    "dtstart",
                    e.get("RECURRENCE-ID").dt if "RECURRENCE-ID" in e else first,
                )

    def convert(e):
        uid = str(e["UID"])
        raw = e.decoded("DTSTART")
        all_day = not isinstance(raw, datetime)
        start = instant(raw, zone)
        end = instant(e.decoded("DTEND"), zone) if "DTEND" in e else None
        rid = (
            instant(
                e.decoded("RECURRENCE-ID") if "RECURRENCE-ID" in e else raw, zone
            ).isoformat()
            if uid in recurring
            else ""
        )
        ref = json.dumps([name, uid, rid], ensure_ascii=False)
        if len(ref.encode()) > 1200:
            raise ValueError("Invalid identifier")
        title = " ".join(str(e.get("SUMMARY") or "Untitled").split())[:180]
        modified = e.get("LAST-MODIFIED") or e.get("DTSTAMP")
        return Activity(
            source_type="calendar",
            source_ref=ref,
            title=title or "Untitled",
            day=start.astimezone(zone).date(),
            start_at=start,
            end_at=end,
            all_day=all_day,
            minutes=int((end - start).total_seconds() / 60)
            if not all_day and end and end > start
            else None,
            modified=instant(modified.dt, zone) if modified else None,
            kind="event",
            topic=title.lower(),
            status="PLANNED",
            confidence="scheduled",
            cancelled=e.get("STATUS") == "CANCELLED",
        )

    for e in recurring_ical_events.of(cal).between(
        bounds(first, zone), bounds(last + timedelta(days=1), zone)
    ):
        a = convert(e)
        result[a.source_ref] = a
    for e in cancellations:
        a = convert(e)
        if "RECURRENCE-ID" not in e:
            if str(e["UID"]) not in recurring:
                result[a.source_ref] = a
            for item in result.values():
                if json.loads(item.source_ref)[1] == str(e["UID"]):
                    item.cancelled = True
        else:
            result[a.source_ref] = a
    return list(result.values())


def store(c, items):
    for a in items:
        if insert(c, a):
            continue
        row = c.execute(
            """SELECT * FROM activities WHERE source_type='calendar' AND source_ref=%s FOR UPDATE""",
            (a.source_ref,),
        ).fetchone()
        if row["status"] != "PLANNED" or (
            row["modified"] and (not a.modified or a.modified < row["modified"])
        ):
            continue
        if c.execute(
            "SELECT 1 FROM activity_events WHERE activity_id=%s AND action='skip' AND NOT undone",
            (row["id"],),
        ).fetchone():
            continue
        fields = a.model_dump(
            include={
                "start_at",
                "end_at",
                "day",
                "title",
                "topic",
                "minutes",
                "cancelled",
                "modified",
                "all_day",
            }
        )
        if any(row[k] != v for k, v in fields.items()):
            event(
                c,
                row["id"],
                "sync",
                Activity.model_validate(row).model_dump(
                    mode="json", include=set(fields)
                ),
            )
            update(c, row["id"], fields)


def icloud(cfg, first, last):
    import caldav

    names = {x.strip() for x in cfg.calendar_include.split(",") if x.strip()} - {
        x.strip() for x in cfg.calendar_exclude.split(",")
    }
    if not names:
        return []
    if not cfg.icloud_username or not cfg.icloud_password:
        raise ValueError
    items = []
    with caldav.DAVClient(
        url="https://caldav.icloud.com/",
        username=cfg.icloud_username.get_secret_value(),
        password=cfg.icloud_password.get_secret_value(),
        timeout=30,
    ) as client:
        for calendar in client.principal().calendars():
            if str(calendar.name) in names:
                for event_obj in calendar.search(
                    start=bounds(first, cfg.zone),
                    end=bounds(last + timedelta(days=1), cfg.zone),
                    event=True,
                    expand=False,
                ):
                    items.extend(
                        expand(event_obj.data, str(calendar.id), first, last, cfg)
                    )
    return items
