# Preference Data v2 Summary

## 目标

把原来的 `preference_data_v1` 从 `30` 条扩到更适合小规模偏好实验的版本，并补齐原来相对薄弱的维度：

- `directionality`
- `completion`
- `clarification_precision`
- `tool_boundary`
- `politeness`
- `structure`

## 数据规模

- v1 原始样本：`30`
- v2 新增样本：`36`
- v2 总样本：`66`

## domain 分布

- `generic_customer_service`: `4`
- `studentaid`: `62`

## scenario_type 分布

- `actionability`: `3`
- `anti_hallucination`: `1`
- `clarification_precision`: `10`
- `clarity`: `2`
- `complaint_support`: `2`
- `completion`: `7`
- `concise_grounded`: `2`
- `contrastive_grounding`: `2`
- `directionality`: `3`
- `empathy`: `6`
- `grounded_direct_answer`: `3`
- `knowledge_insufficient`: `11`
- `no_tool_rewrite`: `1`
- `politeness`: `3`
- `structure`: `2`
- `structured_response`: `1`
- `tool_boundary`: `6`
- `uncertainty_with_next_step`: `1`

## preference_dimensions 分布

- `actionability`: `16`
- `anti_hallucination`: `18`
- `clarification_precision`: `13`
- `clarity`: `7`
- `completion`: `13`
- `conciseness`: `6`
- `directionality`: `4`
- `directness`: `1`
- `empathy`: `9`
- `groundedness`: `27`
- `instruction_following`: `2`
- `politeness`: `5`
- `structure`: `3`
- `tool_boundary`: `9`

## 这次扩充的重点

1. 不再只补 `knowledge_insufficient`
2. 有意识增加“主结论 + 次级信息”“最早/最晚”“不符合但仍可”的 pair
3. 增加更多 `tool_boundary` 样本，避免后面工具策略和风格偏好脱节
4. 增加 `structure / clarity / politeness`，让偏好对齐不只盯 groundedness

## 当前建议

- `preference_data_v1.jsonl`
  - 保留为最初版偏好数据
- `preference_data_v2.jsonl`
  - 作为当前推荐的偏好训练候选数据
- 这份 v2 依然不算“大规模偏好数据”，但已经比 v1 更适合做一轮小型 DPO / ORPO / rerank 实验
