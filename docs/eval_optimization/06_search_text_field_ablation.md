# O06 Search Text Field Ablation

```yaml
stage_id: O06_search_text_field_ablation
area: retrieval
objective: improve recall by changing searchable fields without changing gold labels
depends_on:
  - O04_retrieval_failure_analysis
  - O05_retrieval_query_construction_ablation
```

## 目标

O06 是召回优化第 3 步：优化索引里“拿什么文本去检索”。

当前问题可能不是算法不行，而是 `search_text` 不够完整。例如 gold span 在 chunk content 里，但 query 里的关键词只出现在 title、section heading 或 metadata 中。

## 候选 Variant

| Variant | Search text construction |
| --- | --- |
| `baseline_search_text` | 当前 `chunk.search_text` |
| `title_heading_augmented` | content + title + section heading |
| `neighbor_heading_augmented` | content + current/previous/next heading |
| `metadata_augmented` | content + doc_id + domain aliases + tags |
| `field_weighted_title` | title/heading 重复加权或单独 field boost |
| `policy_phrase_augmented` | 加入 O04 中高频缺失政策短语 |

## Source Files

```text
src/rag/knowledge.py
src/rag/retriever.py
configs/domains_doc2dial_runtime/*.yaml
data/knowledge/doc2dial_runtime/
reports/experiments/optimization/retrieval_failure_analysis_v1/retrieval_failure_slices.csv
```

## 执行步骤

1. 固定 selected retrieval query variant。
2. 固定 chunk 边界，不改 chunk 粒度。
3. 为每个 search_text variant 临时构建索引。
4. 跑 oracle-domain retrieval。
5. 通过 oracle gate 后跑 routed runtime retrieval。
6. 输出 per-domain、per-bucket、overall metrics。
7. 检查是否引入错误召回：
   - top hits 过多同质重复
   - unrelated metadata 造成误召回
   - BM25/TF-IDF 对重复字段过度敏感

## 输出

```text
reports/experiments/optimization/search_text_field_ablation_v1/
  comparison.csv
  per_domain_comparison.csv
  per_bucket_comparison.csv
  selected_search_text_variant.md
  report.json
  manifest.json
```

## 验收标准

selected search_text variant 必须满足：

- `oracle_span_hit_at_20 > 0.676247`
- 相比 selected query baseline 有增益
- `gold_chunk_coverage_rate` 不下降
- `empty_result_rate` 不上升
- routed runtime 不下降
- 输出清楚哪些字段被加入 search_text，哪些字段没有加入

## 不能碰

- 不能改变 gold `doc_id/span_ids`。
- 不能改变 chunk 边界。
- 不能把 generated answer 或 reference answer 加入 search_text。
- 不能把 eval label 文本加入 search_text。
- 不能直接修改默认 knowledge 文件，除非实现阶段明确采用生成式临时索引或 variant index。

## 进入下一步的条件

O06 完成后必须确定：

```yaml
selected_search_text_variant:
fields_added:
fields_forbidden:
oracle_gain:
routed_gain:
regression_slices:
```
