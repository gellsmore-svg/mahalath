"""The Tirzah-backed lexicon keeps Mahalath's documents and their earlier senses."""

from __future__ import annotations

import pytest

# Tirzah is optional for Mahalath. CI installs a pinned revision so these run.
pytest.importorskip("tirzah.ledger")

from mahalath.ledger_lexicon import LedgerLexicon
from mahalath.lexicon_store import Entry, Frame, LexiconError, MappingRecord, Sense
from tirzah.ledger import Ledger


def _sense(text: str, at: str, context: str | None = None) -> Sense:
    return Sense(text=text, recorded_at=at, context_name=context)


def _entry(*senses: Sense, term: str = "field") -> Entry:
    return Entry(label="MPL-001", term=term, language="en", senses=tuple(senses))


def _open(tmp_path) -> LedgerLexicon:
    return LedgerLexicon(Ledger(tmp_path / "lexicon.sqlite"))


def test_a_ledger_revision_stays_addressable_after_a_later_articulation(tmp_path):
    store = _open(tmp_path)
    first = store.record_articulation(
        label="MPL-001",
        term="field",
        language="en",
        text="revision A",
        recorded_at="2026-12-15T00:00:00Z",
        explanation="explanation A",
        exposition="exposition A",
    )
    store.record_articulation(
        label="MPL-001",
        term="field",
        language="en",
        text="revision B",
        recorded_at="2026-12-16T00:00:00Z",
        explanation="explanation B",
        exposition="exposition B",
    )
    assert LedgerLexicon.open_existing(store.ledger) is not None
    assert LedgerLexicon.open_existing(store.ledger, instance_id="absent") is None
    store.ledger.close()
    reopened = LedgerLexicon(Ledger(tmp_path / "lexicon.sqlite"))
    found = reopened.revision(first.revision_id)
    assert found is not None
    assert found.text == "revision A"
    assert found.lexicon_id == "mahalath"
    reopened.ledger.close()


def test_reopen_returns_the_same_entry_and_keeps_the_earlier_sense(tmp_path):
    store = _open(tmp_path)
    store.put_entry(_entry(_sense("cultivated ground", "2026-12-14T00:00:00Z")))
    store.put_entry(
        _entry(
            _sense("cultivated ground", "2026-12-14T00:00:00Z"),
            _sense("region of influence", "2026-12-14T01:00:00Z", "influence"),
        )
    )
    store.ledger.close()
    reopened = LedgerLexicon(Ledger(tmp_path / "lexicon.sqlite")).get_entry("MPL-001")
    assert reopened is not None
    assert [sense.text for sense in reopened.senses] == ["cultivated ground", "region of influence"]
    assert reopened.term == "field"


def test_a_write_that_drops_a_sense_changes_nothing(tmp_path):
    store = _open(tmp_path)
    store.put_entry(_entry(_sense("cultivated ground", "2026-12-14T00:00:00Z")))
    with pytest.raises(LexiconError, match="earlier sense"):
        store.put_entry(_entry(_sense("region of influence", "2026-12-14T01:00:00Z")))
    assert store.get_entry("MPL-001").senses[0].text == "cultivated ground"


def test_a_second_ledger_does_not_return_the_first_lexicon(tmp_path):
    _open(tmp_path).put_entry(_entry(_sense("cultivated ground", "2026-12-14T00:00:00Z")))
    other = LedgerLexicon(Ledger(tmp_path / "other.sqlite"))
    assert other.get_entry("MPL-001") is None
    assert other.labels() == []


def test_frame_and_mapping_keep_the_earlier_mapping_status(tmp_path):
    store = _open(tmp_path)
    store.put_frame(Frame(name="cultivated", description="cultivated ground"))
    store.put_mapping(
        MappingRecord(
            mapping_id="map-1",
            source_label="MPL-001",
            target_label="MPL-002",
            source_language="hbo",
            target_language="grc",
            relationship="translation-correspondence",
            status="perceived",
            rationale="The translator chose this word.",
        )
    )
    store.put_mapping(
        MappingRecord(
            mapping_id="map-1",
            source_label="MPL-001",
            target_label="MPL-002",
            source_language="hbo",
            target_language="grc",
            relationship="translation-correspondence",
            status="distinguished",
            rationale="The choice is not semantic equivalence.",
        )
    )
    store.ledger.close()
    reopened = LedgerLexicon(Ledger(tmp_path / "lexicon.sqlite"))
    assert reopened.get_frame("cultivated").description == "cultivated ground"
    assert reopened.get_mapping("map-1").status == "distinguished"
    assert reopened.earlier_mappings("map-1")[0].status == "perceived"
    old = reopened.ledger.query_assertions(
        "mahalath", predicate="lexicon_document", status="superseded", limit=None
    )
    assert old.total >= 1


def test_the_same_file_keeps_mahalath_apart_from_another_instance(tmp_path):
    ledger = Ledger(tmp_path / "shared.sqlite")
    ledger.create_instance("ed", config={"product": "ed"}, authority="ed")
    store = LedgerLexicon(ledger)
    store.put_entry(_entry(_sense("cultivated ground", "2026-12-14T00:00:00Z")))
    assert ledger.get_entity("ed", "lexicon:entry:MPL-001") is None
    stored = ledger.get_entity("mahalath", "lexicon:entry:MPL-001")
    assert stored["payload"] == {"kind": "entry", "label": "MPL-001"}
    document = ledger.query_assertions(
        "mahalath", subject_id="lexicon:entry:MPL-001", predicate="lexicon_document", status="active"
    )
    assert document.rows[0]["literal"]["entry"]["senses"][0]["text"] == "cultivated ground"
