from datetime import datetime, timedelta, timezone

import pytest
from deferred_intake import evolution_receipt
from tirzah.experimental.consumer import Ref, Span, Unavailable, open_json

from mahalath.db.models import DefinitionContext, Mapping, OntologyEntry, UndecidedItem
from test_field_meaning_identity import field_fixture
from tirzah_adapter import FieldAdapter, SCOPE, read_definition


def test_field_round_trip(tmp_path):
    land, influence, peer, contexts, candidate, mapping = field_fixture()
    first, revision, *framed = land.definitions
    original = (land, influence, peer)
    time = datetime(2026, 12, 8, tzinfo=timezone.utc)
    admin, writer, reader = "host", "fixture-importer", "consumer"
    adapter = FieldAdapter()
    path = tmp_path / "field.json"

    engine = open_json(path, administrator=admin, clock=lambda: time)
    with engine.edit(admin, engine.revision(admin, SCOPE)) as change:
        for scope in (SCOPE, "irrigation", "access"):
            change.grant(writer, scope, {"write", "read", "configure"})
            change.grant(reader, scope, {"read"})
        adapter.configure(change)
        restricted = change.source("private", "restricted", "Restricted evidence.")
    with engine.edit(writer, engine.revision(writer, SCOPE)) as change:
        languages = {
            code: change.entity(f"language-{code}", SCOPE, "language", portable=True)
            for code in ("en", "fr")
        }
        meanings, adoptions = zip(*(adapter.entry(change, entry, languages[entry.language]) for entry in original))
        land_ref, influence_ref, peer_ref = meanings

        evidence = {}
        for key, text in (
            ("fixture-farm-note", "The crew harvested crops from the field."),
            ("fixture-lab-note", "A probe measured the influence across the field."),
            ("fixture-french-note", "Le registre délimite une parcelle."),
        ):
            source = change.source(key, SCOPE, text, portable=True)
            evidence[key] = Span(source, 0, len(text))
        first.model_used = "fixture-definition-model"
        first.decision_log_id = "fixture-farm-debate"
        revision.decision_log_id = "fixture-operator-review"
        initial = adapter.definition(
            change, land_ref, first, evidence["fixture-farm-note"],
        )
        physical = adapter.definition(
            change, influence_ref, influence.definitions[0], evidence["fixture-lab-note"],
        )
        french = adapter.definition(
            change, peer_ref, peer.definitions[0], evidence["fixture-french-note"],
        )
        disputed = adapter.disputed(change, candidate, languages["en"])
        old_selection = change.mapping(
            "lexicon", SCOPE, (*adoptions, initial.assertion, physical.assertion, french.assertion, disputed),
        )
        change.select(SCOPE, old_selection)
    old_store_revision = engine.revision(writer, SCOPE)

    time += timedelta(seconds=1)
    with engine.edit(writer, old_store_revision) as change:
        corrected = adapter.definition(
            change, land_ref, revision, evidence["fixture-farm-note"], prior=initial,
        )
        overlap = adapter.overlap(change, mapping, land_ref, peer_ref, corrected, french)
        selection = change.mapping(
            "lexicon", SCOPE,
            (*adoptions, corrected.assertion, physical.assertion, french.assertion, disputed, overlap),
            prior=old_selection,
        )
        change.select(SCOPE, selection)
        for scope, context, version in zip(("irrigation", "access"), contexts, framed):
            binding = adapter.context(change, context)
            definition = adapter.definition(change, land_ref, version, binding[1])
            contextual = adapter.bind_context(change, definition, binding)
            view = change.mapping(f"{scope}-view", scope, (contextual,))
            change.select(scope, view)

    reopened = open_json(path, administrator=admin)
    historic = reopened.active(reader, SCOPE, at_revision=old_store_revision)
    current = reopened.active(reader, SCOPE)
    assert historic["mapping"] == old_selection.data()
    assert current["mapping"] == selection.data()
    assert historic["assertions"][3] == initial.assertion.data()
    assert current["assertions"][3] == corrected.assertion.data()
    assert initial.assertion.key == corrected.assertion.key
    assert corrected.assertion.revision == initial.assertion.revision + 1

    restored_definitions = [[] for _ in meanings]
    for index, versions in enumerate(((initial, corrected), (physical,), (french,))):
        for ref, version in zip(versions, original[index].definitions):
            record = reopened.read(reader, ref.assertion)
            assert record["subject"] == meanings[index].data()
            assert record["recorded_by"] == writer
            restored = read_definition(reopened, reader, ref.assertion)
            assert restored == version
            restored_definitions[index].append(restored)
    before = reopened.read(reader, initial.assertion)
    after = reopened.read(reader, corrected.assertion)
    assert before["recorded_at"] < after["recorded_at"]
    assert before["ground_groups"][0][-1]["ref"] == evidence["fixture-farm-note"].source.data()
    assert reopened.read_span(reader, evidence["fixture-farm-note"])["text"] == (
        "The crew harvested crops from the field."
    )

    for scope, context, version in zip(("irrigation", "access"), contexts, framed):
        view = reopened.active(reader, scope)
        assert view["status"] == "complete"
        record = reopened.read(reader, Ref(*view["assertions"][0]))
        assert record["relation"] == "in_context"
        definition_ref = Ref(*record["subject"])
        assert reopened.read(reader, definition_ref)["subject"] == land_ref.data()
        restored = read_definition(reopened, reader, definition_ref)
        assert restored == version
        restored_definitions[0].append(restored)
        context_source = Ref(*record["ground_groups"][0][0]["ref"])
        assert DefinitionContext.model_validate_json(reopened.read(reader, context_source)["text"]) == context

    for entry, adoption, definitions in zip(original, adoptions, restored_definitions):
        record = reopened.read(reader, adoption)
        assert record["relation"] == "adopted_entry"
        source = Ref(*record["ground_groups"][0][0]["ref"])
        restored = OntologyEntry.model_validate_json(reopened.read(reader, source)["text"])
        restored.definitions = definitions
        assert restored == entry
    assert len(set(meanings)) == 3
    overlap_record = reopened.read(reader, overlap)
    assert overlap_record["relation"] == "partial_overlap"
    assert overlap_record["subject"] == land_ref.data()
    assert overlap_record["object"] == peer_ref.data()
    sources = overlap_record["ground_groups"][0]
    assert [ground["ref"] for ground in sources[:2]] == [corrected.assertion.data(), french.assertion.data()]
    assert Mapping.model_validate_json(reopened.read(reader, Ref(*sources[2]["ref"]))["text"]) == mapping
    assert read_definition(reopened, reader, french.assertion).language == "fr"
    assert first.language == "en"
    dispute = reopened.read(reader, disputed)
    assert dispute["relation"] == "disputed_candidate"
    assert reopened.read(reader, Ref(*dispute["subject"]))["type"] == "candidate"
    disputed_source = Ref(*dispute["ground_groups"][0][0]["ref"])
    assert UndecidedItem.model_validate_json(reopened.read(reader, disputed_source)["text"]) == candidate

    # A governed shift and maturation carry the old and new exact revisions.
    # Repeating the maturation receipt is one trigger; replay leaves records intact.
    maturation = evolution_receipt(SCOPE, "maturation", initial.assertion, corrected.assertion)
    shift = evolution_receipt(SCOPE, "shift", initial.assertion, physical.assertion)
    assert evolution_receipt(SCOPE, "repeat", corrected.assertion, corrected.assertion) is None
    assert evolution_receipt(SCOPE, "maturation", corrected.assertion, corrected.assertion) is None
    receipts = {event.identity: event for event in (maturation, shift, maturation)}
    assert len(receipts) == 2
    for event in receipts.values():
        prior_subject = reopened.read(reader, event.previous)["subject"]
        next_subject = reopened.read(reader, event.current)["subject"]
        assert (prior_subject == next_subject) == (event.kind == "maturation")
    assert reopened.active(reader, SCOPE, at_revision=old_store_revision) == historic

    errors = []
    for inaccessible in (restricted, Ref("source", "absent", 1)):
        with pytest.raises(Unavailable) as error:
            reopened.read(reader, inaccessible)
        errors.append(str(error.value))
    assert errors[0] == errors[1]
