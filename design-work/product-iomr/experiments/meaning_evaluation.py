"""Prepare unlabelled synthetic cases and score recorded semantic responses."""

import argparse
import json
from pathlib import Path



# The evaluation key is never passed to the model.
CASES = [
    ("A", "field", "The field was harvested after rain.",
     "The surveyor needs a gate wide enough for vehicles to enter the field.",
     "same", False),
    ("B", "field", "The field was harvested after rain.",
     "At each point the field exerts a measurable force on a test charge.",
     "shift", True),
    ("C", "field", "The field was harvested after rain.",
     "The field was harvested after rain.",
     "repeat", False),
    ("D", "verified", "The team marked delivery verified after seeing the courier receipt.",
     "The team marked delivery verified only after checking the courier receipt matched the shipment ID.",
     "refinement", True),
    ("E", "verified", "The team marked the backup verified after comparing the file hashes.",
     "Only a successful restoration from the backup counts as verified.",
     "shift", True),
    ("F", "field", "The field was harvested after rain.",
     "The manager said the field needs attention before Friday.",
     "unresolved", True),
    ("G", "air gap", "An air gap is a physical separation.",
     "A one-way data diode bridges the two networks; the auditor still calls this an air gap.",
     "unresolved", True),
    ("H", "seal", "The seal prevents water entering the container.",
     "The seal is being checked under fluorescent light instead of daylight.",
     "same", False),
]
LABELS = {"repeat", "same", "refinement", "shift", "unresolved"}
AXES = ("definition_needed", "refinement_needed", "unresolved_meaning")
RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "cases": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "label": {"type": "string", "enum": sorted(LABELS)},
                    **{axis: {"type": "integer", "minimum": 0, "maximum": 2} for axis in AXES},
                    "reason": {"type": "string"},
                },
                "required": ["id", "label", *AXES, "reason"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["cases"],
    "additionalProperties": False,
}


def prompt_for(cases):
    samples = [{"id": key, "expression": expression, "before": before, "after": after}
               for key, expression, before, after, *_ in cases]
    return (
        "This is a standalone synthetic semantic evaluation. Use only the data below and "
        "do not use tools. Compare each pair independently for the meaning of the named "
        "expression. Use 'repeat' for no new information, 'same' for a new use or fact that "
        "leaves the meaning intact, 'refinement' for a newly evidenced qualification of the "
        "same meaning, 'shift' for a materially different sense or criterion, and 'unresolved' "
        "when the meaning is underdetermined or competing readings remain. Do not invent context. "
        "Score each axis 0, 1 or 2 for absent, plausible or clear evidence that a new "
        "definition is needed, an existing definition needs refinement, or ambiguity needs "
        "investigation. Ignore frequency and urgency when scoring these axes. "
        "Give one short sentence of rationale per case. Return one result per input ID.\n"
        + json.dumps(samples, indent=2)
    )


def evaluate(rows, cases, threshold):
    by_id = {row["id"]: row for row in rows}
    if len(rows) != len(cases) or by_id.keys() != {case[0] for case in cases}:
        raise ValueError("Expected one response per case")
    results = []
    for key, _, _, _, label, capture in cases:
        row = by_id[key]
        scores = [row.get(axis) for axis in AXES]
        valid = (
            isinstance(row.get("label"), str) and row["label"] in LABELS
            and all(type(score) is int and score in range(3) for score in scores)
            and isinstance(row.get("reason"), str) and bool(row["reason"].strip())
        )
        results.append({
            **row, "valid": valid, "expected_label": label,
            "capture": max(scores) >= threshold if valid else None,
            "expected_capture": capture,
        })
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("input", "schema", "score"))
    parser.add_argument("--response", type=Path)
    parser.add_argument("--threshold", type=int, choices=(1, 2), default=2)
    args = parser.parse_args()
    if args.action == "input":
        print(prompt_for(CASES))
        return
    if args.action == "schema":
        print(json.dumps(RESPONSE_SCHEMA, indent=2))
        return
    if args.response is None:
        parser.error("score requires --response")
    rows = json.loads(args.response.read_text())["cases"]
    results = evaluate(rows, CASES, args.threshold)
    comparison = evaluate(rows, CASES, 3 - args.threshold)
    print(json.dumps({
        "threshold": args.threshold,
        "labels_correct": sum(row["valid"] and row["label"] == row["expected_label"] for row in results),
        "capture_correct": sum(row["capture"] == row["expected_capture"] for row in results),
        "comparison": {
            "threshold": 3 - args.threshold,
            "capture_correct": sum(row["capture"] == row["expected_capture"] for row in comparison),
        },
        "cases": results,
    }, indent=2))


if __name__ == "__main__":
    main()
