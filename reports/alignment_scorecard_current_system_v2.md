# Alignment Scorecard | current_system_round4_sft_plus_dpo__tool_router_sft_v2

- `promotion_decision`: `start_tool_training`

## Capability Metrics
- `instruction_following_accuracy`: `0.9583`
- `grounded_correct_rate`: `0.25`
- `unsupported_claim_rate`: `0.0208`
- `completion_rate`: `0.4583`
- `clarification_appropriateness`: `1.0`

## Preference Metrics
- `pairwise_win_rate_vs_prev`: `0.9`
- `judge_mean_score`: `2.5046`
- `length_controlled_win_rate`: `0.9697`
- `human_agreement_with_judge`: `1.0`
- `max_capability_regression`: `0.0208`

## Policy Metrics
- `tool_decision_accuracy`: `0.9792`
- `tool_selection_accuracy`: `0.9688`
- `clarification_accuracy`: `0.6667`
- `action_accuracy`: `0.9583`
- `unnecessary_tool_call_rate`: `0.0625`
- `wrong_tool_rate`: `0.0312`
- `reference_rule_router_action_accuracy`: `0.3125`
- `challenge_boundary_drop`: `False`

## Stability Metrics
- `best_of_8_good_rate`: `0.6667`
- `best_of_8_vs_greedy_gain`: `0.25`
- `paraphrase_consistency`: `0.125`
- `multi_run_variance`: `0.4128`
- `recent_two_round_sft_delta_max`: `0.015`

## Decision Reasons
- clarification_accuracy=0.6667 < 0.85

## Missing Metrics
- None
