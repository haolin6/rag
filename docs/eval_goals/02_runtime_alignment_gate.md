# G02: Runtime Alignment Gate

```yaml
goal_id: G02_runtime_alignment_gate
objective: prepare and smoke-test a Doc2Dial-aligned runtime profile before any formal baseline, scorecard, or badcase promotion
next_goal: G03_eval_contract_schema
```

## 目标

把后续 formal eval 的 runtime 域集合固定为 `dmv / ssa / studentaid / va`，并保留 legacy curated runtime 作为历史 demo。

这个 goal 的结果只能是 runtime alignment smoke，不产生正式质量结论。

## Entry Condition

- `G01_inventory_boundary_freeze` 已完成。
- `eval_goal_state.yaml` 中 aligned 和 legacy 两条 track 已明确。
- 已明确哪些旧结果需要标为 legacy 或 smoke。

## Files To Read

必读：

- `docs/eval_goals/eval_goal_state.yaml`
- `docs/eval_goals/artifacts/G01_eval_asset_inventory.md`
- `docs/eval_goals/artifacts/G01_domain_boundary_report.md`
- `configs/runtime/default.yaml`
- `configs/domains/`
- `configs/domains_doc2dial_gold/`
- `src/runtime/engine.py`
- `src/runtime/cli.py`

按需读取：

- `src/runtime/config.py`
- `src/runtime/domain_router.py`
- `src/runtime/retrieval.py`
- `src/runtime/claim_grounding.py`
- `src/runtime/retrieval_repair.py`
- `data/knowledge/doc2dial_gold/`

## Allowed Changes

允许的改动必须是最小的 runtime profile/config 层改动：

- 新增 aligned runtime profile，例如 `configs/runtime/doc2dial_aligned.yaml`。
- 新增或补齐 aligned runtime domain config，例如 `configs/domains_doc2dial_runtime/`。
- 给 `dmv/va` 补最小 routing metadata、display metadata、clarification policy 和 prompt template。
- 新增 smoke report 文档，例如 `docs/eval_goals/artifacts/G02_runtime_alignment_smoke.md`。
- 更新 `docs/eval_goals/eval_goal_state.yaml`。

如果 CLI 当前不支持选择 runtime config，只能做以下两种之一：

- 使用现有可配置入口完成 smoke。
- 将“缺少 runtime profile selector”记录为 blocker，不为绕过 smoke 大范围改 CLI。

## Forbidden Changes

禁止：

- 删除 legacy `irs/medicare` 配置。
- 把 `configs/domains_doc2dial_gold/` 直接当作完整 runtime agent config，除非已补齐 runtime 必需字段。
- 重写主 agent、router 或 retrieval 主逻辑。
- 修改训练数据。
- 创建 formal baseline。
- 创建 project scorecard。
- promotion badcase 到 regression。
- 把 smoke 结果写成质量提升。

## Tasks

1. 确认当前 runtime profile 如何加载 `domain_config_dir`。
2. 设计 aligned runtime profile：
   - `domain_set_id: doc2dial_aligned_v1`
   - `domain_config_dir` 指向 aligned runtime domain config
   - corpus snapshot 指向 Doc2Dial gold-aligned corpus
3. 检查 `dmv/ssa/studentaid/va` 的 runtime 必需字段：
   - `display_name`
   - `description`
   - `routing_keywords`
   - `knowledge_path`
   - `allowed_tools`
   - `clarification_policy`
   - `system_prompt_template`
4. 检查 review/grounding/risk config 是否还硬编码 legacy high-risk domains。
5. 运行最小 smoke：
   - 能加载四个 aligned domains
   - 能路由或 fallback
   - 能完成一次 retrieval 或 graceful fallback
   - 输出必须标为 `smoke_only`
6. 更新 state。

## Verification Commands

优先使用项目已有 venv。

基础静态检查：

```powershell
rg -n "domain_config_dir|high_risk_domains|irs|medicare|dmv|va|studentaid|ssa" configs src
git -c safe.directory="C:/Users/haolin6/Desktop/new project" status --short
```

可运行 smoke 示例需要在实现时按实际 CLI 参数确认。若 CLI 只能使用 default profile，应先记录 blocker 或补最小 profile selector。

## Acceptance Criteria

G02 只有在以下条件全部满足时才算完成：

- aligned runtime profile 存在，且明确使用 `dmv/ssa/studentaid/va`。
- legacy runtime profile 仍可保留，且不会进入 aligned main scorecard。
- `domain_set_id = doc2dial_aligned_v1` 出现在 smoke manifest 或 smoke report 中。
- smoke 只验证可加载、可路由、可 fallback，不报告正式质量分数。
- 若修改 config，所有修改都有清楚边界，没有删除 legacy domain。
- 已记录哪些 formal eval 必须在 G02 后重跑。
- `eval_goal_state.yaml` 已推进到 G03。

## Exit Condition

如果验收通过：

```yaml
completed_goals:
  - G01_inventory_boundary_freeze
  - G02_runtime_alignment_gate
current_goal: G03_eval_contract_schema
```

## Blocker Conditions

以下情况必须阻塞：

- runtime 无法选择 aligned profile，且需要大范围 CLI/runtime 重构才能支持。
- `dmv/va` 缺少足够 runtime metadata，无法安全 smoke。
- aligned corpus snapshot 和 retrieval gold corpus 关系无法确认。
- review/grounding 逻辑硬编码 legacy domains，且影响 smoke 结论。

## State Update

完成后更新：

- `active_goal.status`
- `completed_goals`
- `artifacts.domain_boundary_report` 如有修订
- `last_verified`
- `open_blockers`
- `next_action`

