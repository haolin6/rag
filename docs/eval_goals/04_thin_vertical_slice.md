# G04: Thin Vertical Slice

```yaml
goal_id: G04_thin_vertical_slice
objective: run or assemble a minimal aligned evaluation path from case to prediction, trace, score, and report
next_goal: G05_report_scorecard
```

## 目标

用最小样本把评测闭环跑通：

```text
case -> prediction -> trace -> score -> report -> badcase candidate
```

这个 goal 的重点不是提高指标，而是验证 G03 的统一 contract 能贯通至少 4 个核心层：

- E1 Router
- E2 Retrieval
- E4 Generation
- E7 End-to-End

## Entry Condition

- `G03_eval_contract_schema` 已完成。
- `G02_runtime_alignment_gate` 已完成，且 thin slice 使用 `doc2dial_aligned_runtime`。
- 如果 G02 还未完成，本 goal 只能做 legacy smoke，并且不得进入主 scorecard。

## Files To Read

必读：

- `docs/eval_goals/eval_goal_state.yaml`
- `docs/eval_goals/artifacts/G03_eval_contract_v1.md`
- `docs/eval_goals/artifacts/G03_schema_examples_v1.md`
- G02 runtime alignment smoke report

按需读取：

- `data/eval/doc2dial_gold_retrieval_validation_v1.jsonl`
- `data/eval/doc2dial_gold_retrieval_validation_context_v1.jsonl`
- existing router/e2e/review eval sets from `data/eval/`
- `src/eval/`
- `src/runtime/cli.py`
- `reports/experiments/doc2dial_gold/`

## Allowed Changes

允许创建：

- `docs/eval_goals/artifacts/G04_thin_slice_case_map_v1.md`
- `docs/eval_goals/artifacts/G04_thin_slice_report_v1.md`
- `docs/eval_goals/artifacts/G04_mini_scorecard_v1.md`
- 只读脚本或 wrapper，如果它只读取现有 case/report 并输出新的 thin-slice artifact
- `docs/eval_goals/eval_goal_state.yaml`

如果需要 JSONL artifact，应放在明确的 eval-goal artifact 路径，不能伪装成正式数据集。

## Forbidden Changes

禁止：

- 修改 runtime 行为。
- 创建正式 dev/heldout/hidden 数据集。
- 把 stub score 说成真实评测质量。
- 使用 legacy runtime 结果进入 aligned main scorecard。
- 删除 hard cases。
- 改写历史 reports。

## Tasks

1. 从已有 case 中选择最小样本：
   - 每层 3-5 条即可。
   - 优先使用 aligned domain。
   - 每条样本必须能映射到 G03 schema。

2. 建立 case map：
   - 原始文件
   - 原始 case id
   - 新 envelope id
   - layer
   - domain
   - track
   - label strength

3. 生成或收集 prediction：
   - 如果已有 runner 可运行，使用 runner。
   - 如果 runner 暂不可统一输出，先做 documented stub，但必须标注 `stub_only`。

4. 记录 trace：
   - router decision
   - retrieval top-k
   - generation draft/final
   - citations
   - review decision if available

5. 生成 score：
   - 至少包含 pass/fail
   - 标明 metric type
   - 标明 owner layer
   - 标明 failure tags

6. 生成 mini scorecard：
   - dataset composition
   - track
   - domain_set_id
   - score summary
   - gate status
   - claim boundary

## Verification Commands

建议：

```powershell
git -c safe.directory="C:/Users/haolin6/Desktop/new project" status --short
rg -n "domain_set_id|run_id|gate_status|stub_only|legacy_runtime_result|doc2dial_aligned_v1" docs/eval_goals
```

如需运行 runtime 或 eval runner，必须先确认命令不会写入历史 report 或修改正式数据。

## Acceptance Criteria

G04 只有在以下条件全部满足时才算完成：

- 至少 4 个核心层有 thin-slice case map。
- 每条 case 能追溯到原始来源。
- 每条 prediction/trace/score 都能关联 `run_id` 或等价 manifest。
- mini scorecard 明确 `domain_set_id` 和 track。
- stub 和真实运行结果被明确区分。
- 如果使用 legacy runtime，只能标为 legacy smoke，不能进入主 scorecard。
- 没有修改 runtime。

## Exit Condition

如果验收通过：

```yaml
completed_goals:
  - G04_thin_vertical_slice
current_goal: G05_report_scorecard
```

## Blocker Conditions

以下情况必须阻塞：

- aligned runtime 尚未可 smoke，却试图产出 aligned score。
- G03 contract 无法表达某层输出。
- 现有 runner 会覆盖历史 report，且没有安全输出路径。
- 无法追溯 prediction 到 case/source。

## State Update

完成后更新：

- `artifacts.mini_scorecard`
- `last_verified`
- `completed_goals`
- `current_goal`
- `next_action`

