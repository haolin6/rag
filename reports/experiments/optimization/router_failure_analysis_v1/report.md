# O01 Router Failure Analysis Report

```yaml
run_id: router_failure_analysis_v1
stage_id: O01_router_failure_analysis
source_details: reports/experiments/aligned_router_eval_v1/formal/details.jsonl
runtime_failure_source: reports/experiments/aligned_runtime_retrieval_ablation_v1/tfidf/failure_attribution.jsonl
```

## Baseline Metrics

| Metric | Value |
| --- | ---: |
| aligned_domain_accuracy | `0.813725` |
| aligned_top2_recall | `0.931373` |
| aligned_cross_domain_misroute_rate | `0.156863` |
| aligned_context_domain_accuracy | `0.833333` |
| aligned_boundary_fallback_accuracy | `0.388889` |

## Count Alignment

| Item | Count |
| --- | ---: |
| D01 router cases | 120 |
| D01 router failures | 30 |
| D01 failures with gold in top2 | 12 |
| D01 top2-containing failure rate | `0.400000` |
| D02 runtime cases | 1183 |
| D02 primary router failures | 258 |
| D02 primary router failure rate | `0.218090` |

## Failure By Case Category

| Case category | Failure count |
| --- | ---: |
| `boundary_or_fallback` | 13 |
| `context_dependent_domain` | 4 |
| `direct_single_domain` | 13 |

## Top Failure Tags

| Failure tag | Count |
| --- | ---: |
| `boundary_missed_fallback.cross_domain_ambiguous` | 7 |
| `direct_single_domain.gold_missing_from_top2_profile_or_keyword_gap` | 6 |
| `direct_single_domain.gold_in_top2_but_not_top1_or_abstained` | 5 |
| `context_dependent_domain.gold_in_top2_but_not_top1_or_abstained` | 3 |
| `direct_single_domain.false_fallback_or_low_confidence_abstain` | 2 |
| `boundary_missed_fallback.out_of_scope` | 2 |
| `boundary_missed_fallback.underspecified_short_query` | 2 |
| `context_dependent_domain.gold_missing_from_top2_profile_or_keyword_gap` | 1 |

## Interpretation

- D01 has 30 router failures out of 120 cases.
- 12 of those failures still include the gold domain in top2, so a non-trivial subset is ranking/threshold related rather than pure profile coverage.
- D02 has 258 primary router failures out of 1183 runtime retrieval cases, confirming that routed retrieval loss is not only a retriever issue.
- O02 should still test history-aware router inputs, but O03 must also tune keyword/profile/boundary behavior because direct and boundary failures are at least as prominent as context failures.

## Next Step

Proceed to O02 router input resolution ablation, but keep O03 keyword/profile/threshold tuning on the critical path. If O02 history-aware variants do not pass their gates, keep the current router input and use this report to drive O03 targeted rules.
