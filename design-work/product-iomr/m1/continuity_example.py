"""M1 continuity: Mahalath intake/evolution on Tirzah, reconsideration via Abigail.

Real suppliers at exact pins (no stand-ins):
  MAHALATH_TIRZAH_ROOT  -> Tirzah checkout at TIRZAH_PIN (work records, attested speaker)
  MAHALATH_ABIGAIL_ROOT -> Abigail checkout at ABIGAIL_PIN (quiet_worker.run_once)

    python design-work/product-iomr/m1/continuity_example.py            # both phases, real restart
    python design-work/product-iomr/m1/continuity_example.py phase1 DIR # one phase

Phase 1 and phase 2 run as separate processes on one offline JSON store. The
reconsideration runner is structural and labelled as such: it proves the
lifecycle (exactly one logical reconsideration across a restart), not cognition.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

TIRZAH_PIN = "0dddf755e022c4eed8d19cd2244ab8deef0d6e58"
ABIGAIL_PIN = "533743b11ff1db7b35f9e0848570941a2171da4b"
HERE = Path(__file__).resolve()
REPO = HERE.parents[3]
ADMIN, HOST, WORKER = "m1-admin", "m1-host", "m1-quiet-worker"
SCOPE = "team-lexicon"
INPUTS = (
    ("turn-1", "participant-a", "The backup was verified after the checksum matched."),
    ("turn-2", "auditor-b", "From now on, verified means a successful restore on a clean machine; a checksum alone is not verified."),
)


def _pinned(variable: str, pin: str) -> Path:
    root = Path(os.environ[variable]).resolve()
    head = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True, check=True)
    if head.stdout.strip() != pin:
        raise SystemExit(f"{variable} is at {head.stdout.strip()}, expected {pin}")
    sys.path.insert(0, str(root / "src"))
    return root


def _setup():
    _pinned("MAHALATH_TIRZAH_ROOT", TIRZAH_PIN)
    _pinned("MAHALATH_ABIGAIL_ROOT", ABIGAIL_PIN)
    sys.path.insert(0, str(REPO / "src"))


def _engine(directory: Path):
    from tirzah.experimental.consumer import open_json

    return open_json(directory / "memory.json", administrator=ADMIN)


def phase1(directory: Path) -> dict:
    from mahalath.tirzah_intake import TirzahLexicon

    engine = _engine(directory)
    with engine.edit(ADMIN, engine.revision(ADMIN, SCOPE)) as change:
        change.grant(HOST, SCOPE, {"read", "write", "configure", "attest"})
        change.grant(WORKER, SCOPE, {"read", "write"})
    lexicon = TirzahLexicon(engine, HOST, SCOPE)
    lexicon.configure()
    first = lexicon.record_input(INPUTS[0][0], INPUTS[0][2], speaker=INPUTS[0][1])
    occurrence = lexicon.occurrences(first, "verified", "handoff-1")[0]
    before = lexicon.resolve(occurrence).state  # deferred: no meaning yet
    verified = lexicon.admit("verified", "the checksum matched", (occurrence,))
    second = lexicon.record_input(INPUTS[1][0], INPUTS[1][2], speaker=INPUTS[1][1])
    occurrences = lexicon.occurrences(second, "verified", "audit-2")
    existing = lexicon.resolve(occurrences[0])
    # The host's decision that this is a shift in criterion (whole-input trial category B).
    event = lexicon.shift(verified, "a successful restore on a clean machine", occurrences)
    item = lexicon.request_reconsideration(event)
    (directory / "event.json").write_text(json.dumps({
        "kind": event.kind,
        "previous": [event.previous.meaning_id, event.previous.revision],
        "current": [event.current.meaning_id, event.current.revision],
        "grounds": [[g.source_id, g.source_revision, g.start, g.end, g.context_id] for g in event.grounds],
    }))
    # Exit without running the work: the restart must pick it up.
    return {"first_resolution": before, "second_resolution": existing.state,
            "event": event.kind, "work": item.data(), "speaker": engine.read(HOST, second)["attestation"]}


class StructuralNoChange:
    """Structural runner: returns no-change. It is not cognition and claims none."""

    def __init__(self):
        self.calls = 0

    def reflect(self, material):
        self.calls += 1
        return {"outcome": "no-change", "basis": "structural fixture runner; no model judgement"}


def phase2(directory: Path) -> dict:
    from abigail.quiet_worker import PendingWork, run_once
    from tirzah.experimental.consumer import Conflict, Ref, Unavailable

    from mahalath.semantic_intake import DefinitionRef, EvolutionEvent, OccurrenceRef
    from mahalath.tirzah_intake import TirzahLexicon

    engine = _engine(directory)
    lexicon = TirzahLexicon(engine, HOST, SCOPE)
    saved = json.loads((directory / "event.json").read_text())
    event = EvolutionEvent(
        saved["kind"],
        DefinitionRef(SCOPE, *saved["previous"]),
        DefinitionRef(SCOPE, *saved["current"]),
        tuple(OccurrenceRef(SCOPE, s, r, a, b, "en", c) for s, r, a, b, c in saved["grounds"]),
    )
    revision_before = engine.revision(HOST, SCOPE)
    redelivered = lexicon.request_reconsideration(event)  # duplicate delivery after restart
    duplicate_wrote_nothing = engine.revision(HOST, SCOPE) == revision_before

    # Explicit recovery: release claims this worker held when it last stopped.
    for ref in engine.page_latest(WORKER, SCOPE, "work", status="claimed")["refs"]:
        with engine.edit(WORKER, engine.revision(WORKER, SCOPE)) as change:
            change.release(ref, "worker restarted")

    runner = StructuralNoChange()
    claimed: dict[str, Ref] = {}

    def read_current(job: PendingWork):
        try:
            latest = engine.latest(WORKER, SCOPE, "work", job.key)
            with engine.edit(WORKER, engine.revision(WORKER, SCOPE)) as change:
                claimed[job.key] = change.claim(latest)
            record = engine.read(WORKER, claimed[job.key])
            return {"work": record["payload"], "trigger": record["trigger"]}
        except (Unavailable, Conflict):
            return None

    def publish_current(job: PendingWork, outcome: dict) -> bool:
        ref = claimed[job.key]
        trigger = Ref(*engine.read(WORKER, ref)["trigger"])
        try:
            with engine.edit(WORKER, engine.revision(WORKER, SCOPE)) as change:
                change.complete(ref, outcome, expect_current=(trigger,))
            return True
        except (Conflict, Unavailable):
            return False

    outcomes = []
    for _ in range(2):  # a second pass must find nothing
        for ref in engine.page_latest(WORKER, SCOPE, "work", status="pending")["refs"]:
            job = PendingWork(ref.key, SCOPE, saved["current"][1], "reconsideration")
            outcomes.append(run_once(job, foreground_active=lambda: False, read_current=read_current,
                                     runner=runner, publish_current=publish_current))
    done = engine.read(WORKER, engine.latest(WORKER, SCOPE, "work", redelivered.key))
    previous = lexicon.sense(event.previous)
    current = lexicon.sense(event.current)
    return {
        "redelivered_same_item": redelivered.key == saved_work_key(event),
        "duplicate_wrote_nothing": duplicate_wrote_nothing,
        "run_once_outcomes": outcomes,
        "reconsiderations_run": runner.calls,
        "work_status": done["status"],
        "work_result": done["result"],
        "previous_sense_still_readable": previous,
        "current_sense": current,
        "resolution_now": [r.state for r in (lexicon.resolve(o) for o in event.grounds[:1])],
    }


def saved_work_key(event):
    from mahalath.tirzah_intake import work_key

    return work_key(event)


def main(argv):
    if len(argv) >= 2 and argv[0] in {"phase1", "phase2"}:
        _setup()
        result = (phase1 if argv[0] == "phase1" else phase2)(Path(argv[1]))
        print(json.dumps(result))
        return
    with tempfile.TemporaryDirectory(prefix="mahalath-m1-") as directory:
        report = {"pins": {"tirzah": TIRZAH_PIN, "abigail": ABIGAIL_PIN}}
        for phase in ("phase1", "phase2"):
            done = subprocess.run([sys.executable, str(HERE), phase, directory], capture_output=True, text=True)
            if done.returncode:
                raise SystemExit(done.stderr)
            report[phase] = json.loads(done.stdout)
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main(sys.argv[1:])
