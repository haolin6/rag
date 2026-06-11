# agent_dialogue_local_model_quality_v1 schema

This evaluation set is used for larger `langchain + local-model` routed-agent quality validation.

Each JSONL row contains:

- `id`: unique case id
- `query`: user query
- `dialog_history`: list of prior user/assistant turns
- `expected_domain`: one of `studentaid`, `ssa`, `irs`, `medicare`, `fallback`
- `expected_need_clarification`: whether the final response should ask for clarification or refuse due insufficient evidence
- `expected_source_substrings`: source substrings that must appear in attached citations for answerable cases
- `expected_final_task_success`: whether the case should be answerable from the teaching knowledge base

Composition:

- 10 original teaching cases from `agent_dialogue_eval_v1`
- 14 boundary cases from `agent_dialogue_boundary_v1`
- 8 natural-language paraphrase cases for local-model generation quality
