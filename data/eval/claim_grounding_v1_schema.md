# claim_grounding_v1 schema

First-version curated claim-level grounding audit cases.

Required fields:

- `id`: Stable case id.
- `eval_type`: `claim_level_grounding`.
- `domain`: One of `medicare`, `irs`, `ssa`, `studentaid`.
- `query`: User query used as context for the draft.
- `retrieved_context`: Ordered evidence list. Inline citation marker `[n]` maps to `retrieved_context[n-1]`.
- `draft_answer`: Answer text to audit. The first version expects inline numeric markers like `[1]`.
- `expected_claims`: Expected per-claim verdicts. The first dev smoke mostly uses one policy claim per case, but the runner writes one detail row per expected claim.
- `source_basis`: Source chunk id or boundary note.
- `label_method`: Label provenance.
- `split`: `dev`.
- `case_category`: Failure/success category.

Supported `expected_support_status` values:

- `supported`
- `partially_supported`
- `unsupported`
- `contradicted`
- `not_verifiable`
- `not_a_policy_claim`

This data is a dev smoke set, not an independent expert review set.
