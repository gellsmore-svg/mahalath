# Owner direction: exact semantic revision

This note records owner direction from 2026-12-16. It does not approve an IOMR proposal.

## exact revision

The owner required these distinctions and this behaviour.

A reference to a semantic definition must resolve to the exact intended semantic revision. It must not silently resolve to the latest articulation of that meaning.

Mahalath owns the identities and revisions of its semantic definitions. A consumer must not independently invent an alternative authoritative semantic revision mechanism.

Multiple articulations of a meaning must not automatically become multiple independent semantic senses. Semantic evolution is not polysemy.

Physical persistence location must not determine semantic identity. A semantic reference must resolve when Mahalath uses its standalone JSON persistence, a dedicated Tirzah database, or a shared Tirzah database with separate logical instances. The identity must not embed a machine-specific filesystem path.

Missing or unavailable information must produce an explicit result rather than silently substituting another definition revision.
