# Contextual semantic intake on exact disclosed material

Mahalath main `9228f98333e4f0761eaf65276055a871d341e638` already supported optional exact same-scope resolution, explicit historical applicability and a supersession candidate. The additive adapter at `f63d4ad350fe3f0be2151f3976aaa880620e0537` uses Tirzah v1 at `4c25816c052d074773f50a1d48b92f7eb6ca540c`. It uses the advertised `exact-batch-reads` feature only for the new entry point.

## Scoped intake and evolution

The host can pass a grounded memory span to `TirzahLexicon(engine, principal, meaning_scope).resolve_span(span, source_scope=..., context_id=...)`. The result keeps exact source revision and offsets, the source digest, the context and the separate meaning scope. Candidate definition revisions are exact. The source and lexicon must be readable independently before candidate discovery. A final projection checks both scopes and all selected exact revisions in one snapshot. Explicit host applicability may keep an historical definition. Multiple candidates remain ambiguous, and an explicitly empty selection defers resolution. The lexicon never publishes from this call. The host determines relevance to reasoning and any use of the result.

The focused tests use real Tirzah JSON. They cover historical source and meaning revisions after reopen, an explicit no-applicability result, default ambiguity, scopes revoked before or during resolution, indistinguishable denied and absent reads, and work remaining empty after resolution. The unchanged same-scope evolution tests pass alongside these. They invoke the actual baseline Abigail `quiet_worker` from `8116106dccecf27f05a7c40d10b44964ed26ec1d` and exercise release, unavailable model, superseded trigger and exact revision acknowledgement. Those are deterministic host-mechanics checks, with injected reflection. The new read path does not change maturation, shift, supersession or acknowledgement. Candidate enumeration uses existing live pagination. Under concurrent updates the resulting exact candidates remain inspectable and the final projection rechecks grants, but discovery does not promise one atomic view of all current definitions across pages. More than 31 candidates cannot be projected alongside the source in one bounded batch.

## Matched frontier comparison

The independent cases, optional disclosed reasoning context and separate rubric were committed before invocation at `8ba959f`. Two fresh headless Codex CLI 0.174.0 runs using `gpt-6.2-sol`, low reasoning and the existing authorised login, processed identical unmarked cases. One also received the disclosed context as plain text. Exact authorised prompt, raw final response, CLI arguments, elapsed time and reported usage are retained in the two `*-raw.json` files. There were no tool calls. The experiment used synthetic data and no unattended schedule.

| Case | Whole input | With disclosed context |
| --- | --- | --- |
| A. Rare expression | Located the expression and asked an appropriate generic question about release | Located the expression and identified the specific unresolved requirement for a physically independent stop path |
| B. Familiar shift | Identified scan versus count and loss of the original grounds | Also linked that distinction to warehouse reconciliation |
| C. Decorative novelty | No change | No change |
| D. Unresolved referent | Ambiguous | Ambiguous |
| E. Identical repeat | Investigate, introducing an independent corroboration requirement absent from the case | No change |

Action and expression matched the precommitted rubric in four of five cases without context and five of five with it. Case-insensitive exact phrases were compared, with null required for no change. Consequential reasoning was reviewed separately against the precommitted reasons. For case A the baseline identified a plausible question, but it could not ground the independent stop path supplied only in the contextual input. No approach missed a target expression. The whole-input run produced one false positive on the no-change control. Wall time was 9.640 s without context and 8.882 s with it. The respective harness counts were 18,413 and 18,513 input tokens, both with 13,696 cached. Output was 287 and 259 tokens. Two invocations and five synthetic cases do not establish a general improvement, a numerical importance threshold or paired latency savings. The harness received supplied context directly, so this experiment does not establish automatic discovery of the right context during interactive operation.

## Open questions

OQ-004 remains open for contextual value and future CUV correspondence. OQ-005 remains open for supersession. OQ-006 remains open for when consequential change merits investigation and for cases where extra context could introduce misleading direction. A follow-up would exercise the same case without revealing the term in the contextual understanding, then vary its purpose or the available evidence. OQ-007 remains open for scope-local keys in the memory layer. Semantic significance remains a relation between a meaning and a consequential reasoning transition under a particular purpose, with the consumer owning commitment and authority.

## Pending model revision

SCL main `596e51fce87e6326f17c8e33e3dc2a5fa569e08c` updated proposal `proposal-e3d250eb0f4b1b4aac457133`. Current base `b0575c839cabaeec8d675b3c9060f628a9bef3816cb6f83d987985a2c61cca66`. Previous proposal `361992ee493717f59b919f894706add43ace9d96ba6150858e47f7f82267428f`. Revised proposal `6b8b4590b6e65d16b17238bd7dc40f940e80b9929c1c68d7982c655d8c7af8f8`. Candidate `e64332dc23582359b4f9ea34c297a2804d307e0371a29bf5bb81ad3e7046c04f`.

The proposal adds exact occurrence and unresolved applicability evidence under the existing definition-history, visible-ambiguity and exact-evolution requirements. It also keeps OQ-006 open with the comparative observation. Canonical validation, proposal validation and preview returned valid with zero findings. Candidate coverage reported zero cycles. The proposal remains open and the candidate awaits approval.

The full Mahalath suite with real Tirzah and baseline Abigail checkouts reported 583 passes, including 13 focused adapter and reconsideration tests. Set `MAHALATH_TIRZAH_ROOT` and `MAHALATH_ABIGAIL_ROOT` to the verified checkouts to run the adapter suite.
