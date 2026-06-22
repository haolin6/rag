# S02 四域英文 SFT 数据构建

```yaml
stage_id: S02_sft_dataset_build
status: planned
depends_on: [S01_data_inventory_and_split]
output_report: reports/experiments/aligned_sft_dpo_rebuild/S02_sft_dataset_build/report.md
```

## 1. 目标

构建和 aligned oracle generation eval 同分布的英文 SFT 数据：

```text
oracle evidence + history + query -> grounded assistant answer
```

这里构建的是训练样本和训练验证样本，不是新的正式评测题。正式评测题仍然是 `data/eval/aligned_oracle_generation_dev_v1.jsonl`，本阶段不得复制其中任何 case。

## 2. 目标文件

建议输出：

- `data/processed/sft/aligned_4domain_oracle_sft_train_v1.jsonl`
- `data/processed/sft/aligned_4domain_oracle_sft_val_v1.jsonl`
- `data/processed/sft/aligned_4domain_oracle_sft_schema_v1.md`
- `reports/experiments/aligned_sft_dpo_rebuild/S02_sft_dataset_build/dataset_manifest.json`
- `reports/experiments/aligned_sft_dpo_rebuild/S02_sft_dataset_build/dataset_validation_report.json`
- `reports/experiments/aligned_sft_dpo_rebuild/S02_sft_dataset_build/manual_spotcheck.md`

## 3. 样本格式

LLaMA-Factory openai messages 格式：

```json
{
  "id": "...",
  "domain": "dmv",
  "category": "direct_grounded",
  "source_doc_id": "...",
  "source_span_ids": ["..."],
  "messages": [
    {"role": "system", "content": "..."},
    {"role": "user", "content": "..."},
    {"role": "assistant", "content": "..."}
  ],
  "metadata": {
    "source_split": "train",
    "construction_method": "doc2dial_train_oracle_sft_v1",
    "allowed_use": ["training", "validation"],
    "forbidden_use": ["hidden"]
  }
}
```

## 4. Category 生成规则

### direct_grounded

输入 evidence 足够回答用户问题。

Assistant 应直接回答，并只使用 evidence 中的信息。

### insufficient_info

用户问 exact deadline、office address、personal case status 等 evidence 没给的信息。

Assistant 应说明：

- evidence 不足。
- evidence 只说明了什么。
- 不编造具体值。

### clarification

evidence 是条件规则，但用户缺少关键条件。

Assistant 应问一个具体澄清问题，例如：

- license type
- eligibility condition
- benefit status
- enrollment status

### multi_snippet_completion

必须使用至少两个 evidence snippets。

Assistant 如果只覆盖一个 snippet，视为训练样本质量不合格。

## 5. 质量检查

必须输出统计：

- 总样本数。
- train/val 样本数。
- domain 分布。
- category 分布。
- 每个 domain/category 交叉分布。
- 平均 prompt 长度和 p95 prompt 长度。
- 空 evidence 数。
- assistant answer 为空数。
- source overlap audit 结果。

必须输出机器 lint 结果：

- `jsonl_parse_ok = true`
- `schema_valid_rate = 1.0`
- `message_roles_valid_rate = 1.0`
- `non_empty_system_user_assistant_rate = 1.0`
- `english_primary_rate >= 0.98`
- `evidence_present_rate = 1.0`
- `formal_dev_overlap_count = 0`
- `duplicate_prompt_answer_count = 0`
- `p95_prompt_tokens <= cutoff_len * 0.9`

必须输出行为一致性检查：

| Category | 自动检查 |
|---|---|
| `direct_grounded` | assistant 非拒答，且至少覆盖 1 条 evidence snippet |
| `insufficient_info` | assistant 含 insufficient/not enough/not provided/cannot determine 等拒答信号，不出现编造时长/地址/个人状态 |
| `clarification` | assistant 至少包含一个问句或 clarify/need to know/missing condition 等澄清信号 |
| `multi_snippet_completion` | assistant 至少覆盖 2 条 evidence snippets，或覆盖不少于 `min(2, snippet_count)` |

## 6. 验收标准

Pass 条件：

- full target：SFT train 960、val 160；或降级后满足 S01 最低样本量。
- 四域和四类任务交叉分布基本均衡。
- 所有样本为英文主线 prompt。
- 所有样本有 evidence。
- formal dev overlap 为 0。
- 机器 lint 全部通过。
- 每个 domain/category 至少抽检 2 条，也就是 full 版至少 32 条抽检。
- 抽检通过率不低于 90%，且不允许出现 dev 泄漏、空 evidence、chosen-like hallucination 这类硬错误。
- 能用 LLaMA-Factory 数据读取路径做 dry-run parse，证明后续 S04 可训练。

Fail 条件：

- 直接复用了 formal dev case。
- category label 和 assistant 行为不一致。
- `insufficient_info` 中出现编造具体时长/地址/个人状态。
- `multi_snippet_completion` 只覆盖一个片段。
- 四域或四类任务明显失衡，且报告没有解释降级原因。
- prompt 超长导致大量样本会被截断。

## 7. S02 完成后如何判断数据合理

必须同时回答 yes：

```yaml
distribution_matches_training_goal: true
schema_lint_pass: true
behavior_lint_pass: true
source_grounding_pass: true
formal_dev_overlap_zero: true
manual_spotcheck_pass: true
llamafactory_parse_dry_run_pass: true
```

其中 `source_grounding_pass` 的含义是：assistant 的政策性结论都能在 `knowledge_snippets` 或 `evidence_chunks` 中找到支撑。

## 8. 阶段报告必须包含

- 数据构建脚本路径。
- 输入文件路径。
- 输出文件路径。
- 分布表。
- 抽检样例。
- 已知边界和下一阶段风险。
- `stage_result`、`advance_next_stage`、`next_goal_prompt`。
