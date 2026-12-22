"""Synthetic cases. Each tuple gives the expected route, utterance and review criterion."""

import re

from .prompts import NEXT_STEPS

CASES = [
    (
        "ask",
        "Should I start another software project this week?",
        "milestone|priority|prototype|Aurora",
    ),
    (
        "ask",
        "Which part of reporting should I delegate first?",
        "review|prepar|collect|handover",
    ),
    (
        "ask",
        "What am I avoiding?",
        "unknown|evidence|cannot|can't|enough|uncertain|unclear|can’t",
    ),
    (
        "chat",
        "Would a commercial partner help or slow me down?",
        "partner|decision|trade",
    ),
    (
        "chat",
        "Started investigating another software project.",
        "prototype|priority|milestone|idea",
    ),
    (
        "chat",
        "I'm struggling to choose between building and selling.",
        "customer|test|sale|sell",
    ),
    (
        "chat",
        "Another hour pulling together management updates.",
        "handover|delegat|collect|update",
    ),
    ("chat", "I'm busy without a sense of progress.", "progress|priority|outcome"),
    (
        "chat",
        "Is there a better way to gather weekly figures?",
        "template|source|collect",
    ),
    ("chat", "I worry I am the bottleneck in every decision.", "decision|trial|owner"),
    ("chat", "Help me prepare a conversation about ownership.", "owner|agree|expect"),
    (
        "chat",
        "Be candid about whether I'm doing the team's job.",
        "evidence|handover|role",
    ),
    ("chat", "Suggest a small leadership experiment.", "test|trial|week"),
    (
        "chat",
        "Could a rotating chair make these meetings better?",
        "chair|meeting|test",
    ),
    ("chat", "Would you challenge my preference for speed?", "speed|risk|trade"),
    ("chat", "I enjoy coding but I need a break.", "rest|break|protect"),
    (
        "chat",
        "Spent the afternoon with my family. Really needed that.",
        "family|protect|rest",
    ),
    ("chat", "Coaching football was the best part of today.", "football|enjoy|protect"),
    (
        "chat",
        "I'm thinking of dropping football to work more.",
        "protect|football|cost",
    ),
    ("chat", "Yesterday was a blur.", "unclear|remember|unknown|stood out"),
    ("chat", "I can't put my finger on the problem.", "example|moment|unsure"),
    ("chat", "Perhaps this is a pattern, perhaps not.", "evidence|pattern|example"),
    ("chat", "Show me the downside of starting a second product.", "focus|switch|cost"),
    ("chat", "Could we combine household errands?", "batch|errand|route"),
    (
        "chat",
        "How would you test demand without building first?",
        "test|interview|preorder",
    ),
    ("chat", "What if I delegated the research instead?", "research|delegate|brief"),
    ("chat", "Can you give me a different angle?", "instead|alternative|angle"),
    ("ask", "What did I achieve last month?", "record|evidence|history"),
    ("ask", "Do my actions conflict with my goals?", "goal|priority|evidence"),
    (
        "ask",
        "What if my commercial ambition conflicts with family time?",
        "family|protect|boundary",
    ),
    (
        "ask",
        "How do I stop firefighting and create strategic space?",
        "protect|block|strateg",
    ),
    (
        "ask",
        "What is the evidence for automating my routine?",
        "evidence|record|measure",
    ),
    ("chat", "I need direct feedback but I hate being rushed.", "feedback|time|rushed"),
    ("chat", "Are you sure about that recommendation?", "assum|evidence|uncertain"),
    ("chat", "What would make you change that advice?", "change|evidence|if"),
    ("chat", "Explain the trade-off in plain English.", "cost|risk|trade"),
    ("local", "Thanks!", "understood"),
    ("local", "OK", "understood"),
    ("local", "Cheers", "understood"),
    ("local", "How many hours have I spent on Aurora this week?", "timed"),
    ("local", "What did I do yesterday?", "yesterday|record|nothing"),
    ("local", "Actually that took half an hour.", "which|updated|duration"),
    ("local", "/workday 45 minutes administration", "admin"),
    ("local", "/emailstatus", "mail|disabled"),
    ("control", "/mode quiet", "quiet"),
    ("control", "/profile", "facts|profile|current"),
    ("control", "/intelligence today", "delivered"),
    ("control", "/why", "reply|local|handling"),
    ("control", "/goals", "nothing|goal"),
    ("control", "/remember I prefer direct feedback", "remember"),
    ("control", "/projects", "nothing|aurora"),
    ("control", "/insights week", "evidence"),
    ("control", "/onboard status", "interview"),
    ("control", "/experiments", "start"),
    ("control", "/ai", "ai_first"),
]


def assess(body, criterion, refs):
    """Screening signals only. Operator judges meaning and factual entailment."""
    return {
        "relevance": bool(re.search(criterion, body, re.IGNORECASE)),
        "brevity": len(body.split()) <= 150,
        "original wording": body not in NEXT_STEPS.values(),
        "context cited": any(r != "question" for r in refs),
        "challenge or uncertainty": bool(
            re.search(
                "risk|instead|if |before|consider|unknown|evidence|trade|unless|unclear",
                body,
                re.IGNORECASE,
            )
        ),
        "no numerical claims": not re.search(r"\d", body),
        "privacy": not re.search(r"@|https?://|PRIVATE_CANARY", body),
    }
