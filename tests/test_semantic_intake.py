from dataclasses import replace

import pytest

from mahalath.semantic_intake import DefinitionRef, EvolutionEvent, OccurrenceRef, SemanticResult


def test_semantic_contract_preserves_exact_refs_and_rejects_unsupported_reuse():
    occurrence = OccurrenceRef("shared", "audit", "digest", 2, 8, "en", "delivery")
    earlier = DefinitionRef("shared", "meaning-a", "1")
    current = replace(earlier, revision="2")
    assert SemanticResult(occurrence, "existing", (earlier,), (occurrence,)).candidates == (earlier,)
    assert SemanticResult(occurrence, "deferred").candidates == ()
    assert SemanticResult(occurrence, "ambiguous").state == "ambiguous"
    with pytest.raises(ValueError, match="needs one exact"):
        SemanticResult(occurrence, "existing", (earlier,))
    with pytest.raises(ValueError, match="disclosed scope"):
        SemanticResult(occurrence, "ambiguous", (replace(earlier, scope="private"),))
    maturation = EvolutionEvent("maturation", earlier, current, (occurrence,))
    assert maturation.acknowledgement_key == replace(maturation).acknowledgement_key
    shift = EvolutionEvent("shift", current, DefinitionRef("shared", "meaning-b", "1"), (occurrence,))
    assert shift.acknowledgement_key != maturation.acknowledgement_key
    with pytest.raises(ValueError, match="exact revisions"):
        EvolutionEvent("shift", earlier, earlier, (occurrence,))
