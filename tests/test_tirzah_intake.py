"""Mahalath intake/evolution on real Tirzah, reconsideration through Abigail's run_once.

Skipped unless MAHALATH_TIRZAH_ROOT (Tirzah with experimental M1 features) and
MAHALATH_ABIGAIL_ROOT (Abigail with quiet_worker) point at checkouts.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

ROOTS = [os.environ.get("MAHALATH_TIRZAH_ROOT"), os.environ.get("MAHALATH_ABIGAIL_ROOT")]
if not all(ROOTS):
    pytest.skip("set MAHALATH_TIRZAH_ROOT and MAHALATH_ABIGAIL_ROOT", allow_module_level=True)
for root in ROOTS:
    sys.path.insert(0, str(Path(root) / "src"))

from abigail.model_reasoner import ModelUnavailable  # noqa: E402
from abigail.quiet_worker import PendingWork, run_once  # noqa: E402
from tirzah.experimental.consumer import Conflict, Ref, Unavailable, open_json  # noqa: E402

from mahalath.tirzah_intake import TirzahLexicon, work_key  # noqa: E402

ADMIN, HOST, WORKER, OUTSIDER = "t-admin", "t-host", "t-worker", "t-outsider"
SCOPE, OTHER = "lexicon", "other-lexicon"


@pytest.fixture
def setup(tmp_path):
    engine = open_json(tmp_path / "memory.json", administrator=ADMIN)
    with engine.edit(ADMIN, engine.revision(ADMIN, SCOPE)) as change:
        for scope in (SCOPE, OTHER):
            change.grant(HOST, scope, {"read", "write", "configure", "attest"})
        change.grant(WORKER, SCOPE, {"read", "write"})
        change.grant(OUTSIDER, OTHER, {"read", "write"})
    lexicon = TirzahLexicon(engine, HOST, SCOPE)
    lexicon.configure()
    first = lexicon.record_input("in-1", "Verified means the checksum matched.", speaker="p-a")
    ground = lexicon.occurrences(first, "verified", "c1")
    verified = lexicon.admit("verified", "the checksum matched", ground)
    return engine, lexicon, verified, ground


def test_admission_needs_verified_grounds(setup):
    engine, lexicon, _, ground = setup
    with pytest.raises(ValueError):
        lexicon.admit("seal", "keeps water out", ())
    with pytest.raises(ValueError):  # the ground does not quote the label
        lexicon.admit("checksum", "a digest", ground)
    other = TirzahLexicon(engine, HOST, OTHER)
    with pytest.raises(ValueError):  # grounds from another scope
        other.admit("verified", "x", ground)
    absent = ground[0].__class__(SCOPE, "never-recorded", "1", 0, 8, "en", "c1")
    with pytest.raises(Unavailable):
        lexicon.admit("verified", "x", (absent,))
    outsider = TirzahLexicon(engine, OUTSIDER, SCOPE)
    with pytest.raises(Unavailable):  # denied looks the same as absent
        outsider.admit("verified", "x", ground)


def test_resolution_and_scoped_homonyms(setup):
    engine, lexicon, verified, ground = setup
    assert lexicon.resolve(ground[0]).state == "existing"
    assert lexicon.resolve(ground[0]).candidates == (verified,)
    # A homonym in another scope does not make this scope ambiguous.
    other = TirzahLexicon(engine, HOST, OTHER)
    other.configure()
    source = other.record_input("o-1", "Verified here means a signed delivery note.")
    other.admit("verified", "a signed delivery note", other.occurrences(source, "verified", "o"))
    assert lexicon.resolve(ground[0]).state == "existing"
    # A second meaning in the same scope does.
    second = lexicon.record_input("in-2", "In shipping, verified means a signed delivery note.")
    lexicon.admit("verified", "a signed delivery note", lexicon.occurrences(second, "verified", "c2"))
    assert lexicon.resolve(ground[0]).state == "ambiguous"
    novel = lexicon.record_input("in-3", "The trapped-key interlock was bypassed.")
    assert lexicon.resolve(lexicon.occurrences(novel, "trapped-key interlock", "c3")[0]).state == "deferred"


def test_maturation_keeps_identity_and_history(setup):
    engine, lexicon, verified, ground = setup
    event = lexicon.mature(verified, "the checksum matched against the signed manifest", ground)
    assert event.kind == "maturation" and event.current.meaning_id == verified.meaning_id
    assert int(event.current.revision) == int(verified.revision) + 1
    assert lexicon.sense(verified)["sense"] == "the checksum matched"
    assert lexicon.resolve(ground[0]).candidates == (event.current,)


def test_each_evolution_requests_reconsideration_once(setup):
    engine, lexicon, verified, ground = setup
    event = lexicon.mature(verified, "refined", ground)
    item = lexicon.request_reconsideration(event)
    revision = engine.revision(HOST, SCOPE)
    assert lexicon.request_reconsideration(event) == item
    assert engine.revision(HOST, SCOPE) == revision
    assert item.key == work_key(event)
    # Resolving again (no new information) creates no evolution and no work.
    lexicon.resolve(ground[0])
    assert engine.page_latest(HOST, SCOPE, "work")["refs"] == (item,)


class Runner:
    def __init__(self, fail=None):
        self.fail, self.calls = fail, 0

    def reflect(self, material):
        self.calls += 1
        if self.fail:
            raise self.fail
        return {"outcome": "no-change"}


def _host(engine, principal=WORKER):
    claimed = {}

    def read_current(job):
        try:
            latest = engine.latest(principal, SCOPE, "work", job.key)
            with engine.edit(principal, engine.revision(principal, SCOPE)) as change:
                claimed[job.key] = change.claim(latest)
            return engine.read(principal, claimed[job.key])["payload"]
        except (Unavailable, Conflict):
            return None

    def publish_current(job, outcome):
        ref = claimed[job.key]
        trigger = Ref(*engine.read(principal, ref)["trigger"])
        try:
            with engine.edit(principal, engine.revision(principal, SCOPE)) as change:
                change.complete(ref, outcome, expect_current=(trigger,))
            return True
        except (Conflict, Unavailable):
            return False

    def release_unfinished():
        for ref in engine.page_latest(principal, SCOPE, "work", status="claimed")["refs"]:
            with engine.edit(principal, engine.revision(principal, SCOPE)) as change:
                change.release(ref, "attempt did not publish")

    return read_current, publish_current, release_unfinished


def _job(item):
    return PendingWork(item.key, SCOPE, "1", "reconsideration")


def test_foreground_priority_and_model_unavailable_defer_without_losing_work(setup):
    engine, lexicon, verified, ground = setup
    item = lexicon.request_reconsideration(lexicon.mature(verified, "refined", ground))
    read_current, publish_current, release = _host(engine)
    busy = run_once(_job(item), foreground_active=lambda: True, read_current=read_current,
                    runner=Runner(), publish_current=publish_current)
    assert busy == "deferred"
    unavailable = run_once(_job(item), foreground_active=lambda: False, read_current=read_current,
                           runner=Runner(ModelUnavailable("no model")), publish_current=publish_current)
    assert unavailable == "deferred"
    release()
    assert engine.page_latest(WORKER, SCOPE, "work", status="pending")["refs"][0].key == item.key
    runner = Runner()
    assert run_once(_job(item), foreground_active=lambda: False, read_current=read_current,
                    runner=runner, publish_current=publish_current) == "published"
    assert runner.calls == 1


def test_superseded_trigger_is_not_published_and_the_new_change_gets_its_own_work(setup):
    engine, lexicon, verified, ground = setup
    first = lexicon.mature(verified, "refined once", ground)
    item = lexicon.request_reconsideration(first)
    read_current, publish_current, release = _host(engine)

    class SupersedingRunner(Runner):
        def reflect(self, material):
            lexicon.mature(first.current, "refined twice", ground)  # meaning moves on mid-run
            return super().reflect(material)

    assert run_once(_job(item), foreground_active=lambda: False, read_current=read_current,
                    runner=SupersedingRunner(), publish_current=publish_current) == "unavailable"
    release()
    assert engine.read(WORKER, engine.latest(WORKER, SCOPE, "work", item.key))["status"] == "pending"


def test_a_worker_without_authority_gets_nothing(setup):
    engine, lexicon, verified, ground = setup
    item = lexicon.request_reconsideration(lexicon.mature(verified, "refined", ground))
    read_current, publish_current, _ = _host(engine, OUTSIDER)
    assert run_once(_job(item), foreground_active=lambda: False, read_current=read_current,
                    runner=Runner(), publish_current=publish_current) == "unavailable"


def test_host_context_can_select_exact_historical_sense_without_adopting_it(setup):
    _, lexicon, verified, ground = setup
    event = lexicon.mature(verified, "the checksum matched against a signed manifest", ground)
    lexicon.shift(event.current, "a documented restore passed", ground)
    assert lexicon.resolve(ground[0]).state == "ambiguous"
    assert lexicon.resolve(ground[0], applicable=(verified,)).candidates == (verified,)
    assert lexicon.resolve(ground[0], applicable=()).state == "deferred"
    assert lexicon.sense(verified)["sense"] == "the checksum matched"


def test_cannot_label_a_readable_foreign_span_as_local(setup):
    from dataclasses import replace

    engine, lexicon, _, _ = setup
    other = TirzahLexicon(engine, HOST, OTHER)
    other.configure()
    source = other.record_input("remote", "Verified means a valid handover.")
    real = other.occurrences(source, "Verified", "other")[0]
    with pytest.raises(ValueError, match="outside the lexicon scope"):
        lexicon.resolve(replace(real, scope=SCOPE))
    with pytest.raises(ValueError, match="outside the lexicon scope"):
        lexicon.occurrences(source, "Verified", "mislabelled")


def test_supersession_proposal_keeps_coexisting_meanings(setup):
    engine, lexicon, verified, ground = setup
    alternative = lexicon.shift(verified, "a witnessed recovery succeeded", ground).current
    before = engine.revision(HOST, SCOPE)
    candidate = lexicon.propose_supersession(verified, alternative, ground, "Review within the recovery context.")
    assert candidate.previous == verified and candidate.successor == alternative
    assert engine.revision(HOST, SCOPE) == before
    assert lexicon.resolve(ground[0]).state == "ambiguous"
