# Dataset Build Protocol

```yaml
protocol_id: eval_dataset_build_protocol_v1
scope: next-stage dataset construction after G01-G07
```

## 目标

把 G05 暴露的 `not_yet_run` 缺口推进成可执行的数据集构建任务，但保持三条边界：

1. 先建 dev / candidate，不直接建 hidden。
2. 先定义 schema、比例、来源、rubric 和验收，再写数据。
3. 每个数据集只能服务一个明确评测层，不把 router / retrieval / generation 混成一个分数。
4. 每个正式 runner 都必须通过统一 report 输出接入 G05，而不是让测试集或 details 直接进入 scorecard。

## 续跑顺序

每次继续时读取：

```text
dataset_build_state.yaml
00_dataset_build_protocol.md
04_runner_adapter_and_report_output.md
current_stage 对应文档
当前阶段列出的 source files
```

只有当前阶段需要时，才读取：

```text
docs/eval_goals/artifacts/G03_eval_contract_v1.md
docs/eval_goals/artifacts/G05_project_scorecard_v1.md
docs/eval_goals/artifacts/G06_dataset_creation_rules_v1.md
```

## 状态更新规则

每完成一个 stage，必须更新 `dataset_build_state.yaml`：

- `current_stage`
- `completed_stages`
- `artifacts`
- `last_verified`
- `decision_log`
- `next_action`

## 全局必读文档

无论当前 stage 是 D01、D02 还是 D03，只要要生成数据、实现 runner、运行评测或写报告，都必须读取：

```text
docs/eval_dataset_build/04_runner_adapter_and_report_output.md
```

原因：

- D01/D02/D03 定义各自的数据集和指标。
- D04 定义这些数据和指标如何通过 runner adapter、score、`eval_report_v1` 进入 G05。
- 如果跳过 D04，runner 可能能跑，但结果不能稳定进入 main scorecard。

## 数据写入规则

未到 implementation stage 前，只能创建 docs。

允许写入数据文件时，必须满足：

- schema 已定义
- source path 已定义
- split 已定义
- ratio constraint 已定义
- contamination rule 已定义
- verification command 已定义
- no-hidden policy 已明确

## Report 写入规则

测试集不能直接流入 G05。正式链路必须是：

```text
eval_case_v1 dataset
-> runner adapter
-> prediction / trace
-> score
-> eval_report_v1
-> G05 scorecard ingestion
```

每个正式 runner 至少输出：

```text
manifest.yaml
predictions.jsonl
scores.jsonl
details.jsonl
report.yaml 或 report.json
```

其中只有 `report.yaml/json` 是 G05 的直接输入。`details.jsonl`、`predictions.jsonl`、`scores.jsonl` 是可追溯证据，不直接聚合进主 scorecard。

统一 report 必须包含：

- `schema_version`
- `run_id`
- `result_type`
- `track`
- `domain_set_id`
- `runtime_profile`
- `domain_config_dir`
- `case_set_id`
- `case_source_path`
- `prediction_path`
- `score_path`
- `metrics[].metric_name`
- `metrics[].metric_type`
- `metrics[].gate_status`
- `metrics[].owner_layer`
- `metrics[].source_path`

## 命名规则

未来数据集建议命名：

```text
data/eval/aligned_router_eval_dev_v1.jsonl
data/eval/aligned_router_eval_boundary_candidate_v1.jsonl
data/eval/aligned_oracle_generation_dev_v1.jsonl
```

未来报告建议命名：

```text
reports/experiments/aligned_router_eval_v1/
reports/experiments/aligned_runtime_retrieval_v1/
reports/experiments/aligned_generation_oracle_v1/
```

每个报告目录建议包含：

```text
manifest.yaml
predictions.jsonl
details.jsonl
scores.jsonl
report.yaml
```

## 禁止事项

- 不创建 hidden set。
- 不把 generated / synthetic case 直接标成 heldout 或 hidden。
- 不把 Doc2Dial retrieval hit 当成 generation correctness。
- 不把 generation reference answer 当成 retrieval gold。
- 不把 legacy runtime case 混入 aligned runtime set。
- 不把 Codex-authored boundary case 当成 dataset-native gold。
- 不在本阶段触发训练。
- 不在本阶段自动 promotion badcase。
- 不让没有 `eval_report_v1` 的 runner 输出进入 G05 main scorecard。
- 不让不同 runner 自定义互不兼容的 metric row 字段。
