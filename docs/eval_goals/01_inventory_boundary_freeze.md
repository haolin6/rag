# G01: Inventory And Boundary Freeze

```yaml
goal_id: G01_inventory_boundary_freeze
objective: freeze current eval assets, domain tracks, claim boundaries, and invalid-result rules before any runtime or dataset change
next_goal: G02_runtime_alignment_gate
```

## 目标

把当前项目里已有的 eval、数据、配置、报告和 runtime 域集合全部盘清楚，并明确哪些属于 legacy runtime，哪些能服务于 Doc2Dial-aligned 主评测。

这个 goal 只做静态盘点和文档化，不改 runtime，不建数据集，不重跑正式评测。

## Entry Condition

- `docs/eval_system_rebuild_spec_zh.md` 已存在。
- `docs/eval_goals/eval_goal_state.yaml` 的 `current_goal` 是 `G01_inventory_boundary_freeze`。
- 没有正在执行的 runtime alignment 或 formal scorecard goal。

## Files To Read

必读：

- `AGENTS.md`
- `docs/eval_goals/eval_goal_state.yaml`
- `docs/eval_goals/00_goal_execution_protocol.md`
- `docs/eval_system_rebuild_spec_zh.md`
- `configs/runtime/default.yaml`
- `configs/domains/`
- `configs/domains_doc2dial_gold/`

按需读取：

- `data/eval/`
- `reports/`
- `src/eval/`
- `src/runtime/`
- `docs/history_dependency_eval_spec_zh.md`
- `docs/rag_gold_standard_retrieval_refactor_spec_zh.md`

## Allowed Changes

只能创建或修改文档类产物：

- `docs/eval_goals/artifacts/G01_eval_asset_inventory.md`
- `docs/eval_goals/artifacts/G01_domain_boundary_report.md`
- `docs/eval_goals/eval_goal_state.yaml`

允许使用只读命令：

- `rg`
- `Get-ChildItem`
- `Get-Content`
- `git status --short`

## Forbidden Changes

禁止：

- 修改 `src/` 下任何 runtime 或 eval runner。
- 修改 `configs/runtime/`。
- 修改 `configs/domains/` 或 `configs/domains_doc2dial_gold/`。
- 创建或修改 `data/eval/` 数据集。
- 创建或修改 `reports/` 历史结果。
- 将 legacy result 重新命名为 aligned baseline。
- 删除 `irs` 或 `medicare` legacy 配置。

## Tasks

1. 列出所有现有 eval 资产：
   - 文件路径
   - eval layer
   - case 数量或 report 数量
   - 使用的 domain set
   - 是否 runtime-sensitive
   - 是否能进入 aligned main scorecard
   - claim boundary

2. 列出所有 domain config：
   - legacy runtime config: `studentaid/ssa/irs/medicare`
   - Doc2Dial gold config: `dmv/ssa/studentaid/va`
   - 哪些字段可直接复用
   - 哪些字段只是 retrieval eval 配置，不能直接当 runtime agent 配置

3. 标注已有 report：
   - `legacy_runtime_result`
   - `doc2dial_gold_retrieval_result`
   - `generation_single_domain_result`
   - `exploratory_result`
   - `unknown_until_verified`

4. 写清楚主评测边界：
   - 主 domain set 是 `dmv/ssa/studentaid/va`
   - `irs/medicare` 只作为 legacy curated demo 或未来 extension
   - generation SFT/DPO 不能被表述成四域训练已充分覆盖
   - retrieval gold hit 必须保持 `doc_id + span_ids overlap` 口径

5. 更新 `eval_goal_state.yaml`：
   - 填写 G01 产物路径
   - 记录完成检查结果
   - 若验收通过，把 `current_goal` 推进到 `G02_runtime_alignment_gate`

## Verification Commands

建议执行：

```powershell
git -c safe.directory="C:/Users/haolin6/Desktop/new project" status --short
rg -n "domain_config_dir|high_risk_domains" configs src
rg -n "doc2dial|span_ids|studentaid|ssa|irs|medicare|dmv|va" data/eval reports docs src
```

这些命令只用于静态盘点，不作为质量结论。

## Acceptance Criteria

G01 只有在以下条件全部满足时才算完成：

- 生成 `G01_eval_asset_inventory.md`。
- 生成 `G01_domain_boundary_report.md`。
- 每个现有 eval/report 至少有一个归类标签。
- 明确列出 legacy domain set 和 aligned domain set。
- 明确列出 runtime-sensitive 的结果，说明哪些必须在 G02 后重跑。
- 明确列出不受 runtime 改动影响的静态产物。
- 没有修改 runtime、data、reports 或 config。
- `eval_goal_state.yaml` 已记录 G01 完成和下一步。

## Exit Condition

如果验收通过：

```yaml
completed_goals:
  - G01_inventory_boundary_freeze
current_goal: G02_runtime_alignment_gate
```

如果验收不通过，保持当前 goal，不得进入 G02。

## Blocker Conditions

遇到以下情况必须停下并更新 blocker：

- 无法判断某个 report 的 domain set。
- 现有文件结构与主 spec 中假设明显冲突。
- 发现已有 aligned/legacy 结果已被混入同一 scorecard，且无法只通过文档标注解决。

## State Update

完成后更新：

- `artifacts.inventory`
- `artifacts.domain_boundary_report`
- `last_verified`
- `completed_goals`
- `current_goal`
- `next_action`

