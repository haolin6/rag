# Multi-Domain Agent 评测集字段说明

这份评测集用于验证四域 routed agent 的第一版端到端行为，重点看：

- domain 是否正确
- 是否给出 grounded response
- 引用是否来自预期官方来源
- 该澄清时是否澄清

## Case 字段

- `id`
  - 样本唯一标识
- `query`
  - 当前轮用户问题
- `dialog_history`
  - 可选历史上下文
- `expected_domain`
  - 预期命中的 domain
- `expected_need_clarification`
  - 是否应该先澄清
- `expected_source_substrings`
  - 预期 citation 里应包含的 source 片段
- `expected_final_task_success`
  - 该样本是否应被视为端到端成功

## Prediction 字段

`src/runtime/cli.py eval-agent` 产出的预测 JSONL 至少包含：

- `id`
- `predicted_domain`
- `predicted_confidence`
- `answer`
- `citations`
- `needs_clarification`
- `used_tool`
- `final_task_success`

## 指标

- `domain_accuracy`
- `grounded_answer_rate`
- `citation_support_rate`
- `clarification_accuracy`
- `final_task_success_rate`
