"""Offline workout-only interchange. Never write Aurora activities or call a provider."""

import argparse
import fcntl
import hashlib
import json
import os
import re
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Record(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False)
    source: Literal["apple-health", "apple-watch", "manual"]
    identifier: str | None = Field(default=None, pattern=r"^[a-zA-Z0-9_-]{1,80}$")
    sport: Literal["run", "ride", "swim", "walk", "gym", "football"]
    start: str
    end: str
    distance: float | None = Field(default=None, gt=0, le=1000000)
    unit: Literal["km", "mi", "m"] | None = None

    @property
    def interval(self):
        return tuple(
            datetime.fromisoformat(x).astimezone(UTC) for x in (self.start, self.end)
        )

    @model_validator(mode="after")
    def check(self):
        for value in (self.start, self.end):
            if not re.fullmatch(
                r"20\d\d-\d\d-\d\dT\d\d:\d\d:\d\d(?:Z|[+-](?:0\d|1[0-4]):[0-5]\d)",
                value,
            ):
                raise ValueError
        start, end = self.interval
        if not timedelta(0) < end - start <= timedelta(days=1) or end > datetime.now(
            UTC
        ):
            raise ValueError
        if (self.distance is None) != (self.unit is None):
            raise ValueError
        return self

    @property
    def key(self):
        anchor = self.identifier or f"{self.sport}:{self.interval[0].isoformat()}"
        return hashlib.sha256(f"{self.source}:{anchor}".encode()).hexdigest()[:24]

    def describe(self, units):
        start, end = self.interval
        elapsed = (end - start).total_seconds() / 60
        distance = ""
        if self.distance:
            metres = {"km": 1000, "m": 1, "mi": 1609.344}
            distance = (
                f" · {self.distance * metres[self.unit] / metres[units]:.2f} {units}"
            )
        return f"{self.key} {self.source} {self.sport} {self.start} · {elapsed:g} min elapsed{distance}"


class Batch(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    version: int = Field(ge=1, le=1)
    workouts: list[Record] = Field(max_length=2000)


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError
    return dict(pairs)


def read(path):
    with path.open("rb") as stream:
        raw = stream.read(1048577)
    if len(raw) > 1048576:
        raise ValueError
    return Batch.model_validate(json.loads(raw, object_pairs_hook=unique)).workouts


def manual(c, cfg, day):
    from . import specialists

    ids = [r.id for r in specialists.samples(c, "exercise", day)]
    return c.execute(
        "SELECT id,day,start_at,end_at FROM activities WHERE id=ANY(%s)", (ids,)
    ).fetchall()


def reconcile(prior, incoming, manual_rows=(), replace=None, zone=None):
    # No silent merge. Even cross-sport overlaps need review.
    accepted = {r.key: r for r in prior}
    if replace and (
        len(incoming) != 1 or replace not in accepted or incoming[0].key != replace
    ):
        raise ValueError
    results = []
    for row in incoming:
        a, b = row.interval
        status = "new"
        if row == accepted.get(row.key):
            status = "replay"
        elif row.key in accepted and not replace:
            status = "review identity"
        elif any(
            a < other.interval[1] and b > other.interval[0]
            for k, other in accepted.items()
            if k != row.key
        ):
            status = "review overlap"
        elif any(
            (a < r["end_at"] and b > r["start_at"])
            if r["start_at"] and r["end_at"]
            else (
                a.astimezone(zone).date() <= r["day"] <= b.astimezone(zone).date()
                if zone
                else r["day"] == datetime.fromisoformat(row.start).date()
            )
            for r in manual_rows
        ):
            status = "review manual"
        else:
            accepted[row.key] = row
            if replace:
                status = "correction"
        results.append(status)
    return list(accepted.values()), results


def save(path, rows):
    encoded = (
        Batch(version=1, workouts=rows).model_dump_json(exclude_none=True).encode()
    )
    if len(encoded) > 1048576:
        raise ValueError
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        try:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
            os.replace(stream.name, path)
        finally:
            Path(stream.name).unlink(missing_ok=True)


def summary(rows, day, zone, manual_rows=()):
    first = day - timedelta(days=27)
    period = [r for r in rows if first <= r.interval[0].astimezone(zone).date() <= day]
    included, _ = reconcile([], period, manual_rows, zone=zone)
    manual_count = sum(first <= r["day"] <= day for r in manual_rows)
    elapsed = (
        sum((r.interval[1] - r.interval[0]).total_seconds() for r in included) / 60
    )
    return (
        f"{first} – {day} · {len(included)} imported sessions ({sum(r.sport == 'run' for r in included)} runs), {elapsed:g} imported elapsed minutes. "
        f"{manual_count} manual sessions in comparison · {len(period) - len(included)} imports withheld for review. "
        "No changes to Aurora totals."
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action", choices=["validate", "preview", "import", "list", "remove", "summary"]
    )
    parser.add_argument("file", nargs="?", type=Path)
    parser.add_argument("--store", type=Path)
    parser.add_argument("--confirm", action="store_true")
    parser.add_argument("--key")
    parser.add_argument(
        "--check-manual",
        action="store_true",
        help="Read the configured owner's last 56 days of manual exercise",
    )
    parser.add_argument("--units", choices=["km", "mi"], default="km")
    args = parser.parse_args()
    if args.action in ("import", "remove") and not args.confirm:
        parser.error("Explicit --confirm required")
    incoming = []
    if args.action in ("preview", "import", "validate"):
        if not args.file or not (incoming := read(args.file)):
            parser.error("Supply a nonempty workout file")
        if args.action == "validate":
            print(f"Valid format · {len(incoming)} workouts")
            return
    store = args.store
    if (
        not store
        or store.is_symlink()
        or store.parent.stat().st_mode & 0o077
        or store.parent.stat().st_uid != os.getuid()
        or (args.file and store.resolve() == args.file.resolve())
    ):
        parser.error("Choose a separate --store in a private owner directory (0700)")
    directory = os.open(store.parent, os.O_DIRECTORY | os.O_RDONLY)
    try:
        fcntl.flock(directory, fcntl.LOCK_EX)
        prior = read(store) if store.exists() else []
        manual_rows = []
        zone = UTC
        if args.check_manual:
            from . import db
            from .config import Settings

            cfg = Settings.load()
            with db.connect() as conn, db.transaction(conn, cfg, readonly=True) as c:
                zone = cfg.zone
                manual_rows = manual(c, cfg, datetime.now(zone).date())
        if args.action == "summary":
            if not args.check_manual:
                print("Imports only · UTC · manual records unchecked")
            print(summary(prior, datetime.now(zone).date(), zone, manual_rows))
            return
        if args.action == "list":
            for row in prior:
                print(row.describe(args.units))
            return
        if args.action == "remove":
            kept = [r for r in prior if r.key != args.key]
            if len(kept) != len(prior) - 1:
                parser.error("Choose an existing --key")
            save(store, kept)
            print("Removed one observation")
            return
        if not args.check_manual:
            print(
                "Manual records unchecked. Keep these observations separate from Aurora totals."
            )
        kept, statuses = reconcile(prior, incoming, manual_rows, args.key, zone)
        for row, status in zip(incoming, statuses, strict=True):
            print(status, row.describe(args.units))
        if any(s.startswith("review") for s in statuses):
            parser.error("Review conflicts and resubmit. No changes.")
        if args.action == "import" and kept != prior:
            save(store, kept)
            print("Local file updated")
    finally:
        os.close(directory)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, OverflowError, RecursionError):
        raise SystemExit(
            "Invalid workout input, identity or local file. Check the format and permissions."
        ) from None
