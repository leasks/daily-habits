"""Generated material is a proposal. Historical facts and receipts have separate renderers."""

import re


def proposed(text):
    from . import reasoning

    text = " ".join(text.split())
    if len(text) > 3200:
        raise ValueError("output_too_long")
    if reasoning.PRIVATE.search(text) or re.search(r"https?://|[<>#\x00-\x08]", text):
        raise ValueError("privacy")
    if reasoning.operational(text) or re.search(
        r"\b(?:my|our) (?:watchlist|list|radar)|\b(?:is|are|it's|now) (?:now )?on (?:the|your) (?:list|plan|calendar)|\b(?:I|we)(?:['’]ve|['’]ll| have| will)\b",
        text,
        re.IGNORECASE,
    ):
        raise ValueError("operation_claim")
    if re.search(
        r"\b(?:you|Stephen)\s+(?:\w+ly\s+)?(?:(?!need\b|feed\b)\w+ed|ran|did|had|were|have done|have been|went|got)\b|\b(?:last|in) (?:week|month|year|December)\b.{0,30}\d",
        text,
        re.IGNORECASE,
    ):
        raise ValueError("personal_claim")
