"""Owner intent about one activity. None is silence, False an explicit veto."""

import re

ACTIONS = {
    "automation": re.compile(r"\bautomat(?:e[ds]?|ing|ion|ions)\b"),
    "delegation": re.compile(r"\b(?:delegat(?:e[ds]?|ing|ion)|hand over)\b"),
}
NEGATIVE = re.compile(
    r"\b(?:not|no|never|don't|doesn't|wouldn't|shouldn't|can't|cannot|isn't|won't|avoid|against|unsuitable|inappropriate|without|instead of|too sensitive to|hate(?: the idea of)?)\b"
)
PROTECT = re.compile(
    r"\b(?:keep (?:doing |handling )?(?:this|it|that) myself|want to protect|protect this|keep this manual)\b"
)


def extract(text):
    result = {}
    text = text.casefold().replace("’", "'").replace("‘", "'")
    for part in re.split(
        r"[,;.!?\n]+|\b(?:but|however|whereas|and (?=i (?:want|could|would)))\b", text
    ):
        if PROTECT.search(part) and not NEGATIVE.search(part):
            result.update(
                automation=False, delegation=False, perceived_value="protected"
            )
        if re.search(
            r"\benjoy(?:ed)? (?:doing |working on )?(?:it|that|this)\b", part
        ) and not NEGATIVE.search(part):
            result["enjoyment"] = True
        for key, pattern in ACTIONS.items():
            match = pattern.search(part)
            if not match:
                continue
            before, after = part[: match.start()], part[match.end() :]
            negative = NEGATIVE.search(before) or re.match(
                r"\s+(?:(?:is|would be|seems|looks|was) )?(?:not|never|inappropriate|unsuitable|isn't)\b",
                after,
            )
            if negative:
                result[key] = False
            elif (
                result.get(key) is not False
                and "?" not in text
                and not re.search(
                    r"\b(?:unsure|uncertain|might|perhaps|maybe|whether)\b", part
                )
            ):
                result[key] = True
    return result


def protected(a):
    return a.enjoyment or a.perceived_value == "protected" or a.opportunity == "PROTECT"


def supported(rows, key):
    return any(getattr(a, key) for a in rows) and not any(
        getattr(a, key) is False or protected(a) for a in rows
    )


def veto(a):
    return a.automation is False or a.delegation is False or protected(a)
