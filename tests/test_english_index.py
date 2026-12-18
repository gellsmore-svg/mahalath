"""The indexed English reference dictionary: lookup by form, with WordNet's own identities."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from mahalath.english_index import EnglishIndex, build

SAMPLE = Path(__file__).parent / "fixtures" / "oewn-sample.xml"


@pytest.fixture
def index(tmp_path):
    out = tmp_path / "english.sqlite"
    built = build(SAMPLE, out)
    assert (built["entries"], built["senses"], built["synsets"]) == (2, 3, 2)
    return EnglishIndex(out)


def test_a_word_is_found_as_written_and_by_its_endings_and_says_how(index):
    found = index.lookup("redeem")
    senses = found["by_part_of_speech"]["verb"]
    assert [s["sense_number"] for s in senses] == [1, 2] and senses[0]["sense_id"] == "oewn-redeem__2.41.04.."
    assert senses[1]["also_said"] == ["ransom"] and senses[1]["examples"] == ["We ransomed the prisoners"]
    assert found["standing"] == "supplied" and found["english_is_not_an_authority_over_original_meaning"] is True
    assert found["source"]["license"].endswith("by/4.0") and "Princeton" in found["source"]["attribution"]
    assert index.lookup("Redeemed")["by_part_of_speech"]["verb"][0]["found_as"] == "by removing -ed"
    assert index.lookup("redeemeth")["senses_total"] == 2
    assert index.lookup("redeem", pos="n")["senses_total"] == 0


def test_absence_compounds_and_archaic_forms_are_reported_not_guessed(index):
    missing = index.lookup("kinsman")
    assert missing["senses_total"] == 0 and "present-day English" in missing["absent"]
    compound = index.lookup("ransom-redeem")
    assert [part["part"] for part in compound["compound_parts"]] == ["ransom", "redeem"]
    assert "need not mean" in compound["compound_note"]


def test_only_open_english_wordnet_under_its_licence_is_indexed(tmp_path):
    other = tmp_path / "other.xml"
    other.write_text(SAMPLE.read_text(encoding="utf-8").replace('id="oewn"', 'id="other"'), encoding="utf-8")
    with pytest.raises(ValueError, match="not an Open English WordNet"):
        build(other, tmp_path / "x.sqlite")
    assert not (tmp_path / "x.sqlite").exists() and not (tmp_path / "x.sqlite.partial").exists()


def test_the_command_builds_and_looks_up(tmp_path, capsys):
    from mahalath.cli import main

    out = tmp_path / "english.sqlite"
    assert main(["english", "build", str(SAMPLE), str(out)]) == 0
    capsys.readouterr()
    assert main(["english", "lookup", "ransomed", "--index", str(out)]) == 0
    shown = json.loads(capsys.readouterr().out)
    assert shown["by_part_of_speech"]["verb"][0]["lemma"] == "ransom"
