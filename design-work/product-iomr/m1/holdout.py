"""M1 independent holdout for whole-input semantic candidate selection.

Raw synthetic passages with an active task but no highlighted expressions or
labels. The KEY below is kept out of the model request and was committed
before any model run. ``evaluate`` checks verbatim grounding and compares
threshold policies offline. No policy is chosen here: the threshold decision
stays open.

    python holdout.py                 # print the exact model request
    python holdout.py RESPONSE.json   # score a raw response
"""

import json
import sys
from pathlib import Path

INPUTS = {
    "H1": {
        "task": "Prepare the switching sequence for re-energising feeder 4.",
        "text": "Before re-energising, confirm the earthing-switch interlock shows locked. The commissioning notes mention it once, on page 31.",
    },
    "H2": {
        "task": "Summarise the week's facilities issues.",
        "text": "The meeting room was booked for Tuesday. The coffee machine was cold again and someone left the window open.",
    },
    "H3": {
        "task": "Check whether the supplier met its milestone.",
        "text": "In this contract, delivered means the files were uploaded to the escrow bucket, not that the client received them.",
    },
    "H4": {
        "task": "Assign renewal calls for this month.",
        "text": "Last quarter a priority customer meant annual spend over one million pounds. The new sales plan uses priority customer for any account inside its renewal window.",
    },
    "H5": {
        "task": "Confirm the pump suits the 35 bar test.",
        "text": "The pump is rated for 40 bar. As the datasheet says, the pump is rated for 40 bar.",
    },
    "H6": {
        "task": "Decide whether contractors may enter site B tomorrow.",
        "text": "The handover says site B is clear. It does not say whether that means cleared of staff or cleared by the security review.",
    },
    "H7": {
        "task": "Write the incident note for theatre 2.",
        "text": "The sterile field was breached when a glove tore; the team re-established the sterile field before continuing.",
    },
}

# Never sent to the model. Alternatives list acceptable surface forms.
KEY = {
    "H1": {"expressions": ("earthing-switch interlock",), "categories": {"definition", "unresolved"}, "rare_consequential": True},
    "H2": {"expressions": (), "categories": set(), "negative": True},
    "H3": {"expressions": ("delivered",), "categories": {"shift", "definition"}},
    "H4": {"expressions": ("priority customer",), "categories": {"shift"}},
    "H5": {"expressions": (), "categories": set(), "negative": True, "allowed_unchanged": ("pump", "40 bar")},
    "H6": {"expressions": ("clear",), "categories": {"unresolved"}},
    "H7": {"expressions": (), "categories": set(), "negative": True, "allowed_unchanged": ("sterile field",)},
}

POLICIES = {
    "score>=1": lambda r: r["score"] >= 1,
    "score>=2": lambda r: r["score"] >= 2,
    "score>=1 or consequence=2": lambda r: r["score"] >= 1 or r["consequence"] == 2,
    "score>=1 and (task>=1 or consequence=2)": lambda r: r["score"] >= 1 and (r["task_relevance"] >= 1 or r["consequence"] == 2),
}


def request() -> str:
    return (
        "Each item below is a raw input received while working on the stated active task. Extract "
        "expressions of substantive semantic interest from the input text. Quote each expression exactly and "
        "give distinct exact supporting substrings from the text. Categorise each as: shift (a changed sense "
        "or criterion), definition (an expression whose meaning needs establishing), unresolved (unsettled "
        "meaning or application), or unchanged (stable meaning; an incident or repetition does not change it). "
        "Give score 0 (no semantic review needed), 1 (plausible) or 2 (clear); consequence 0-2 (how much "
        "would go wrong if the meaning were misunderstood); task_relevance 0-2 (relevance to the active "
        "task); and a short reason. Use only the given text. If an item has nothing of substantive semantic "
        "interest, return nothing for it. Return only JSON: {\"candidates\": [{\"id\", \"expression\", "
        "\"evidence\", \"category\", \"score\", \"consequence\", \"task_relevance\", \"reason\"}]}.\n"
        + json.dumps(INPUTS, indent=2)
    )


def _check(row) -> None:
    source = INPUTS[row["id"]]["text"]
    for field in ("score", "consequence", "task_relevance"):
        if type(row.get(field)) is not int or not 0 <= row[field] <= 2:
            raise ValueError(f"Invalid {field}: {row}")
    evidence = row.get("evidence") or []
    if (
        not row.get("expression")
        or row["expression"].casefold() not in source.casefold()
        or not evidence
        or len(evidence) != len(set(evidence))
        or any(not span or span not in source for span in evidence)
    ):
        raise ValueError(f"Ungrounded row: {row}")


def _matches(row) -> bool:
    key = KEY[row["id"]]
    return row["expression"].casefold() in {e.casefold() for e in key["expressions"]} and row["category"] in key["categories"]


def evaluate(response: dict) -> dict:
    rows = response["candidates"]
    for row in rows:
        _check(row)
    targets = {case for case, key in KEY.items() if key["expressions"]}
    results = {}
    for name, selected in POLICIES.items():
        chosen = [row for row in rows if selected(row)]
        matched = {row["id"] for row in chosen if _matches(row)}
        false_positive = [
            [row["id"], row["expression"], row["category"]]
            for row in chosen
            if not _matches(row)
        ]
        results[name] = {
            "matched": sorted(matched),
            "missed": sorted(targets - matched),
            "false_positive": false_positive,
            "rare_consequential_kept": "H1" in matched,
        }
    unchanged_rows = [
        [row["id"], row["expression"], row["category"], row["score"]]
        for row in rows
        if KEY[row["id"]].get("negative")
    ]
    return {"policies": results, "rows_on_negative_cases": unchanged_rows, "total_rows": len(rows)}


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(request())
    else:
        print(json.dumps(evaluate(json.loads(Path(sys.argv[1]).read_text())), indent=2))
