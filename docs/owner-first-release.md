# Owner direction: first usable research release

This note records owner direction from the mandate "Integrated Knowledge Environment —
First Usable Research Release", 2026-12-18. Section numbers follow the mandate. It does
not approve an IOMR proposal. It builds on the interactive exploration increment
(`owner-interactive-exploration.md`).

## intent

Deliver a dependable, practically usable integrated biblical research environment for the owner and for AI agents.
The emphasis is usability, semantic integrity, breadth of accessible linguistic knowledge and reproducible distribution.
Do not pursue additional architectural complexity for its own sake.

## 1 IOMR governance

Review the current federated IOMR proposals before implementation.
Synthesize the direction into the product models, distinguishing required outcomes, implementation decisions, demonstrated capabilities, outstanding deficiencies and unresolved architectural questions.
Maintain product ownership boundaries. Validate the collective model with open proposals applied. Do not infer formal owner approval.

## 2 semantic integrity audit

Investigate and resolve eight findings from independent source review: the graphical word view's choice of revision; navigation caches without invalidation after research writes; semantic phrase variants without explicit standing, direction, relationship type and provenance per substitution; unqualified Mahalath labels; deduplication by destination concealing paths and relationships; whole inventories retrieved before traversal limits; exact matches from a limited subset of normalised matches; the long-expression surface search without a lexical anchor.
Reproduce each before changing the implementation; where a finding is not a defect, record why. Establish regression tests across the relevant interfaces.

## 3 biblical dictionary breadth

The living dictionary must be useful for ordinary exploration across the Bible, not only for researched words.
Investigate suitable licensed Hebrew, Aramaic and Greek lexical datasets.
Distinguish a supplied reference definition or gloss, a sourced lexical analysis, an independently developed Mahalath articulation, the contextual applicability of a meaning to an occurrence, and contested or unresolved understandings.
Do not present an imported gloss as an independently researched meaning. Preserve homonymy, polysemy, source provenance and competing lexical analyses.
Provide useful reference information for words not yet researched.

## 4 English Mahalath instance

Extend the independent English dictionary beyond the bounded WordNet example, with an efficient indexed lookup and a scalable import.
Investigate inflected forms, parts of speech, multiple senses, compound words, multi-word expressions, and historical and contemporary usage.
Retain source attribution and stable source identities. Show that English lexical knowledge can inform translation research without becoming authoritative over the original text. Expose it in the graphical application.

## 5 contextual applicability

Resolve the boundary between Mahalath's reusable applicability capability and Ed's biblical occurrence assignments.
Distinguish a lexical identity, a meaning, a revision of that meaning, evidence supporting its applicability, an assignment to an occurrence or expression, and the historical standing of an assignment.
Applicability can be investigated, contested and revised without destroying prior findings. Do not conflate semantic similarity with semantic equivalence.

## 6 graphical research experience

Develop the explorer into a coherent everyday Bible research application: side-by-side English and original text; comparison between English editions; selection of words and phrases of up to five words; contextual meanings with reference definitions; navigable occurrences, root families and related expressions; explicitly distinguished relationship types; English dictionary consultation; semantic revision history; passage and research bookmarks; persistent workspace notes; keyboard accessibility and readable Hebrew and Greek typography.
Results lead directly to their source passages. Disclose detail progressively. The interface consumes the same capabilities as the CLI and MCP.

## 7 integrated Noa distribution

Implement a candidate Windows distribution profile through Noa, keeping composition apart from product function.
At minimum: graphical explorer, command-line executable, MCP access, shared corpus and lexical configuration, required supporting capabilities, optional examiner configuration, a reproducible corpus initialisation and verification process, explicit dependency and dataset version manifests, health checks and actionable diagnostics.
The owner launches the application without configuring paths or entering terminal commands.
Separate application files, replaceable datasets, derived indexes, semantic knowledge, configuration and user research.
Do not delete unrelated software, models or user files for disk space without explicit permission. MongoDB is not a requirement of the standalone Windows profile.

## 8 research integrity through upgrades

Extend case V to the full corpus on Windows with packaged versions. An upgrade preserves research exercises and journals, semantic identities and revisions, contextual assignments, dependencies, dictionary contents, user workspaces and notes, and configuration.
Exercise backup, recovery, interruption and incompatible-version handling. Test any migration explicitly.

## 9 real-world validation

Complete an exploratory scenario in the installed graphical application: Genesis 1:1 (creation, root families, differentiated lexical identities); Leviticus 25 and Ruth 4 (contextual meanings of גאל); Genesis 1:1 (a related five-word expression); John 1:1 (Greek lexical and grammatical exploration); Job 38:19–20 (related expressions and cross-references); a word with no researched meaning (reference-lexicon fallback); an English word with materially different senses; an AI research exercise resumed by another session in the same installation; a dictionary edit retrieved immediately by GUI, CLI and MCP; restart and upgrade with research preserved.
Measure cold and warm performance on the native Windows host. Report what automated tests establish apart from what needs human evaluation or approval.

## 10 delivery

Update the completion and maturity registers, removing statements contradicted by later evidence. Reconcile product pins with the exact versions delivering the validated capabilities.
Run regression suites and integration tests. Commit and push coherent increments to the existing review branches.
Produce a concise owner-facing report: installation and launch, exact artifact locations, principal capabilities, known limitations, outstanding decisions, recommended first research exercises.
The outcome is the first integrated research application the owner can install, use and evaluate, without claiming the wider programme complete.
