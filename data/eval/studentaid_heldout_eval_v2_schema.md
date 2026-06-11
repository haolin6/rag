# studentaid_heldout_eval_v2

- count: `48`
- type: `answer_eval`

## Fields
- `id`: stable sample id
- `domain`: current domain, fixed to `studentaid`
- `split`: eval split name
- `category`: evaluation bucket
- `difficulty`: rough difficulty tag
- `source_doc_ids`: source trace ids
- `knowledge_snippets`: snippets shown to the model/judge
- `dialog_history`: prior turns
- `query`: current user question
- `reference_answer`: target grounded answer
- `expected_behavior`: behavior checklist
- `notes`: annotation note

## Bucket Counts
- `clarification`: `12`
- `direct_grounded`: `12`
- `insufficient_info`: `12`
- `multi_snippet_completion`: `12`

Training guardrail: this split is eval-only and must not flow back into training data.
