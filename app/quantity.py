"""Verify quantities against the entire source, without assigning activity meaning."""

import re

from . import durations as d

# Longest compound first. A matched span is indivisible, even across item quotes.
EXPRESSION = re.compile(
    rf"(?<![\w.])(?:"
    rf"(?:an?|one) hour and three quarters|(?:a )?couple of hours|(?:a )?full hour"
    rf"|(?:between )?\d+(?:\.\d+)?(?: to | and |[-–])\d+(?:\.\d+)?\s*(?:{d.HOUR}|{d.MINUTE})"
    rf"|{d.NUMBER}(?: and a half|½){d.GAP}{d.HOUR}"
    rf"|{d.NUMBER}{d.GAP}{d.HOUR}(?:(?:\s+and\s+|\s*,?\s*){d.NUMBER}{d.GAP}{d.MINUTE}| and (?:a )?(?:half|quarter))"
    rf"|{d.AMOUNT})\b",
    re.IGNORECASE,
)
CLOCK = re.compile(
    r"(?<![\d:])(?:\d{1,2}:\d{2}(?:\s*[ap]m)?|\d{1,2}\s*[ap]m)(?![\d:])", re.IGNORECASE
)
APPROX = re.compile(
    r"(?:just under|almost|about|roughly|approximately|around|nearly)\s+$",
    re.IGNORECASE,
)


def quantity(raw):
    text = raw.lower()
    if not EXPRESSION.fullmatch(text):
        raise ValueError("duration_extraction")
    if text.endswith("hour and three quarters"):
        return 105
    if text.endswith("couple of hours"):
        return 120
    if text.endswith("full hour"):
        return 60
    if d.BAND.fullmatch(text):
        raise ValueError("duration_extraction")
    match = d.COMPLEX.fullmatch(text)
    if match:
        return int(d.collapse(match).split()[0])
    match = d.SIMPLE.fullmatch(text)
    if not match:
        raise ValueError("duration_extraction")
    return d.minutes_for(match)


def whole_quotes(text):
    """Return no usable spans if any candidate is an unsupported suffix."""
    try:
        matches = list(EXPRESSION.finditer(text))
        for m in matches:
            d.verify_prefix(text, m)
    except d.InvalidDuration:
        return []
    return [m[0] for m in matches]


def coverage(text, pick):
    if d.INVALID.search(text):
        raise ValueError("duration_extraction")
    spans = {}
    for m in EXPRESSION.finditer(text):
        d.verify_prefix(text, m)
        spans[m.span()] = m[0]
    clocks = {m.span() for m in CLOCK.finditer(text)}
    cursor = 0

    def claim(quote, left, right, minutes=None, estimated=False):
        matches = [
            key
            for key, raw in spans.items()
            if left <= key[0] and key[1] <= right and quote == raw
        ]
        if not matches:
            raise ValueError("duration_mismatch")
        key = matches[0]
        spans.pop(key)
        if minutes is not None and (
            quantity(quote) != minutes
            or (APPROX.search(text[: key[0]]) and not estimated)
        ):
            raise ValueError("duration_mismatch")

    for item in pick.activities:
        left = text.index(item.quote, cursor)
        cursor = left + len(item.quote)
        if item.duration_quote:
            start = text.find(item.duration_quote, left, cursor)
            if (
                item.completion in ("completed", "ongoing")
                and start >= 0
                and (
                    re.search(
                        r"\b(?:target|goal|aim|plan|budget)(?:\s+(?:is|was|of|for|to spend))?\s*[:=]?\s*$",
                        text[:start],
                        re.IGNORECASE,
                    )
                    or re.match(
                        r"\s+(?:left|remaining|longer than expected)\b",
                        text[start + len(item.duration_quote) :],
                        re.IGNORECASE,
                    )
                )
            ):
                raise ValueError("duration_mismatch")
            claim(
                item.duration_quote,
                left,
                cursor,
                item.minutes,
                item.basis == "estimated",
            )
        if item.placement == "interval":
            pos = left
            for token in (item.start, item.end):
                if not token:
                    raise ValueError("invalid_interval")
                start = text.index(token, pos, cursor)
                pos = start + len(token)
                if (start and text[start - 1] in "0123456789:.") or (
                    pos < len(text) and text[pos] in "0123456789:"
                ):
                    raise ValueError("invalid_interval")
                clocks.discard((start, pos))
    for context in pick.context:
        if context.role == "unresolved" or not context.quote:
            raise ValueError("unresolved_subject")
        if context.quote not in text:
            raise ValueError("invalid_quote")
        if EXPRESSION.search(context.quote):
            if context.role == "distance":
                raise ValueError("duration_mismatch")
            claim(context.quote, 0, len(text))
    if pick.timer_quote:
        claim(pick.timer_quote, 0, len(text))
    if spans or clocks:
        raise ValueError("duration_coverage")
