"""Generated material is a proposal. Historical facts and receipts have separate renderers."""

import re


def proposed(text, *, limit=3200):
    from . import reasoning

    text = " ".join(text.split())
    if len(text) > limit:
        raise ValueError("output_too_long")
    if reasoning.PRIVATE.search(text) or re.search(r"https?://|[<>#\x00-\x08]", text):
        raise ValueError("privacy")
    # Prose can recommend future quantities. Owner records and operation
    # state belong to local renderers, even when prose cites an evidence key.
    if re.search(
        r"\b(?:your|our|my|the) (?:[a-z]+ ){0,2}(?:reminder|appointment|commitment|booking|goal|task|plan|request)s? (?:is|are|has|have|was|were|will be)\b",
        text,
        re.IGNORECASE,
    ):
        raise ValueError("operation_claim")
    if re.search(
        r"\b(?:your|our|my) (?:[a-z]+ ){0,2}(?:history|records|logs|statistics|measurements|results)\b",
        text,
        re.IGNORECASE,
    ) or re.search(
        r"\b(?:there (?:are|were)|you have|you.ve|you did|you spent|you read|you slept|total(?:led)?|reported|recorded)\b.{0,32}\d",
        text,
        re.IGNORECASE,
    ):
        raise ValueError("personal_claim")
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
