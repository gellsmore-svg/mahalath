"""Senses of descriptors: fuller definitions, aliases, free relationships between senses, and contextual replacement.

Needs only a Tirzah that keeps relationships. MAHALATH_TIRZAH_ROOT names its checkout.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

ROOT = os.environ.get("MAHALATH_TIRZAH_ROOT")
if not ROOT:
    pytest.skip("set MAHALATH_TIRZAH_ROOT", allow_module_level=True)
sys.path.insert(0, str(Path(ROOT) / "src"))

from tirzah.experimental.consumer import Rule, open_json  # noqa: E402
from tirzah.experimental.features import API_FEATURES  # noqa: E402

if "semantic-relationships-1" not in API_FEATURES:
    pytest.skip("this Tirzah keeps no relationships", allow_module_level=True)

from mahalath.tirzah_intake import MEANING_TYPES, TirzahLexicon  # noqa: E402

ADMIN, SCOPE = "admin", "lexicon"
TEXT = "The bridge carries the load. A model carries the argument. It bears the weight."


@pytest.fixture
def lexicon(tmp_path):
    engine = open_json(tmp_path / "memory.json", administrator=ADMIN)
    with engine.edit(ADMIN, 0) as change:
        change.grant(ADMIN, SCOPE, {"read", "write", "configure"})
    lexicon = TirzahLexicon(engine, ADMIN, SCOPE)
    lexicon.configure()
    return lexicon


def two_senses(lexicon):
    grounds = lexicon.occurrences(lexicon.record_input("text", TEXT), "carries", "talk")
    physical = lexicon.admit("carries", "holds up a weight", grounds[:1], definition="It passes a force on to a support.",
                             usage="Of structures. Not of arguments.", aliases=("bears",))
    figurative = lexicon.admit("carries", "conveys", grounds[1:])
    return grounds, physical, figurative


def test_a_descriptor_has_a_short_and_a_full_definition_and_other_names(lexicon):
    _, physical, _ = two_senses(lexicon)
    held = lexicon.sense(physical)
    assert (held["sense"], held["definition"]) == ("holds up a weight", "It passes a force on to a support.")
    assert lexicon.meanings_for("Bears") == (physical,)
    found = lexicon.discover_visible("It bears much and carries more.", context_id="x")
    assert [(row["expression"], row["state"]) for row in found["candidates"]] == [("bears", "candidate"), ("carries", "ambiguous")]


def test_refining_keeps_what_was_not_mentioned(lexicon):
    grounds, physical, _ = two_senses(lexicon)
    event = lexicon.mature(physical, "holds up a load", grounds[:1])
    held = lexicon.sense(event.current)
    assert held["sense"] == "holds up a load" and held["aliases"] == "bears" and held["usage"].startswith("Of structures")
    assert lexicon.sense(physical)["sense"] == "holds up a weight"


def test_a_sense_gives_way_in_one_context_only(lexicon):
    _, physical, figurative = two_senses(lexicon)
    lexicon.set_aside(physical, figurative, context="talk of arguments", because="Nothing weighs anything there.")
    here = lexicon.senses_in("carries", "talk of arguments")
    assert [(row["sense"], row["set_aside_here"]) for row in here] == [("conveys", False), ("holds up a weight", True)]
    assert not any(row["set_aside_here"] for row in lexicon.senses_in("carries", "bridge building"))
    assert not any(row["set_aside_here"] for row in lexicon.senses_in("carries"))
    with pytest.raises(ValueError):
        lexicon.set_aside(physical, figurative, context=" ", because="everywhere")
    with pytest.raises(ValueError):
        lexicon.set_aside(physical, physical, context="here", because="x")


def test_senses_are_related_in_any_words_and_the_words_can_change(lexicon):
    _, physical, figurative = two_senses(lexicon)
    first = lexicon.relate(figurative, physical, "is a figure drawn from", "The image of bearing weight is kept.", because="Noticed in reading.")
    second = lexicon.relate(figurative, physical, "is a worn-out figure of", "Nobody hears the image any more.", because="Usage shows it.", key=first.key)
    third = lexicon.relate(physical, figurative, "is confused with", "Readers take one for the other.", because="A mistake seen twice.")
    assert second.revision == 2 and third.key != first.key
    newest = lexicon.engine.relationship_history(ADMIN, second)[0]
    assert newest["changed"][0]["changes"]["label"]["before"] == "is a figure drawn from"


def test_a_lexicon_from_before_is_brought_up_to_date_with_its_meanings_untouched(tmp_path):
    engine = open_json(tmp_path / "memory.json", administrator=ADMIN)
    old = {"meaning": {"attributes": {name: {"type": "string", "required": True} for name in ("label", "sense")}}}
    lexicon = TirzahLexicon(engine, ADMIN, SCOPE)
    with engine.edit(ADMIN, 0) as change:
        change.adopt_contract(SCOPE, change.contract(lexicon.key("meanings"), SCOPE, (Rule("shifted_from", "meaning", "meaning"),), types=old))
    grounds = lexicon.occurrences(lexicon.record_input("text", TEXT), "carries", "talk")
    before = lexicon.admit("carries", "holds up", grounds[:1])
    lexicon.configure()
    revision = engine.revision(ADMIN, SCOPE)
    lexicon.configure()  # doing it again changes nothing
    assert engine.revision(ADMIN, SCOPE) == revision
    assert engine.read(ADMIN, engine.latest(ADMIN, SCOPE, "contract", lexicon.key("meanings")))["types"] == MEANING_TYPES
    assert lexicon.sense(before) == {"label": "carries", "sense": "holds up"}
    assert lexicon.sense(lexicon.mature(before, "holds up", grounds[:1], aliases=("bears",)).current)["aliases"] == "bears"


def test_many_meanings_are_all_looked_through(lexicon):
    for number in range(40):
        source = lexicon.record_input(f"t{number}", f"word{number:02d} is used")
        lexicon.admit(f"word{number:02d}", "a word", lexicon.occurrences(source, f"word{number:02d}", "x"))
    found = lexicon.discover_visible("Here word39 is said.", context_id="x")
    assert found["candidates"][0]["expression"] == "word39" and not found["bounded"]
