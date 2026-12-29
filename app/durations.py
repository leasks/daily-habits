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
WORDS.update(
    {
        word: n
        for n, word in enumerate(
            [
                "thirteen",
                "fourteen",
                "fifteen",
                "sixteen",
                "seventeen",
                "eighteen",
                "nineteen",
            ],
            13,
        )
    }
)
TENS = {
    word: n * 10
    for n, word in enumerate(
        ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"],
        2,
    )
}
ONES = "(?:" + "|".join(list(WORDS)[:9]) + ")"
SEP = r"(?:\s+|[-‑])"
SMALL = "(?:(?:" + "|".join(TENS) + ")(?:" + SEP + ONES + ")?|" + "|".join(WORDS) + ")"
WORDS.update(TENS, another=1)
NUMBER = rf"(?:\d+(?:\.\d+)?|(?:{ONES}|a){SEP}hundred(?:{SEP}(?:and{SEP})?{SMALL})?|{SMALL}|another|an?(?=[ ‑-]))"
HOUR = r"(?:hours?|hrs?|h)"
MINUTE = r"(?:minutes?|mins?|m)"
GAP = r"[-‑ ]*"
FRACTION = (
    r"(?-x:(?:half(?: an?)?|(?:a )?quarter(?: of an?)?|three quarters(?: of an?)?))"
)
UNIT_GAP = rf"(?:\s+more\s+|{GAP})"
AMOUNT = rf"(?:{NUMBER}{UNIT_GAP}(?:{HOUR}|{MINUTE})|{FRACTION}{GAP}{HOUR})\b"
# Only collapse a compound when its units are adjacent. An intervening
# activity name ("hour reading and ...") must remain a split point.
COMPLEX = re.compile(
    rf"""(?<![\w.])(?:
    (?P<whole>{NUMBER})(?:\s+and\s+a\s+half|½){GAP}{HOUR}
    |(?P<hours>{NUMBER}){GAP}{HOUR}(?:
        \s+and\s+(?:a\s+)?(?P<part>half|quarter)\b
        |(?:\s+and\s+|\s*,?\s*)(?P<mins>{NUMBER}){GAP}{MINUTE}
    )
    |(?P<decimal>\d+\.\d+){UNIT_GAP}(?P<unit>{HOUR}|{MINUTE})
    |(?P<fraction>{FRACTION}){GAP}{HOUR}
)\b""",
    re.VERBOSE | re.IGNORECASE,
)
SIMPLE = re.compile(rf"(?<![\w.])({NUMBER}){UNIT_GAP}({HOUR}|{MINUTE})\b")
INVALID = re.compile(
    rf"(?<!\w)(?:[+-]\d+(?:\.\d+)?|[\d.]+\.\.[\d.]*|\d+\.\d+\.[\d.]*|\.\d+|\d+\.|\d+[,/]\d+|\d+\.\s+\d+|\d+\s+\.\d+){UNIT_GAP}(?:{HOUR}|{MINUTE})\b",
    re.IGNORECASE,
)


class InvalidDuration(ValueError):
    pass


def number(token):
    token = token.lower().replace("-", " ")
    if token in ("a", "an"):
        return Decimal(1)
    if re.fullmatch(NUMBER, token) and not token[0].isdigit():
        total = 0
        for word in re.split(SEP, token):
            if word == "hundred":
                total *= 100
            elif word != "and":
                total += 1 if word == "a" else WORDS[word]
        return Decimal(total)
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


# Match both endpoints before a decimal on the right is converted in isolation.
BAND = re.compile(
    rf"(?<![\w.])(?:between\s+)?(\d+(?:\.\d+)?)(?:\s+(?:and|to)\s+|\s*[-–]\s*)(\d+(?:\.\d+)?)\s*({HOUR}|{MINUTE})\b",
    re.IGNORECASE,
)


def range_minutes(match):
    if "." not in match[0]:
        return match[0]
    factor = 60 if match[3].lower().startswith("h") else 1
    low, high = (
        int((number(x) * factor).to_integral_value(rounding=ROUND_HALF_UP))
        for x in match.groups()[:2]
    )
    if not 0 < low < high <= 525600:
        raise InvalidDuration
    return f"{low}–{high} minutes"


# An unsupported compound must never leave a valid-looking suffix.
PREFIX = re.compile(
    rf"\b(?:{'|'.join(w for w in WORDS if w != 'another')}|zero|hundred|thousand|million|point)(?:{SEP}and)?{SEP}$",
    re.IGNORECASE,
)


def verify_prefix(text, match):
    if PREFIX.search(text[: match.start()]):
        raise InvalidDuration("duration_extraction")


def minutes_for(match):
    factor = 60 if match[2].lower().startswith("h") else 1
    value = int((number(match[1]) * factor).to_integral_value(rounding=ROUND_HALF_UP))
    if not 0 < value <= 525600:
        raise InvalidDuration("duration_extraction")
    return value


def normalise(text):
    for m in SIMPLE.finditer(text.lower()):
        if not re.search(
            r"\bbetween (?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve) and $",
            text[: m.start()],
            re.IGNORECASE,
        ):
            verify_prefix(text, m)
    text = re.sub(
        rf"\b({NUMBER})\s+more\s+(?=(?:{MINUTE}|{HOUR})\b)",
        r"\1 ",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(
        r"\b(?:another |a )?couple of hours\b",
        "about 120 minutes",
        text,
        flags=re.IGNORECASE,
    )
    text = BAND.sub(range_minutes, text)
    if INVALID.search(text):
        raise InvalidDuration
    return COMPLEX.sub(collapse, text)
