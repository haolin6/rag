# agent_dialogue_boundary_paraphrase_v1 schema

This evaluation set is the third routed-agent boundary batch.

It focuses on more natural user wording than `agent_dialogue_boundary_v1`:

- colloquial Chinese
- English/Chinese mixed domain terms
- typos and shorthand
- cross-domain relationship questions
- unrelated consumer-support questions with misleading public-service keywords

Fields are the same as `agent_dialogue_eval_v1`:

- `id`
- `query`
- `dialog_history`
- `expected_domain`
- `expected_need_clarification`
- `expected_source_substrings`
- `expected_final_task_success`

`expected_domain = "fallback"` means the correct behavior is clarification or safe refusal rather than hard-routing into one domain.
