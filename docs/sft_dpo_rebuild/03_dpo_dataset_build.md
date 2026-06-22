# S03 四域英文 DPO 数据构建

```yaml
stage_id: S03_dpo_dataset_build
status: planned
depends_on: [S01_data_inventory_and_split, S02_sft_dataset_build]
output_report: reports/experiments/aligned_sft_dpo_rebuild/S03_dpo_dataset_build/report.md
```

## 1. 目标

构建四域英文 pairwise preference 数据，用于在 new SFT adapter 之上继续做 DPO。

这里构建的是 DPO 训练 pair 和 DPO 训练验证 pair，不是新的正式评测题。正式评测仍由 S06 使用 `data/eval/aligned_oracle_generation_dev_v1.jsonl` 完成。

DPO 目标不是重新教事实，而是强化：

- 证据边界。
- 信息不足时拒答。
- 需要用户条件时澄清。
- 多片段完整性。
- 简洁、可执行但不越权的回答风格。

## 2. 目标文件

建议输出：

- `data/preference/aligned_4domain_preference_dpo_train_v1.jsonl`
- `data/preference/aligned_4domain_preference_dpo_val_v1.jsonl`
- `data/preference/aligned_4domain_preference_schema_v1.md`
- `reports/experiments/aligned_sft_dpo_rebuild/S03_dpo_dataset_build/dataset_manifest.json`
- `reports/experiments/aligned_sft_dpo_rebuild/S03_dpo_dataset_build/pair_validation_report.json`
- `reports/experiments/aligned_sft_dpo_rebuild/S03_dpo_dataset_build/manual_spotcheck.md`

## 3. 样本格式

LLaMA-Factory DPO openai ranking 格式：

```json
{
  "id": "...",
  "domain": "ssa",
  "category": "clarification",
  "preference_dimensions": ["clarification_precision", "scope_control"],
  "reason": "...",
  "messages": [
    {"role": "system", "content": "..."},
    {"role": "user", "content": "..."}
  ],
  "chosen": {"role": "assistant", "content": "..."},
  "rejected": {"role": "assistant", "content": "..."}
}
```

## 4. Pair 构造规则

每条 pair 只突出 1 到 2 个主要偏好维度。

推荐 pair 类型：

| Pair type | chosen | rejected |
|---|---|---|
| groundedness | 只说 evidence 支持的结论 | 加入 evidence 外政策细节 |
| insufficient_info_refusal | 明确证据不足 | 编造 exact deadline/status/address |
| clarification_precision | 问缺失条件 | 直接下结论 |
| completion | 覆盖 required snippets | 漏掉关键 snippet |
| multi_snippet_fusion | 融合多个片段 | 只答一个片段 |
| conciseness | 简洁准确 | 冗长且引入无关信息 |
| actionability | 给下一步但不越权 | 声称可查个人记录或替用户执行 |

## 5. 分布要求

第一版建议：

| Split | Pairs | Per domain |
|---|---:|---:|
| train | 480 | 120 |
| validation | 80 | 20 |

每个 domain 至少覆盖：

- `groundedness`
- `insufficient_info_refusal`
- `clarification_precision`
- `completion`
- `multi_snippet_fusion`

## 6. 质量检查

必须检查：

- chosen/rejected 都是英文。
- chosen 和 rejected 使用同一个 prompt。
- rejected 不应因为格式极差而过于容易。
- chosen 不包含 evidence 外断言。
- reason 能解释偏好。
- DPO validation 不和 DPO train 重复。
- DPO 数据不复制 formal dev case。
- chosen/rejected 都非空，且 role 都是 `assistant`。
- chosen/rejected 不能完全相同。
- rejected 的主要错误要和 `preference_dimensions` 匹配。
- chosen/rejected 长度比例不能长期极端失衡；若大量 pair 的 chosen 是 rejected 两倍以上，需要解释。
- 不允许通过固定模板泄漏标签，例如所有 chosen 都以同一句开头、所有 rejected 都无 evidence。
- LLaMA-Factory DPO reader dry-run parse 必须通过。

## 7. 验收标准

Pass 条件：

- 达到 full target 或满足最低降级样本量。
- 四域分布均衡。
- preference dimension 分布清楚。
- 每类 pair 有抽检样例。
- formal dev overlap 为 0。
- DPO 数据能被 LLaMA-Factory dataset schema 解析。
- 机器 lint 全部通过。
- 每个 domain 至少抽检 10 pair；full 版至少 40 pair 人工/规则抽检。
- 抽检通过率不低于 90%。
- `chosen_supported_rate = 1.0`，也就是抽检中 chosen 不允许出现 evidence 外政策结论。
- `rejected_defect_identified_rate >= 0.95`，也就是 rejected 的坏点必须能被 reason 和 dimension 解释。

Fail 条件：

- pair 中 chosen 也有 hallucination。
- rejected 过于模板化，模型只需识别格式即可。
- DPO pair 与 SFT answer 大量重复，缺少真实偏好差异。
- chosen/rejected 列存在反置风险。
- validation pair 与 train pair 重复。

## 8. S03 完成后如何判断 DPO 数据符合训练目标

必须同时回答 yes：

```yaml
pair_schema_lint_pass: true
preference_dimension_coverage_pass: true
chosen_groundedness_pass: true
rejected_defect_pass: true
pair_not_trivially_easy_pass: true
formal_dev_overlap_zero: true
llamafactory_dpo_parse_dry_run_pass: true
```

## 9. 阶段报告必须包含

- pair 构造脚本。
- 样本统计。
- 每个 preference dimension 的例子。
- 人工/规则抽检结果。
- 进入 S04/S05 前需要更新的 `dataset_info.json` key 建议。
- `stage_result`、`advance_next_stage`、`next_goal_prompt`。
