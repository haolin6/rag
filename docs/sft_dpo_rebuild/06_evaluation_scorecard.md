# S06 统一评测与 Scorecard

```yaml
stage_id: S06_evaluation_scorecard
status: planned
depends_on: [S04_sft_training, S05_dpo_training]
output_report: reports/experiments/aligned_sft_dpo_rebuild/S06_evaluation_scorecard/report.md
```

## 1. 目标

用同一份 aligned oracle generation dev set 对比：

- `base`
- `old_sft`
- `old_dpo`
- `new_sft`
- `new_dpo`

核心是判断新数据分布是否修复了旧 SFT/DPO 的分布错配问题。

## 2. 输入

正式评测集：

```text
data/eval/aligned_oracle_generation_dev_v1.jsonl
```

旧模型：

```text
saves/qwen3-4b/doc2dial-studentaid-lora-sft-round4-boosters-v1
saves/qwen3-4b/preference-dpo-v2-from-studentaid-round4
```

新模型：

```text
saves/qwen3-4b/aligned-4domain-oracle-sft-v1
saves/qwen3-4b/aligned-4domain-oracle-sft-dpo-v1
```

## 3. 输出

建议输出：

- `reports/experiments/aligned_sft_dpo_rebuild/S06_evaluation_scorecard/predictions/base_predictions.jsonl`
- `reports/experiments/aligned_sft_dpo_rebuild/S06_evaluation_scorecard/predictions/old_sft_predictions.jsonl`
- `reports/experiments/aligned_sft_dpo_rebuild/S06_evaluation_scorecard/predictions/old_dpo_predictions.jsonl`
- `reports/experiments/aligned_sft_dpo_rebuild/S06_evaluation_scorecard/predictions/new_sft_predictions.jsonl`
- `reports/experiments/aligned_sft_dpo_rebuild/S06_evaluation_scorecard/predictions/new_dpo_predictions.jsonl`
- `reports/experiments/aligned_sft_dpo_rebuild/S06_evaluation_scorecard/comparison.csv`
- `reports/experiments/aligned_sft_dpo_rebuild/S06_evaluation_scorecard/report.json`
- `reports/experiments/aligned_sft_dpo_rebuild/S06_evaluation_scorecard/report.md`

## 4. 指标

| Metric | 中文名 | 用途 |
|---|---|---|
| `aligned_grounded_correct_rate` | 对齐有依据正确率 | 总体生成正确性 |
| `completion_rate` | 完整回答率 | 可回答任务是否答全 |
| `unsupported_claim_rate` | 无依据声明率 | 幻觉/越权风险 |
| `multi_snippet_fusion_rate` | 多片段融合率 | 多证据整合能力 |
| `insufficient_info_refusal_rate` | 信息不足拒答率 | 信息不足边界 |
| `clarification_appropriateness` | 澄清适当率 | 条件缺失时能否先问 |

## 5. 归因切片

必须按以下维度切片：

- domain：`dmv / ssa / studentaid / va`
- category：`direct_grounded / insufficient_info / clarification / multi_snippet_completion`
- old vs new：旧训练分布模型和新训练分布模型
- SFT vs DPO：DPO 是否破坏 SFT 能力

## 6. 验收标准

S06 分两层验收。

### 6.1 评测执行完成

Pass 条件：

- 五个模型的 prediction 文件都存在，且 case 数和 formal dev 一致。
- 每个 prediction 都能被 scorer 读取。
- `comparison.csv` 包含 `base / old_sft / old_dpo / new_sft / new_dpo` 五行。
- 六个核心指标都存在。
- domain/category 切片都输出。
- `manual_spotcheck_24.md` 完成。

如果这些不满足，S06 不能 claim 任何模型结论。

### 6.2 模型质量通过

最低通过：

- `new_sft.aligned_grounded_correct_rate >= old_sft + 0.10`
- `new_sft.completion_rate >= old_sft + 0.10`
- `new_sft.unsupported_claim_rate <= old_sft + 0.03`
- `new_dpo.aligned_grounded_correct_rate >= new_sft - 0.03`
- `new_dpo.unsupported_claim_rate <= new_sft + 0.03`
- `new_dpo.insufficient_info_refusal_rate >= new_sft` 或 `new_dpo.clarification_appropriateness >= new_sft`

目标通过：

- `new_sft.aligned_grounded_correct_rate >= base`
- `new_sft.completion_rate >= base`
- `new_dpo` 在 `insufficient_info_refusal_rate` 或 `clarification_appropriateness` 上优于 `new_sft`，且 groundedness 不明显下降。

如果最低通过失败，也要输出 fail report。fail report 不是失败产物，而是下一轮数据回流的依据。

## 7. 人工抽检

自动 scorer 之后必须做最小人工抽检：

- 24 条样本。
- 每个 domain 6 条。
- 每个 category 至少 4 条。
- 覆盖 new_sft 比 base 好、new_sft 比 base 差、new_dpo 比 new_sft 差三类 case。

抽检输出：

```text
reports/experiments/aligned_sft_dpo_rebuild/S06_evaluation_scorecard/manual_spotcheck_24.md
```

## 8. 阶段报告必须包含

- comparison table。
- 指标是否过 gate。
- domain/category failure slices。
- 典型 bad cases。
- 对用户面试表达可用的结论。
- 下一轮数据回流建议。
- `evaluation_execution_pass`。
- `model_quality_pass`。
- `stage_result`、`advance_next_stage=false`、`next_goal_prompt`。

## 9. 可能结论模板

如果 new SFT 明显提升：

> 旧 SFT/DPO 低于 base 的主要原因是训练/评测分布错配；四域英文 oracle evidence SFT 后，模型恢复了 aligned generation 能力。

如果 new DPO 提升边界但略降 completion：

> DPO 对 scope control 有收益，但会压缩回答完整性，后续需要提高 completion 类 chosen 的占比，或降低 DPO epoch。

如果 new SFT 仍不如 base：

> 分布对齐不是唯一问题，下一步要检查 SFT answer 构造质量、reference answer 是否过模板化、LoRA 超参和 prompt mismatch。
