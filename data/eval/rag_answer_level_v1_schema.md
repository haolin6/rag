# rag_answer_level_v1 schema

Purpose: deterministic answer-level eval for final RAG output. It measures citation presence, citation support, groundedness, intent coverage, refusal correctness, unsupported claims, and completeness. It does not use an LLM judge as ground truth.

Required fields:

- `id`
- `eval_type`: `answer_level_eval`
- `domain`
- `query`
- `dialog_history`
- `expected_should_answer`
- `expected_should_refuse`
- `expected_domain`
- `expected_source_substrings`
- `required_citation_count`
- `required_answer_keywords_any`
- `required_answer_keywords_all`
- `forbidden_answer_keywords`
- `expected_answer_intent`
- provenance fields: `source_basis`, `label_method`, `created_by`, `generation_method`, `created_at`, `split`, `difficulty`, `case_category`, `notes`
