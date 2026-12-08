import json

from meaning_evaluation import CASES, evaluate, prompt_for


def test_model_input_contains_passages_and_evaluator_alone_sees_expectations():
    case = CASES[3]
    key, expression, before, after, label, capture = case
    _, payload = prompt_for([case]).split("\n", 1)
    assert json.loads(payload) == [{"id": key, "expression": expression, "before": before, "after": after}]

    row = {"id": key, "label": label, "definition_needed": 0, "refinement_needed": 1,
           "unresolved_meaning": 0, "reason": "The criterion is more specific."}
    strict, = evaluate([row], [case], 2)
    loose, = evaluate([row], [case], 1)
    invalid, = evaluate([{**row, "label": expression}], [case], 1)
    assert strict["expected_capture"] is capture
    assert strict["capture"] is False
    assert loose["capture"] is True
    assert invalid["valid"] is False and invalid["capture"] is None
