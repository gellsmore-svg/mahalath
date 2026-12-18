"""An English lexicon filled from Open English WordNet, for named lemmas only."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from mahalath import dictionary
from mahalath.english_source import FRAME, import_wordnet, read_wordnet
from mahalath.lexicon_store import LexiconStore

SAMPLE = Path(__file__).parent / "fixtures" / "oewn-sample.xml"
AT = "2026-12-17T00:00:00Z"


def test_only_the_named_lemmas_are_read_in_wordnet_order():
    read = read_wordnet(SAMPLE, ["redeem", "kinsman"])
    assert [(s["lemma"], s["sense_number"], s["definition"]) for s in read["senses"]] == [
        ("redeem", 1, "save from sins"),
        ("redeem", 2, "exchange or buy back for money; under threat"),
    ]
    assert read["senses"][0]["synonyms"] == ["deliver", "save"] and read["missing"] == ["kinsman"]
    with pytest.raises(ValueError):
        read_wordnet(SAMPLE, [" "])


def test_each_sense_becomes_a_meaning_with_attribution_and_a_second_import_adds_nothing(tmp_path):
    store = LexiconStore(tmp_path / "english", lexicon_id="english")
    first = import_wordnet(store, SAMPLE, ["redeem", "ransom"], recorded_at=AT)
    assert [(row["label"], row["lemma"]) for row in first["added"]] == [("MPL-001", "redeem"), ("MPL-002", "redeem"), ("MPL-003", "ransom")]
    assert first["english_is_not_an_authority_over_original_meaning"] is True
    entry = dictionary.entry(store, "MPL-002")
    revision = entry["revisions"][0]
    assert entry["language"] == "en" and revision["codified"] == "Exchange or buy back for money; under threat."
    assert "“We ransomed the prisoners”" in revision["explanation"] and "Said also with: ransom." in revision["explanation"]
    assert "synset oewn-02265019-v" in revision["exposition"] and "Princeton WordNet" in revision["exposition"]
    assert "Creative Commons Attribution 4.0" in store.get_frame(FRAME).description
    again = import_wordnet(store, SAMPLE, ["redeem", "ransom"], recorded_at="2026-12-18T00:00:00Z")
    assert again["added"] == [] and len(again["already_present"]) == 3 and store.labels() == ["MPL-001", "MPL-002", "MPL-003"]


def test_a_file_that_is_not_open_english_wordnet_is_refused(tmp_path):
    other = tmp_path / "other.xml"
    other.write_text(SAMPLE.read_text(encoding="utf-8").replace('id="oewn" label', 'id="pwn" label'), encoding="utf-8")
    with pytest.raises(ValueError, match="not an Open English WordNet"):
        import_wordnet(LexiconStore(tmp_path / "en", lexicon_id="english"), other, ["redeem"], recorded_at=AT)
    unlicensed = tmp_path / "unlicensed.xml"
    unlicensed.write_text(SAMPLE.read_text(encoding="utf-8").replace("licenses/by/4.0", "licenses/by-nc/4.0"), encoding="utf-8")
    with pytest.raises(ValueError, match="licence"):
        import_wordnet(LexiconStore(tmp_path / "en2", lexicon_id="english"), unlicensed, ["redeem"], recorded_at=AT)


def test_the_command_starts_an_english_lexicon(tmp_path, capsys):
    from mahalath import cli

    root = str(tmp_path / "english")
    assert cli.main(["dictionary", "--lexicon", root, "--create", "english", "import-wordnet", str(SAMPLE), "--lemma", "redeem"]) == 0
    assert len(json.loads(capsys.readouterr().out)["added"]) == 2
    assert json.loads((tmp_path / "english" / "lexicon.json").read_text(encoding="utf-8"))["lexicon_id"] == "english"
