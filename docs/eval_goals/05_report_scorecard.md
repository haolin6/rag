# G05: Report And Scorecard

```yaml
goal_id: G05_report_scorecard
objective: build a traceable project scorecard from aligned thin-slice artifacts and verified existing reports
next_goal: G06_data_gap_badcase_inbox
```

## 目标

把分散的 report 汇总成一份可解释、可追溯、不会混淆边界的项目级 scorecard。

第一版 scorecard 的价值是表达：

- 哪些 metric 是 gate。
- 哪些 metric 只是 diagnostic。
- 哪些 result 是 aligned formal。
- 哪些 result 是 legacy/exploratory/smoke。
- 每个失败应该回流到哪个 owner layer。

## Entry Condition

- `G04_thin_vertical_slice` 已完成。
- G04 mini scorecard 已经能从 case 追溯到 score。
- `eval_goal_state.yaml` 中没有未解决的 runtime alignment blocker。

## Files To Read

必读：

- `docs/eval_goals/eval_goal_state.yaml`
- `docs/eval_goals/artifacts/G01_eval_asset_inventory.md`
- `docs/eval_goals/artifacts/G03_eval_contract_v1.md`
- `docs/eval_goals/artifacts/G04_mini_scorecard_v1.md`

按需读取：

- `reports/round4_sft_heldout_v2_metrics.json`
- `reports/round4_sft_plus_dpo_heldout_v2_metrics.json`
- `reports/preference_eval_round4_vs_dpo_metrics.json`
- `reports/experiments/doc2dial_gold/`
- review-loop and agent dialogue reports if present

## Allowed Changes

允许创建：

- `docs/eval_goals/artifacts/G05_unified_report_template_v1.md`
- `docs/eval_goals/artifacts/G05_project_scorecard_v1.md`
- `docs/eval_goals/artifacts/G05_claim_boundary_summary_v1.md`
- 只读汇总脚本或人工汇总表
- `docs/eval_goals/eval_goal_state.yaml`

## Forbidden Changes

禁止：

- 改写历史 report。
- 把缺失指标填成 0。
- 把 exploratory result 放进 final gate。
- 把 generation heldout metric 和 retrieval hit metric 合并成一个单一总分。
- 把 legacy runtime result 写入 aligned main scorecard。
- 把 smoke result 表述为正式 baseline。

## Tasks

1. 设计 unified report template：
   - run manifest
   - dataset composition
   - metric table
   - gate status
   - blocker/warning
   - owner layer
   - claim boundary

2. 设计 scorecard 分层：
   - Router
   - Retrieval
   - Rerank
   - Generation/SFT
   - DPO/Preference
   - Tool Policy
   - Review Loop
   - End-to-End
   - Safety/Adversarial RAG

3. 为每个 metric 标注：
   - source report
   - track
   - domain_set_id
   - split
   - metric type
   - gate status
   - owner layer

4. 单独列出 claim boundary：
   - 已验证
   - smoke only
   - exploratory
   - legacy only
   - design only

5. 输出第一版 project scorecard。

## Verification Commands

建议：

```powershell
git -c safe.directory="C:/Users/haolin6/Desktop/new project" status --short
rg -n "legacy_runtime_result|smoke_only|gate_status|domain_set_id|metric_type|owner_layer" docs/eval_goals
```

## Acceptance Criteria

G05 只有在以下条件全部满足时才算完成：

- `G05_unified_report_template_v1.md` 已创建。
- `G05_project_scorecard_v1.md` 已创建。
- 每个 scorecard metric 都有 source path。
- 每个 metric 都有 `metric_type`。
- 每个 gate 都有 owner layer。
- legacy/aligned/smoke/exploratory 明确分开。
- 缺失指标用 `not_available` 或 `not_yet_run`，不伪造数值。
- 不改历史 report。

## Exit Condition

如果验收通过：

```yaml
completed_goals:
  - G05_report_scorecard
current_goal: G06_data_gap_badcase_inbox
```

## Blocker Conditions

以下情况必须阻塞：

- 关键 metric 没有 source path。
- 无法判断某 report 是否 legacy/aligned。
- 同一个 scorecard 里不可避免地混入 legacy 和 aligned 结果。
- 发现 G03 contract 缺少 scorecard 必要字段。

## State Update

完成后更新：

- `artifacts.project_scorecard`
- `last_verified`
- `completed_goals`
- `current_goal`
- `next_action`

