# History Dependency Eval 分桶 Spec

日期：2026-06-09

## 1. 目标

本阶段新增一个离线评测分桶，用来判断 retrieval repair loop 的问题来自：

1. 评测集没有足够覆盖真正需要 history 的样本；
2. `evidence_strong / query_sufficiency / history_resolution` 规则把应触发 history 的 case 提前放行；
3. history 拼接本身会污染检索。

本阶段只新增 spec、离线 runner、分桶数据和验收报告，不改 runtime 默认行为。

## 2. 边界

- 只使用 Doc2Dial gold validation case。
- 只覆盖 Doc2Dial gold domains：`dmv / ssa / studentaid / va`。
- 不使用 Doc2Dial test split。
- 不调用 LLM judge。
- 不改 `src/runtime/retrieval_repair.py`。
- 不调整 `min_retrieval_score` 或 `accept_repair_score_delta`。
- 不把完整 history 默认塞给线上 retriever。
- `has_dialog_history=true` 或非首轮只表示可作为候选，不等于需要 history。

因此，本阶段不能 claim：

- `irs / medicare` 已有同等级 history dependency gold eval；
- 当前 retrieval repair loop 已经可以默认开启；
- history selector 已经达到生产级语义判断。

## 3. 数据来源

输入候选来自：

```text
data/eval/doc2dial_gold_retrieval_validation_v1.jsonl
data/eval/doc2dial_gold_retrieval_validation_context_v1.jsonl
```

候选过滤条件：

```text
has_dialog_history = true
dialog_history 非空
gold_spans 非空
domain 属于 dmv / ssa / studentaid / va
```

如果两个源文件存在重复 `id`，只保留第一条。

## 4. Counterfactual Retrieval

对每条候选 case 跑两种检索：

| 名称 | retrieval query | 用途 |
|---|---|---|
| `query_only` | 当前 `query` | 测裸 query 是否已经足够 |
| `history_recent4_query` | 最近最多 4 条 `dialog_history` + 当前 `query` | 测 history 是否能补缺失槽位 |

gold 命中定义沿用现有 Doc2Dial gold metric：

```text
hit = retrieved doc_id == case.doc_id
      AND retrieved span_ids 与 case.gold_spans 有交集
```

主要 rank 字段：

```text
query_only_rank
history_rank
rank_delta = history_rank - query_only_rank
```

如果某一侧 top-k 未命中，rank 记为空。

## 5. 分桶规则

默认参数：

```text
top_k = 20
unneeded_top_k = 5
significant_drop = 5
max_history_turns = 4
```

桶定义：

| bucket | 规则 | 用途 |
|---|---|---|
| `history_required` | `query_only_rank` 为空，`history_rank` 非空 | 正例：必须测 history repair 能否触发 |
| `history_unneeded` | `query_only_rank <= 5`，`history_rank` 非空，且没有实质提升或明显伤害 | 负例：测试不要乱用 history |
| `history_harmful` | `query_only_rank` 非空，但 `history_rank` 为空，或 `history_rank - query_only_rank >= 5` | 负例：测试 history 污染风险 |
| `history_helpful` | 两边都命中，且 `history_rank < query_only_rank` | 诊断桶，不进入三类主 eval |
| `retrieval_hard` | 两边都未命中 | 检索本身困难，不用于 history trigger 主评测 |
| `history_neutral` | 其他两边都命中的中性样本 | 诊断桶，不进入三类主 eval |

三类主 eval 只输出：

```text
history_required
history_unneeded
history_harmful
```

## 6. 输出文件

三类主 eval：

```text
data/eval/doc2dial_history_required_v1.jsonl
data/eval/doc2dial_history_unneeded_v1.jsonl
data/eval/doc2dial_history_harmful_v1.jsonl
```

全集诊断：

```text
reports/experiments/history_dependency/history_dependency_buckets_v1.jsonl
reports/experiments/history_dependency/history_dependency_bucket_report.csv
```

每条诊断记录至少包含：

```text
id
domain
query
selected_history
history_recent4_query
query_only_rank
history_rank
rank_delta
bucket
bucket_reason
query_only_top_hit_doc_id
history_top_hit_doc_id
```

## 7. 执行命令

分桶：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.history_dependency_bucket_runner --source-cases data\eval\doc2dial_gold_retrieval_validation_v1.jsonl data\eval\doc2dial_gold_retrieval_validation_context_v1.jsonl --domain-config-dir configs\domains_doc2dial_gold --chunk-variant section_medium --embedding-backend tfidf --rerank-backend none --out-dir reports\experiments\history_dependency
```

对三类 eval 分别跑 baseline 与 repair loop。示例：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.retrieval_repair_loop_eval_runner --cases data\eval\doc2dial_history_required_v1.jsonl --mode current_query_only --domain-config-dir configs\domains_doc2dial_gold --chunk-variant section_medium --embedding-backend tfidf --rerank-backend none --metrics-out reports\experiments\history_dependency\required_baseline_report.csv --details-out reports\experiments\history_dependency\required_baseline_details.jsonl --predictions-out reports\experiments\history_dependency\required_baseline_predictions.jsonl
```

## 8. 验收报告

验收报告路径：

```text
reports/experiments/history_dependency/history_dependency_eval_acceptance.md
```

报告必须包含：

1. 每个 bucket 的 case count 和 domain breakdown。
2. `history_required`：
   - `history_trigger_recall`
   - `span_hit@20_delta`
   - `span_mrr_delta`
3. `history_unneeded`：
   - `history_skip_rate`
   - `unnecessary_history_rate`
4. `history_harmful`：
   - `history_harm_avoidance_rate`
   - demotion count
5. 失败样例：
   - 尤其是 `query_sufficiency=needs_history` 但因为 raw retrieval 被判 `evidence_ready` 而未触发 history 的 case。

## 9. 后续决策

如果 `history_required` 中大量 case 未触发 history，优先检查 `evidence_strong` gate 是否过于乐观。

如果 `history_harmful` 中 repair loop 频繁使用 history，说明 history selection 需要更强约束，不能默认把 history 拼给 retriever。

如果 `retrieval_hard` 占比很高，说明问题不在 history trigger，而在 chunking / retrieval / rerank。

是否改 runtime 规则，必须等本阶段验收报告完成后再决定。
