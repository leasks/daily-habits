"""Treat calendar data strictly as planned observations. No writes to CalDAV."""

import json
import logging
from collections.abc import Iterable
from datetime import UTC, date, datetime, time, timedelta
from typing import Protocol
from unicodedata import normalize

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
        if all_day and end is None:
            from datetime import timedelta

            end = instant(raw + timedelta(days=1), zone)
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
            title=("Tentative · " if e.get("STATUS") == "TENTATIVE" else "")
            + (title or "Untitled"),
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
    # Serialise calendar writers only. A row lock cannot protect a missing
    # occurrence when a scheduled import overlaps a manual one.
    c.execute("SELECT pg_advisory_xact_lock(817362)")
    for a in items:
        row = c.execute(
            """SELECT * FROM activities WHERE user_id=aurora_uid() AND source_type='calendar' AND source_ref=%s FOR UPDATE""",
            (a.source_ref,),
        ).fetchone()
        if row is None:
            insert(c, a)
            continue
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


def calendar_names(value: str) -> set[str]:
    return {normalize("NFC", name.strip()) for name in value.split(",") if name.strip()}


def client_for(cfg):
    import caldav

    if not cfg.icloud_username or not cfg.icloud_password:
        raise ValueError("Missing iCloud credentials")
    return caldav.DAVClient(
        url="https://caldav.icloud.com/",
        username=cfg.icloud_username.get_secret_value(),
        password=cfg.icloud_password.get_secret_value(),
        timeout=30,
    )


def discover(client):
    for calendar in client.principal().calendars():
        name = calendar.get_display_name() or ""
        yield normalize("NFC", name.strip()), calendar


def calendar_status(cfg):
    """Explicit terminal diagnostic. Never call this from scheduled jobs."""
    include = calendar_names(cfg.calendar_include)
    exclude = calendar_names(cfg.calendar_exclude)
    with client_for(cfg) as client:
        available = [name for name, _ in discover(client)]
    lines = [f"iCloud returned {len(available)} calendars"]
    for name in sorted(set(available) | include):
        if name in exclude:
            state = "EXCLUDED"
        elif name not in include:
            state = "AVAILABLE"
        elif name not in available:
            state = "NOT FOUND"
        else:
            state = "SELECTED"
        lines.append(f"{state} {name!r}")
    return "\n".join(lines)


def icloud(cfg, first, last):
    names = calendar_names(cfg.calendar_include) - calendar_names(cfg.calendar_exclude)
    if not names:
        return Partial()
    items = []
    matched = set()
    with client_for(cfg) as client:
        for name, calendar in discover(client):
            if name not in names:
                continue
            matched.add(name)
            for event_obj in calendar.search(
                start=bounds(first, cfg.zone),
                end=bounds(last + timedelta(days=1), cfg.zone),
                event=True,
                expand=False,
            ):
                items.extend(expand(event_obj.data, str(calendar.id), first, last, cfg))
    if names - matched:
        logging.getLogger("aurora.calendar").warning(
            "%d of %d requested calendar names missing. Run calendar-status privately.",
            len(names - matched),
            len(names),
        )
        return Partial(items)
    return items


class Partial(list):
    """Usable entries with missing requested sources."""


def subscription(cfg, first, last):
    """Read one operator-configured feed. Never use its secret URL as an event ID."""
    import httpx

    raw = cfg.ics_subscription_url.get_secret_value()
    if not raw:
        return []
    url = httpx.URL(raw)
    if url.scheme == "webcal":
        url = url.copy_with(scheme="https")
    if url.scheme != "https" or not url.host or url.userinfo:
        raise ValueError("Expected a secure calendar feed")
    data = bytearray()
    with httpx.stream("GET", url, timeout=30, follow_redirects=False) as response:
        response.raise_for_status()
        for chunk in response.iter_bytes(65536):
            if len(data) + len(chunk) > 5000000:
                raise ValueError("Calendar too large")
            data.extend(chunk)
    return expand(bytes(data), "subscription", first, last, cfg)
