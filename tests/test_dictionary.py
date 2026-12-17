"""The lexicon explored as a dictionary, from either store."""

from __future__ import annotations

import pytest

from mahalath import dictionary
from mahalath.lexicon_store import LexiconStore, MappingRecord

AT = "2026-12-17T00:00:00Z"


def _filled(store):
    redeem = store.record_articulation(label="MPL-030", term="גאל", language="hbo", text="To get back or set free.", recorded_at=AT,
                                       explanation="As kin does.", exposition="Lev 25:25.")  # fmt: skip
    store.record_articulation(label="MPL-030", term="גאל", language="hbo", text="To get back, or set free, as kin.", recorded_at="2026-12-17T01:00:00Z")
    store.record_articulation(label="MPL-031", term="גאל", language="hbo", text="To stain.", recorded_at=AT)
    rival = store.record_articulation(label="MPL-031", term="גאל", language="hbo", text="To make unclean.", recorded_at=AT, refines=None)
    store.record_articulation(label="MPL-035", term="λυτρόω", language="grc", text="To set free.", recorded_at=AT)
    store.put_mapping(MappingRecord(mapping_id="gaal-lytroo", source_label="MPL-030", target_label="MPL-035", source_language="hbo",
                                    target_language="grc", relationship="partial_overlap", status="proposed", rationale="Overlap.",
                                    source_revision_id=redeem.revision_id))  # fmt: skip
    return redeem, rival


@pytest.fixture(params=["files", "ledger"])
def store(request, tmp_path):
    if request.param == "files":
        return LexiconStore(tmp_path / "lexicon", lexicon_id="test")
    pytest.importorskip("tirzah.ledger")
    from tirzah.ledger import Ledger

    from mahalath.ledger_lexicon import LedgerLexicon

    return LedgerLexicon(Ledger(tmp_path / "ledger.sqlite"))


def test_two_meanings_of_one_spelling_are_found_apart(store):
    _filled(store)
    found = dictionary.search(store, "גאל")
    assert [entry["label"] for entry in found["entries"]] == ["MPL-030", "MPL-031"]
    assert [entry["label"] for entry in dictionary.search(store, "goel")["entries"]] == ["MPL-030", "MPL-031"]
    assert dictionary.search(store, "lutroo")["entries"][0]["matched_on"] == ["transliteration"]


def test_an_entry_shows_every_articulation_its_rivals_and_its_mappings(store):
    redeem, rival = _filled(store)
    shown = dictionary.entry(store, "MPL-030")
    assert [r["codified"] for r in shown["revisions"]] == ["To get back or set free.", "To get back, or set free, as kin."]
    assert shown["revisions"][0]["explanation"] == "As kin does." and not shown["revisions"][0]["standing"]
    assert shown["rival_articulations"] is False
    assert shown["mappings"][0]["relationship"] == "partial_overlap" and shown["mappings"][0]["direction"] == "from"
    assert dictionary.related(store, "MPL-035")["mappings"][0]["other_label"] == "MPL-030"
    defile = dictionary.entry(store, "MPL-031")
    assert defile["rival_articulations"] is True and rival.revision_id in defile["standing_revisions"]
    assert dictionary.entry(store, "MPL-999") == {"label": "MPL-999", "found": False, "absent": "No entry MPL-999 in lexicon " + store.lexicon_id}


def test_browse_keeps_languages_apart(store):
    _filled(store)
    assert [row["label"] for row in dictionary.browse(store, language="grc")["entries"]] == ["MPL-035"]
    assert dictionary.browse(store, limit=1)["total"] == 3
    assert dictionary.transliterate("לֵב") == "lb" and dictionary.transliterate("ψυχή") == "psuche"
