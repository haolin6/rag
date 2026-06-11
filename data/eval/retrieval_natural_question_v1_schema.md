# retrieval_natural_question_v1 schema

Purpose: source-checked natural user question retrieval eval. It measures whether retrieval returns answerable evidence for real-looking user questions. It is not an answer-quality eval and is not a production traffic sample.

Required fields:

- `id`
- `eval_type`: `retrieval_natural_question_eval`
- `domain`
- `query`
- `dialog_history`
- `expected_should_retrieve`
- `expected_answer_intent`
- `acceptable_doc_title_contains_any`
- `acceptable_section_contains_any`
- `required_answer_keywords_any`
- `required_answer_keywords_all`
- `top_k`
- `source_basis`
- `label_method`
- `created_by`
- `generation_method`
- `created_at`
- `split`
- `difficulty`
- `case_category`
- `notes`

Formal v1 cases must use `generation_method=assistant_source_grounded` or `assistant_boundary_source_grounded` and must have non-empty `source_basis`.
