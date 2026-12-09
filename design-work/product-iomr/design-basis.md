# Mahalath — differentiated meanings

7 December 2026. This is the design basis for the product IOMR requested in gellsmore-svg/mahalath#28. Mahalath is an independently useful lexicon. Abigail is a possible later consumer of differentiated meanings, not a required participant, and this model does not name an Abigail record or a federation link. Tirzah is not a storage dependency and is not a participant.

The candidate was prepared with SCL `43c0ba19fd7f52d96137dbcb00998533ba10b0fd`, experimental `iomr-evolved` 2.1.0. Issue #28 names `536abdd` or a subsequently reviewed compatible pin. `43c0ba1` is that later merged main. The 2.1.0 metamodel bytes are unchanged from `536abdd`. The project was created with `bootstrap_project`. Model id `mahalath`, path `knowledge`.

Main was inspected at `19476db101ae5aeb28a4637ad9a017966c48379f`. PR #27 (`iomr/consumer-root` at `2acf502`) stays unmerged. Its scaffold is `iomr-evolved` 2.0.0 at `meta/iomr-model`, with no `model_id`. `proposal-d2fd128f23af65877293841d` is a proposed capture of 41 `capture_source` operations. This branch does not copy those captures, does not overwrite that proposal, and does not merge that PR.

The current README, terminology, implementation and tests are evidence of behaviour. They are not automatically requirements. No new storage engine is chosen. No runtime change and no model approval are authorised here.

## Owner purpose

Enable independent consumers to differentiate meanings across contexts and frames, with a stable meaning identity, auditable definitions and provenance, an explicit hierarchy and explicit relationships, and room for meaningful ambiguity.

The sentence completes the purpose clause in issue #28 into an intent. It is not a separate confirmation beyond that request.

## Meaning boundary

Mahalath differentiates meanings and keeps a governed lexicon. It does not decide that a meaning is cognitively significant, pertinent, or the right one to apply. It does not require a particular persistence engine. Languages are peers. A relationship across languages is an explicit mapping assertion. It is not a translation and it is not a silent equivalence. A disputed meaning and a revised meaning both stay visible. Uncertainty stays explicit.

## Stable identity

A meaning has an opaque label that does not change when the human word changes or when a definition is revised. The human word is a handle. Older definition text remains readable when a later definition becomes the active one. Each definition carries provenance for who or what wrote it.

## Frames and hierarchy

One human word may have more than one meaning, each in a named frame. The frames stay distinct. A hierarchy, where one is recorded, is an explicit broader relation and not an inference from the spelling of a word. Ambiguity that the lexicon has not settled stays visible. It is not forced into a single accepted meaning.

## Language peers

Each lexicon belongs to one language. An entry in one language is not derived from an entry in another by ingestion. A cross-language mapping names both entries and a declared relation. Unresolved and rejected mappings stay distinct from accepted ones.

## Significance stays outside

Abigail's proposed model `proposal-028ef4af4248ea7e0ab80439` contains intent ids `intent-evolving-understanding`, `intent-differentiate-meaning`, `intent-discover-intentionality`, `intent-continuity`, `intent-preserve-dissonance`, `intent-autonomous-understanding`, `intent-scope-authority`, `intent-visible-accessible-understanding` and `intent-reciprocal-understanding`. That proposal is unapproved. None of those ids is a record in this model. Tirzah's proposed model id `tirzah-semantic-engine` is likewise not a record here. A later contribution can name either only after the target is committed.

## First fixture

A synthetic English lexicon, with no organisational corpus and no call to Abigail or Tirzah. The word "field" has two framed meanings, one for cultivated ground and one for a region of influence, under two stable labels. A revised definition of the first meaning leaves the earlier text readable. A third candidate stays disputed and is not presented as accepted. A peer-language entry is a separate label. A mapping between them is an explicit partial overlap, and the fixture does not translate either definition into the other language. Negative controls: collapsing the two frames because they share a word, treating the mapping as a translation, and raising confidence because an external passage exists.

## Open questions

These stay open.

- Is a framed meaning a new stable identity, or a definition context on one identity? The terminology describes a definition context of kind frame. The README also describes several co-equal meanings.
- Which visible uncertainty must stay unresolved rather than accepted? The implementation's confidence threshold is evidence, not yet a product rule.
- Is any persistence product, including Tirzah, a later store for this lexicon? No dependency is created here.
- Which of the proposed Abigail intent ids, once committed, may this lexicon inform?
