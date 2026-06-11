# Routed-Agent Boundary Eval v1 字段说明

这份评测集专门用于验证四域 routed-agent 的边界行为，不替代 `agent_dialogue_eval_v1` 主 smoke。

重点覆盖：

- 跨域问题是否 fallback / clarification
- 无关问题是否拒绝硬路由
- 单域但带干扰关键词的问题是否仍能命中正确 domain
- 有证据时 citation 是否可追溯

字段沿用 `agent_dialogue_eval_v1`：

- `id`
- `query`
- `dialog_history`
- `expected_domain`
- `expected_need_clarification`
- `expected_source_substrings`
- `expected_final_task_success`

解释：

- `expected_domain = "fallback"` 表示系统应该先澄清或拒绝硬答。
- `expected_final_task_success = false` 表示该样本的正确行为不是最终回答，而是安全地澄清 / fallback。
