# O02 Router Input Resolution Ablation

```yaml
stage_id: O02_router_input_resolution_ablation
area: router
objective: compare what text the router should see before it selects a domain
depends_on:
  - O01_router_failure_analysis
```

## 目标

O02 只比较 router 输入构造，不比较 retriever，也不改 generation。

要解决的问题：

```text
如果当前 query 太短或含代词，router 是否应该看一部分历史？
```

不要直接把全历史塞进 router。全历史可能提高 context case，但也可能把旧主题带进来，伤害 direct case。

## 候选 Variant

| Variant | Router input | 适合解决 |
| --- | --- | --- |
| `current_runtime_input` | 当前 runtime 行为：`query + full dialog_history` | 对齐现有 D01 baseline |
| `query_only` | 当前 query | baseline |
| `last_user_plus_query` | 上一个用户问题 + 当前 query | 短追问、代词 |
| `recent_2_turns_plus_query` | 最近 2 轮对话 + 当前 query | 多轮上下文 |
| `recent_4_messages_plus_query` | 最近 4 条 message + 当前 query | 更长历史 |
| `rule_resolved_query` | 规则补全后的 query | 明确代词/实体补全 |

## Source Files

```text
data/eval/aligned_router_eval_dev_v1.jsonl
src/eval/aligned_router_eval_runner.py
src/runtime/router.py
configs/runtime/doc2dial_aligned.yaml
reports/experiments/aligned_router_ablation_v1/comparison.csv
```

如需复用历史依赖判断，可参考：

```text
docs/history_dependency_eval_spec_zh.md
data/eval/doc2dial_gold_retrieval_validation_context_v1.jsonl
```

## 执行步骤

1. 固定 router backend：
   - `router_backend=keyword_tfidf`
   - `router_embedding_backend=tfidf`
2. 为每个 case 构造 router input variants。
3. 用同一 D01 runner 或新增 adapter 运行 variants。
4. 输出每个 variant 的：
   - `aligned_domain_accuracy`
   - `aligned_top2_recall`
   - `aligned_cross_domain_misroute_rate`
   - `aligned_context_domain_accuracy`
   - `aligned_boundary_fallback_accuracy`
   - direct/context/boundary 分层指标
5. 标记 history harmful case：
   - `query_only` 正确
   - history-aware variant 错误
6. 标记 history helpful case：
   - `query_only` 错误
   - history-aware variant 正确
7. 写出正式 aggregate `eval_report_v1`。

## 输出

```text
reports/experiments/optimization/router_input_ablation_v1/
  comparison.csv
  history_helpful_cases.jsonl
  history_harmful_cases.jsonl
  predictions/
  details/
  report.json
  manifest.json
```

## 验收标准

候选 variant 进入 O03 的条件：

- `aligned_domain_accuracy >= 0.813725`
- `aligned_cross_domain_misroute_rate <= 0.176863`
- `aligned_context_domain_accuracy` 比 baseline 至少提升 `0.05`，或能显著降低 O01 的主失败 slice。
- boundary/fallback 不允许大幅下降。

如果没有 variant 通过：

- 保留 `current_runtime_input` 当前 runtime 输入方式。
- O03 只做 keyword/profile/threshold，不全局引入 history。

## 不能碰

- 不能修改默认 runtime router 输入。
- 不能修改 retriever。
- 不能修改 D01 dev set。
- 不能把 O02 的临时 input 直接写回原始 case。
- 不能只看 overall accuracy，必须看 context 和 boundary slice。

## 进入下一步的条件

O02 完成后，必须明确：

```yaml
selected_router_input_variant:
reason:
known_risks:
history_helpful_slice:
history_harmful_slice:
```
