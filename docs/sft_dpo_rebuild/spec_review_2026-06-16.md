# SFT/DPO Rebuild Spec 审查结论

审查日期：2026-06-16

## 结论

这套 spec 现在可以支持 goal mode 持续推进。关键原因是每个阶段都已经具备：

- 明确输入。
- 明确输出。
- 机器可读验收资产。
- pass / fail / blocked 判定。
- 是否允许推进下一阶段的字段。
- 训练产物验收和最终模型质量验收的区分。

## 本次补强点

### 1. 执行协议

新增每阶段固定结尾：

```yaml
stage_result: pass | fail | blocked
advance_next_stage: true | false
state_update_required: true | false
next_stage: ...
next_goal_prompt: "..."
```

这样后续 Codex 不需要猜是否能继续。

### 2. 数据构建验收

SFT 数据现在要求：

- schema lint 通过。
- 四域四类分布达标。
- formal dev overlap 为 0。
- evidence 全部存在。
- category 和 answer 行为一致。
- 每个 domain/category 至少抽检 2 条。
- LLaMA-Factory dry-run parse 通过。

DPO 数据现在要求：

- chosen/rejected schema 正确。
- chosen 受 evidence 支持。
- rejected 有明确缺陷。
- preference dimension 和 pair 差异一致。
- pair 不能过于模板化或 trivially easy。
- 每个 domain 至少抽检 10 pair。
- LLaMA-Factory DPO dry-run parse 通过。

### 3. SFT 训练验收

S04 现在只判断 `training_artifact_pass`：

- smoke/full train 通过。
- adapter 文件完整。
- adapter 可加载。
- loss 是有限数值。
- 有 GPU 证据。
- 8 条 sanity generation 非异常。

SFT 是否真正变好，不在 S04 判断，必须等 S06。

### 4. DPO 训练验收

S05 现在只判断 `training_artifact_pass`：

- 从 new SFT adapter 出发。
- chosen/rejected 方向检查通过。
- DPO adapter 文件完整。
- adapter 可加载。
- reward/loss 指标有限。
- 8 条 sanity generation 非异常。

DPO 是否真的改善拒答/澄清，不在 S05 判断，必须等 S06。

### 5. 最终评测验收

S06 分成两层：

- `evaluation_execution_pass`：五个模型都跑完、prediction/scorer/comparison/spotcheck 都齐。
- `model_quality_pass`：new SFT/DPO 指标过 gate。

如果模型质量不过，也仍然要输出 fail report，用来指导下一轮数据回流。

## 仍需注意的边界

- 自动 scorer 只能作为离线评测依据，不等价人工专家评审。
- S04/S05 训练完成不能 claim 模型质量提升。
- 只有 S06 过 gate 后，才能说 new SFT/DPO 相对 old SFT/DPO 或 base 有效果。
- 不能把 formal dev 的失败 case 直接回填进训练。
- S02/S03 构建的是训练/训练验证数据，不是新的正式评测题；正式评测题仍然只有 `data/eval/aligned_oracle_generation_dev_v1.jsonl`。
