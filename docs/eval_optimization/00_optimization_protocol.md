# Eval Optimization Protocol

```yaml
protocol_id: aligned_eval_optimization_protocol_v1
date: 2026-06-15
scope: router and retrieval optimization after aligned eval scorecards
parent_state: docs/eval_dataset_build/dataset_build_state.yaml
track: doc2dial_aligned_runtime
domain_set_id: doc2dial_aligned_v1
domains: [dmv, ssa, studentaid, va]
```

## 目标

把当前已经跑通的 D01/D02 评测体系变成可执行的优化 loop。

本阶段只优化两层：

1. Router：降低进错 domain 造成的真实链路损失。
2. Retrieval：提高给对 domain 后能否找回 gold doc/span 的上限。

本阶段不优化：

- generation answer style
- SFT / DPO training
- safety challenge set
- review loop
- LangSmith replacement
- hidden set
- production deployment

## Goal 模式续跑顺序

每次续跑时只读最小上下文：

```text
docs/eval_optimization/optimization_state.yaml
docs/eval_optimization/00_optimization_protocol.md
docs/eval_optimization/optimization_spec_zh.md
docs/eval_optimization/09_goal_mode_readiness_check.md
current_stage 对应的小阶段文档
```

只有当小阶段文档明确需要时，才读取：

```text
docs/eval_dataset_build/dataset_build_state.yaml
docs/eval_dataset_build/01_aligned_router_eval_dataset.md
docs/eval_dataset_build/02_routed_runtime_retrieval_scorecards.md
docs/eval_dataset_build/04_runner_adapter_and_report_output.md
reports/experiments/*/report.json
reports/experiments/*/comparison.csv
```

## 工程循环

每个优化阶段都按同一个顺序执行：

```text
baseline evidence
-> failure slice
-> hypothesis
-> isolated change proposal
-> diagnostic run
-> formal run if diagnostic passes
-> eval_report_v1 / ingestion manifest
-> update optimization_state.yaml
```

不要先改代码再解释原因。每个实现前必须先有 failure slice 和验收指标。

## 失败降级规则

每个 stage 都必须允许“没有优化成功”的结果。失败时不要硬改默认链路：

```text
candidate fails gate
-> keep baseline or previous selected candidate
-> write negative finding into report
-> update optimization_state.yaml with completed_no_change or blocked_with_reason
-> continue only if next stage does not depend on the failed candidate
```

具体规则：

- Router 优化失败：继续使用 `keyword_tfidf` router。
- Router input 优化失败：继续使用当前 runtime router input。
- Retrieval query 优化失败：继续使用当前 retrieval query。
- Search text 优化失败：继续使用 baseline search_text。
- Chunk/index/candidate depth 优化失败：继续使用当前 TF-IDF top20 candidate path。
- Reranker 优化失败：不进入 default profile，只能保留为 optional diagnostic。

失败不是工程失败，只要报告能解释原因并证明没有把坏 candidate 推到默认链路，就是有效结论。

## 测试规则

每个实现阶段至少补齐：

- runner / analyzer `py_compile`
- schema or CSV/JSON shape test
- baseline count alignment test
- no-hidden / no-training-use boundary test
- report field test
- formal report 的 scorecard ingestion test

O01/O04 是 analysis-only，可以不输出 formal `eval_report_v1`，但必须有 count-alignment 和 output-shape tests。
O02/O03/O05/O06/O07/O08 只要输出 formal aggregate report，就必须走 `eval_report_v1 -> scorecard_ingestion`。

## 数据边界

默认不创建新数据集。允许创建的只有两类 candidate：

1. Regression candidate subset
   - 从已有 Doc2Dial gold case 派生。
   - 只能保存 `case_id`、gold source reference、failure tags、slice tags。
   - 不重新标注 gold doc/span。
   - 不进入 training。
   - 不进入 hidden。

2. Rubric-authored boundary candidate
   - 只用于 router boundary / fallback。
   - 必须先写 rubric，再生成 case。
   - 必须有 duplicate / contamination / label check 字段。
   - 不能伪装成 Doc2Dial dataset-native gold。
   - 不进入 training。
   - 不进入 hidden。

任何正式 scorecard 仍必须通过：

```text
runner output -> eval_report_v1 -> scorecard_ingestion
```

cases、predictions、details、scores 不能直接进入 G05 main scorecard。

## 优化顺序

推荐严格按顺序：

1. O01 router failure analysis
2. O02 router input resolution ablation
3. O03 router keyword/profile/threshold tuning
4. rerun D01 + D02 fixed retriever baseline
5. O04 retrieval failure analysis
6. O05 retrieval query construction ablation
7. O06 search_text field construction ablation
8. O07 chunk / index / candidate depth ablation
9. O08 hybrid / reranker / final routed gate
10. rerun routed runtime retrieval with selected router and retriever

为什么 router 在前：

- 当前 D02 TF-IDF oracle hit@20 是 `0.676247`。
- 当前 D02 TF-IDF routed hit@20 是 `0.530854`。
- 当前固定-router route accuracy 是 `0.781910`。
- 因此真实链路有一块明确损失来自进错 domain。

为什么 retrieval 仍然要做：

- 即使 route correct，TF-IDF 也仍有大量 retriever miss。
- `gold_chunk_coverage_rate = 1.0`，说明 gold span 已经在索引里，问题更多是检索文本、query、chunk、排序和候选召回。

## 禁止事项

本阶段不能碰：

- `data/eval/*hidden*`
- SFT / DPO training data
- model checkpoints
- generation scorer semantics
- safety / review-loop benchmark
- default production claim wording
- unrelated Web / CLI behavior

没有通过阶段验收前不能碰：

- `configs/runtime/default.yaml`
- runtime default router behavior
- runtime default retriever behavior
- existing D01/D02/D03 formal datasets

允许后续实现阶段新增：

- diagnostic runner
- analysis report
- non-default config variant
- candidate subset file
- formal aggregate report

但必须由对应阶段文档授权。

## 状态更新规则

每完成一个阶段，必须更新：

- `optimization_state.yaml.current_stage`
- `optimization_state.yaml.completed_stages`
- `optimization_state.yaml.artifacts`
- `optimization_state.yaml.last_verified`
- `optimization_state.yaml.decision_log`
- `optimization_state.yaml.next_action`

不能只在聊天里说完成。
