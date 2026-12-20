from datetime import UTC, datetime, timedelta

from .activities import handle
from .config import Settings
from .db import transaction
from .demo import fixture

SCRIPT = [
    "My main priority this week is getting Aurora working.",
    "Spent an hour preparing the weekly report.",
    "Gathering it. About 80%.",
    "What would that involve?",
    "Add that to the backlog.",
    "Just spent 45 minutes walking the dog.",
    "Actually it was only 30 minutes.",
    "Spent two hours watching my daughter play football. Really enjoyed it.",
    "Started working on Aurora.",
    "Finished working on Aurora.",
    "How much time have I spent working on Aurora?",
    "Could delegate scheduling to a colleague.",
    "The team lead",
    "/delegate",
    "Challenge me more.",
    "I've just started thinking about another app idea.",
    "Have I made progress against my priorities?",
]


def run():
    print("Offline synthetic conversation · deterministic responses · no AI calls")
    cfg = Settings(telegram_user_id=1001)
    now = datetime(2026, 6, 11, 9, tzinfo=UTC)
    with fixture() as conn:
        for n, text in enumerate(SCRIPT):
            now += timedelta(minutes=80 if n == 9 else 1)
            with transaction(conn, cfg) as c:
                print(f"\nStephen › {text}\nAurora  › {handle(c, text, now, cfg, n)}")


if __name__ == "__main__":
    run()
