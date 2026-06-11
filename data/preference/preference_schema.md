# Preference Data 字段说明

这份数据用于补齐 Day 5 的偏好对齐模块，目标不是复刻大规模 DPO 数据，而是先做一份：

- 可解释
- 可审阅
- 可转训练格式
- 贴近当前项目失败模式

的 pairwise preference 数据。

## 当前版本

- `preference_data_v1.jsonl`
  - `30` 条，首版偏好数据
- `preference_data_v2.jsonl`
  - `66` 条，当前推荐的偏好训练候选数据

两版都以 `studentaid` 为主，并保留少量 `generic_customer_service` 样本用于补“拟人沟通 / 客服式表达”。

## Case 字段

- `id`
  - 样本唯一标识
- `domain`
  - 当前场景域，如 `studentaid` 或 `generic_customer_service`
- `scenario_type`
  - 用于按错误模式或偏好目标分桶
- `user_query`
  - 当前用户问题
- `dialog_history`
  - 历史对话，首版允许为空列表
- `knowledge_snippets`
  - 当前偏好判断所依赖的知识片段；若无外部知识，可为空列表
- `response_a`
  - 候选回复 A
- `response_b`
  - 候选回复 B
- `preferred`
  - 首版取值为 `A` 或 `B`
- `chosen`
  - 优选回复文本，便于后续直接转成 DPO / ORPO 格式
- `rejected`
  - 非优选回复文本
- `preference_dimensions`
  - 当前偏好判断涉及的维度列表
- `reason`
  - 为什么这一条更好
- `source_type`
  - 当前统一为 `rule_authored`

## 主要偏好维度

- `groundedness`
- `anti_hallucination`
- `clarification_precision`
- `completion`
- `directionality`
- `empathy`
- `politeness`
- `conciseness`
- `actionability`
- `structure`
- `tool_boundary`

## 设计原则

1. 先贴当前项目真实短板
   - 误拒答
   - 编造细节
   - 澄清不准
   - 多片段不完整
   - 风格不够客服
2. 尽量一条样本只突出 1 到 2 个主偏好维度
3. 允许保留少量 generic customer service 样本
   - 用来补“情绪安抚 / 客服式表达”
4. `chosen` / `rejected` 已经同步写好
   - 后续转换训练格式时不需要再次判标签

## 后续可直接转换的方向

- pairwise judge / rerank
- DPO / ORPO 训练
- SFT 风格正样本抽取

## 当前限制

- 即使是 `v2`，规模也仍然偏小，不能当成完整偏好训练集
- 当前主要服务于：
  - 面试表达
  - 项目闭环完整性
  - 小规模对齐实验准备
