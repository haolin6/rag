# query_rewrite_v1 schema

Purpose: node-level eval for the deterministic query rewrite backend. It checks intent preservation, expected domain terms, forbidden terms, and retrieval rank before/after rewrite.

Required fields:

- `id`
- `eval_type`: `query_rewrite_eval`
- `domain`
- `query`
- `dialog_history`
- `expected_rewrite_contains_any`
- `expected_rewrite_contains_all`
- `forbidden_rewrite_terms`
- `expected_preserve_intent`
- `expected_retrieval_hit_not_worse`
- natural retrieval expectation fields used for rank comparison
- provenance fields: `source_basis`, `label_method`, `created_by`, `generation_method`, `created_at`, `split`, `difficulty`, `case_category`, `notes`
