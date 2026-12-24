"""Run as the deployment user. No unit names or shell commands come from a file."""

import argparse
import json
import os
import subprocess
import time
from pathlib import Path

CORE = (
    "aurora.service",
    "aurora-jobs.timer",
    "aurora-calendar-sync.timer",
    "aurora-backup.timer",
)
WEB = "aurora-ledger.service"
REFRESH = "aurora-ledger-refresh.service"
TIMER = "aurora-ledger-refresh.timer"
SOCKETS = ("aurora-codex.socket", "aurora-engineering.socket")
STOP = (TIMER, WEB, *SOCKETS)
AUTONOMOUS = "aurora-commission.timer"
UNITS = (
    *CORE,
    *STOP,
    REFRESH,
    AUTONOMOUS,
    "aurora-commission.service",
    "aurora-jobs.service",
    "aurora-calendar-sync.service",
    "aurora-backup.service",
)


def system(*args):
    return subprocess.check_output(["systemctl", *args], text=True).strip()


def snapshot():
    units = {}
    for unit in UNITS:
        fields = system("show", "--property=LoadState,ActiveState,UnitFileState", unit)
        record = dict(line.split("=", 1) for line in fields.splitlines())
        if (
            record.get("LoadState") not in ("loaded", "not-found")
            or "ActiveState" not in record
        ):
            raise SystemExit("Inspect unit state for " + unit)
        units[unit] = record
    return units


def idle(state):
    for unit in (*STOP, REFRESH, "aurora-commission.service", AUTONOMOUS):
        if state[unit]["ActiveState"] not in (
            ("active", "inactive") if unit in STOP else ("inactive",)
        ):
            raise SystemExit("Wait for idle optional units. Inspect " + unit)
    if state[AUTONOMOUS].get("UnitFileState") not in ("disabled", "masked", "", None):
        raise SystemExit("Commission scheduling must remain disabled")
    if system(
        "list-units",
        "--no-legend",
        "--state=active,activating,deactivating",
        "aurora-codex@*.service",
        "aurora-engineering@*.service",
    ):
        raise SystemExit("An assignment is in progress")


def control(command, unit):
    subprocess.run(["sudo", "systemctl", command, unit], check=True)


def run(command, path):
    current = snapshot()
    idle(current)
    if command == "record":
        with path.open("x") as f:
            json.dump({"time": time.time(), "units": current}, f, indent=2)
        for unit, r in current.items():
            print(unit, r["LoadState"], r.get("UnitFileState", ""), r["ActiveState"])
        return
    if (
        path.is_symlink()
        or path.stat().st_uid != os.getuid()
        or path.stat().st_mode & 0o077
    ):
        raise SystemExit("Use your own private snapshot")
    data = json.loads(path.read_text())
    before = data["units"]
    if not 0 <= time.time() - data["time"] < 86400 or set(before) != set(UNITS):
        raise SystemExit("Review stale or incomplete snapshot manually")
    for unit in UNITS:
        for field in ("LoadState", "UnitFileState"):
            if current[unit].get(field) != before[unit].get(field):
                raise SystemExit(
                    "Review changed installation or enablement for " + unit
                )
    active = [u for u in STOP if before[u]["ActiveState"] == "active"]
    if any(current[u]["ActiveState"] == "active" and u not in active for u in STOP):
        raise SystemExit("Unexpected activation. Review before continuing.")
    if command == "pause":
        for unit in STOP:
            if unit in active and current[unit]["ActiveState"] == "active":
                control("stop", unit)
        after = snapshot()
        idle(after)
        if any(after[u]["ActiveState"] != "inactive" for u in STOP):
            raise SystemExit("Optional units still active")
        print("Optional units idle. No enablement changes.")
        return
    if (
        any(current[u]["ActiveState"] != before[u]["ActiveState"] for u in CORE)
        or current[CORE[0]]["ActiveState"] != "active"
    ):
        raise SystemExit("Check core health and timer states first")
    if command == "ledger":
        if WEB in active or TIMER in active:
            control("start", REFRESH)
            if system("show", "--property=Result", "--value", REFRESH) != "success":
                raise SystemExit("Ledger refresh failed")
        selected = (WEB, TIMER)
    elif command == "sockets":
        selected = SOCKETS
    else:
        raise ValueError
    for unit in selected:
        if unit in active and current[unit]["ActiveState"] == "inactive":
            control("start", unit)
            if system("is-active", unit) != "active":
                raise SystemExit("Failed to resume " + unit)
            print("Resumed", unit)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["record", "pause", "ledger", "sockets"])
    parser.add_argument("snapshot", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    run(args.command, args.snapshot)
