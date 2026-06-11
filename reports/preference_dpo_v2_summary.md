# Preference DPO v2 数据摘要

## 概览

- 源文件：`C:\Users\haolin6\Desktop\new project\data\preference\preference_data_v2.jsonl`
- 导出文件：`C:\Users\haolin6\Desktop\new project\data\preference\preference_data_v2_dpo_openai.jsonl`
- 样本数：`66`
- 格式：`openai` ranking pairwise
- 训练方式：可直接接 `LlamaFactory` 的 `stage: dpo`

## Prompt 构造

- `messages[0]`：统一 system prompt，约束 groundedness、拒答、澄清和客服式表达。
- `messages[1]`：把历史对话、知识片段和当前问题拼成一个 user turn，避免 history 结构不一致导致 pairwise 数据失配。
- `chosen/rejected`：统一导出成 `assistant` message dict，直接映射到 pairwise 训练目标。

## 统计

- 含历史对话样本：`6`
- 含知识片段样本：`45`
- 最长 user prompt 字符数：`105`

## Domain 分布

- `generic_customer_service`: `4`
- `studentaid`: `62`

## Scenario 分布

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

## Preference 维度分布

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
