# Mahalath M1 slice — evidence

9 December 2026. Mahalath's bounded slice of collective milestone M1, from the
first CURRENT NEXT TRANCHE in [BUILD-NEXT.md](../../../BUILD-NEXT.md).

## What was built

`src/mahalath/tirzah_intake.py` holds Mahalath's semantic intake and evolution
on real Tirzah. Mahalath keeps no queue, store or scheduler of its own.

- **Input and occurrences.** A whole authorised input is stored as one
  Tirzah source revision, with the speaker attested by the host.
  Occurrences are exact, word-bounded spans of that revision
  (`OccurrenceRef`).
- **Resolution.** An occurrence resolves as `existing` when one meaning of
  that label is in scope, `ambiguous` when several are, and `deferred`
  when none is. Homonyms in another scope never cause ambiguity here.
- **Admission.** A new meaning is admitted only with exact occurrence
  grounds, which Tirzah reads back and which must quote the label. Model
  output alone admits nothing.
- **Evolution.** *Maturation* is a new revision of the same meaning
  identity. A *shift* is a new identity linked to the previous one by a
  grounded `shifted_from` assertion. Every earlier revision stays readable.
- **Reconsideration.** `request_reconsideration` records a Tirzah work
  item whose key derives from the event's acknowledgement key. Delivering
  the same event again writes nothing.

## Real three-way continuity example

`design-work/product-iomr/m1/continuity_example.py` uses real suppliers at
exact pins. The example refuses any other revision.

| Supplier | Pin | Used for |
| --- | --- | --- |
| Tirzah | `0dddf755e022c4eed8d19cd2244ab8deef0d6e58` | Storage, attested speaker, durable work records |
| Abigail | `533743b11ff1db7b35f9e0848570941a2171da4b` | `quiet_worker.PendingWork` and `run_once` |

```sh
MAHALATH_TIRZAH_ROOT=<tirzah@pin> MAHALATH_ABIGAIL_ROOT=<abigail@pin> \
  python design-work/product-iomr/m1/continuity_example.py
MAHALATH_TIRZAH_ROOT=... MAHALATH_ABIGAIL_ROOT=... python -m pytest -q tests/test_tirzah_intake.py
```

Phase 1 and phase 2 run as separate processes on one offline JSON store.

- **Phase 1.** "verified" resolves as `deferred`, then is admitted from
  the participant's turn. In the auditor's turn it resolves as
  `existing`. The host records a **shift**, with grounds in both
  occurrences in that turn, and one work item is created. The process
  then exits without running the work.
- **Phase 2 (after the restart).** The same event is re-delivered and
  returns the same work item, with the store revision unchanged. Claims
  left over from the previous process are released explicitly. Abigail's
  `run_once` claims the item, runs the runner once, and publishes through
  `complete(expect_current=(trigger,))`. A second pass finds nothing.
  Result: `run_once_outcomes: ["published"]`, `reconsiderations_run: 1`,
  work `done`. Both the old sense ("the checksum matched") and the new one
  ("a successful restore on a clean machine") remain readable at their
  exact revisions.

The reconsideration runner is **structural**: it returns `no-change` and
makes no model judgement. The example proves the lifecycle (exactly one
logical reconsideration across a restart), not cognition about the change.

Controls in `tests/test_tirzah_intake.py` (7 pass) cover:

- grounds that are missing, don't quote the label, belong to another
  scope, are absent, or are denied (denied and absent both raise
  `Unavailable`);
- scoped homonyms, and deferral of a novel term;
- maturation keeping its identity and history;
- no-change resolution creating no work, and duplicate delivery writing
  nothing;
- foreground priority and an unavailable model both deferring, with the
  work recovered by explicit release;
- a trigger superseded mid-run, which is not published;
- a worker without authority, which gets `unavailable`.

## Independent holdout with a frontier model

The holdout has seven new synthetic passages, each with an active task and
no highlighted expressions. They cover a rare consequential term, a
familiar-word false-positive trap, a familiar word given a contract-specific
sense, a context-driven shift, no-change repetition, unresolved ambiguity,
and an incident that should not be read as a redefinition.

- **Committed first.** The key, scorer and exact request were committed
  in `b87ac74` (2026-12-09T07:50:21Z), before any model run.
- **Model and route.** Claude Opus 5.5, as a fresh Claude Code subagent
  given only the exact request text, with no repository, key or tools.
  This keeps the response independent of the author who wrote the key.
  The author is the same model family in another session, which is a
  limitation. No separate API credentials or spend were used.
- **Files.** [request](holdout-request.txt) ·
  [raw output](holdout-output-raw.json) · [score](holdout-score.json) ·
  [scorer and key](holdout.py)

Results against the pre-committed key:

| Policy | Matched | Missed | False positives |
| --- | --- | --- | --- |
| score ≥ 1 | H3, H4, H6 | H1 | H1 "locked" |
| score ≥ 2 | H3, H4, H6 | H1 | none |
| score ≥ 1 or consequence = 2 | H3, H4, H6 | H1 | H1 "locked" |
| score ≥ 1 and (task ≥ 1 or consequence = 2) | H3, H4, H6 | H1 | H1 "locked" |

- **Negatives were handled correctly.** H2 (facilities chatter) produced
  no rows. H5 (repeated rating) and H7 (breach then re-establishment)
  came back `unchanged` at score 0.
- **H1, the rare consequential term, is a recorded miss.** The model
  flagged the passage as consequential (consequence 2, task relevance 2,
  score 1). It quoted the state word "locked" rather than the device
  "earthing-switch interlock" that the key expects. Arguably this is the
  same concern seen from a different angle. The key was not changed after
  the run, so it is scored as a miss plus a false positive. The case also
  shows that a key can be too narrow about which expression to quote.
- **Threshold comparison.** With score ≥ 2, the H1 row is not selected at
  all. The other three policies keep it. This agrees with the
  whole-input trial of 8 December: a universal cutoff of 2 drops rare
  consequential material. One run of seven items does not choose a
  policy, and **the threshold decision stays open**.

## Interface findings and gaps

- **Tirzah keys are global across a store.** A second scope could not
  reuse the contract key `mahalath-meanings`. Mahalath now prefixes every
  key with its scope. Whether Tirzah should make keys scope-local is a
  question for Tirzah, raised in the coordination note.
- **After a shift the label is ambiguous.** The old and new meanings both
  remain current, so "verified" now resolves as `ambiguous`. This follows
  the rule against silently overwriting interpretations. Whether a shift
  should mark the earlier meaning superseded within its scope is an open
  question (OQ-005 in the proposal).
- **Abigail.** `run_once` was used exactly as published at `533743b`. The
  host callbacks for claiming, publishing and releasing are written in
  the example and are not provided by Abigail. That host role is not yet
  packaged by any supplier.
- **Not done.** Live reconsideration by a model (as opposed to the
  structural runner), packaging of the cross-repo fixture beyond these
  pins, and Windows runs.

## IOMR amendment through SCL

`update_proposal` through SCL main `a84347d`, which contains the reviewed
`13f11014`. The canonical model files were not edited.

| Item | Value |
| --- | --- |
| Base model revision | `b0575c839cabaeec8d675b3c9060f628a9bef3816cb6f83d987985a2c61cca66` (unchanged) |
| Proposal | `proposal-e3d250eb0f4b1b4aac457133` |
| Revision | `882569109e07…` → `361992ee493717f59b919f894706add43ace9d96ba6150858e47f7f82267428f` |
| Preview | Valid with 0 findings, nothing destructive. Candidate `77335366cc966d0ff5ee5f29bea2bc677437ac712d05097dfbea9af285743689`; digest `6e7609c143b16d2d8ac83a68523e609cdfd43a4558aa51eed13fe2449d8b8665` |
| State | `proposed`, `approval_verified: false`. Nothing was approved. |

The amendment kept all 83 earlier changes and added 11:

- **Two sources:** the M1 tranche at `4186544`, and this evidence file at
  `1b5293f`.
- **Two stated requirements:** grounded definition admission, and
  reconsideration once per evolution. Each `specifies` the record-meaning
  model and is constrained by the meaning-boundary decision.
- **Three open questions:** OQ-005 (shift supersession), OQ-006 (candidate
  policy) and OQ-007 (scope-local Tirzah keys).
