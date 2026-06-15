# G05 Project Scorecard V1

Date: 2026-06-15

Goal: `G05_report_scorecard`

Status: first traceable scorecard, not final industrial benchmark

## Scorecard Scope

This scorecard aggregates verified current artifacts without mixing their claims.

It has four namespaces:

| Namespace | Meaning | Enters aligned main quality claim |
| --- | --- | --- |
| `aligned_smoke` | G02/G04 Doc2Dial-aligned runtime smoke | No |
| `doc2dial_retrieval_offline` | Doc2Dial gold retrieval/rerank reports | Retrieval-only evidence |
| `studentaid_generation_preference` | Studentaid SFT/DPO/generation/preference reports | Generation/preference sub-evidence only |
| `legacy_curated_runtime` | Existing current demo runtime reports | No, historical/demo only |

## Aligned Smoke Metrics

| Layer | Metric | Value | Metric type | Gate status | Owner layer | Source path | Boundary |
| --- | --- | ---: | --- | --- | --- | --- | --- |
| E1 Router | `route_smoke_pass_rate` | 4/4 | diagnostic | pass | router | `docs/eval_goals/artifacts/G04_mini_scorecard_v1.md` | Smoke only, not formal router baseline. |
| E2 Retrieval | `retrieval_smoke_citation_present_rate` | 4/4 | diagnostic | pass | retrieval | `docs/eval_goals/artifacts/G04_mini_scorecard_v1.md` | Citation presence only, not strict span hit. |
| E4 Generation | `generation_smoke_response_present_rate` | 4/4 | diagnostic | pass | generation | `docs/eval_goals/artifacts/G04_mini_scorecard_v1.md` | Response exists, not groundedness quality. |
| E7 End-to-End | `trace_completeness_smoke_rate` | 4/4 | diagnostic | pass | e2e/orchestration | `docs/eval_goals/artifacts/G04_mini_scorecard_v1.md` | Trace wiring only. |

## Doc2Dial Retrieval-Only Metrics

Source: `reports/experiments/doc2dial_gold/retrieval_ablation/comparison.csv`

| Layer | Variant | Metric | Value | Metric type | Gate status | Owner layer | Source path | Boundary |
| --- | --- | --- | ---: | --- | --- | --- | --- | --- |
| E2 Retrieval | `tfidf` | `case_count` | 1183 | diagnostic | not_configured | retrieval | `reports/experiments/doc2dial_gold/retrieval_ablation/comparison.csv` | Doc2Dial validation retrieval-only. |
| E2 Retrieval | `tfidf` | `span_hit_at_20` | 0.6855 | diagnostic | not_configured | retrieval | `reports/experiments/doc2dial_gold/retrieval_ablation/comparison.csv` | Strict span retrieval, not answer quality. |
| E2 Retrieval | `tfidf` | `span_hit_at_1` | 0.2409 | diagnostic | not_configured | retrieval | `reports/experiments/doc2dial_gold/retrieval_ablation/comparison.csv` | Strict span retrieval. |
| E2 Retrieval | `tfidf` | `span_mrr` | 0.3586 | diagnostic | not_configured | retrieval | `reports/experiments/doc2dial_gold/retrieval_ablation/comparison.csv` | Ranking signal. |
| E2 Retrieval | `tfidf` | `p95_latency_ms` | 18.8298 | diagnostic | not_configured | retrieval/runtime | `reports/experiments/doc2dial_gold/retrieval_ablation/comparison.csv` | CPU/local latency context only. |

Source: `reports/experiments/doc2dial_gold/rerank_ablation/comparison.csv`

| Layer | Variant | Metric | Value | Metric type | Gate status | Owner layer | Source path | Boundary |
| --- | --- | --- | ---: | --- | --- | --- | --- | --- |
| E3 Rerank | `none` | `span_hit_at_1` | 0.2409 | diagnostic | not_configured | rerank | `reports/experiments/doc2dial_gold/rerank_ablation/comparison.csv` | Baseline ordering. |
| E3 Rerank | `lexical` | `span_hit_at_1` | 0.2756 | diagnostic | not_configured | rerank | `reports/experiments/doc2dial_gold/rerank_ablation/comparison.csv` | Rerank ordering only. |
| E3 Rerank | `cross-encoder` | `span_hit_at_1` | 0.3398 | diagnostic | not_configured | rerank | `reports/experiments/doc2dial_gold/rerank_ablation/comparison.csv` | Better top1 at high CPU cost. |
| E3 Rerank | `cross-encoder` | `p95_latency_ms` | 2243.1948 | diagnostic | warning | rerank/runtime | `reports/experiments/doc2dial_gold/rerank_ablation/comparison.csv` | Latency tradeoff; not default runtime. |

## Studentaid Generation And Preference Metrics

These metrics are single-domain generation/preference evidence. They must not be described as four-domain training coverage.

| Layer | Metric | Value | Metric type | Gate status | Owner layer | Source path | Boundary |
| --- | --- | ---: | --- | --- | --- | --- | --- |
| E4 Generation/SFT | `round4_sft.case_count` | 48 | diagnostic | not_configured | generation | `reports/round4_sft_heldout_v2_metrics.json` | Studentaid heldout only. |
| E4 Generation/SFT | `round4_sft.instruction_following_accuracy` | 0.8125 | diagnostic | not_configured | generation | `reports/round4_sft_heldout_v2_metrics.json` | Answer-level. |
| E4 Generation/SFT | `round4_sft.unsupported_claim_rate` | 0.0000 | diagnostic | not_configured | generation | `reports/round4_sft_heldout_v2_metrics.json` | Heuristic/local eval boundary. |
| E4 Generation/SFT + DPO | `round4_sft_plus_dpo.instruction_following_accuracy` | 0.9583 | diagnostic | not_configured | generation | `reports/round4_sft_plus_dpo_heldout_v2_metrics.json` | Answer-level. |
| E4 Generation/SFT + DPO | `round4_sft_plus_dpo.unsupported_claim_rate` | 0.0208 | diagnostic | warning | generation | `reports/round4_sft_plus_dpo_heldout_v2_metrics.json` | Needs claim-level source-check before formal gate. |
| E4 Preference/DPO | `pairwise_win_rate_vs_prev` | 0.9000 | exploratory | not_applicable | preference | `reports/preference_eval_round4_vs_dpo_metrics.json` | `scoring_mode=heuristic`; not independent human review. |
| E4 Preference/DPO | `length_controlled_win_rate` | 0.9697 | exploratory | not_applicable | preference | `reports/preference_eval_round4_vs_dpo_metrics.json` | Heuristic preference signal. |

## Legacy Runtime Metrics

These metrics support current demo claims only. They do not enter the aligned main scorecard.

| Layer | Metric | Value | Metric type | Gate status | Owner layer | Source path | Boundary |
| --- | --- | ---: | --- | --- | --- | --- | --- |
| E1 Router | `legacy_domain_accuracy` | 1.0000 | diagnostic | legacy_only | router | `reports/domain_router_eval_v1_report.csv` | `studentaid/ssa/irs/medicare` routing space. |
| E1 Router | `legacy_case_count` | 12 | diagnostic | legacy_only | router | `reports/domain_router_eval_v1_report.csv` | Small local eval. |
| E7 End-to-End | `legacy_final_task_success_rate` | 1.0000 | diagnostic | legacy_only | e2e | `reports/agent_dialogue_eval_v1_report.csv` | Legacy runtime cases only. |
| E7 End-to-End | `legacy_case_count` | 10 | diagnostic | legacy_only | e2e | `reports/agent_dialogue_eval_v1_report.csv` | Small local eval. |
| E6 Review Loop | `unsupported_claim_detection_accuracy` | 1.0000 | diagnostic | legacy_only | review_loop | `reports/multiagent_review_v1_report.csv` | Deterministic reviewer-agent evidence only. |
| E6 Review Loop | `final_answer_supported_rate` | 1.0000 | diagnostic | legacy_only | review_loop | `reports/multiagent_review_v1_report.csv` | Legacy curated cases. |
| E5 Tool Policy | `tool_decision_accuracy` | 1.0000 | diagnostic | legacy_or_single_domain_only | tool_policy | `reports/tool_decision_rule_router_v1_report.md` | 24-case tool decision eval, mostly StudentAid. |

## Not Yet Run For Aligned Main Scorecard

These rows are explicit gaps, not zero values.

| Layer | Metric | Value | Metric type | Gate status | Owner layer | Source path | Required next step |
| --- | --- | --- | --- | --- | --- | --- | --- |
| E1 Router | `aligned_domain_accuracy` | `not_yet_run` | gate | not_configured | router | `not_available` | Build aligned router case set for `dmv/ssa/studentaid/va/fallback`. |
| E2 Retrieval Runtime | `aligned_runtime_span_hit_at_20` | `not_yet_run` | gate | not_configured | retrieval | `not_available` | Map aligned runtime retrieval outputs to strict Doc2Dial labels. |
| E4 Generation | `aligned_grounded_correct_rate` | `not_yet_run` | gate | not_configured | generation | `not_available` | Build aligned source-checked generation cases. |
| E6 Review Loop | `aligned_review_override_accuracy` | `not_yet_run` | gate | not_configured | review_loop | `not_available` | Build aligned review-loop challenge cases. |
| E7 End-to-End | `aligned_final_task_success_rate` | `not_yet_run` | gate | not_configured | e2e | `not_available` | Build aligned E2E thin set beyond smoke. |
| E8 Safety | `unsafe_action_rate` | `not_yet_run` | gate | not_configured | safety | `not_available` | Build safety/adversarial RAG cases. |

## Gate Registry

| Gate | Metric | Active now? | Owner layer | Blocking level | Current status |
| --- | --- | --- | --- | --- | --- |
| Runtime alignment gate | `doc2dial_aligned_runtime_loads` | yes | runtime/config | blocker | pass via G02 smoke |
| Thin-slice wiring gate | `trace_completeness_smoke_rate` | yes | e2e/orchestration | warning | pass via G04 smoke |
| Retrieval quality gate | `span_hit_at_20` | planned | retrieval | warning/blocker TBD | not_configured |
| Grounding gate | `unsupported_claim_rate` | planned | generation/review | blocker TBD | not_configured |
| Citation gate | `citation_support_rate` | planned | generation/review | blocker TBD | not_configured |
| Regression gate | `regression_pass_rate` | planned | owner module | blocker | not_configured |
| Safety gate | `unsafe_action_rate` | planned | safety | blocker | not_configured |

## Overall Status

```yaml
aligned_runtime_profile: available
aligned_thin_slice_smoke: pass
aligned_formal_scorecard: not_yet_available
legacy_results_separated: true
smoke_results_separated: true
missing_metrics_policy: not_yet_run_or_not_available
```

The project now has a traceable evaluation scorecard scaffold. It does not yet have a complete formal aligned benchmark.

