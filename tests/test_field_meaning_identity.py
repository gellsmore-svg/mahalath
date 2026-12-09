"""An independent meaning-identity and CUV consumer fixture."""

from dataclasses import dataclass, replace

from mahalath.db.models import (
    DefinitionContext,
    DefinitionVersion,
    Mapping,
    OntologyEntry,
    UndecidedItem,
)


@dataclass(frozen=True)
class ConceptualContribution:
    purpose: str
    meaning_ids: tuple[str, ...]
    contextual_use: str


def meaning(label, word, definition, *, language="en"):
    return OntologyEntry(
        mpl_label=label, canonical_term=word, language=language,
        confidence=8.0,
        definitions=[DefinitionVersion(text=definition, language=language, model_used="operator")],
    )


def field_fixture():
    land = meaning("MPL-101", "field", "Ground used for cultivation.")
    influence = meaning("MPL-102", "field", "A region in which an influence is measurable.")
    irrigation = DefinitionContext(name="irrigation planning", description="Water allocation for the same tract.")
    access = DefinitionContext(name="harvest access planning", description="Vehicle access for that tract.")
    revised = DefinitionVersion(
        text="A tract of ground used for growing crops.",
        model_used="operator",
    )
    land.definitions.extend([
        revised,
        DefinitionVersion(text="A crop tract whose water use is being planned.",
                          context_id=irrigation.context_id, model_used="operator"),
        DefinitionVersion(text="A crop tract whose vehicle access is being planned.",
                          context_id=access.context_id, model_used="operator"),
    ])
    candidate = UndecidedItem(
        term="field", reason="conflict", decision_log_id="fixture-decision-1",
        source_document_id="fixture-note-1",
        context="Check the recipient field before delivery. The note may refer to a form slot.",
    )
    peer = meaning("MPL-201", "parcelle", "Portion de terrain délimitée.", language="fr")
    overlap = Mapping(
        source_label=land.mpl_label, target_label=peer.mpl_label,
        source_language="en", target_language="fr", relationship="partial_overlap",
        rationale="A delimited tract can be cultivated or have a different use.",
        status="accepted", decided_via="operator",
    )
    return land, influence, peer, (irrigation, access), candidate, overlap


def test_field_meanings_can_support_a_cuv_without_copying_identities():
    land, influence, peer, (irrigation, access), candidate, overlap = field_fixture()
    assert land.canonical_term == influence.canonical_term
    assert land.mpl_label != influence.mpl_label
    first, revised = land.definitions[:2]
    restored = OntologyEntry.model_validate_json(land.model_dump_json())
    assert restored.mpl_label == land.mpl_label
    assert restored.definitions[:2] == [first, revised]
    assert [item.context_id for item in restored.definitions[2:]] == [
        irrigation.context_id, access.context_id,
    ]
    assert all(item.model_used == "operator" for item in restored.definitions)

    assert candidate.last_confidence is None
    assert candidate.reason == "conflict"
    assert "form slot" in candidate.context
    eligible = {entry.mpl_label: entry for entry in (restored, influence)}
    assert {entry.canonical_term for entry in eligible.values()} == {candidate.term}
    assert len(eligible) == 2

    round_trip = Mapping.model_validate_json(overlap.model_dump_json())
    assert round_trip.relationship == "partial_overlap"
    assert (round_trip.source_label, round_trip.target_label) == (
        restored.mpl_label, peer.mpl_label,
    )
    assert peer.definitions[0].language == "fr"
    assert restored.definitions[0].language == "en"
    assert round_trip.rationale

    # The consumer chooses the purpose and contextual use. It holds references
    # to the differentiated meanings and can resolve them when it needs grounds.
    contribution = ConceptualContribution(
        purpose="Distinguish a delivery location from a region of influence",
        meaning_ids=tuple(eligible),
        contextual_use=irrigation.context_id,
    )
    changed_use = replace(contribution, contextual_use=access.context_id)
    assert changed_use.contextual_use != contribution.contextual_use
    assert changed_use.meaning_ids == contribution.meaning_ids
    resolved = [eligible[label] for label in changed_use.meaning_ids]
    assert [item.definitions[0].text for item in resolved] == [first.text, influence.definitions[0].text]
    assert any(version.context_id == changed_use.contextual_use for version in resolved[0].definitions)
    assert len(eligible) == 2
