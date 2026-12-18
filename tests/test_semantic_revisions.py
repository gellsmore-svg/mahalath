"""Articulations keep one identity, can compete, and can be pinned by a mapping."""

from __future__ import annotations

import sys
import types
from dataclasses import replace

import pytest

from mahalath import file_lock
from mahalath.lexicon_store import LexiconError, LexiconStore, MappingRecord


def _directory(tmp_path):
    return LexiconStore(tmp_path / "lexicon")


def _ledger(tmp_path):
    ledger = pytest.importorskip("tirzah.ledger")
    from mahalath.ledger_lexicon import LedgerLexicon

    return LedgerLexicon(ledger.Ledger(tmp_path / "lexicon.sqlite"))


@pytest.fixture(params=[_directory, _ledger], ids=["directory", "ledger"])
def lexicon(request, tmp_path):
    return request.param(tmp_path)


def _record(lexicon, text, at, label="MPL-001", **kwargs):
    return lexicon.record_articulation(
        label=label, term="field", language="en", text=text, recorded_at=at, **kwargs
    )


def test_replaying_an_earlier_articulation_returns_its_first_identity(lexicon):
    first = _record(lexicon, "cultivated ground", "2026-12-16T00:00:00Z")
    second = _record(lexicon, "ground set apart for use", "2026-12-16T01:00:00Z")
    assert _record(lexicon, "cultivated ground", "2026-12-16T00:00:00Z") == first
    assert _record(lexicon, "ground set apart for use", "2026-12-16T01:00:00Z") == second
    assert [item.revision_id for item in lexicon.revisions("MPL-001")] == [
        first.revision_id,
        second.revision_id,
    ]


def test_a_record_replayed_elsewhere_has_the_same_identities(tmp_path):
    original = _directory(tmp_path / "one")
    copied = _directory(tmp_path / "two")
    for store in (original, copied):
        _record(store, "cultivated ground", "2026-12-16T00:00:00Z")
        _record(store, "a rival", "2026-12-16T01:00:00Z", refines=None)
    assert original.revisions("MPL-001") == copied.revisions("MPL-001")


def test_a_rival_is_not_filed_as_a_correction(lexicon):
    first = _record(lexicon, "cultivated ground", "2026-12-16T00:00:00Z")
    rival = _record(lexicon, "region of influence", "2026-12-16T01:00:00Z", refines=None)
    refined = _record(
        lexicon, "ground set apart for use", "2026-12-16T02:00:00Z", refines=first.revision_id
    )
    assert rival.earlier_revision_id is None
    assert refined.earlier_revision_id == first.revision_id
    assert {item.revision_id for item in lexicon.standing("MPL-001")} == {
        rival.revision_id,
        refined.revision_id,
    }
    assert lexicon.revision(first.revision_id) == first


def test_refining_an_unknown_revision_is_refused(lexicon):
    _record(lexicon, "cultivated ground", "2026-12-16T00:00:00Z")
    with pytest.raises(LexiconError, match="refined revision"):
        _record(lexicon, "other", "2026-12-16T01:00:00Z", refines="mahalath:MPL-001:" + "0" * 24)


def test_a_revision_id_that_does_not_match_its_wording_is_not_stored(lexicon):
    _record(lexicon, "cultivated ground", "2026-12-16T00:00:00Z")
    entry = lexicon.get_entry("MPL-001")
    forged = replace(
        entry.senses[0],
        text="something else",
        revision_id="mahalath:MPL-001:" + "0" * 24,
        earlier_revision_id=entry.senses[0].revision_id,
    )
    with pytest.raises(LexiconError, match="does not match"):
        lexicon.put_entry(replace(entry, senses=(*entry.senses, forged)))
    assert lexicon.get_entry("MPL-001") == entry


def test_a_mapping_keeps_the_revision_it_was_judged_against(lexicon):
    source = _record(lexicon, "cultivated ground", "2026-12-16T00:00:00Z")
    target = _record(lexicon, "any ground", "2026-12-16T00:00:00Z", label="MPL-002")
    mapping = MappingRecord(
        mapping_id="field-ground",
        source_label="MPL-001",
        target_label="MPL-002",
        source_language="en",
        target_language="en",
        relationship="narrower_than",
        status="proposed",
        source_revision_id=source.revision_id,
        target_revision_id=target.revision_id,
    )
    lexicon.put_mapping(mapping)
    _record(lexicon, "ground set apart for use", "2026-12-16T02:00:00Z")
    assert lexicon.get_mapping("field-ground") == mapping
    absent = "mahalath:MPL-001:" + "0" * 24
    with pytest.raises(LexiconError, match="not in this lexicon"):
        lexicon.put_mapping(replace(mapping, source_revision_id=absent))
    with pytest.raises(LexiconError, match="different label"):
        lexicon.put_mapping(replace(mapping, source_revision_id=target.revision_id))


def test_an_unpinned_mapping_document_is_unchanged():
    mapping = MappingRecord("m", "MPL-001", "MPL-002", "hbo", "grc", "unresolved", "proposed")
    assert "source_revision_id" not in mapping.to_dict()
    assert MappingRecord.from_dict(mapping.to_dict()) == mapping


def test_the_directory_lexicon_locks_without_fcntl(tmp_path, monkeypatch):
    """Windows has no fcntl. This stands in for msvcrt; it is not a Windows run."""
    calls = []
    attempts = iter([OSError("held"), None])

    def locking(_descriptor, mode, _length):
        calls.append(mode)
        if mode == 1:
            outcome = next(attempts, None)
            if outcome is not None:
                raise outcome

    double = types.SimpleNamespace(LK_NBLCK=1, LK_UNLCK=2, locking=locking)
    monkeypatch.setitem(sys.modules, "msvcrt", double)
    monkeypatch.setattr(file_lock, "fcntl", None)
    monkeypatch.setattr(file_lock, "_RETRY_SECONDS", 0)
    handle = (tmp_path / ".lock").open("a+")
    file_lock.lock_exclusive(handle)
    file_lock.unlock(handle)
    handle.close()
    assert calls == [1, 1, 2]
