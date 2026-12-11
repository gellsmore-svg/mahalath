"""Cross-scope semantic reads on the pinned experimental Tirzah engine."""

from hashlib import sha256
import os
from pathlib import Path
import sys

import pytest

tirzah_root = os.environ.get("MAHALATH_TIRZAH_ROOT")
if not tirzah_root:
    pytest.skip("set MAHALATH_TIRZAH_ROOT", allow_module_level=True)
sys.path.insert(0, str(Path(tirzah_root) / "src"))

from tirzah.experimental.consumer import Ref, Span, Unavailable, open_json  # noqa: E402

from mahalath.tirzah_intake import TirzahLexicon  # noqa: E402


@pytest.fixture
def example(tmp_path):
    db_file = tmp_path / "mind.json"
    engine = open_json(db_file, administrator="owner")
    with engine.edit("owner", engine.revision("owner", "operations")) as change:
        change.grant("host", "operations", {"read", "write"})
        change.grant("host", "lexicon", {"read", "write", "configure"})
        change.grant("host", "staff", {"read"})
        source = change.source("run-log", "operations", "The permissive was recorded by the same controller.")
        hidden = change.source("restricted-log", "staff", "A permissive outside the disclosed inquiry.")
    lexicon = TirzahLexicon(engine, "host", "lexicon")
    lexicon.configure()
    definition_input = lexicon.record_input("definition-log", "A permissive means signal to proceed.")
    grounds = lexicon.occurrences(definition_input, "permissive", "operation-criteria")
    original = lexicon.admit("permissive", "signal to proceed", grounds)
    maturation = lexicon.mature(original, "a controller flag granting permission", grounds)
    shift = lexicon.shift(maturation.current, "permission from an independent verifier", grounds)
    return engine, db_file, lexicon, source, hidden, original, maturation, shift


def test_disclosed_span_carries_historical_meaning_and_source_through_reopen(example):
    engine, db_file, _, source, _, original, maturation, shift = example
    with engine.edit("host", engine.revision("host", "operations")) as change:
        replacement = change.source(source.key, "operations", "A separate verifier gave permission.", prior=source)
    engine = open_json(db_file, administrator="owner")
    lexicon = TirzahLexicon(engine, "host", "lexicon")
    revision = engine.revision("host", "lexicon")
    span = Span(source, 4, 14)
    reading = lexicon.resolve_span(span, source_scope="operations", context_id="restart")
    assert reading.state == "ambiguous"
    assert set(reading.candidates) == {maturation.current, shift.current}
    assert reading.occurrence.source_revision == str(source.revision)
    assert (reading.occurrence.start, reading.occurrence.end, reading.occurrence.context_id) == (4, 14, "restart")
    assert reading.source_sha256 == sha256(engine.read("host", source)["text"].encode()).hexdigest()
    assert lexicon.resolve_span(span, source_scope="operations", context_id="historical",
                               applicable=(original, original)).candidates == (original,)
    assert lexicon.sense(original)["sense"] == "signal to proceed"
    assert lexicon.resolve_span(span, source_scope="operations", context_id="no-applicability",
                               applicable=()).state == "deferred"
    assert lexicon.resolve_span(Span(replacement, 2, 10), source_scope="operations",
                               context_id="revised").state == "deferred"
    assert engine.revision("host", "lexicon") == revision
    assert engine.page_latest("host", "lexicon", "work")["refs"] == ()


def test_requires_each_scope_and_masks_denied_as_unavailable(example):
    engine, _, lexicon, source, hidden, original, _, _ = example
    with engine.edit("owner", engine.revision("owner", "staff")) as change:
        change.grant("host", "staff", set())
    for ref in (hidden, Ref("source", "nonexistent", 1)):
        with pytest.raises(Unavailable, match="Requested material is unavailable."):
            lexicon.resolve_span(Span(ref, 2, 12), source_scope="operations", context_id="inquiry")
    with pytest.raises(Unavailable):
        lexicon.resolve_span(Span(source, 4, 14), source_scope="lexicon", context_id="mislabelled")
    with pytest.raises(ValueError, match="must match the exact expression"):
        lexicon.resolve_span(Span(source, 19, 27), source_scope="operations", context_id="wrong-label",
                             applicable=(original,))
    with engine.edit("owner", engine.revision("owner", "lexicon")) as change:
        change.grant("host", "lexicon", set())
    with pytest.raises(Unavailable):
        lexicon.resolve_span(Span(source, 4, 14), source_scope="operations", context_id="revoked", applicable=())


def test_final_projection_rechecks_grants_after_candidate_selection(example):
    engine, _, lexicon, source, _, _, _, _ = example
    meanings_for = lexicon.meanings_for

    def revoke_after_selection(label):
        selected = meanings_for(label)
        with engine.edit("owner", engine.revision("owner", "operations")) as change:
            change.grant("host", "operations", set())
        return selected

    lexicon.meanings_for = revoke_after_selection
    with pytest.raises(Unavailable):
        lexicon.resolve_span(Span(source, 4, 14), source_scope="operations", context_id="in-flight")


def test_context_discovery_preserves_ambiguity_and_masks_revoked_scope(example):
    engine, _, lexicon, source, _, _, maturation, shift = example
    body = engine.read("host", source)["text"]
    result = lexicon.discover_context(Span(source, 0, len(body)), source_scope="operations", context_id="restart")
    candidate, = result["candidates"]
    assert candidate["expression"] == "permissive"
    assert candidate["source"] == source.data()
    assert candidate["state"] == "ambiguous"
    assert {tuple(item["reference"][1:]) for item in candidate["definitions"]} == {
        (maturation.current.meaning_id, int(maturation.current.revision)),
        (shift.current.meaning_id, int(shift.current.revision)),
    }
    with engine.edit("owner", engine.revision("owner", "lexicon")) as change:
        change.grant("host", "lexicon", set())
    with pytest.raises(Unavailable):
        lexicon.discover_context(Span(source, 0, len(body)), source_scope="operations", context_id="restart")


def test_visible_attention_returns_offsets_and_does_not_capture_prompt(example):
    engine, _, lexicon, _, _, _, maturation, shift = example
    text = "During restart, the permissive came from a separate verifier."
    revision = engine.revision("host", "lexicon")
    candidate, = lexicon.discover_visible(text, context_id="turn")["candidates"]
    assert candidate["source"] is None
    assert candidate["sha256"] == sha256(text.encode()).hexdigest()
    assert text[candidate["start"]:candidate["end"]] == "permissive"
    assert candidate["state"] == "ambiguous"
    assert {row["reference"][1] for row in candidate["definitions"]} == {
        maturation.current.meaning_id, shift.current.meaning_id}
    assert engine.revision("host", "lexicon") == revision
    with engine.edit("owner", revision) as change:
        change.grant("host", "lexicon", set())
    assert lexicon.discover_visible(text, context_id="turn") == {"candidates": [], "bounded": False}
