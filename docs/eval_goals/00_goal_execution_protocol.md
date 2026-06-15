# Goal Execution Protocol

本文件定义 Codex 在本项目中持续执行 eval rebuild spec 的工作方式。

## 执行模型

采用单主 agent 模式。

```yaml
execution_model: single_main_agent_with_bounded_subagents
main_agent_owns:
  - global_state
  - active_goal
  - runtime_alignment_gate
  - schema_compatibility
  - acceptance_decision
  - state_update
subagents_allowed_for:
  - read_only_analysis
  - module_specific_risk_review
  - checklist_generation
  - proposal_draft
subagents_forbidden_from:
  - changing_runtime
  - defining_incompatible_schema
  - promoting_badcase_to_regression_or_training
  - mixing_legacy_and_aligned_results
  - declaring_project_scorecard_pass
```

## 上下文读取顺序

每次执行必须先恢复状态，而不是凭对话记忆继续。

读取顺序：

1. `AGENTS.md`
2. `docs/eval_goals/eval_goal_state.yaml`
3. `docs/eval_goals/00_goal_execution_protocol.md`
4. `current_goal` 对应的 goal 文档
5. 当前 goal 文档列出的 `files_to_read`

只有当前 goal 文档要求时，才读取主 spec 的相关章节。

## 单轮执行循环

每个 goal 都按以下 loop 执行：

```text
restore_state
-> read_current_goal
-> verify_entry_condition
-> inspect_required_files
-> propose_minimal_plan
-> execute_allowed_changes_only
-> run_verification
-> evaluate_acceptance
-> update_state
-> stop_or_advance
```

任何时候只能有一个 `current_goal`。

## Goal 文档必须包含的字段

每个 goal 文档必须显式写清：

```yaml
goal_id:
objective:
entry_condition:
files_to_read:
allowed_changes:
forbidden_changes:
tasks:
verification_commands:
acceptance_criteria:
exit_condition:
blocker_conditions:
state_update:
next_goal:
```

如果这些字段缺失，先补文档，不直接实现。

## 状态更新规则

`docs/eval_goals/eval_goal_state.yaml` 是续跑的唯一状态入口。

每次完成或阻塞一个 goal 后，必须更新：

- `current_goal`
- `active_goal.status`
- `completed_goals`
- `last_verified`
- `open_blockers`
- `decision_log`
- `next_action`

如果只是做了探索但没有满足验收，不得把 goal 标记为 completed。

## 结果命名规则

所有 formal report、scorecard、badcase pool 必须带 track 信息。

推荐命名：

```text
<track>_<goal>_<artifact>_<version>.<ext>
```

示例：

```text
doc2dial_aligned_G04_mini_scorecard_v1.md
legacy_curated_G04_smoke_trace_v1.jsonl
doc2dial_aligned_badcase_inbox_v1.jsonl
```

## Runtime Alignment Gate

在 `G02_runtime_alignment_gate` 完成前，禁止：

- 生成 aligned formal baseline。
- 生成 aligned project scorecard。
- promotion badcase 到 aligned regression。
- 把 legacy result 和 aligned result 画成同一条提升曲线。

允许：

- 做静态盘点。
- 设计 schema。
- 写 contract。
- 跑 smoke。
- 标注 legacy result。

## Badcase 回流边界

badcase 的最早状态是 inbox，不是训练数据。

必须先具备：

- raw trace
- failure_tags
- owner_layer
- source_check_status
- case_family_id 或无法归并说明
- promotion decision

禁止：

- 自动把所有 badcase 加入 regression。
- 自动把 badcase 加入 SFT/DPO。
- 把 heldout/hidden 的 failure 直接变成训练样本。
- 跨 runtime track 合并 badcase pool。

## Blocker 处理

遇到 blocker 时，不要绕过边界继续做。

应更新 state：

```yaml
active_goal:
  status: blocked
open_blockers:
  - blocker_id:
    description:
    blocking_goal:
    required_decision:
next_action:
```

只有 blocker 被解决后，才能继续当前 goal 或切换 goal。

## 退出标准

一个 goal 完成必须同时满足：

- 所有 `acceptance_criteria` 已验证。
- 验证命令或人工检查结果被记录。
- 产物路径明确。
- 没有违反 `forbidden_changes`。
- `eval_goal_state.yaml` 已更新。

