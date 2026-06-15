# O07 Chunk / Index / Candidate Depth Ablation

```yaml
stage_id: O07_chunk_index_candidate_depth_ablation
area: retrieval
objective: improve candidate recall by changing chunking, index construction, and candidate depth
depends_on:
  - O04_retrieval_failure_analysis
  - O05_retrieval_query_construction_ablation
  - O06_search_text_field_ablation
```

## 目标

O07 是召回优化第 4 步：解决 gold span 是否进入候选池的问题。

这一步仍然先看 recall，不先看 reranker。因为如果 gold 不在候选池，reranker 没法救。

## 候选 Variant

| Variant | Purpose |
| --- | --- |
| `chunk_current_top20` | baseline |
| `chunk_small_overlap_top20` | 看更小 chunk 是否提高 span 精度 |
| `chunk_section_medium_top20` | 看 section chunk 是否更稳 |
| `tfidf_top50` | 判断 top20 是否太浅 |
| `tfidf_top100` | 判断候选池是否足够覆盖 |
| `bm25_tuned_top50` | 判断 BM25 调参是否补足 sparse recall |
| `hybrid_candidate_union_top50` | sparse + dense union，只看候选召回 |

## Source Files

```text
src/eval/doc2dial_gold_utils.py
src/eval/doc2dial_gold_chunk_ablation_runner.py
src/eval/doc2dial_gold_retrieval_ablation_runner.py
src/rag/retriever.py
src/rag/knowledge.py
reports/experiments/doc2dial_gold/chunk_ablation/comparison.csv
reports/experiments/aligned_runtime_retrieval_ablation_v1/comparison.csv
```

## 执行步骤

1. 固定 selected router candidate。
2. 固定 selected retrieval query variant。
3. 固定 selected search_text variant。
4. 分别跑 chunk variants 和 candidate depth variants。
5. 先输出 oracle-domain retrieval metrics。
6. 对通过 oracle gate 的 variant 跑 routed runtime retrieval。
7. 输出 latency / index size / duplicate rate。
8. 标注哪些提升来自：
   - chunk 边界
   - candidate depth
   - sparse/dense union
   - BM25 调参

## 输出

```text
reports/experiments/optimization/chunk_index_candidate_depth_ablation_v1/
  comparison.csv
  candidate_depth_curve.csv
  chunk_variant_comparison.csv
  index_size_latency.csv
  report.json
  manifest.json
```

## 验收标准

selected candidate variant 必须满足：

- `oracle_span_hit_at_20` 明显高于当前 selected baseline。
- 若只在 top50/top100 提升，必须说明 top20 是否需要改成更深 candidate pool。
- `gold_chunk_coverage_rate` 不下降。
- p95 latency 有记录。
- duplicate / near-duplicate top hits 不显著恶化。

推荐目标：

```yaml
oracle_span_hit_at_20: ">= 0.750000 if feasible"
routed_span_hit_at_20: "higher than fixed-router TF-IDF baseline"
```

## 不能碰

- 不能让 reranker 参与 O07 主结论。
- 不能把 top100 reranked result 伪装成 top20 baseline。
- 不能改变评测 hit rule。
- 不能把 chunk 改动写成默认 runtime，除非 O08 最终 gate 通过。

## 进入下一步的条件

O07 完成后必须确定：

```yaml
selected_chunk_variant:
selected_candidate_depth:
selected_index_variant:
candidate_recall_curve:
latency_tradeoff:
```
