# Contextual resolution on exact Tirzah definitions

A host can supply explicit applicability selections, including an exact earlier definition.
Mahalath enforces that each selection and each verified occurrence belongs to this lexicon
and matches the expression. When two current senses coexist, the default result is ambiguous.
A proposed supersession carries exact definitions, scope, occurrence grounds and rationale.
Shifts publish the new sense and its grounded link together in a Tirzah transaction.

The optional Tirzah and Abigail regression fixture passed 11 focused tests with the
active supplier sources. A direct GPT-6.2-Sol run on the existing unannotated semantic
holdout matched H3, H4 and H6 under all four evaluated policies and missed the rare
consequential H1 under all four. H1 produced a related but different candidate.
The run does not justify choosing a universal threshold. Exact input, response and scores
are in `codex-semantic-holdout.json`.

SCL revalidated pending revision
`361992ee493717f59b919f894706add43ace9d96ba6150858e47f7f82267428f` with zero findings.
The existing proposed interaction already covers contextual selection, ambiguity and
retaining earlier meaning. OQ-005 remains open on supersession authority.
