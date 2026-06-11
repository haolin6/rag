# Tool / No-Tool 评测集字段说明

这份评测集用于补齐 Day 7 的策略决策部分，重点不是回答内容本身，而是先判断：

- 该不该调用工具
- 该调用哪个工具
- 该不该先澄清再调用

## 工具集合

当前 v1 固定 4 个候选动作：

- `retrieve_policy`
  - 面向一般性政策、资格、流程、时间规则问题
- `query_application_status`
  - 面向 TPD 等申请流程的用户特定进度查询
- `query_loan_servicer_status`
  - 面向还款、付款、贷款服务机构状态的用户特定查询
- `handoff_human_support`
  - 面向明确人工升级、投诉、重复失败场景

如果当前问题不需要工具，则动作视为 `no_tool`。

## Case 字段

- `id`
  - 样本唯一标识
- `domain`
  - 当前默认是 `studentaid`
- `query`
  - 当前轮用户输入
- `dialog_history`
  - 历史对话或已提供上下文
- `task_type`
  - 用于按场景分桶分析
- `available_tools`
  - 当前回合候选工具列表
- `need_tool`
  - 是否应该进入工具路径
- `need_clarification`
  - 是否应先澄清缺失信息
- `expected_tool`
  - 预期工具名；不应调用工具时为空字符串
- `expected_behavior`
  - 预期策略行为列表
- `expected_answer_type`
  - 当前固定为 `routing_decision`

## Prediction 字段

`src/eval/tool_decision_eval_runner.py` 期望预测文件为 JSONL，至少包含：

- `id`
- `predicted_need_tool`
- `predicted_need_clarification`
- `predicted_tool`

可选字段：

- `predicted_action`
  - 如果未提供，runner 会自动由 `predicted_need_tool` 和 `predicted_tool` 推导
- `notes`
  - 记录策略解释或错误原因

## v1 指标

- `tool_decision_accuracy`
  - `predicted_need_tool` 与 `need_tool` 一致
- `tool_selection_accuracy`
  - 在应调用工具样本中，`predicted_tool` 与 `expected_tool` 一致
- `clarification_accuracy`
  - `predicted_need_clarification` 与 `need_clarification` 一致
- `action_accuracy`
  - 推导后的整体动作是否正确，`no_tool` 也算一个动作类
- `need_tool_precision`
  - 所有预测为“需要工具”的样本中，有多少是真的需要工具
- `need_tool_recall`
  - 所有真实需要工具的样本中，有多少被成功识别
- `unnecessary_tool_call_rate`
  - 不该调用工具却调用了工具的比例
- `missed_tool_call_rate`
  - 应调用工具却没调用工具的比例
- `wrong_tool_rate`
  - 需要工具时调错工具的比例

## v1 样本分布

- 总题数：`24`
- `policy_retrieval`: `6`
- `application_status`: `4`
- `loan_servicer_status`: `6`
- `handoff_request`: `2`
- `no_tool_*`: `6`

## 使用建议

- 先用 prompt baseline 或 rule router 产出预测 JSONL
- 再用 `src/eval/tool_decision_eval_runner.py` 跑指标
- 未来如果做 LoRA / GRPO，可继续沿用这套 v1 题集，不改题只横向比较
