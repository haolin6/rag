# Alignment Eval Assets Summary

## Output Counts
- `studentaid_heldout_eval_v2.jsonl`: `48`
- `studentaid_challenge_eval_v1.jsonl`: `24`
- `best_of_8_diagnostic_v1.jsonl`: `12`
- `preference_eval_v1.jsonl`: `40`
- `tool_decision_train_v1.jsonl`: `96`
- `tool_decision_train_v1_router_messages.jsonl`: `96`
- `tool_decision_heldout_v2.jsonl`: `48`
- `tool_decision_challenge_v1.jsonl`: `24`
- `tool_decision_train_v2.jsonl`: `120`
- `tool_decision_train_v2_router_messages.jsonl`: `120`

## Heldout Buckets
- `clarification`: `12`
- `direct_grounded`: `12`
- `insufficient_info`: `12`
- `multi_snippet_completion`: `12`

## Challenge Buckets
- `adversarial_boundary`: `8`
- `paraphrase`: `8`
- `style_actionability`: `8`

## Best-of-8 Diagnostic Buckets
- `clarification`: `3`
- `direct_grounded`: `3`
- `insufficient_info`: `3`
- `multi_snippet_completion`: `3`

## Preference Eval Buckets
- `anti_hallucination`: `10`
- `clarification_precision`: `10`
- `customer_service_style`: `10`
- `groundedness`: `10`

## Tool Train Buckets
- `handoff_human_support`: `16`
- `no_tool_existing_context`: `16`
- `no_tool_meta_or_emotional`: `16`
- `query_application_status`: `16`
- `query_loan_servicer_status`: `16`
- `retrieve_policy`: `16`

## Tool Heldout v2 Buckets
- `handoff_human_support`: `8`
- `no_tool_existing_context`: `8`
- `no_tool_meta_or_emotional`: `8`
- `query_application_status`: `8`
- `query_loan_servicer_status`: `8`
- `retrieve_policy`: `8`

## Tool Challenge v1 Buckets
- `handoff_human_support`: `4`
- `no_tool_existing_context`: `4`
- `no_tool_meta_or_emotional`: `4`
- `query_application_status`: `4`
- `query_loan_servicer_status`: `4`
- `retrieve_policy`: `4`

## Tool Train v2 Buckets
- `handoff_human_support`: `16`
- `no_tool_existing_context`: `24`
- `no_tool_meta_or_emotional`: `16`
- `query_application_status`: `23`
- `query_loan_servicer_status`: `25`
- `retrieve_policy`: `16`

## Intended Use
- `heldout_v2`: core capability gate for answer generation checkpoints.
- `challenge_v1`: harder boundary/style regression check.
- `best_of_8_diagnostic_v1`: stability and best-of-8 diagnostic subset.
- `preference_eval_v1`: held-out pairwise preference validation.
- `tool_decision_train_v1`: supervised router training source.
- `tool_decision_train_v1_router_messages.jsonl`: direct SFT input for router LoRA.
- `tool_decision_heldout_v2`: core gate for supervised router checkpoints.
- `tool_decision_challenge_v1`: harder routing boundary regression check.
- `tool_decision_train_v2`: router v2 training source with targeted boundary boosters.
- `tool_decision_train_v2_router_messages.jsonl`: direct SFT input for router LoRA v2.
