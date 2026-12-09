# Mahalath semantic intake and persistence evidence

## Field fixture on Tirzah JSON

The optional adapter runs against Tirzah consumer API v1 at
`babfe782310999b296ee456c62e8b6709cbd90de`. It shares the original
Mahalath fixture and compares reconstructed `OntologyEntry`,
`DefinitionVersion`, `DefinitionContext`, `Mapping` and `UndecidedItem`
values after closing and reopening the JSON store.

- Each opaque label becomes its own meaning entity. An adopted-entry
  assertion names its language entity. The disputed candidate has a
  separate typed assertion and retains its unresolved evidence.
- Definition assertions point to a definition-line entity. Exact source
  spans carry wording, original Mahalath provenance and synthetic
  corpus evidence. Tirzah requires entities or assertions as relation
  endpoints. The author's model or operator, the original decision ID
  and definition time survive independently of the writer and recording
  time. The fixture uses an importer principal distinct from both authors.
- Historical selections preserve exact definition revisions. Irrigation
  and harvest-access selections use the same cultivated-ground meaning
  while pointing at different context definitions. The English and
  French entries retain their own meanings and wording. An explicit
  partial-overlap assertion cites both exact definitions.
- In the fixture a denied direct read and an absent direct read both return
  `Unavailable` with the same message. The trusted host supplies grants
  and principals.

The existing data-model path retains these domain records directly.
Tirzah adds scoped selection history and exact referenced grounding.
The adapter stores host metadata in immutable text sources, so Tirzah
cannot query or validate its internal fields. The fixture populates
known references and uses Mahalath's labels. Lexicon discovery, latest
revision lookup, label allocation and typed original speaker attribution
still need a consumer or a generic contract extension. A production
consumer also needs a capacity strategy for the v1 limits of 32
operations per transaction, 32 roots per mapping, 128 records per
closure and a 1 MiB JSON snapshot. This fixture uses its small known
inventory and makes no capacity claim. These observations reproduce
the relevant G1–G3 gaps on Mahalath's side of the Tirzah namespace
investigation. [Tirzah #90](https://github.com/gellsmore-svg/Tirzah/issues/90)
[Tirzah namespace investigation](https://github.com/gellsmore-svg/Tirzah/blob/91d50a3/design-work/semantic-engine-iomr/MODEL-NAMESPACES-INVESTIGATION.md)

## Intake and reconsideration

The host supplies authorised occurrences. The bounded batch fixture
groups exact expressions by language and context while retaining source
revision and span for each occurrence. A replay before acknowledgement
offers the same work. Once acknowledged, it offers the next group.
This demonstrates candidate grouping and replays in memory. Durable work,
failure recovery across processes, capacity detection and scheduling
remain integration questions.

The evolution fixture presents explicit maturation and shift receipts
using stored previous and current definition references. A replay
coalesces by scope and exact references. The earlier selection remains
readable. An unchanged observation yields no receipt. Reconsideration is consumer-owned. Consumers can retain
several meaning and definition references per CUV with contextual,
disputed or partial correspondences. This experiment assigns neither
CUV significance nor authority over CUV correspondence.
[Abigail's owner direction](https://github.com/gellsmore-svg/Abigail/blob/e4ce29f979da48e23dca9150bf4acb67df77a286/design-work/initial-product-iomr/SEMANTIC-MATURATION-AND-QUIET-COGNITION.md)

## Frontier-model evaluation

The harness invoked `gpt-6.2-sol` via Codex CLI 0.174.0, using the existing
ChatGPT login, medium reasoning effort and a JSON response schema. A
fresh ephemeral session received only the synthetic passages, category
definitions and response schema. The session made no tool calls. The
case-specific answer key stayed in the evaluator. The exact
[model input](experiments/frontier-input.txt) and
[raw output](experiments/frontier-output.json) are committed.

The model matched **7 of 8 meaning classifications** and **8 of 8
candidate capture decisions**. It distinguished agricultural and
physical senses of “field”, retained the agricultural sense in a
different context, detected the repeated observation, and distinguished
receipt-based refinement from a change in the criterion for backup
verification. It also left the generic “field needs attention” passage
unresolved. On “air gap,” it chose a material shift. The rubric kept
that case unresolved because the auditor's wording alone leaves open
whether the connection violates the existing term or reflects a
broader usage. Both judgments capture the expression for investigation.
That disagreement matters before any governed adoption.

Each of the three candidate axes uses 0 for absent, 1 for plausible and
2 for clear evidence. The experimental default of 2 captured the same
five candidates and excluded the same three controls as a cutoff of 1.
The sample contained no borderline score of 1, so the live run cannot
select a cutoff. A deterministic test verifies that a score of 1 would
change routing. The passages name the expressions being compared. The
run measures differentiation and capture of those expressions, with
whole-input extraction, recurrence-based attention and generalisation
left unmeasured. A local-model draft run before the updated handoff
returned malformed classifications or case coverage and supplied no
scored evidence.

## Proposal for review

SCL `c4f42a1909c02e7bdbb6edea99e538cc4d14abb3` validated both the
canonical base and the amended proposal with zero findings. The service
created the amendment through `update_proposal`.

- Proposal `proposal-e3d250eb0f4b1b4aac457133`
- Review revision `882569109e0787905d09e1ea94f19d211c0f911ef6285d566456d669d6649dcb`
- Canonical base `b0575c839cabaeec8d675b3c9060f628a9bef3816cb6f83d987985a2c61cca66`
- All four intents have coverage. Intake and deferred consideration
  trace through `model-differentiate-frames`. Exact evolution references
  trace through `model-record-meaning`. OQ-004 remains open for collective
  integration.
- The evolution requirement has `claimed_basis=stated` in its AI-origin
  provenance, with `original_basis=inferred` and effective
  `basis=derived`. The owner direction supplies the evidence.
  `approval_verified` is false, and all three new requirements remain
  pending owner review. The canonical SCL files match the starting branch
  byte for byte.

## Verification

- The baseline suite passed 569 tests with one existing Starlette warning.
- Four focused deterministic tests passed, including the shared fixture
  and the separate optional Tirzah round-trip.
- Ruff and Git whitespace checks passed.

## Reproduce

From the Mahalath root with the pinned Tirzah checkout available:

```sh
PYTHONPATH=src:tests:/path/to/pinned/tirzah/src python -m pytest -q \
  tests/test_field_meaning_identity.py design-work/product-iomr/experiments
```

For the model experiment, run `meaning_evaluation.py input` and
`meaning_evaluation.py schema` in the experiment directory. Supply only
that input and schema to a fresh frontier session. Save its raw JSON and
score it with `meaning_evaluation.py score --response output.json`.
A higher candidate threshold requires clear evidence on at least one
axis. The evaluator compares both cutoffs against the same output.
