# Mahalath independent build evidence

## Model revision for review

- SCL `89a44c2cde2594f5a8036c372a5b6222c925fea1` with `iomr-evolved` 2.1.0.
- Proposal `proposal-e3d250eb0f4b1b4aac457133`.
- Canonical base `b0575c839cabaeec8d675b3c9060f628a9bef3816cb6f83d987985a2c61cca66`.
- Previous proposal revision `69f4fe5ad55c41219352bdc45a4ecf3a1295b5f79dbcf203a83e2fbca59561c3`.
- Amended proposal revision `4e65d4c359bdf0ca110894c59cc0fb9a1fe1df0d832c12f9c05144e70af09213`.
- SCL `validate_proposal` returned `valid` with zero findings. `validate_model` returned `valid` for the canonical base.

OQ-001 is resolved. OQ-002 is resolved. OQ-003 is resolved. OQ-004 is open. Coverage reports zero local open-question blockers. The collective integration question names the proposed contribution without tying local readiness to future federation. SCL traces all four intent rows in the candidate. The candidate still awaits approval and integration, so the coverage report shows all four rows as pending.

- `intent-differentiated-meanings` via its three refinements
- `intent-frames-and-hierarchy` → `outcome-distinct-frames`
- `intent-language-peers` → `outcome-explicit-cross-language-mapping`
- `intent-stable-meaning-identity` → `outcome-addressable-meaning`

The owner's statements are anchored in [the owner direction](owner-direction-2026-12-07.md). The proposal records directly supported requirements with submitted basis `stated`. Experimental implementation choices below are engineering conclusions. In an SCL preview of this `ai-inferred` proposal, provenance retains the submitted `claimed_basis` and normalises `original_basis` to `inferred`, effective basis to `derived`, and proposed record status to `planned`. The proposal remains pending. Canonical records still contain zero model records.

## Observations

The offline fixture uses the existing Mahalath lexicon, definition context, mapping and undecided-queue data models. Cultivated ground and a region of measurable influence receive separate opaque labels for “field”. Two uses of the cultivated-ground sense share one label. A correction and its previous definition round-trip together with provenance. A third candidate stays in the undecided shape with an explicit conflict and absent confidence. A French peer entry retains its independent definition and an explicit partial-overlap assertion.

The synthetic consumer uses both meaning IDs for a conceptual contribution, resolves their definitions when it needs grounds, and changes the contextual use while reusing those IDs. It supplies its own purpose and use. The test introduces no lexical inference, numerical value judgement or storage dependency. Its JSON round-trip exercises the data model. The full existing suite separately exercises Mahalath's current database paths.

Tirzah's experimental v1 consumer contract at `babfe782310999b296ee456c62e8b6709cbd90de` provides stable typed entities, immutable source references, exact assertion revisions, grounded relations and scoped historical mappings. An optional adapter could map each Mahalath label to a typed entity, encode definitions as immutable text sources with meaning assertions, encode peer-language partial overlap as an explicit assertion, and reuse references in contextual views. Tirzah supplies principals, access checks, record-time attribution and chronology. [Tirzah consumer contract](https://github.com/gellsmore-svg/Tirzah/blob/babfe782310999b296ee456c62e8b6709cbd90de/design-work/semantic-engine-iomr/CONSUMER-CONTRACT.md)

The adapter would still need to define language and context relation types, preserve original operator/model provenance separately from the writing principal, and map disputed versus accepted meanings without claiming equivalence. The public API has no direct entity attributes, lexicon discovery or ranking, or Mahalath label allocator. Its bounds and explicit reference model need evaluation on realistic lexicon sizes. This was a documentation comparison. Storage and live calls remain outside the experiment.

## Verification

- Baseline `PYTHONPATH=src .venv/bin/python -m pytest -q` returned 568 passed.
- Focused `PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_field_meaning_identity.py` returned 1 passed.
- Final `PYTHONPATH=src .venv/bin/python -m pytest -q` returned 569 passed.
