# G03: Eval Contract And Schema

```yaml
goal_id: G03_eval_contract_schema
objective: define a shared eval contract for case, prediction, trace, score, run manifest, and gate status
next_goal: G04_thin_vertical_slice
```

## 目标

把所有评测层统一到一个最小可执行契约，避免 router、retrieval、generation、review-loop、E2E 各自输出无法聚合的格式。

本 goal 只定义 schema、示例和只读映射规则。除非明确需要，不改 runner。

## Entry Condition

- `G01_inventory_boundary_freeze` 已完成。
- `G02_runtime_alignment_gate` 已完成，或被明确标记为 blocker 且本 goal 只做静态 schema 设计。
- `eval_goal_state.yaml` 的 `current_goal` 是 `G03_eval_contract_schema`。

## Files To Read

必读：

- `docs/eval_goals/eval_goal_state.yaml`
- `docs/eval_system_rebuild_spec_zh.md` 的 Phase 2、Phase 3、Phase 14、Phase 15
- `docs/eval_goals/artifacts/G01_eval_asset_inventory.md`

按需读取：

- `data/eval/` 中各 eval case 示例
- `reports/` 中已有 metrics/report 示例
- `src/eval/` 中现有 runner 输出字段
- `src/runtime/engine.py` 中 runtime trace 或 response 结构

## Allowed Changes

允许创建或修改：

- `docs/eval_goals/artifacts/G03_eval_contract_v1.md`
- `docs/eval_goals/artifacts/G03_schema_examples_v1.md`
- `docs/eval_goals/eval_goal_state.yaml`

如果实现验证脚本，必须只读输入，不改变 runtime/data/report 原文件。

## Forbidden Changes

禁止：

- 因 schema 未覆盖而修改 runtime 行为。
- 为了统一 schema 改写已有 report。
- 创建正式新数据集。
- 把 exploratory metric 填成 gate metric。
- 把 generation metric 和 retrieval metric 混成一个总分。
- 让 contract 依赖某个单一 runner 的私有字段。

## Tasks

1. 定义公共 case envelope：
   - `case_id`
   - `case_family_id`
   - `split`
   - `domain`
   - `domain_set_id`
   - `track`
   - `layer`
   - `query`
   - `history`
   - `construction_method`
   - `label_strength`
   - `provenance`
   - `source_check_status`

2. 定义 layer-specific label：
   - router: expected domain/fallback/reason
   - retrieval: gold evidence items, `doc_id`, `span_ids`, acceptable evidence mode
   - rerank: relevant candidates and rank metrics
   - generation: claim-level support, clarification, refusal/fallback expectation
   - DPO/preference: chosen/rejected and preference dimensions
   - tool policy: expected tool/no-tool and args boundary
   - review-loop: draft support, expected override, final support
   - E2E: task success, evidence support, fix route

3. 定义 prediction schema：
   - model/backend/config
   - raw output
   - normalized output
   - citations/evidence
   - latency

4. 定义 trace schema：
   - router decision
   - retrieval candidates
   - rerank output
   - generation draft
   - tool calls
   - review decisions
   - final answer

5. 定义 score schema：
   - metric name
   - metric type: `gate` / `diagnostic` / `exploratory`
   - value
   - pass/fail
   - owner layer
   - failure tags

6. 定义 run manifest：
   - `run_id`
   - `timestamp`
   - `domain_set_id`
   - `runtime_profile`
   - `corpus_snapshot_id`
   - `index_id`
   - `case_set_id`
   - `git_commit`
   - `legacy_or_aligned`

7. 写最少 3 个 schema example：
   - router case
   - retrieval case
   - review-loop or E2E case

## Verification Commands

静态检查：

```powershell
rg -n "case_id|run_id|domain_set_id|span_ids|unsupported_claim|gate_status" docs data src reports
git -c safe.directory="C:/Users/haolin6/Desktop/new project" status --short
```

如果有 JSON/YAML 示例，可用解析器做格式检查，但不得重写原始数据。

## Acceptance Criteria

G03 只有在以下条件全部满足时才算完成：

- `G03_eval_contract_v1.md` 已创建。
- `G03_schema_examples_v1.md` 已创建。
- 每个 eval layer 都能映射到统一 envelope。
- retrieval strict hit 明确保留 `doc_id + span_ids overlap`。
- generation/SFT/DPO 明确不是 retrieval-hit-level metric。
- run manifest 能表达 legacy/aligned track。
- gate/diagnostic/exploratory metric 区分清楚。
- 没有改 runtime 或正式数据集。

## Exit Condition

如果验收通过：

```yaml
completed_goals:
  - G03_eval_contract_schema
current_goal: G04_thin_vertical_slice
```

## Blocker Conditions

以下情况必须阻塞：

- 某个核心 eval layer 无法表达在统一 schema 中。
- 缺少 `domain_set_id` 或 `track` 导致 legacy/aligned 无法区分。
- 现有 trace 不足以定位 owner layer。

## State Update

完成后更新：

- `artifacts.eval_contract`
- `last_verified`
- `completed_goals`
- `current_goal`
- `next_action`

