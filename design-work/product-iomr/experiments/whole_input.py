"""An unlabelled whole-input extraction trial and a separate fixed evaluator."""

import json
import sys
from pathlib import Path

INPUTS = {
    "A": "The eastern field was harvested yesterday. At today's handoff, leave the consignee field blank unless customs supplies an identifier.",
    "B": "The backup was marked verified after the checksum matched. The new audit instruction says only a successful restore on a clean machine counts as verified.",
    "C": "Abandon the lift if a trapped-key interlock permits opening the guard before the drum stops. The minutes were approved and the meeting ended.",
    "D": "The switch room is described as air-gapped. The inspector saw a temporary cable during maintenance, and the report does not say whether it was connected.",
    "E": "The seal prevents water entering the case. Yesterday it was inspected indoors. Today it was inspected in daylight. The seal prevents water entering the case.",
    "F": "The donor registry feeds two approved teams. The notes call a third team a downstream steward but give no clue whether that means someone accountable for records or someone entitled to receive them.",
}
# Kept out of the generated request. Group alternative surface forms explicitly.
KEY = {
    "A": (("field", "consignee field"), {"shift"}),
    "B": (("verified",), {"shift"}),
    "C": (("trapped-key interlock",), {"definition", "unresolved"}),
    "D": (("air-gapped",), {"unresolved", "unchanged"}),
    "E": (("seal",), {"unchanged"}),
    "F": (("downstream steward",), {"unresolved"}),
}


def request():
    return (
        "From these raw synthetic inputs, extract expressions of substantive semantic interest. "
        "Identify the exact expression and quote distinct supporting substrings. Distinguish a change "
        "of sense or criterion (shift), a new expression needing explanation (definition), "
        "unsettled meaning or application (unresolved), and stable meaning (unchanged). "
        "An incident can violate a term's conditions without redefining it. Recurrence can warrant "
        "attention without creating a change. For each extraction give evidence urgency for semantic "
        "review as score 0 (none), 1 (plausible), 2 (clear), plus a concise rationale. "
        "Use only the input. Return JSON with candidates, an array of objects with fields id, "
        "expression, evidence (array of exact substrings), category, score, reason. No tool calls.\n"
        + json.dumps(INPUTS, indent=2)
    )


def evaluate(response):
    rows = response["candidates"]
    for row in rows:
        source = INPUTS[row["id"]]
        evidence = row["evidence"]
        if (not row["expression"] or row["expression"] not in source or not evidence
                or len(evidence) != len(set(evidence))
                or any(not span or span not in source for span in evidence)
                or type(row["score"]) is not int or not 0 <= row["score"] <= 2):
            raise ValueError(f"Invalid grounding or score: {row}")
    results = {}
    for cutoff in (1, 2):
        selected = [row for row in rows if row["score"] >= cutoff]
        hits = {
            row["id"] for row in selected
            if row["id"] != "E" and row["expression"] in KEY[row["id"]][0]
            and row["category"] in KEY[row["id"]][1]
        }
        extras = [
            [row["id"], row["expression"], row["category"]] for row in selected
            if row["id"] == "E" or row["expression"] not in KEY[row["id"]][0]
            or row["category"] not in KEY[row["id"]][1]
        ]
        results[cutoff] = {"matched": sorted(hits), "missed": sorted(set(KEY) - {"E"} - hits),
                           "additional_or_disputed": extras}
    return results


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(request())
    else:
        print(json.dumps(evaluate(json.loads(Path(sys.argv[1]).read_text())), indent=2))
