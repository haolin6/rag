# SFT/DPO Rebuild 执行协议

```yaml
stage_id: S00
status: planned
purpose: keep each goal-mode run scoped, auditable, and resumable
```

## 1. 执行原则

每次 Codex goal mode 只推进一个阶段，除非该阶段文档明确允许继续下一阶段。

阶段推进顺序固定：

```text
S01 -> S02 -> S03 -> S04 -> S05 -> S06
```

禁止跳过数据审计直接训练。

## 2. 每阶段开始前

必须先读：

- `docs/sft_dpo_rebuild/sft_dpo_rebuild_spec_zh.md`
- `docs/sft_dpo_rebuild/sft_dpo_rebuild_state.yaml`
- 当前 stage 文档

然后确认：

- 当前 stage 是否等于 state 文件里的 `current_stage`。
- 上一阶段是否已经有 report。
- 输入文件是否存在。
- 是否会写入训练数据、配置、模型输出或评测报告。

## 3. 每阶段结束时

必须输出：

```text
reports/experiments/aligned_sft_dpo_rebuild/<stage_id>/report.md
```

如果有结构化统计，还要输出：

```text
reports/experiments/aligned_sft_dpo_rebuild/<stage_id>/summary.json
```

如果阶段产出数据集，还要输出：

```text
reports/experiments/aligned_sft_dpo_rebuild/<stage_id>/dataset_manifest.json
```

每个阶段报告还必须有固定结尾：

```yaml
stage_result: pass | fail | blocked
advance_next_stage: true | false
state_update_required: true | false
next_stage: ...
next_goal_prompt: "..."
```

这几个字段用于 goal mode 连续执行。没有这些字段时，不允许自动推进下一阶段。

## 4. State 更新规则

阶段 pass 后才能更新：

- `completed_stages`
- `current_stage`
- `artifacts.<stage_id>`
- `updated_at`

阶段 pass 只表示“本阶段产物可被下一阶段消费”，不等于最终质量成功。训练阶段尤其要区分：

- `training_artifact_pass`：训练跑通、adapter 完整、能加载、能最小推理。
- `model_quality_pass`：只有 S06 统一评测过 gate 后才能 claim。

阶段 fail 时：

- 不推进 `current_stage`
- 写清 failure reason
- 给出可执行修复项

阶段 blocked 时：

- 写清 blocker
- 写清需要用户提供的东西或外部条件

## 5. 污染控制

以下 case 不能进入训练：

- `aligned_oracle_generation_dev_v1`
- `aligned_router_eval_dev_v1`
- 任何 `forbidden_use` 含 `training` 的 case
- 任何 formal dev/test case 的原始 prompt、reference answer、case_id、parent_case_id 直接复制版本

训练数据构建必须输出 overlap audit：

- 按 `case_id` 检查。
- 按 `parent_case_id` 检查。
- 按 `source_dialogue_id + turn_id` 检查。
- 按 `source_doc_id + source_span_ids + query normalized hash` 检查。

overlap audit 必须是机器可读 JSON，至少包含：

```yaml
checked_against:
  - aligned_oracle_generation_dev_v1
  - aligned_router_eval_dev_v1
overlap_counts:
  case_id: 0
  parent_case_id: 0
  source_turn: 0
  normalized_prompt_hash: 0
decision: pass | fail
```

## 6. Claim 边界

可以 claim：

- 某阶段完成了数据构建、训练或评测。
- 某模型在某个固定 dev set 上某指标提升。
- 当前结论只适用于离线 aligned oracle evidence generation。

不能 claim：

- 线上可用。
- 四域真实用户泛化已经解决。
- 自动 scorer 等价人工专家评审。
- DPO 必然优于 SFT。
- loss 降低等于回答质量提升。

## 7. 最小验收资产

每个阶段都要尽量产出可复查资产，而不是只写自然语言报告：

| Stage | 必须有的机器可读资产 |
|---|---|
| S01 | `source_inventory.json`, `split_plan.json`, `overlap_audit.json` |
| S02 | `dataset_manifest.json`, `dataset_validation_report.json`, `manual_spotcheck.md` |
| S03 | `dataset_manifest.json`, `pair_validation_report.json`, `manual_spotcheck.md` |
| S04 | `training_summary.json`, `artifact_check.json`, `sanity_predictions.jsonl` |
| S05 | `training_summary.json`, `artifact_check.json`, `sanity_predictions.jsonl` |
| S06 | `comparison.csv`, `report.json`, `manual_spotcheck_24.md` |
