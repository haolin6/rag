# Eval Goals Execution Layer

这个目录是 `docs/eval_system_rebuild_spec_zh.md` 的执行层。

主 spec 负责定义评测体系的全局设计和边界；本目录负责让 Codex 在 goal 模式下可以按小目标持续推进，并且在上下文压缩后能恢复当前状态。

## 执行入口

每次继续执行时，优先读取：

1. `AGENTS.md`
2. `docs/eval_goals/eval_goal_state.yaml`
3. `docs/eval_goals/00_goal_execution_protocol.md`
4. 当前 `current_goal` 对应的 goal 文档
5. 当前 goal 文档里的 `files_to_read`

不要默认读取完整主 spec。只有当前 goal 明确需要全局背景时，才读取 `docs/eval_system_rebuild_spec_zh.md` 的相关章节。

## Goal 顺序

| Order | Goal ID | Document | Purpose |
| --- | --- | --- | --- |
| 0 | protocol | `00_goal_execution_protocol.md` | 规定 Codex 如何续跑、验收、更新状态 |
| 1 | `G01_inventory_boundary_freeze` | `01_inventory_boundary_freeze.md` | 冻结当前 eval 资产、legacy/aligned 边界和不可混用规则 |
| 2 | `G02_runtime_alignment_gate` | `02_runtime_alignment_gate.md` | 把 formal eval 的 runtime 域集合对齐到 Doc2Dial gold domains |
| 3 | `G03_eval_contract_schema` | `03_eval_contract_schema.md` | 定义统一 case/prediction/trace/score/manifest 契约 |
| 4 | `G04_thin_vertical_slice` | `04_thin_vertical_slice.md` | 用 aligned runtime 跑通最小 case -> prediction -> trace -> score -> report |
| 5 | `G05_report_scorecard` | `05_report_scorecard.md` | 汇总现有和新增 report，形成可追溯 scorecard |
| 6 | `G06_data_gap_badcase_inbox` | `06_data_gap_badcase_inbox.md` | 补最小数据缺口，建立 badcase inbox 和回流边界 |
| 7 | `G07_langgraph_eval_flow` | `07_langgraph_eval_flow.md` | 只把 LangGraph 用于 eval orchestration 和 badcase routing |

## 恢复提示词

以后可以这样启动：

```text
按 docs/eval_goals/eval_goal_state.yaml 的 current_goal 继续执行。
只读取 AGENTS.md、eval_goal_state.yaml、00_goal_execution_protocol.md、当前 goal 文档，以及当前 goal 文档明确列出的文件。
不要推进到下一个 goal，除非当前 goal 的 acceptance_criteria 全部满足并已更新 state。
```

## 全局硬边界

- `doc2dial_aligned_runtime` 的主域集合是 `dmv / ssa / studentaid / va`。
- `legacy_curated_runtime` 的历史 demo 域集合是 `studentaid / ssa / irs / medicare`。
- legacy result 和 aligned result 必须分开命名、分开 scorecard。
- runtime alignment 完成前产出的 runtime 结果只能标为 legacy 或 smoke，不能作为 aligned formal baseline。
- heldout 和 hidden case 不得直接回流训练。
- badcase 必须先进入 inbox，再 triage、source-check、归因和 promotion。
- LangGraph 第一版只用于评测编排，不作为默认 runtime。

