from datetime import UTC, datetime

import pytest

from app import correspondence, parsing, reasoning
from app.mailopoly import Message
from app.passive_demo import PERSONAL, message, settings

NOW = datetime(2026, 12, 25, 17, tzinfo=UTC)
CFG = settings()


@pytest.mark.parametrize(
    "subject,level",
    [
        ("Your train is no longer delayed today.", "informational"),
        (
            "Your appointment tomorrow is confirmed. Cancellation policy applies.",
            "informational",
        ),
        (
            "Booking confirmation 26 December. Free cancellation until midnight.",
            "informational",
        ),
        ("Your payment is overdue today.", "important"),
        ("Flight cancelled tomorrow 26 December.", "urgent"),
    ],
)
def test_mail(subject, level):
    data = message(PERSONAL[0], 1, subject)
    data["date"] = NOW
    assert correspondence.assess(Message(**data), CFG).bucket == level


def test_capture():
    (a,) = parsing.parse(
        "Spent another couple of hours developing Aurora this afternoon. Probably spent more time than I should have but really enjoyed learning how everything works.",
        NOW,
        CFG,
    )
    assert (
        a.minutes == 120
        and a.confidence == "estimated"
        and a.enjoyment
        and a.time_window
    )
    items = parsing.parse(
        "Did an hour in the garden, went shopping for about 40 minutes and spent the rest of the afternoon with family.",
        NOW,
        CFG,
    )
    assert [a.minutes for a in items] == [60, 40, None]
    (a,) = parsing.parse(
        "Spent an hour doing that report again. It's becoming ridiculous but it's too sensitive to automate.",
        NOW,
        CFG,
    )
    assert a.automation is False and a.minutes == 60 and a.frustration


def test_context_veto():
    with pytest.raises(ValueError, match="excluded action"):
        reasoning.guard(
            {
                "interpretation": "advice",
                "reply": "Automate the step",
                "references": ["activity1"],
                "category": "",
            },
            {"evidence": {"activity1": [{"automation": False}]}},
            CFG,
        )


@pytest.mark.parametrize(
    "claim",
    [
        "Automate the process",
        "Measure 10 hours saved",
        "Compare scripts",
        "Compare https://example.invalid",
        "Compare delegation costs",
    ],
)
def test_reject_unbounded_experiments(claim):
    from app.assessment import Experiment

    with pytest.raises(ValueError):
        Experiment(
            trial="simplify",
            confidence="low",
            reference="summary",
            hypothesis="Repeated effort may hide duplication.",
            comparison=claim,
        ).detail()
