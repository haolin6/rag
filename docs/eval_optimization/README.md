# Eval Optimization Docs

This folder defines the next optimization layer after the aligned eval dataset and scorecard layer.

Goal-mode entry order:

1. Read `optimization_state.yaml`.
2. Read `00_optimization_protocol.md`.
3. Read `optimization_spec_zh.md`.
4. Read `09_goal_mode_readiness_check.md` when starting or auditing implementation.
5. Read only the current stage document from `stage_index`.
6. Read source files listed in that stage document only when needed.

The current optimization target is not generation quality. It is the routed retrieval path:

```text
query / dialog_history
-> router
-> selected domain
-> query rewrite
-> retriever
-> top_hits
-> doc_id + span_ids hit
```

Stage order:

| Stage | Area | Purpose |
| --- | --- | --- |
| O01 | Router | Slice router failures before changing logic |
| O02 | Router | Compare router input construction variants |
| O03 | Router | Tune keyword/profile/threshold behavior |
| O04 | Retrieval | Slice route-correct retriever failures |
| O05 | Retrieval | Compare retrieval query construction variants |
| O06 | Retrieval | Optimize search_text field construction |
| O07 | Retrieval | Ablate chunk, index, and candidate depth |
| O08 | Retrieval | Gate hybrid/reranker and final routed combination |

Current baseline evidence:

| Metric | Value | Source |
| --- | ---: | --- |
| D01 `keyword_tfidf.aligned_domain_accuracy` | `0.813725` | `reports/experiments/aligned_router_ablation_v1/comparison.csv` |
| D01 `keyword_tfidf.aligned_cross_domain_misroute_rate` | `0.156863` | `reports/experiments/aligned_router_ablation_v1/comparison.csv` |
| D02 TF-IDF `aligned_runtime_span_hit_at_20` | `0.530854` | `reports/experiments/aligned_runtime_retrieval_ablation_v1/comparison.csv` |
| D02 TF-IDF `oracle_span_hit_at_20` | `0.676247` | `reports/experiments/aligned_runtime_retrieval_ablation_v1/comparison.csv` |
| D02 fixed-router `route_accuracy` | `0.781910` | `reports/experiments/aligned_runtime_retrieval_ablation_v1/comparison.csv` |

Hard boundary for this planning pass: documentation only. Do not modify runtime code, configs, data files, or eval runners until a later implementation stage is explicitly started.

Implementation safety rule: if a stage fails to beat the baseline, keep the current baseline, write the negative result into the stage report, update `optimization_state.yaml`, and continue only if the next stage remains logically independent.
