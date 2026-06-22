# S01 数据盘点与切分

```yaml
stage_id: S01_data_inventory_and_split
status: planned
depends_on: []
output_report: reports/experiments/aligned_sft_dpo_rebuild/S01_data_inventory_and_split/report.md
```

## 1. 目标

本阶段只回答一个问题：

```text
哪些数据可以用于训练，哪些只能用于评测，以及 train/validation 如何切分才能不污染正式 dev。
```

不在本阶段生成最终 SFT/DPO 训练文件。

## 2. 输入

允许读取：

- `data/raw/doc2dial/doc2dial_dial_train.json`
- `data/raw/doc2dial/doc2dial_doc.json`
- `data/eval/aligned_oracle_generation_dev_v1.jsonl`
- `data/eval/aligned_oracle_generation_dev_v1_schema.md`
- 旧 SFT/DPO 文件，仅用于统计和归因

旧训练数据统计要复核：

- `data/processed/sft/sft_grounded_doc2dial_studentaid_messages_with_negatives_and_boosters_round4_v1.jsonl`: 224 条。
- `data/preference/preference_data_v2_dpo_openai.jsonl`: 66 条。
- `data/eval/aligned_oracle_generation_dev_v1.jsonl`: 96 条。

## 3. 输出

必须输出：

- `reports/experiments/aligned_sft_dpo_rebuild/S01_data_inventory_and_split/report.md`
- `reports/experiments/aligned_sft_dpo_rebuild/S01_data_inventory_and_split/source_inventory.json`
- `reports/experiments/aligned_sft_dpo_rebuild/S01_data_inventory_and_split/split_plan.json`
- `reports/experiments/aligned_sft_dpo_rebuild/S01_data_inventory_and_split/overlap_audit.json`

## 4. 切分要求

第一版建议：

| Dataset | Train | Validation |
|---|---:|---:|
| SFT | 960 | 160 |
| DPO | 480 | 80 |

如果 train split 某些 domain/category 不足，允许降级，但必须满足：

- 四域都覆盖。
- 四类 generation behavior 都覆盖。
- 每个 domain/category 在 SFT train 中不少于 20 条。
- 每个 domain 在 DPO train 中不少于 40 pair。

## 5. 去污染检查

必须检查 train/val 候选和 formal dev 的 overlap：

- `case_id`
- `parent_case_id`
- `source_dialogue_id + turn_id`
- `source_doc_id + source_span_ids + normalized_query_hash`
- normalized prompt text hash

只要发现 overlap，候选样本必须剔除或改为审计样本，不进入训练。

## 6. 验收标准

Pass 条件：

- 数据源和禁用源列清楚。
- 四域可构建样本量统计清楚。
- train/validation/dev 边界清楚。
- 输出 split plan。
- 报告写明旧 SFT/DPO 分布错配的证据。
- `source_inventory.json` 至少包含每个 domain 的 train dialogue 数、train turn 数、可取 evidence turn 数。
- `split_plan.json` 至少包含目标样本数、最低可接受样本数、实际候选样本数、降级策略。
- `overlap_audit.json` 中 formal dev overlap 全部为 0。
- 明确 S02/S03 可以使用的 source key，例如 `source_dialogue_id`、`turn_id`、`doc_id`、`span_ids`。
- 明确 S02/S03 不能使用的字段，例如 formal dev 的 `case_id`、`reference_answer`、`query` 直接文本。

Fail 条件：

- 无法确认 source split。
- 无法防止 dev 泄漏。
- 某个 domain 完全没有可用训练来源。
- 无法为任一 domain/category 给出最低候选量。
- split plan 没有固定随机种子或可复现排序规则。

## 7. S01 完成后如何判断可以进入 S02/S03

必须同时满足：

```yaml
stage_result: pass
advance_next_stage: true
next_stage: S02_sft_dataset_build
source_inventory_complete: true
split_plan_complete: true
overlap_audit_pass: true
minimum_candidate_counts_met: true
```

## 8. 边界条件

本阶段不能修改：

- `data/llamafactory/dataset_info.json`
- `configs/llamafactory/*`
- `saves/*`
- 任何正式 eval dev 文件
