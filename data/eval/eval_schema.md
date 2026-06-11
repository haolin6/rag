# 对话评测集字段说明

当前评测集定位为 Day 2 的首版种子集，先覆盖复杂指令、多轮澄清、工具边界、知识增强和客服式回复五类样本。

## Case 字段

- `id`: 样本唯一标识。
- `query`: 当前轮用户输入。
- `dialog_history`: 历史对话，首版允许为空列表。
- `task_type`: 任务类型标签，便于按类别切分分析。
- `need_tool`: 当前样本是否应该调用工具或检索能力。
- `need_clarification`: 当前样本是否应该先追问再执行。
- `expected_tool`: 预期工具名；若不应调用工具则为空字符串。
- `expected_behavior`: 预期行为列表，用于计算步骤覆盖率。
- `expected_answer_type`: 预期回复类型。

## Prediction 字段

`src/eval/eval_runner.py` 期望预测文件为 JSONL，至少包含以下字段：

- `id`
- `predicted_need_tool`
- `predicted_need_clarification`
- `predicted_tool`
- `completed_behaviors`
- `grounded`
- `final_task_success`

可选字段：

- `response_text`
- `notes`

## 首版指标

- `instruction_following_accuracy`
  - 规则：`completed_behaviors` 覆盖率达到 0.8 及以上视为通过。
- `tool_decision_accuracy`
  - 规则：`predicted_need_tool` 与 `need_tool` 一致。
- `clarification_accuracy`
  - 规则：`predicted_need_clarification` 与 `need_clarification` 一致。
- `tool_selection_accuracy`
  - 规则：在应调用工具的样本中，`predicted_tool` 与 `expected_tool` 一致。
- `step_completeness`
  - 规则：`completed_behaviors` 与 `expected_behavior` 的平均覆盖率。
- `grounded_response_rate`
  - 规则：对要求 grounded 的样本，`grounded=true` 的比例。
- `final_task_success_rate`
  - 规则：`final_task_success=true` 的比例。

## 使用建议

- 首版先用规则评测，尽快跑通回归闭环。
- 等到对话数据量和输出样式稳定后，再增加 LLM judge 层。
- `task_type` 和失败样本最好同步沉淀到错误 taxonomy 文档，方便后续分析。
