# Mahalath product IOMR: modelling review

Proposed model only. The runtime is unchanged. PR #27 is unmerged. The model is not approved. No storage engine is chosen.

## Tooling

SCL `43c0ba19fd7f52d96137dbcb00998533ba10b0fd`, experimental `iomr-evolved` 2.1.0. Issue #28 names `536abdd` or a subsequently reviewed compatible pin. `43c0ba1` is that later merged main. The 2.1.0 metamodel bytes are unchanged from `536abdd`. The service ran from an extract of that pin. The project was created with `bootstrap_project`.

Model id `mahalath`, path `knowledge`. Among the `imk.json` files checked (`abigail`, `deborah`, `ellensuly`, `mahalath`, `tirzah-semantic-engine`) the id is unique. This repository's `main` had no `imk.json`.

## Bootstrap

- `imk.json`: `iomr-evolved` 2.1.0, model path `knowledge`, `model_id` `mahalath`.
- `knowledge/metamodel.json`: the shipped 2.1.0 metamodel.
- `knowledge/nodes/records.json` and `knowledge/relationships/links.json`: empty arrays. They are still empty after the proposal.
- `meta/open-questions.md`: the register header only. The four questions are in the proposal and compile on commit.

Base model revision `b0575c839cabaeec8d675b3c9060f628a9bef3816cb6f83d987985a2c61cca66`. `validate_model` on this pin is valid.

## Reconciliation with PR #27

PR #27 remains open and unmerged at `2acf502` on `iomr/consumer-root`. Its scaffold is `iomr-evolved` 2.0.0 at `meta/iomr-model`, with no `model_id`. `proposal-d2fd128f23af65877293841d` holds 41 `capture_source` operations and stays on that branch, still proposed. This branch does not copy those captures and does not merge that PR.

Current README, terminology, implementation and tests are evidence of behaviour. They are not copied in as requirements.

## Proposal

| | |
|---|---|
| Proposal | `proposal-e3d250eb0f4b1b4aac457133` |
| State | `proposed`; approval absent |
| Origin | `ai-inferred`; author claim `Grok` |
| Proposal revision | `69f4fe5ad55c41219352bdc45a4ecf3a1295b5f79dbcf203a83e2fbca59561c3` |
| Base model revision | `b0575c839cabaeec8d675b3c9060f628a9bef3816cb6f83d987985a2c61cca66` |
| Validation | `valid`, 0 findings, `candidate_valid` true |
| Changes | 72: 24 records, 43 relationships, 1 source, 4 questions |
| Destructive changes | none |

The one `stated` record is `decision-meaning-boundary`. Its text is the Meaning boundary section, which restates the constraints in issue #28: Mahalath differentiates meanings and keeps a governed lexicon; cognitive significance, pertinence and application stay outside; no persistence engine is required; languages are peers; a cross-language relationship is an explicit mapping assertion; disputed and revised meanings stay visible; uncertainty stays explicit.

The root intent `intent-differentiated-meanings` is `inferred`. Its sentence completes the purpose clause in issue #28. It is not a separate confirmation.

Ten requirements are `derived` restatements of that boundary or of the design-basis sections that quote it. The three refinements, three outcomes, three interactions, the lexicographer, the system, and `requirement-frames-stay-distinct` are `inferred`. Each inferred record carries its own inference. `requirement-frames-stay-distinct` keeps frames distinct and leaves open whether a frame is a new identity.

`commit_change` on an `ai-inferred` proposal rewrites stored basis to `derived`, records `original_basis` `inferred`, and turns `proposed` record status into `planned`. The change list is what this review shows. That rewrite is not a human statement, and this review does not approve or commit.

## Traceability

`get_intent_coverage` with this proposal id. Every leaf is covered. No untraced outcome. No cycle. `product_ready` is false because the chain records are uncommitted and four questions are open. That is the expected state of an unapproved proposal.

| Intent | Coverage | Open questions | Uncommitted chain records | product_ready |
|---|---|---|---|---|
| intent-differentiated-meanings | descendant | 4 | 21 | false |
| intent-frames-and-hierarchy | direct | 4 | 8 | false |
| intent-language-peers | direct | 2 | 8 | false |
| intent-stable-meaning-identity | direct | 2 | 8 | false |

## Open questions

All four stay open.

- OQ-001 blocks `requirement-frames-stay-distinct`. Whether a framed meaning is a new stable identity or a definition context on one identity is unanswered. `docs/terminology.md` describes a definition context of kind `frame`. The README also describes several co-equal meanings. Risk level High.
- OQ-002 blocks `requirement-ambiguity-stays-visible`. Which visible uncertainty must stay unresolved is unanswered. The terminology threshold of 8.0 is implementation evidence, and this model does not adopt it.
- OQ-003 blocks `requirement-no-required-persistence-engine`. Whether any persistence product, including Tirzah, is a later store is unanswered. `tirzah-semantic-engine` is not a record here, and there is no dependency.
- OQ-004 blocks `requirement-mahalath-does-not-judge-significance`. Which committed Abigail intent this lexicon may inform is unanswered. The nine ids in unapproved `proposal-028ef4af4248ea7e0ab80439` are named in the question context. None is a record here, and there is no federation link.

## Reuse

| Class | What |
|---|---|
| Retain | Opaque permanent labels (`docs/terminology.md`). Definition versions, with older text kept. One lexicon per language (`src/mahalath/db/models.py`, ADR-028). Cross-language mapping kinds, including `partial_overlap`, recorded as an assertion and described as not a translation. Unresolved and rejected mappings kept distinct from accepted ones. |
| Adapt | The confidence threshold 8.0, the debate-agent pair, optional frontier review, and the current local store. They are implementation evidence. They are not product rules. |
| Create | This product IOMR. The rule that current code is evidence. The significance boundary. The synthetic fixture below. |
| Unknown | Whether a frame is a new identity or a definition context. Whether any persistence product is a later store. Which committed Abigail intents the lexicon may inform. |
| Retire | Nothing. |

## Fixture

Specified, and not run. A synthetic English lexicon, with no organisational corpus. The word "field" has two framed meanings, cultivated ground and a region of influence, under two stable labels. A revised definition of the first meaning leaves the earlier text readable. A third candidate stays disputed. A peer-language entry is a separate label. A mapping between them is an explicit partial overlap, and neither definition is rewritten in the other language. Negative controls: collapsing the two frames because they share a word, treating the mapping as a translation, and raising confidence because an external passage exists. No call to Abigail or Tirzah. No store is prescribed.

## Contribution intents

No contribution intent id was created. No reciprocal federation link was added.
