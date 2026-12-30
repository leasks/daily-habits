"""Generated material is a proposal. Historical facts and receipts have separate renderers."""

import re

# Attribution is checked against a complete clause in the current permitted
# statement. A matching digit elsewhere in the packet is not evidence.
CLAUSE = re.compile(r"(?<=[.!?;])\s+|\n+")
ATTRIBUTED = re.compile(
    r"you (?:reported|said|provided|gave)(?: that)?\s+(.+)", re.IGNORECASE
)
QUANTITY = re.compile(
    r"\d|\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\w+teen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|half|quarter)\b",
    re.IGNORECASE,
)
# Indicative measurements, past events, possessive metrics and apparent data
# sources are reserved for record renderers. A proposal is not a past event.
OBSERVED = re.compile(
    r"\b(?:yesterday|previously|last (?:night|week|month|year)|there were|had|was|were|has been|have been|took|spent|ran|saw|cost you|(?:you|we|it|aurora|requests?|repairs?|calls?|runs?) (?:have )?\w+ed)\b"
    r"|\b(?:your|our|my|Aurora(?:['’]s)?)\b.{0,60}\b(?:is|are|has|have|shows?|stands?|totals?|accounts?|averages?)\b"
    r"|\b(?:you have|you did|you['’]ve|reported|recorded|totalled|lasted)\b"
    r"|\b(?:rate|average|total|count|duration|latency|failures?|errors?|requests?|repairs?|success|cost|log[s]?|records?|diagnostics)\b\s*(?:is|are|of|at|=|:|shows?|indicates?)\s*\d",
    re.IGNORECASE,
)
PROPOSAL = re.compile(
    r"\b(?:if|suppose|assuming|hypothetical|target|aim|could|would|should|consider|try|propose|recommend|example|allow|plan for|estimate|budget for|test|trial|simulate|limit|compare|benchmark|threshold|cap|set|start|use|keep|at most|up to|at least|per second)\b",
    re.IGNORECASE,
)
# Observational metrics in free text have no trustworthy source. Numerical
# targets/examples are fine, even when a diagnostics packet is available.
METRIC = re.compile(
    r"\b(?:failures?|errors?|calls?|requests?|repairs?|attempts?|invalid outputs?|rejections?|latency|success|validation rate|failure rate)\b",
    re.IGNORECASE,
)
INSPECTION = re.compile(
    r"\b(?:i|we|aurora)(?:['’]ve| have| has| also| just)* (?:inspected|accessed|checked|reviewed|queried|read|analysed|examined|scanned|looked (?:at|through))\b",
    re.IGNORECASE,
)


def normal(value):
    return " ".join(value.casefold().split()).strip(" .!")


def grounded_prose(text, statement, *, diagnostics=False):
    if INSPECTION.search(text):
        raise ValueError("operation_claim")
    supplied = {
        re.sub(
            r"^i (?:reported|said|provided|gave|saw|observed) (?:that )?", "", normal(v)
        )
        for v in CLAUSE.split(statement)
    }
    remaining = []
    for sentence in CLAUSE.split(text):
        clause = normal(sentence)
        attributed = ATTRIBUTED.fullmatch(clause)
        if attributed:
            if not attributed[1] or attributed[1] not in supplied:
                raise ValueError("unsupported_attribution")
            continue
        # A list position or software version is not a measurement. In a
        # diagnostic answer every remaining quantity must be prospective or
        # attributed. The observed numbers come from the local report.
        prose = re.sub(
            r"^\s*(?:[-*]|\d+[.)])(?:\s+|$)|\bv?\d+\.\d+\.\d+\b",
            "",
            sentence.casefold(),
        )
        for part in re.split(r",|\b(?:but|because|although|whereas|and)\b", prose):
            if not QUANTITY.search(part):
                continue
            claim = OBSERVED.search(part)
            proposal = PROPOSAL.search(part)
            if claim and (not proposal or claim.start() < proposal.start()):
                raise ValueError("personal_claim")
            # A period-labelled measurement is ambiguous even without a verb.
            # Require prospective framing or the structured record renderer.
            if not proposal and re.search(
                r"\b(?:this|today|tonight|current|so far|to date)\b[^:]*?(?::|[–—])",
                part,
            ):
                raise ValueError("personal_claim")
            if METRIC.search(part) and not proposal:
                raise ValueError("personal_claim")
            if (
                diagnostics
                and not proposal
                and not (part.strip().startswith("there are ") and "%" not in part)
            ):
                raise ValueError("personal_claim")
        remaining.append(sentence)
    return " ".join(remaining)


def proposed(text, *, limit=3200, statement=None, diagnostics=False):
    from . import reasoning

    original = text
    text = " ".join(text.split())
    if len(text) > limit:
        raise ValueError("output_too_long")
    if reasoning.PRIVATE.search(text) or re.search(r"https?://|[<>#\x00-\x08]", text):
        raise ValueError("privacy")
    if statement is not None:
        if reasoning.operational(text):
            raise ValueError("operation_claim")
        text = grounded_prose(original, statement, diagnostics=diagnostics)
    # Prose can recommend future quantities. Owner records and operation
    # state belong to local renderers, even when prose cites an evidence key.
    if re.search(
        r"\b(?:your|our|my|the) (?:[a-z]+ ){0,2}(?:reminder|appointment|commitment|booking|goal|task|plan|request)s? (?:is|are|has|have|was|were|will be)\b",
        text,
        re.IGNORECASE,
    ):
        raise ValueError("operation_claim")
    if (
        re.search(
            r"\b(?:your|our|my) (?:[a-z]+ ){0,2}(?:history|records|logs|statistics|measurements|results)\b",
            text,
            re.IGNORECASE,
        )
        or statement is None
        and re.search(
            r"\b(?:there (?:are|were)|you have|you.ve|you did|you spent|you read|you slept|total(?:led)?|reported|recorded)\b.{0,32}\d",
            text,
            re.IGNORECASE,
        )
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
