# O04 Retrieval Failure Analysis

```yaml
stage_id: O04_retrieval_failure_analysis
area: retrieval
objective: slice route-correct retriever misses before changing search text, chunks, or indexes
depends_on:
  - O03_router_keyword_profile_threshold_tuning
  - docs/eval_dataset_build/02_routed_runtime_retrieval_scorecards.md
```

## 目标

O04 是召回优化第 1 步：先解释 retriever 为什么 miss。

当前 TF-IDF baseline：

| Metric | Value |
| --- | ---: |
| `oracle_span_hit_at_20` | `0.676247` |
| `aligned_runtime_span_hit_at_20` | `0.530854` |
| `span_hit_at_20_given_route_correct` | `0.678919` |
| `gold_chunk_coverage_rate` | `1.0` |

重点不是所有失败，而是：

```text
route_correct == true
AND routed_hit_at_20 == false
```

其中 `oracle_domain_hit_at_20 == false` 的 case 是纯 retriever 上限问题。

## Source Files

```text
reports/experiments/aligned_runtime_retrieval_ablation_v1/comparison.csv
reports/experiments/aligned_runtime_retrieval_ablation_v1/tfidf/failure_attribution.jsonl
reports/experiments/aligned_runtime_retrieval_ablation_v1/bm25_only/failure_attribution.jsonl
reports/experiments/aligned_runtime_retrieval_ablation_v1/dense_only/failure_attribution.jsonl
reports/experiments/aligned_runtime_retrieval_ablation_v1/hybrid_rrf/failure_attribution.jsonl
data/eval/doc2dial_gold_retrieval_validation_v1.jsonl
src/eval/doc2dial_gold_utils.py
src/rag/retriever.py
src/rag/embeddings.py
```

## 必须切的 failure buckets

| Bucket | Definition | 用途 |
| --- | --- | --- |
| `tfidf_only_hit` | TF-IDF hit, BM25 miss | 解释 char n-gram 优势 |
| `bm25_only_hit` | BM25 hit, TF-IDF miss | 找 BM25 可补足空间 |
| `all_sparse_miss` | TF-IDF/BM25 都 miss | 需要 query/search_text/chunk |
| `dense_rescue` | dense/hybrid 命中 sparse miss | 判断 dense 是否有价值 |
| `history_required_miss` | 需要历史补全才可能检索 | 进入 O05 |
| `metadata_missing_miss` | title/section/doc metadata 缺失 | 进入 O06 |
| `candidate_depth_miss` | rank > 20 but <= 100 | 进入 O07 |
| `true_hard_miss` | 多方案都 miss | 保留 hard regression |

## 执行步骤

1. 汇总四个 retrieval variant 的 per-case hit/miss。
2. 只读 gold case，不改 gold label。
3. 给每个 miss case 标 failure bucket。
4. 抽样检查每个 bucket 的 query、gold doc/span、top hits。
5. 生成 win/loss matrix：
   - TF-IDF vs BM25
   - TF-IDF vs dense
   - TF-IDF vs hybrid
6. 生成 retrieval hard candidate subset。

## 输出

```text
reports/experiments/optimization/retrieval_failure_analysis_v1/
  retrieval_failure_slices.csv
  retrieval_variant_win_loss.csv
  retrieval_failure_examples.jsonl
  report.md
```

允许创建：

```text
data/eval/retrieval_hard_regression_candidate_v1.jsonl
```

候选集要求：

- 必须来自 `data/eval/doc2dial_gold_retrieval_validation_v1.jsonl`。
- 必须保留原始 `case_id`、`gold_domain`、`doc_id`、`span_ids`。
- 只能新增 `failure_bucket`、`source_run_id`、`allowed_use`、`forbidden_use`。
- 不能重新标注。
- 不能训练。
- 不能 hidden。

## 验收标准

- TF-IDF route-correct retriever miss 数和 D02 report 对齐。
- 每个 miss case 至少有一个 bucket。
- `retrieval_variant_win_loss.csv` 能回答 BM25/hybrid 是否补足 TF-IDF。
- `report.md` 必须给出 O05/O06/O07 的优先级建议。

## 不能碰

- 不能修改 retriever。
- 不能修改 chunk。
- 不能修改 search_text。
- 不能修改 query rewrite。
- 不能把 hard candidates 写入 training。

## 进入下一步的条件

O04 完成后，必须明确：

```yaml
top_retrieval_failure_buckets:
query_construction_priority:
search_text_priority:
chunk_or_candidate_depth_priority:
```
