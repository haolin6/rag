# O08 Hybrid / Rerank / Final Routed Gate

```yaml
stage_id: O08_hybrid_rerank_final_gate
area: retrieval
objective: decide whether hybrid retrieval or reranking should be enabled after candidate recall has been improved
depends_on:
  - O03_router_keyword_profile_threshold_tuning
  - O05_retrieval_query_construction_ablation
  - O06_search_text_field_ablation
  - O07_chunk_index_candidate_depth_ablation
```

## 目标

O08 是召回优化第 5 步，也是 router + retrieval 优化层的最终 gate。

要回答：

1. 是否启用 hybrid candidate pool？
2. 是否启用 reranker？
3. 最终组合在真实 routed runtime 上是否比 baseline 好？
4. latency / complexity 是否值得？

## 为什么 reranker 放最后

reranker 只能重排已有候选。它不能召回不在 candidate pool 的 gold span。

所以 O08 的前置条件是：

- O05 已经确定 retriever query。
- O06 已经确定 search_text。
- O07 已经确定 chunk / candidate depth / index candidate pool。

## 候选组合

最终至少比较四组：

| Variant | Router | Retriever |
| --- | --- | --- |
| `baseline_router_baseline_retriever` | current `keyword_tfidf` | current TF-IDF |
| `optimized_router_baseline_retriever` | selected O03 | current TF-IDF |
| `baseline_router_optimized_retriever` | current `keyword_tfidf` | selected O05-O07 |
| `optimized_router_optimized_retriever` | selected O03 | selected O05-O07 |

reranker optional variants：

| Variant | Purpose |
| --- | --- |
| `optimized_no_reranker` | 看纯召回提升 |
| `optimized_cross_encoder_reranker` | 看排序/MRR/top1 是否提升 |
| `optimized_reranker_top50_candidate` | 看深候选 + rerank 是否值得 |

## Source Files

```text
reports/experiments/optimization/router_tuning_v1/report.json
reports/experiments/optimization/retrieval_query_ablation_v1/report.json
reports/experiments/optimization/search_text_field_ablation_v1/report.json
reports/experiments/optimization/chunk_index_candidate_depth_ablation_v1/report.json
src/eval/aligned_runtime_retrieval_runner.py
src/eval/aligned_runtime_retrieval_ablation_runner.py
src/rag/reranker.py
configs/runtime/doc2dial_aligned.yaml
```

## 执行步骤

1. 固定 baseline。
2. 固定 selected router candidate。
3. 固定 selected retriever candidate。
4. 跑四组 router/retriever decomposition。
5. 对 selected retriever candidate 再跑 reranker optional variants。
6. 输出：
   - routed hit@20
   - oracle hit@20
   - route accuracy
   - span hit given route correct
   - top1 / MRR
   - p95 latency
   - primary failure layer distribution
7. 通过 `eval_report_v1` 和 scorecard ingestion。

## 输出

```text
reports/experiments/optimization/hybrid_rerank_gate_v1/
  comparison.csv
  latency_comparison.csv
  rerank_tradeoff.csv
  report.json
  manifest.json

reports/experiments/optimization/final_router_retrieval_v1/
  comparison.csv
  failure_attribution.jsonl
  report.json
  manifest.json

reports/experiments/optimization/final_router_retrieval_ingestion_manifest_v1.yaml
```

## 验收标准

最终 selected default 必须满足：

- `aligned_runtime_span_hit_at_20 > 0.530854`
- `oracle_span_hit_at_20 >= 0.676247`
- `route_accuracy >= 0.781910`
- `gold_chunk_coverage_rate == 1.0` 或不低于 baseline
- `routed_minus_oracle_gap` 不扩大
- latency 可解释
- per-domain 没有严重 regression

reranker 作为默认的条件：

- top1 / MRR 提升。
- hit@20 不下降。
- p95 latency 可接受。
- failure attribution 没有出现大量 reranker-demote-gold。

如果 reranker 只提升 top1/MRR 但 latency 高：

- 可以进入 optional profile。
- 不进入 default profile。

## 不能碰

- 不能把 optional reranker 宣称为 default，除非 default config 已改且验证通过。
- 不能只报告 oracle retrieval，不报告 routed runtime。
- 不能只报告 average，不报告 per-domain regression。
- 不能绕过 scorecard ingestion。

## 完成条件

O08 完成后，状态文件必须记录：

```yaml
selected_router:
selected_retriever:
selected_reranker:
default_profile_change:
optional_profile_change:
final_report:
final_ingestion_manifest:
interview_claim_boundary:
```

面试可讲的边界：

- 可以讲 router 和 retriever 分层定位、分别优化、再组合验证。
- 可以讲 fixed-router retrieval ablation 和 optimized-router/optimized-retriever decomposition。
- 不能把 optional reranker 或 diagnostic variant 说成线上默认。
