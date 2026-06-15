# G07: LangGraph Eval Flow

```yaml
goal_id: G07_langgraph_eval_flow
objective: prototype LangGraph only as evaluation orchestration and badcase routing, without changing the default runtime
next_goal: null
```

## 目标

把 LangGraph 用在最适合它的地方：评测编排、状态记录、条件路由和 badcase workflow。

第一版不迁移主 runtime，不做自动修复闭环，不触发训练。

## Entry Condition

- `G06_data_gap_badcase_inbox` 已完成。
- badcase lifecycle 已有明确状态机。
- G03 eval contract 已稳定。
- G05 scorecard 能表达 owner layer 和 gate status。

## Files To Read

必读：

- `docs/eval_goals/eval_goal_state.yaml`
- `docs/eval_goals/artifacts/G03_eval_contract_v1.md`
- `docs/eval_goals/artifacts/G06_badcase_lifecycle_v1.md`
- `docs/eval_goals/artifacts/G06_badcase_triage_rubric_v1.md`
- `docs/eval_system_rebuild_spec_zh.md` 的 Phase 13

按需读取：

- existing eval runners in `src/eval/`
- runtime trace structures in `src/runtime/`
- existing review-loop outputs

## Allowed Changes

允许创建：

- `docs/eval_goals/artifacts/G07_langgraph_eval_design_v1.md`
- `docs/eval_goals/artifacts/G07_langgraph_state_schema_v1.md`
- `docs/eval_goals/artifacts/G07_badcase_routing_report_v1.md`
- eval-only LangGraph prototype code, 前提是不会被默认 runtime 调用
- `docs/eval_goals/eval_goal_state.yaml`

## Forbidden Changes

禁止：

- 把 LangGraph 接成默认 runtime。
- 自动修改数据集。
- 自动触发训练。
- 自动 promotion badcase 到 regression。
- 开放式 autonomous repair loop。
- 让 graph eval 和 classic eval 使用不同评分规则。

## Proposed Flow

第一版 graph 只表达 eval 状态流：

```text
load_case
-> run_prediction_or_load_prediction
-> score_router
-> score_retrieval
-> score_generation
-> score_review_loop
-> score_e2e
-> aggregate_score
-> route_badcase
-> write_eval_artifact
```

条件边：

```text
router_fail -> router_badcase
retrieval_miss -> retrieval_hard_candidate
unsupported_claim -> generation_or_review_badcase
citation_mismatch -> citation_badcase
tool_policy_fail -> tool_policy_badcase
safety_fail -> safety_blocker
```

## Tasks

1. 定义 graph state schema，必须兼容 G03 contract。
2. 定义每个 scorer node 的输入输出。
3. 定义 condition edge 到 badcase pool 的路由。
4. 选择 G04 thin-slice case 作为最小 graph demo。
5. 比较 classic eval 和 graph eval：
   - 同一 case
   - 同一 prediction
   - 同一 score rule
   - 同一 gate status
6. 输出 badcase routing report。

## Verification Commands

建议：

```powershell
git -c safe.directory="C:/Users/haolin6/Desktop/new project" status --short
rg -n "LangGraph|graph state|route_badcase|condition edge|default runtime|autonomous" docs/eval_goals src
```

如果实现 prototype code，必须增加只读 smoke，并证明默认 CLI/chat 路径没有依赖它。

## Acceptance Criteria

G07 只有在以下条件全部满足时才算完成：

- `G07_langgraph_eval_design_v1.md` 已创建。
- `G07_langgraph_state_schema_v1.md` 已创建。
- `G07_badcase_routing_report_v1.md` 已创建。
- graph state 兼容 G03 contract。
- graph eval 与 classic eval 在同一 case 上评分一致。
- 每条失败有 route decision。
- 没有开放式循环。
- 默认 runtime 未被替换。

## Exit Condition

如果验收通过：

```yaml
completed_goals:
  - G07_langgraph_eval_flow
current_goal: null
active_goal:
  status: completed
```

这代表第一版 eval rebuild execution loop 完成，但不代表工业级 eval platform 已建成。

## Blocker Conditions

以下情况必须阻塞：

- 评分规则在 graph 和 classic runner 中不一致。
- graph 需要修改默认 runtime 才能运行。
- badcase routing 需要自动修改数据集才能闭环。
- graph state 无法承载 run manifest 或 owner layer。

## State Update

完成后更新：

- `artifacts.langgraph_eval_report`
- `last_verified`
- `completed_goals`
- `current_goal`
- `next_action`

