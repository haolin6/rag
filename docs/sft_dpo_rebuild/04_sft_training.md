# S04 四域 Aligned SFT 训练

```yaml
stage_id: S04_sft_training
status: planned
depends_on: [S02_sft_dataset_build]
output_report: reports/experiments/aligned_sft_dpo_rebuild/S04_sft_training/report.md
```

## 1. 目标

用 S02 生成的四域英文 SFT 数据训练新的 LoRA adapter，验证训练链路和分布对齐后的生成能力。

## 2. 目标配置

建议新增：

```text
configs/llamafactory/qwen3_aligned_4domain_oracle_sft_v1.yaml
```

建议 dataset key：

```text
aligned_4domain_oracle_sft_train_v1
```

建议输出：

```text
saves/qwen3-4b/aligned-4domain-oracle-sft-v1
```

## 3. 推荐参数

沿用旧 SFT 的稳定配置作为起点：

```yaml
stage: sft
finetuning_type: lora
lora_rank: 8
lora_alpha: 16
lora_target: all
template: qwen3_nothink
cutoff_len: 1536
learning_rate: 1.0e-4
num_train_epochs: 3.0
per_device_train_batch_size: 1
gradient_accumulation_steps: 8
val_size: 0.0
bf16: true
```

如果 S02 已经输出独立 validation 文件，优先使用显式 validation，而不是 LLaMA-Factory 内部随机 `val_size`。

## 4. 训练前检查

必须确认：

- GPU 环境可用。
- `models/Qwen3-4B-Instruct-2507` 存在。
- `data/llamafactory/dataset_info.json` 已添加新 dataset key。
- SFT train/val 文件存在。
- smoke run 先通过。

## 5. 验收标准

Pass 条件：

- smoke SFT 能跑通。
- full SFT 能完成训练并保存 adapter。
- train/eval loss 曲线没有明显异常。
- adapter 可被 `src/inference/run_aligned_oracle_generation_models.py` 加载。
- 至少跑一个小规模 generation sanity check。
- 输出目录存在，且至少包含 `adapter_config.json`、adapter 权重文件、训练状态或 trainer 日志。
- `adapter_config.json` 中 base model、LoRA rank/alpha 和配置文件一致。
- training summary 中 `train_loss`、`eval_loss` 为有限数值，不是 NaN/Inf。
- 训练日志能证明实际使用 GPU；如果 CPU-only，必须在报告中标为 degraded，不允许当 full training pass。
- sanity check 至少覆盖 8 条 case：四个 domain 各 2 条，并至少覆盖 `direct_grounded`、`insufficient_info`、`clarification`、`multi_snippet_completion` 四类。
- sanity predictions 输出到 `reports/experiments/aligned_sft_dpo_rebuild/S04_sft_training/sanity_predictions.jsonl`。
- artifact check 输出到 `reports/experiments/aligned_sft_dpo_rebuild/S04_sft_training/artifact_check.json`，其中 `load_ok=true`、`generate_ok=true`。

Fail 条件：

- 数据解析失败。
- 训练只在 CPU 上误跑且未说明。
- loss 为 NaN。
- adapter 保存不完整或无法加载。
- sanity generation 全为空、全重复、全中文，或明显没有遵守 oracle evidence prompt。

## 6. SFT 训练完成后到底怎么判断

S04 判断的是 `training_artifact_pass`，不是最终质量。

可以进入 S05/S06 的条件：

```yaml
smoke_train_pass: true
full_train_pass: true
adapter_files_complete: true
adapter_load_ok: true
sanity_generation_ok: true
loss_finite: true
gpu_evidence_present: true
training_artifact_pass: true
model_quality_pass: not_evaluated_until_S06
```

SFT 是否真正有效，要到 S06 看：

- 是否超过 old SFT。
- 是否追平或超过 base。
- 哪些 domain/category 提升或退化。
- 是否有 unsupported claim 上升。

## 7. 阶段报告必须包含

- 配置路径。
- dataset key。
- 训练命令。
- 环境证据：CUDA、torch、GPU。
- 训练日志摘要。
- 输出 adapter 路径。
- smoke generation 示例。
- 不能 claim 的边界。
- `training_summary.json` 路径。
- `artifact_check.json` 路径。
- `sanity_predictions.jsonl` 路径。
- `stage_result`、`advance_next_stage`、`next_goal_prompt`。
