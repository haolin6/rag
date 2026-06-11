# Tool / No-Tool 指标表（v1）

## 目的

这份表用于记录策略决策模块的横向对比结果。  
当前先把表格和评测入口定下来，等 `prompt baseline` 或 `rule router` 跑完后再填数。

## 评测输入

- 数据集：`data/eval/tool_decision_eval_v1.jsonl`
- schema：`data/eval/tool_decision_eval_schema.md`
- runner：`src/eval/tool_decision_eval_runner.py`

## 指标表

| system | tool_decision_accuracy | tool_selection_accuracy | clarification_accuracy | action_accuracy | unnecessary_tool_call_rate | missed_tool_call_rate | notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| prompt_only_base | 0.9583 | 0.9375 | 0.7917 | 0.9167 | 0.1250 | 0.0000 | 纯提示词 + base model；整体判断已接近可用，但澄清意识偏弱，且会把“解释已有内容”或“个人还款调整”误判成一般政策查询 |
| prompt_only_round4_sft | 0.9167 | 0.8750 | 0.8333 | 0.8333 | 0.2500 | 0.0000 | 回答侧 `round4 SFT` 没有顺带提升隐式路由，反而更容易把已有内容解释或个人状态问题拉向 `retrieve_policy` |
| prompt_only_round4_sft_dpo | 0.9167 | 0.8750 | 0.8333 | 0.8333 | 0.2500 | 0.0000 | 与 `prompt_only_round4_sft` 基本同一水平；当前回答侧 DPO 没有显著改善 tool/no-tool 路由边界 |
| rule_router_v1 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0.0000 | 0.0000 | 在当前 24 题 v1 评测集上全对；但这是小规模规则集，不代表真实环境零误差 |
| future_lora_router | TBD | TBD | TBD | TBD | TBD | TBD | 暂未开始 |
| future_grpo_router | TBD | TBD | TBD | TBD | TBD | TBD | 暂未开始 |

## 运行命令模板

```powershell
python src/eval/tool_decision_eval_runner.py `
  --cases data/eval/tool_decision_eval_v1.jsonl `
  --predictions reports/tool_decision_predictions_v1.jsonl `
  --metrics-out reports/tool_decision_eval_report.csv `
  --details-out reports/tool_decision_eval_details.jsonl
```

## 当前判断

- 这部分已经从“口头设计”推进到了“有评测集 + 有 runner + 有可复现 baseline 指标”的可执行模块。
- `rule_router_v1` 证明当前动作空间、澄清逻辑和评测口径是一致的，至少在 v1 小评测集上没有明显定义冲突。
- 但这组结果不能直接当成“真实场景全解决”，因为它来自一套规模较小、结构较规整的人工评测集。
- `prompt_only_base` 结果说明：纯提示词模型路由已经很接近可用，但和规则路由相比，主要短板在 `need_clarification`，以及把“已有内容解释”误当成政策检索。
- `prompt_only_round4_sft` 和 `prompt_only_round4_sft_dpo` 的结果说明：回答侧 SFT / DPO 并不会自动带来更好的隐式路由能力，这条能力线需要单独评测、单独优化。
- 当前最合理的下一步不再是继续期待回答侧训练“顺带修好路由”，而是进入：
  - `tool_decision_train_v1`
  - 轻量 LoRA router
  - 然后再决定是否值得做 GRPO / RLOO router
