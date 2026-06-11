# Alignment Scorecard | round4_sft_plus_dpo_prompt_router

- `promotion_decision`: `start_tool_training`

## Capability Metrics
- `instruction_following_accuracy`: `None`
- `grounded_correct_rate`: `None`
- `unsupported_claim_rate`: `None`
- `completion_rate`: `None`
- `clarification_appropriateness`: `None`

## Preference Metrics
- `pairwise_win_rate_vs_prev`: `None`
- `judge_mean_score`: `None`
- `length_controlled_win_rate`: `None`
- `human_agreement_with_judge`: `None`

## Policy Metrics
- `tool_decision_accuracy`: `0.9167`
- `tool_selection_accuracy`: `0.875`
- `clarification_accuracy`: `0.8333`
- `action_accuracy`: `0.8333`
- `unnecessary_tool_call_rate`: `0.25`
- `wrong_tool_rate`: `0.125`
- `reference_rule_router_action_accuracy`: `1.0`

## Stability Metrics
- `best_of_8_good_rate`: `None`
- `best_of_8_vs_greedy_gain`: `None`
- `paraphrase_consistency`: `None`
- `multi_run_variance`: `None`
- `recent_two_round_sft_delta_max`: `None`

## Decision Reasons
- action_accuracy=0.8333 < 0.90
- clarification_accuracy=0.8333 < 0.85
- rule_router_gap=0.1667 > 0.05

## Missing Metrics
- `capability_metrics.instruction_following_accuracy`
- `capability_metrics.grounded_correct_rate`
- `capability_metrics.unsupported_claim_rate`
- `capability_metrics.completion_rate`
- `capability_metrics.clarification_appropriateness`
- `preference_metrics.pairwise_win_rate_vs_prev`
- `preference_metrics.judge_mean_score`
- `preference_metrics.length_controlled_win_rate`
- `preference_metrics.human_agreement_with_judge`
- `stability_metrics.best_of_8_good_rate`
- `stability_metrics.best_of_8_vs_greedy_gain`
- `stability_metrics.paraphrase_consistency`
- `stability_metrics.multi_run_variance`
- `stability_metrics.recent_two_round_sft_delta_max`
