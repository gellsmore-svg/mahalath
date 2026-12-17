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
    assert dictionary.entry(store, "MPL-999") == {"label": "MPL-999", "found": False, "defined": False,
                                                  "absent": "No entry MPL-999 in lexicon " + store.lexicon_id}


def test_browse_keeps_languages_apart(store):
    _filled(store)
    assert [row["label"] for row in dictionary.browse(store, language="grc")["entries"]] == ["MPL-035"]
    assert dictionary.browse(store, limit=1)["total"] == 3
    assert dictionary.transliterate("לֵב") == "lb" and dictionary.transliterate("ψυχή") == "psuche"


def test_layers_are_disclosed_one_at_a_time_and_held_layers_are_named(store):
    _filled(store)
    first = dictionary.entry(store, "MPL-030", depth=1)
    assert first["layers_shown"] == ["codified"]
    assert "explanation" not in first["revisions"][0]
    assert first["revisions"][0]["layers_held"] == ["codified", "explanation", "exposition"]
    assert dictionary.entry(store, "MPL-030", depth=2)["revisions"][0]["explanation"] == "As kin does."
    assert "exposition" not in dictionary.entry(store, "MPL-030", depth=2)["revisions"][0]
    assert dictionary.entry(store, "MPL-030")["revisions"][0]["exposition"] == "Lev 25:25."
    with pytest.raises(ValueError):
        dictionary.entry(store, "MPL-030", depth=4)


def test_search_reaches_inside_explanation_and_exposition(store):
    _filled(store)
    store.record_articulation(label="MPL-040", term="κτίζω", language="grc", text="To found.", recorded_at=AT,
                              explanation="A city or a people is brought into being.")  # fmt: skip
    found = dictionary.search(store, "into being")
    assert [hit["label"] for hit in found["entries"]] == ["MPL-040"]
    assert found["entries"][0]["matched_on"] == ["explanation"]
    assert "brought into being" in found["entries"][0]["excerpts"][0]["excerpt"]
    # The exposition of the first articulation of MPL-030 was developed further, so it is found only on request.
    assert dictionary.search(store, "Lev 25")["total"] == 0
    earlier = dictionary.search(store, "Lev 25", earlier=True)
    assert earlier["entries"][0]["matched_on"] == ["earlier_articulation"]


def test_an_unknown_label_is_not_presented_as_defined(store):
    absent = dictionary.entry(store, "MPL-404")
    assert absent["found"] is False and absent["defined"] is False


def test_articulate_develops_rivals_and_starts_new_meanings(store):
    redeem, _ = _filled(store)
    developed = dictionary.articulate(store, "MPL-030", text="To set free, as kin.", recorded_at=AT)
    assert developed["develops"] != redeem.revision_id and developed["entry"]["rival_articulations"] is False
    pinned = dictionary.articulate(store, "MPL-030", text="To buy back.", develops=redeem.revision_id, recorded_at=AT)
    assert pinned["develops"] == redeem.revision_id
    rival = dictionary.articulate(store, "MPL-030", text="To defend a relative.", rival=True, recorded_at=AT)
    assert rival["develops"] is None and rival["recording_is_not_approval"] is True
    assert dictionary.entry(store, "MPL-030")["rival_articulations"] is True
    assert len(store.revisions("MPL-030")) == 5, "nothing earlier is removed"
    new = dictionary.articulate(store, None, text="To make.", term="עשה", language="hbo", recorded_at=AT)
    assert new["new_meaning"] is True and new["entry"]["label"] == "MPL-036"
    with pytest.raises(ValueError, match="term and its language"):
        dictionary.articulate(store, None, text="To make.")
    with pytest.raises(ValueError, match="not both"):
        dictionary.articulate(store, "MPL-030", text="x", rival=True, develops=redeem.revision_id)
    with pytest.raises(ValueError, match="not in this entry"):
        dictionary.articulate(store, "MPL-030", text="x", develops="mahalath:MPL-030:000000000000000000000000")


def test_relate_pins_each_side_and_refuses_an_unnamed_rival(store):
    _filled(store)
    with pytest.raises(ValueError, match="rival articulations"):
        dictionary.relate(store, "stain-free", source="MPL-031", target="MPL-035", relationship="disjoint")
    rival = store.standing("MPL-031")[0].revision_id
    first = dictionary.relate(store, "stain-free", source="MPL-031", target="MPL-035", relationship="disjoint",
                              source_revision=rival)  # fmt: skip
    assert first["revised"] is False and first["mapping"]["target_revision_id"] == store.standing("MPL-035")[0].revision_id
    second = dictionary.relate(store, "stain-free", source="MPL-031", target="MPL-035", relationship="unresolved",
                               source_revision=rival, rationale="On reflection.")  # fmt: skip
    assert second["revised"] is True
    assert dictionary.related(store, "MPL-035")["mappings"][-1]["earlier"][0]["relationship"] == "disjoint"
    with pytest.raises(ValueError, match="not these"):
        dictionary.relate(store, "stain-free", source="MPL-030", target="MPL-035", relationship="disjoint")
    with pytest.raises(ValueError, match="no entry"):
        dictionary.relate(store, "x", source="MPL-030", target="MPL-404", relationship="disjoint")


def test_the_dictionary_command_reads_and_edits_without_a_database(tmp_path, capsys, monkeypatch):
    import json

    from mahalath import cli

    monkeypatch.setattr(cli, "load_config", lambda: (_ for _ in ()).throw(AssertionError("no configuration needed")))
    root = str(tmp_path / "en")
    assert cli.main(["dictionary", "--lexicon", root, "browse"]) == 2
    assert "--create" in capsys.readouterr().err
    assert cli.main(["dictionary", "--lexicon", root, "--create", "english", "articulate", "--term", "redeem",
                     "--language", "en", "--wording", "To buy back.", "--explanation", "Of a pledge."]) == 0  # fmt: skip
    recorded = json.loads(capsys.readouterr().out)
    assert recorded["entry"]["label"] == "MPL-001"
    assert cli.main(["dictionary", "--lexicon", root, "search", "pledge"]) == 0
    assert json.loads(capsys.readouterr().out)["entries"][0]["matched_on"] == ["explanation"]
    assert cli.main(["dictionary", "--lexicon", root, "--text", "entry", "MPL-001"]) == 0
    text = capsys.readouterr().out
    assert "To buy back." in text and "Also held: explanation (--depth 2)" in text
