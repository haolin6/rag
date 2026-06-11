# Multi-Agent Review Eval v1 Schema

Each JSONL row is a deterministic review-loop test case.

Required fields:

- `id`: stable case id.
- `query`: user query sent to the routed-agent runtime.
- `dialog_history`: list of prior dialogue strings.
- `expected_unsupported_claim_detected`: whether the review loop should flag the draft as unsupported.
- `expected_needs_clarification`: whether the final review verdict should ask for clarification, fallback, or evidence repair.
- `expected_override_applied`: whether the coordinator should replace the draft answer.
- `expected_final_answer_supported`: whether the final answer after review stays within evidence boundaries.

Optional perturbation fields for negative tests:

- `drop_citations`: removes draft citations before review, simulating an ungrounded draft.
- `draft_answer_override`: replaces the draft answer before review, simulating a bad generator.
- `draft_needs_clarification_override`: forces the draft clarification flag before review.

The dataset tests the review loop, not base-domain answer quality. Cases may inject bad drafts so the reviewer can demonstrate override behavior.
