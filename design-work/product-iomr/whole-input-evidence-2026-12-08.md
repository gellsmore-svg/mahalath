# Whole-input extraction and semantic intake

The synthetic passages contain no highlighted expressions or case labels. Codex
CLI 0.174.0 ran gpt-6.2-sol with medium reasoning, ChatGPT authentication and
a fresh read-only session. The independent evaluator keys the raw passages
before inference, checks verbatim grounding and applies two cutoffs offline.

At cutoff 1 the run captured all five targets and produced zero additional
capture decisions. At cutoff 2 it captured three. The rare trapped-key
interlock and the uncertain application of “air-gapped” each scored 1. The
field and backup examples identified a changed sense or criterion, and
repeated seal descriptions stayed unchanged at score 0. This small synthetic
set establishes the caution against making 2 a universal requirement.

[Exact input](experiments/whole-input-frontier.txt)
[Raw output](experiments/whole-output-frontier.json)

```sh
python design-work/product-iomr/experiments/whole_input.py \
  design-work/product-iomr/experiments/whole-output-frontier.json
python -m pytest -q tests/test_semantic_intake.py tests/test_field_meaning_identity.py
```

The optional Python boundary exposes exact occurrence and definition refs,
validated existing/ambiguous/deferred results, and exact maturation/shift
events with stable acknowledgement keys. The trusted host remains
responsible for authorisation and durable acknowledgement. The fixture
exercised missing grounds, mixed scopes, replay and no-change rejection.
Durable queue ownership and collective integration remain open.

Reviewed SCL c4f42a1909c02e7bdbb6edea99e538cc4d14abb3 revalidated proposal
`882569109e0787905d09e1ea94f19d211c0f911ef6285d566456d669d6649dcb` with zero
findings. The proposal awaits owner approval.
