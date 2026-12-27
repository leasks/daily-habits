"""Positive evidence of participation. A generated category alone is never proof."""

import re

HEALTH = "Health and energy"
LEARNING = "Learning and creativity"
SOFTWARE = "Software development"
# Intransitive motion verbs need a boundary or a physical complement.
TAIL = r"(?=$|[.,;!]|\s+(?:for|with|at|in|on|around|along|up|down|before|after|this|today|yesterday|outside|indoors|outdoors|to (?:the park|work|school|the office)|and then|\d+)\b)"
MOTION = {
    "run": r"ran|running|jogged|jogging|(?:a|my|the|morning|evening|training|easy|long) run|^run",
    "walk": r"walked|walking|walk",
    "ride": r"cycled|cycling|bike ride|went riding",
    "swim": r"swam|swimming|swim",
}
NON_PARTICIPATION = re.compile(
    r"\b(?:watch\w*|spectat\w*|coach\w*|organis\w*|arrang\w*|plan\w*|preparing|took|taking|drove|driving|cancel\w*|missed|skipped|tomorrow|next week|want to|need to|will|didn.t|did not)\b"
)
STUDY = re.compile(
    r"\b(?:learn(?:ing|ed|t)?|stud(?:y|ied|ying)|(?:read|reading|finished) (?:an? |the |my )?(?:book|novel|chapter|textbook|paper|tutorial|course)|coding|programming|develop(?:ing|ed)? aurora|working on aurora|aurora development)\b"
)


def classify(title, category="", topic="", *, owner=False):
    s = " ".join(title.casefold().strip().split())
    if owner and category != HEALTH:
        return "learning" if category in (LEARNING, SOFTWARE) else None
    # Remove only qualifying complements, keeping other negation and plans.
    s = re.sub(
        r"\b(?:with|wearing) (?:my |an? )?apple watch\b|\bwith (?:my |a )?coach\b",
        "",
        s,
    ).strip()
    s = re.sub(r"\b(?:took|taking) (?=(?:a |my )?(?:\d+[- ]minutes? )?walk\b)", "", s)
    if re.search(
        r"\b(?:ran|running|run) (?:on|in|at) (?:\w+ ){0,3}(?:servers?|cloud|docker|laptop|computer|production|linux|windows|ubuntu|background|machine|cluster|python)\b|\b(?:planning|planned|training) (?:for|to)\b|\b(?:online|professional|work|team) training\b",
        s,
    ):
        return None
    if NON_PARTICIPATION.search(s):
        return None
    if re.search(
        r"\b(?:played|playing|play) (?:a game of |five.a.side )?football\b", s
    ):
        return "football"
    if re.search(r"\b(?:runna|treadmill)(?: workout| session| run| training)\b", s):
        return "run"
    if re.search(
        r"\b(?:workout|gym|strength training|exercised|exercising|exercise)\b" + TAIL, s
    ):
        return "gym"
    for sport, pattern in MOTION.items():
        if re.search(r"\b(?:" + pattern + r")\b" + TAIL, s):
            return sport
    if owner:
        return "gym"
    if topic != "email" and STUDY.search(s):
        return "learning"
    return None
