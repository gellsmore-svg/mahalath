"""A lexicon reopens from its directory with its earlier senses intact."""

from __future__ import annotations

import pytest

from mahalath.lexicon_store import (
    Entry,
    Frame,
    LexiconError,
    LexiconStore,
    MappingRecord,
    Sense,
)


def _sense(text: str, at: str, context: str | None = None) -> Sense:
    return Sense(text=text, recorded_at=at, context_name=context)


def _entry(*senses: Sense, term: str = "field") -> Entry:
    return Entry(label="MPL-001", term=term, language="en", senses=tuple(senses))


def test_reopen_returns_the_same_entry_and_keeps_the_earlier_sense(tmp_path):
    store = LexiconStore(tmp_path)
    store.put_entry(_entry(_sense("cultivated ground", "2026-12-14T00:00:00Z")))
    store.put_entry(
        _entry(
            _sense("cultivated ground", "2026-12-14T00:00:00Z"),
            _sense("region of influence", "2026-12-14T01:00:00Z", "influence"),
        )
    )
    reopened = LexiconStore(tmp_path).get_entry("MPL-001")
    assert reopened is not None
    assert [sense.text for sense in reopened.senses] == ["cultivated ground", "region of influence"]
    assert reopened.term == "field"


def test_a_write_that_drops_a_sense_changes_nothing(tmp_path):
    store = LexiconStore(tmp_path)
    store.put_entry(_entry(_sense("cultivated ground", "2026-12-14T00:00:00Z")))
    before = (tmp_path / "entries" / "MPL-001.json").read_bytes()
    with pytest.raises(LexiconError, match="earlier sense"):
        store.put_entry(_entry(_sense("region of influence", "2026-12-14T01:00:00Z")))
    assert (tmp_path / "entries" / "MPL-001.json").read_bytes() == before
    assert LexiconStore(tmp_path).get_entry("MPL-001").senses[0].text == "cultivated ground"


def test_a_second_root_does_not_return_the_first_lexicon(tmp_path):
    LexiconStore(tmp_path / "one").put_entry(_entry(_sense("cultivated ground", "2026-12-14T00:00:00Z")))
    other = LexiconStore(tmp_path / "two")
    assert other.get_entry("MPL-001") is None
    assert other.labels() == []


def test_a_sense_may_contain_more_than_one_line(tmp_path):
    store = LexiconStore(tmp_path)
    prose = "The examined sense.\nIt is not a second sense."
    store.put_entry(
        _entry(
            Sense(
                text=prose,
                recorded_at="2026-12-15T00:00:00Z",
                detail="Supports the same sense.\nIt does not add one.",
            )
        )
    )
    reopened = LexiconStore(tmp_path).get_entry("MPL-001")
    assert reopened is not None
    assert reopened.senses[0].text == prose
    assert "\n" in reopened.senses[0].detail


def test_a_revision_id_resolves_to_that_articulation_after_a_later_one(tmp_path):
    store = LexiconStore(tmp_path, lexicon_id="biblical-json")
    first = store.record_articulation(
        label="MPL-001",
        term="ברא",
        language="hbo",
        text="revision A",
        recorded_at="2026-12-15T00:00:00Z",
        explanation="explanation A",
        exposition="exposition A",
    )
    second = store.record_articulation(
        label="MPL-001",
        term="ברא",
        language="hbo",
        text="revision B",
        recorded_at="2026-12-16T00:00:00Z",
        explanation="explanation B",
        exposition="exposition B",
    )
    assert first.revision_id != second.revision_id
    assert second.earlier_revision_id == first.revision_id
    assert ":" in first.revision_id and "/" not in first.revision_id
    store_again = LexiconStore(tmp_path, lexicon_id="biblical-json")
    found = store_again.revision(first.revision_id)
    assert found is not None
    assert found.text == "revision A"
    assert found.explanation == "explanation A"
    assert found.exposition == "exposition A"
    assert store_again.revision(second.revision_id).text == "revision B"
    assert store_again.revision("mahalath:MPL-001:" + "ab" * 12) is None
    with pytest.raises(LexiconError, match="lexicon id"):
        LexiconStore(tmp_path, lexicon_id="other-json")


def test_hebrew_term_reopens(tmp_path):
    store = LexiconStore(tmp_path)
    store.put_entry(
        Entry(
            label="MPL-002",
            term="ברא",
            language="hbo",
            senses=(_sense("the sense under examination", "2026-12-14T00:00:00Z"),),
        )
    )
    assert LexiconStore(tmp_path).get_entry("MPL-002").term == "ברא"


def test_frame_and_mapping_reopen_and_the_earlier_mapping_status_stays(tmp_path):
    store = LexiconStore(tmp_path)
    store.put_frame(Frame(name="cultivated", description="cultivated ground"))
    mapping = MappingRecord(
        mapping_id="map-1",
        source_label="MPL-001",
        target_label="MPL-002",
        source_language="en",
        target_language="fr",
        relationship="partial_overlap",
        status="unresolved",
        rationale="the overlap is still under examination",
    )
    store.put_mapping(mapping)
    store.put_mapping(
        MappingRecord(
            mapping_id="map-1",
            source_label="MPL-001",
            target_label="MPL-002",
            source_language="en",
            target_language="fr",
            relationship="partial_overlap",
            status="accepted",
            rationale="the overlap is still under examination",
        )
    )
    reopened = LexiconStore(tmp_path)
    assert reopened.get_frame("cultivated").description == "cultivated ground"
    assert reopened.get_mapping("map-1").status == "accepted"
    assert reopened.earlier_mappings("map-1")[0].status == "unresolved"


def test_repeating_a_mapping_does_not_invent_an_earlier_status(tmp_path):
    store = LexiconStore(tmp_path)
    mapping = MappingRecord(
        mapping_id="map-1",
        source_label="MPL-001",
        target_label="MPL-002",
        source_language="en",
        target_language="fr",
        relationship="distinct",
        status="unresolved",
    )
    store.put_mapping(mapping)
    store.put_mapping(mapping)
    assert LexiconStore(tmp_path).earlier_mappings("map-1") == ()


def test_a_label_that_is_not_an_mpl_label_is_refused(tmp_path):
    store = LexiconStore(tmp_path)
    with pytest.raises(LexiconError):
        store.put_entry(Entry(label="../secret", term="field", language="en"))
    assert list(tmp_path.glob("entries/*.json")) == []
