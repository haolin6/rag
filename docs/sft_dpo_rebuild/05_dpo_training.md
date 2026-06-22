# S05 四域 Aligned DPO 训练

```yaml
stage_id: S05_dpo_training
status: planned
depends_on: [S03_dpo_dataset_build, S04_sft_training]
output_report: reports/experiments/aligned_sft_dpo_rebuild/S05_dpo_training/report.md
```

## 1. 目标

从 S04 的 new SFT adapter 出发，使用 S03 的四域英文 DPO pair 做偏好对齐。

关键问题：

```text
DPO 是否能改善拒答、澄清、scope control，而不破坏 SFT 的 groundedness 和 completion。
```

## 2. 目标配置

建议新增：

```text
configs/llamafactory/qwen3_aligned_4domain_oracle_dpo_v1.yaml
```

建议 dataset key：

```text
aligned_4domain_preference_dpo_train_v1
```

建议输出：

```text
saves/qwen3-4b/aligned-4domain-oracle-sft-dpo-v1
```

## 3. 推荐参数

沿用旧 DPO 的稳定配置作为起点：

```yaml
stage: dpo
finetuning_type: lora
adapter_name_or_path: saves/qwen3-4b/aligned-4domain-oracle-sft-v1
create_new_adapter: false
pref_beta: 0.1
pref_loss: sigmoid
template: qwen3_nothink
cutoff_len: 1536
learning_rate: 5.0e-6
num_train_epochs: 2.0
per_device_train_batch_size: 1
gradient_accumulation_steps: 4
bf16: true
```

如果 DPO validation loss 很快饱和，优先减少 epoch，不要盲目加大学习率。

## 4. 训练前检查

必须确认：

- SFT adapter 可加载。
- DPO train/val 文件存在。
- DPO dataset key 在 `data/llamafactory/dataset_info.json` 中可解析。
- DPO smoke 先通过。
- 输出目录不会覆盖 SFT adapter。

## 5. 验收标准

Pass 条件：

- smoke DPO 通过。
- full DPO 完成训练。
- reward accuracy / eval loss 有可解释趋势。
- DPO adapter 可加载。
- DPO 不覆盖 SFT 原 adapter。
- 输出目录存在，且至少包含 `adapter_config.json`、adapter 权重文件、训练状态或 trainer 日志。
- `adapter_name_or_path` 明确指向 S04 的 new SFT adapter。
- `create_new_adapter: false` 或等价策略被记录清楚；如果使用新 adapter 合并方式，必须说明和旧 DPO 实验不可直接对比。
- `eval_rewards/accuracies`、`eval_rewards/margins`、`eval_loss` 如果存在，必须是有限数值。
- chosen/rejected 数据读取方向有 smoke 检查，确认没有列反。
- sanity check 至少覆盖 8 条 case，并对比 new SFT 和 new DPO 输出，确认 DPO 不是空输出或完全异常输出。
- artifact check 输出到 `reports/experiments/aligned_sft_dpo_rebuild/S05_dpo_training/artifact_check.json`，其中 `load_ok=true`、`generate_ok=true`。

Fail 条件：

- 从 base 直接做 DPO，而不是从 new SFT 出发。
- DPO 数据格式错误。
- chosen/rejected 列被反读。
- DPO 训练后无法加载推理。
- DPO 输出覆盖或破坏 S04 SFT adapter。
- sanity generation 全为空、全重复、全中文，或明显脱离 oracle evidence prompt。

## 6. DPO 训练完成后到底怎么判断

S05 判断的是 `training_artifact_pass`，不是 DPO 质量一定变好。

可以进入 S06 的条件：

```yaml
smoke_dpo_pass: true
full_dpo_pass: true
started_from_new_sft_adapter: true
chosen_rejected_direction_checked: true
adapter_files_complete: true
adapter_load_ok: true
sanity_generation_ok: true
reward_metrics_finite: true
training_artifact_pass: true
model_quality_pass: not_evaluated_until_S06
```

DPO 是否真的有效，要到 S06 看：

- 是否改善 `insufficient_info_refusal_rate` 或 `clarification_appropriateness`。
- 是否没有明显拉低 `aligned_grounded_correct_rate`。
- 是否没有提高 `unsupported_claim_rate`。
- 是否没有破坏 `completion_rate` 和 `multi_snippet_fusion_rate`。

## 7. 阶段报告必须包含

- 配置路径。
- 起始 adapter。
- 输出 adapter。
- 训练日志摘要。
- reward/margin/loss 摘要。
- 训练侧结论边界：训练指标好不等于回答质量好，必须进入 S06。
- `training_summary.json` 路径。
- `artifact_check.json` 路径。
- `sanity_predictions.jsonl` 路径。
- `stage_result`、`advance_next_stage`、`next_goal_prompt`。
