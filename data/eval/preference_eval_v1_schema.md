# preference_eval_v1

- count: `40`
- type: `pairwise_eval`

## Fields
- `id`: stable sample id
- `split`: fixed eval split
- `domain`: current domain, fixed to `studentaid`
- `scenario_type`: eval bucket
- `user_query`: current user question
- `dialog_history`: optional prior turns
- `knowledge_snippets`: evidence snippets
- `response_a` / `response_b`: pairwise candidate answers
- `preferred`: gold label, `A` or `B`
- `chosen` / `rejected`: normalized pairwise fields
- `preference_dimensions`: aligned preference dimensions
- `reason`: why the preferred answer wins

## Bucket Counts
- `anti_hallucination`: `10`
- `clarification_precision`: `10`
- `customer_service_style`: `10`
- `groundedness`: `10`

## Preference Dimension Counts
- `actionability`: `3`
- `anti_hallucination`: `11`
- `clarification_precision`: `10`
- `completion`: `9`
- `customer_service_style`: `10`
- `directionality`: `1`
- `groundedness`: `10`
- `precision`: `4`
- `structure`: `1`

Training guardrail: keep this split held out from DPO training.
