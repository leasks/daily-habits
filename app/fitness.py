"""Normalised completed exercise only. No provider transport, routes or health samples."""

from dataclasses import dataclass
from datetime import date
from typing import Protocol


@dataclass(frozen=True)
class Workout:
    identity: str
    day: date
    minutes: int
    sport: str
    enjoyed: bool = False
    estimated: bool = False


class FitnessEvidence(Protocol):
    def completed(self, first: date, last: date) -> list[Workout]: ...


def reconcile(workouts, first, last):
    # Source adapters must supply a common owner-scoped identity for known copies.
    unique = {}
    for w in workouts:
        if (
            not isinstance(w, Workout)
            or not w.identity
            or type(w.minutes) is not int
            or not 0 < w.minutes <= 1440
            or w.sport not in {"run", "walk", "ride", "swim", "gym", "football"}
        ):
            raise ValueError("Invalid exercise evidence")
        if first <= w.day <= last and unique.setdefault(w.identity, w) != w:
            raise ValueError("Conflicting workout")
    return sorted(unique.values(), key=lambda w: w.day, reverse=True)
