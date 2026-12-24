"""Recognise whole duration phrases before splitting activities or offsets."""

import re
from decimal import ROUND_HALF_UP, Decimal

WORDS = {
    word: i
    for i, word in enumerate(
        [
            "one",
            "two",
            "three",
            "four",
            "five",
            "six",
            "seven",
            "eight",
            "nine",
            "ten",
            "eleven",
            "twelve",
        ],
        1,
    )
}
WORDS.update(another=1, fifteen=15, twenty=20, thirty=30, forty=40, ninety=90)
NUMBER = r"(?:\d+(?:\.\d+)?|an?(?=[ ‑-])|forty[- ]five|" + "|".join(WORDS) + ")"
HOUR = r"(?:hours?|hrs?|h)"
MINUTE = r"(?:minutes?|mins?|m)"
GAP = r"[-‑ ]*"
FRACTION = (
    r"(?-x:(?:half(?: an?)?|(?:a )?quarter(?: of an?)?|three quarters(?: of an?)?))"
)
AMOUNT = rf"(?:{NUMBER}{GAP}(?:{HOUR}|{MINUTE})|{FRACTION}{GAP}{HOUR})\b"
# Only collapse a compound when its units are adjacent. An intervening
# activity name ("hour reading and ...") must remain a split point.
COMPLEX = re.compile(
    rf"""(?<![\w.])(?:
    (?P<whole>{NUMBER})(?:\s+and\s+a\s+half|½){GAP}{HOUR}
    |(?P<hours>{NUMBER}){GAP}{HOUR}(?:
        \s+and\s+(?:a\s+)?(?P<part>half|quarter)\b
        |(?:\s+and\s+|\s*,?\s*)(?P<mins>{NUMBER}){GAP}{MINUTE}
    )
    |(?P<decimal>\d+\.\d+){GAP}(?P<unit>{HOUR}|{MINUTE})
    |(?P<fraction>{FRACTION}){GAP}{HOUR}
)\b""",
    re.VERBOSE | re.IGNORECASE,
)
SIMPLE = re.compile(rf"(?<![\w.])({NUMBER}){GAP}({HOUR}|{MINUTE})\b")
INVALID = re.compile(
    rf"(?<!\w)(?:[+-]\d+(?:\.\d+)?|[\d.]+\.\.[\d.]*|\d+\.\d+\.[\d.]*|\.\d+|\d+\.|\d+[,/]\d+|\d+\.\s+\d+|\d+\s+\.\d+){GAP}(?:{HOUR}|{MINUTE})\b",
    re.IGNORECASE,
)


class InvalidDuration(ValueError):
    pass


def number(token):
    token = token.lower().replace("-", " ")
    if token in ("a", "an"):
        return Decimal(1)
    if token == "forty five":
        return Decimal(45)
    if token in WORDS:
        return Decimal(WORDS[token])
    if len(token) > 16:
        raise InvalidDuration
    return Decimal(token)


def collapse(match):
    if match["whole"]:
        value = number(match["whole"]) * 60 + 30
    elif match["hours"]:
        extra = (
            number(match["mins"])
            if match["mins"]
            else Decimal(30 if match["part"].lower() == "half" else 15)
        )
        if extra >= 60 or "." in match["hours"]:
            raise InvalidDuration
        value = number(match["hours"]) * 60 + extra
    elif match["decimal"]:
        value = number(match["decimal"]) * (
            60 if match["unit"].lower().startswith("h") else 1
        )
    else:
        phrase = match["fraction"].lower()
        value = Decimal(
            45
            if phrase.startswith("three")
            else 30
            if phrase.startswith("half")
            else 15
        )
    minutes = int(value.to_integral_value(rounding=ROUND_HALF_UP))
    if not 0 < minutes <= 525600:
        raise InvalidDuration
    return f"{minutes} minutes"


def normalise(text):
    if INVALID.search(text):
        raise InvalidDuration
    return COMPLEX.sub(collapse, text)
