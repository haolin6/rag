# G06: Data Gap And Badcase Inbox

```yaml
goal_id: G06_data_gap_badcase_inbox
objective: fill only the minimum evaluation data gaps and establish a controlled badcase inbox without contaminating heldout, hidden, or training data
next_goal: G07_langgraph_eval_flow
```

## 目标

在 scorecard 暴露出缺口后，只补最小必要数据，并建立 badcase inbox。

这个 goal 不追求扩量。它只解决：

- 哪些 eval layer 缺少基本覆盖。
- 哪些失败需要进入 inbox。
- 哪些 badcase 可以成为 boundary、regression candidate、retrieval hard case 或 training candidate。
- 哪些 badcase 绝对不能回流。

## Entry Condition

- `G05_report_scorecard` 已完成。
- scorecard 已明确哪些 layer 缺数据。
- G03 eval contract 已定义数据字段。

## Files To Read

必读：

- `docs/eval_goals/eval_goal_state.yaml`
- `docs/eval_goals/artifacts/G03_eval_contract_v1.md`
- `docs/eval_goals/artifacts/G05_project_scorecard_v1.md`
- `docs/eval_system_rebuild_spec_zh.md` 的 Phase 3 和 Phase 12

按需读取：

- `data/eval/`
- `reports/`
- `src/eval/`
- `docs/history_dependency_eval_spec_zh.md`

## Allowed Changes

允许创建：

- `docs/eval_goals/artifacts/G06_data_gap_report_v1.md`
- `docs/eval_goals/artifacts/G06_badcase_lifecycle_v1.md`
- `docs/eval_goals/artifacts/G06_badcase_triage_rubric_v1.md`
- `docs/eval_goals/artifacts/G06_dataset_creation_rules_v1.md`
- badcase inbox 或 candidate 文件，前提是路径、track、split、source_check_status 明确
- `docs/eval_goals/eval_goal_state.yaml`

允许新增的 case 类型：

- `dev`
- `boundary_candidate`
- `challenge_candidate`
- `regression_candidate`
- `retrieval_hard_candidate`

## Forbidden Changes

禁止：

- 创建 hidden set。
- 把 generated/synthetic case 直接放入 heldout 或 hidden。
- 把 heldout/hidden failure 直接变成训练样本。
- 把 badcase 自动加入 SFT/DPO。
- 把没有修复验证的 badcase 放入 regression。
- 跨 legacy/aligned runtime track 合并 badcase pool。
- 为了提升分数删除 hard case。

## Dataset Creation Requirements

每条新增或候选 case 必须包含：

```yaml
case_id:
case_family_id:
track:
domain_set_id:
domain:
layer:
split:
construction_method:
label_strength:
provenance:
source_check_status:
created_from:
contamination_notes:
allowed_use:
forbidden_use:
```

`construction_method` 只允许：

- `dataset_native`
- `rewrite`
- `synthetic`
- `source_curated`
- `badcase_mined`

`label_strength` 必须明确：

- `gold_span`
- `source_checked`
- `rubric_only`
- `heuristic`
- `unlabeled_candidate`

## Badcase Promotion Rules

badcase 初始只能进入 inbox。

```text
failure trace
-> badcase_inbox
-> dedupe
-> triage
-> source_check
-> promotion decision
```

promotion 条件：

| Target | Required Condition |
| --- | --- |
| regression | 已有修复，且连续验证通过 |
| boundary | source-checked，但不一定已修复 |
| training_candidate | 不来自 heldout/hidden，且重新构造训练输入输出 |
| challenge | 用于暴露边界，不追求稳定通过 |
| retrieval_hard_cases | gold evidence confirmed indexable |

## Tasks

1. 从 G05 scorecard 找出最缺的 1-2 个 eval layer。
2. 为每个缺口判断：
   - 是否真的需要新数据。
   - 是否可以先用已有 case 映射。
   - 是否只能做 candidate，不可进入 formal set。
3. 建立 badcase lifecycle 文档。
4. 建立 triage rubric。
5. 如需新增 case，只补最小数量，并严格标注字段。
6. 更新 state。

## Verification Commands

建议：

```powershell
git -c safe.directory="C:/Users/haolin6/Desktop/new project" status --short
rg -n "case_family_id|construction_method|label_strength|source_check_status|allowed_use|forbidden_use" docs/eval_goals data/eval
rg -n "hidden|heldout|training_candidate|badcase_inbox|regression_candidate" docs/eval_goals
```

如果创建 JSONL，必须做 JSONL 解析检查。

## Acceptance Criteria

G06 只有在以下条件全部满足时才算完成：

- `G06_data_gap_report_v1.md` 已创建。
- `G06_badcase_lifecycle_v1.md` 已创建。
- `G06_badcase_triage_rubric_v1.md` 已创建。
- `G06_dataset_creation_rules_v1.md` 已创建。
- 每条新增或候选 case 都有 `case_family_id`。
- 每条新增或候选 case 都有 source/provenance 和 allowed/forbidden use。
- 没有污染 heldout/hidden。
- 没有自动进入训练。
- badcase pool 按 track 分开。

## Exit Condition

如果验收通过：

```yaml
completed_goals:
  - G06_data_gap_badcase_inbox
current_goal: G07_langgraph_eval_flow
```

## Blocker Conditions

以下情况必须阻塞：

- 无法确认某 case 是否来自 heldout/hidden。
- 无法确认 source-check 状态。
- case family 无法归并且没有说明。
- badcase 的 owner layer 无法判断。

## State Update

完成后更新：

- `artifacts.badcase_inbox`
- `last_verified`
- `completed_goals`
- `current_goal`
- `next_action`

