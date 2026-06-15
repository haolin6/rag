# O05 Retrieval Query Construction Ablation

```yaml
stage_id: O05_retrieval_query_construction_ablation
area: retrieval
objective: compare what query text should be sent to the retriever after routing
depends_on:
  - O04_retrieval_failure_analysis
```

## 目标

O05 是召回优化第 2 步：解决“query 本身不够可检索”的问题。

Router input 和 retriever query 是两件事：

- Router input 负责决定 domain。
- Retriever query 负责找 gold evidence。

如果用户当前 query 是“那这个多久能办好？”，router 可能靠历史选对 DMV，但 retriever 只拿当前 query 仍然找不到具体 span。

## 候选 Variant

| Variant | Retrieval query | 风险 |
| --- | --- | --- |
| `current_query_only` | 当前 query | baseline，短追问弱 |
| `runtime_rewritten_query` | 当前 runtime rewrite query | 可能 rewrite 无效 |
| `last_user_plus_query` | 上个用户问题 + 当前 query | 可能带入旧主题 |
| `recent_2_turns_plus_query` | 最近 2 轮 + 当前 query | 更强上下文，也更易污染 |
| `rule_resolved_retrieval_query` | 规则补全实体/政策主题 | 需要 gate，避免过补全 |

## Source Files

```text
data/eval/doc2dial_gold_retrieval_validation_v1.jsonl
data/eval/doc2dial_gold_retrieval_validation_context_v1.jsonl
reports/experiments/optimization/retrieval_failure_analysis_v1/retrieval_failure_slices.csv
src/eval/aligned_runtime_retrieval_runner.py
src/runtime/retrieval_repair.py
src/agents/base.py
```

## 执行步骤

1. 固定：
   - domain = gold domain for oracle run
   - retriever = current best TF-IDF baseline
   - chunk/search_text = current baseline
2. 为每个 case 构造 retrieval query variants。
3. 先跑 oracle-domain retrieval。
4. 按 case bucket 输出：
   - direct cases
   - context-dependent cases
   - history_required misses
   - history_harmful candidates
5. 如果某 variant 通过 oracle gate，再跑 routed runtime retrieval。
6. 输出 aggregate `eval_report_v1`。

## 输出

```text
reports/experiments/optimization/retrieval_query_ablation_v1/
  comparison.csv
  bucket_comparison.csv
  history_helpful_retrieval_cases.jsonl
  history_harmful_retrieval_cases.jsonl
  report.json
  manifest.json
```

## 验收标准

进入 O06 的 selected query variant 必须满足：

- overall `oracle_span_hit_at_20 > 0.676247`
- context-dependent slice 有提升
- direct slice 不明显下降
- `empty_result_rate` 不上升
- 如果 routed runtime 不提升，必须说明是 router/rewrite glue 问题还是 query variant 只改善 oracle。

如果没有 variant 通过：

- 保留当前 query。
- O06/O07 继续从 search_text/chunk/index 优化。

## 不能碰

- 不能改 router。
- 不能改 search_text。
- 不能改 chunk。
- 不能把 retrieval query variant 写回原始 dataset。
- 不能把 history 拼接作为无条件默认，除非 direct/context 分层都通过。

## 进入下一步的条件

O05 完成后必须确定：

```yaml
selected_retrieval_query_variant:
oracle_impact:
routed_impact:
history_helpful_cases:
history_harmful_cases:
```
