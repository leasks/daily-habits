"""Eligibility always uses the processing clock, never a Telegram timestamp."""

from datetime import UTC, datetime


def now():
    return datetime.now(UTC)


def today(cfg):
    return now().astimezone(cfg.zone).date()
