"""Applicability: the general model a host uses to say a meaning applies somewhere."""

from __future__ import annotations

import pytest

from mahalath import applicability as ap
from mahalath.lexicon_store import LexiconStore

AT = "2026-12-18T00:00:00Z"


@pytest.fixture
def store(tmp_path):
    store = LexiconStore(tmp_path / "lexicon", lexicon_id="test")
    store.record_articulation(label="MPL-030", term="גאל", language="hbo", text="To get back, as kin.", recorded_at=AT)
    store.record_articulation(label="MPL-031", term="גאל", language="hbo", text="To stain.", recorded_at=AT)
    store.record_articulation(label="MPL-031", term="גאל", language="hbo", text="To make unclean.", recorded_at=AT, refines=None)
    return store


def _event(claim, withdrawn=None):
    return {"claim": claim, "withdrawn": withdrawn}


def test_a_claim_pins_the_wording_it_was_judged_against(store):
    made = ap.claim(store, subject="ed:occ:1", label="MPL-030", basis="Lev 25:25: a kinsman buys back.", standing="settled",
                    evidence=[{"kind": "context", "ref": "Lev 25:25", "shows": "the nearest kin acts"}])  # fmt: skip
    assert made.judged_against == tuple(r.revision_id for r in store.standing("MPL-030"))
    assert made.evidence[0].kind == "context" and made.claim_id.startswith("applicability:")
    assert ap.Claim.from_dict(made.to_dict()) == made
    rivals = ap.claim(store, subject="ed:occ:2", label="MPL-031", basis="Isa 63:3.")
    assert len(rivals.judged_against) == 2, "a claim does not choose between rival wordings"
    with pytest.raises(ap.ApplicabilityError):
        ap.claim(store, subject="ed:occ:1", label="MPL-030", basis="x", revision=rivals.judged_against[0])
    with pytest.raises(ap.ApplicabilityError):
        ap.claim(store, subject="ed:occ:1", label="MPL-999", basis="x")
    with pytest.raises(ap.ApplicabilityError):
        ap.claim(store, subject="ed:occ:1", label="MPL-030", basis="  ")


def test_a_rewording_marks_a_claim_as_made_against_earlier_wording_without_undoing_it(store):
    made = ap.claim(store, subject="ed:occ:1", label="MPL-030", basis="Lev 25:25.")
    assert ap.stale(store, made)["reworded_since"] is False
    store.record_articulation(label="MPL-030", term="גאל", language="hbo", text="To get back what was lost, as kin.", recorded_at=AT)
    after = ap.stale(store, made)
    assert after["reworded_since"] is True and made.judged_against[0] not in after["standing_now"]
    legacy = ap.Claim.from_dict({"lexicon_id": "test", "label": "MPL-030", "standing": "settled", "basis": "old"}, subject="ed:occ:9")
    assert ap.stale(store, legacy)["judged_against_unknown"] is True


def test_revision_and_withdrawal_keep_the_history(store):
    first = ap.claim(store, subject="s", label="MPL-030", basis="first reading", standing="settled")
    second = ap.claim(store, subject="s", label="MPL-031", basis="second reading", standing="contested", revises=first.claim_id)
    rival = ap.claim(store, subject="s", label="MPL-030", basis="still kin", standing="contested")
    read = ap.current([_event(first), _event(second), _event(rival)])
    assert read["state"] == "contested" and {c["label"] for c in read["applies"]} == {"MPL-030", "MPL-031"}
    assert [h["now"] for h in read["history"]] == ["revised", "standing", "standing"]
    read = ap.current([_event(first), _event(second), _event(rival, withdrawn="the kin reading fails at v. 26")])
    assert read["state"] == "contested" and [c["label"] for c in read["applies"]] == ["MPL-031"]
    assert read["history"][2]["withdrawal_reason"].startswith("the kin")
    assert ap.current([])["state"] == "unassigned"


def test_resemblance_is_never_counted_as_the_meaning_applying(store):
    near = ap.claim(store, subject="s", label="MPL-030", basis="close to buying back, but no kin", fit="resembles")
    read = ap.current([_event(near)])
    assert read["state"] == "unassigned" and read["resembles"][0]["label"] == "MPL-030" and not read["applies"]
    settled = ap.claim(store, subject="s", label="MPL-031", basis="defiled", standing="settled")
    ap.check_addition([near], [settled])  # a resemblance does not compete
    with pytest.raises(ap.ApplicabilityError):
        ap.check_addition([settled], [ap.claim(store, subject="s", label="MPL-030", basis="kin", standing="contested")])
    ap.check_addition([settled], [ap.claim(store, subject="s", label="MPL-030", basis="kin", standing="settled",
                                           revises=settled.claim_id)])  # fmt: skip
    with pytest.raises(ap.ApplicabilityError):
        ap.Claim.from_dict({"subject": "s", "lexicon_id": "t", "label": "MPL-030", "basis": "b", "fit": "equals"})


def test_meanings_in_different_lexicons_do_not_compete(store, tmp_path):
    english = LexiconStore(tmp_path / "english", lexicon_id="english")
    english.record_articulation(label="MPL-030", term="redeem", language="en", text="To buy back.", recorded_at=AT)
    hebrew = ap.claim(store, subject="s", label="MPL-030", basis="kin", standing="settled")
    other = ap.claim(english, subject="s", label="MPL-030", basis="the English word used", standing="settled")
    assert hebrew.claim_id != other.claim_id
    ap.check_addition([hebrew], [other])
    read = ap.current([_event(hebrew), _event(other)])
    assert read["state"] == "in several lexicons" and read["by_lexicon"] == {"english": "settled", "test": "settled"}
    with pytest.raises(ap.ApplicabilityError, match="in lexicon test"):
        ap.check_addition([hebrew], [ap.claim(store, subject="s", label="MPL-031", basis="stain", standing="contested")])
