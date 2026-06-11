# Agent Dialogue Short Query v1 Schema

This JSONL set uses the existing `eval-agent` runner schema. It focuses on natural short Chinese user questions that do not explicitly name the product domain in English.

Required fields:

- `id`
- `query`
- `dialog_history`
- `expected_domain`
- `expected_need_clarification`
- `expected_source_substrings`
- `expected_final_task_success`

Purpose:

- Catch router over-abstention on natural policy wording.
- Catch retrieval failures caused by query wording mismatch.
- Preserve fallback behavior for truly ambiguous short questions.
