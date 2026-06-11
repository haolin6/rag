# 接下来 3-5 天的优先级推进计划

## Summary
- 当前主线不再回头深挖 `studentaid` SFT，也不扩第二个 domain。
- 接下来按你选的“平衡推进 + 轻量 RL 证据”执行，顺序固定为：
  1. 补齐统一评测与 scorecard
  2. 补齐 tool 路由的 heldout/challenge 与 `tool_router_sft_v2`
  3. 做一个 very small 的 tool 轻量 RL 证据实验
  4. 收尾 Day 9 / Day 10 的讲稿、Q&A、流程图
- 默认锚点保持不变：
  - 回答侧主基座：`round4 SFT`
  - 偏好增强分支：`round4 SFT + DPO`
  - tool 策略基线：`rule_router_v1` + `prompt_only_base`

## Key Changes
### 1. 先把 Day 3 的“统一评测栈”真正做完整
- 基于现有 `heldout_v2`、`challenge_v1`、`preference_eval_v1`，补齐 `alignment_scorecard_v1` 里当前缺失的三组指标：
  - `capability_metrics`：`instruction_following_accuracy`、`grounded_correct_rate`、`unsupported_claim_rate`、`completion_rate`、`clarification_appropriateness`
  - `preference_metrics`：`pairwise_win_rate_vs_prev`、`judge_mean_score`、`length_controlled_win_rate`、`human_agreement_with_judge`
  - `stability_metrics`：`best_of_8_good_rate`、`best_of_8_vs_greedy_gain`、`paraphrase_consistency`、`multi_run_variance`
- 固定 3 个评测对象：
  - `round4 SFT`
  - `round4 SFT + DPO`
  - `prompt_only_base` / `rule_router_v1` 仅用于 tool 线
- 新增一个小型 `best_of_8_diagnostic_v1` 子集：
  - `12` 题
  - 从 `heldout_v2` 四个回答桶中各取 `3` 题
  - 只用于 stability 诊断，不回流训练
- 偏好评测默认采用“judge + 人工 spot-check 混合”：
  - `preference_eval_v1 = 40`
  - 全量 judge
  - 人工抽检固定 `20` 条
- 输出物固定为：
  - 当前主 checkpoint 的完整 scorecard
  - 一份“是否满足进入轻量 RL”的 gate 报告

### 2. 先补 tool 线的数据和评测，再做 `tool_router_sft_v2`
- 新增两套 tool 专项评测数据：
  - `tool_decision_heldout_v2 = 48`
  - `tool_decision_challenge_v1 = 24`
- 桶分布固定为 6 类均衡：
  - `retrieve_policy`
  - `query_application_status`
  - `query_loan_servicer_status`
  - `handoff_human_support`
  - `no_tool_existing_context`
  - `no_tool_meta_or_emotional`
- `tool_router_sft_v2` 的新增训练样本只补当前已知边界，不改动作空间：
  - clarification boundary
  - no-tool explanation vs `retrieve_policy`
  - personal status vs generic policy
- `tool_router_sft_v2` 的对比对象固定为：
  - `prompt_only_base`
  - `rule_router_v1`
  - `tool_router_sft_v1`
- `tool_router_sft_v2` 的 promotion gate 固定为：
  - `action_accuracy >= 0.90`
  - `clarification_accuracy >= 0.85`
  - 相对 `tool_router_sft_v1` 至少有一项核心指标提升 `>= 0.03`
  - challenge 集不出现明显新退化

### 3. 只做一个 very small 的 tool 轻量 RL 证据实验
- 前提：只有 `tool_router_sft_v2` 达到上面的 gate，才进入这一步。
- RL 范围只限 tool 决策，不碰回答生成主线。
- 采用最小证据策略：
  - 保持同一 base model
  - 以 `tool_router_sft_v2` 为 warm start
  - 奖励只覆盖当前 `rl_design.md` 已定义的 7 类信号，不再扩奖励体系
- 这轮 RL 只要求回答 1 个问题：
  - “在已有 router baseline 上，轻量策略优化能不能进一步修 clarification / unnecessary tool call 边界”
- 接受标准固定为：
  - 相对 `tool_router_sft_v2`
  - `action_accuracy` 或 `clarification_accuracy` 至少一项提升 `>= 0.03`
  - `wrong_tool_rate`、`unnecessary_tool_call_rate` 不得变差超过 `0.02`
- 如果达不到这个标准，直接把 RL 结论记为“可讲的负结果”，停止继续深挖。

### 4. 最后收尾 Day 9 / Day 10 的求职交付
- 技术线收口后，立即补齐 5 份对外材料：
  - `30 秒版项目介绍`
  - `90 秒版项目介绍`
  - `3 分钟版项目讲稿`
  - `Q&A 文档`
  - `简历项目最终版`
- 同时补 2 张图：
  - 系统流程图
  - 评测与优化闭环图
- 内容统一以当前主线为准：
  - `round4 SFT` 是回答侧主基座
  - `round4 SFT + DPO` 是偏好增强证据
  - `rule_router_v1 / prompt_only_base / tool_router_sft_v1-v2` 是策略决策线
- 默认不再引入 `ssa`，除非以上 4 步全部完成后还有余力。

## Public Interfaces / Data Contracts
- 保持现有 `alignment_scorecard_v1` 结构不变，只补齐缺失字段值。
- 新增数据资产命名固定为：
  - `tool_decision_heldout_v2`
  - `tool_decision_challenge_v1`
  - `best_of_8_diagnostic_v1`
- 不新增新的 tool 动作标签；继续使用现有 5 类动作和 `need_clarification` 标记。
- 所有 `heldout / challenge / pairwise_eval / best_of_8_diagnostic` 严禁回流训练。

## Test Plan
- 回答侧 checkpoint 每次必须同时跑：
  - `heldout_v2`
  - `challenge_v1`
  - `preference_eval_v1`
  - `best_of_8_diagnostic_v1`
- DPO 线必须额外跑：
  - 相对 `round4 SFT` 的 `pairwise_win_rate_vs_prev`
  - `20` 条人工抽检一致性
- tool checkpoint 每次必须同时对比：
  - `prompt_only_base`
  - `rule_router_v1`
  - `tool_router_sft_v1`
- 轻量 RL 只允许在 `tool_router_sft_v2` 达标后进行，并且必须保留：
  - pre-RL vs post-RL 指标表
  - 至少 `10` 条边界 case 对照样例
- Day 9 / Day 10 交付完成标准：
  - 讲稿齐全
  - Q&A 齐全
  - 两张图齐全
  - 简历版项目描述齐全

## Assumptions
- 当前阶段默认不扩第二个 domain，不做 `ssa`。
- 当前阶段默认不再继续补新的 `studentaid` 回答侧 SFT 数据。
- 轻量 RL 只做“能讲清楚策略优化逻辑”的证据实验，不追求完整 RL 系统。
- 若 `tool_router_sft_v2` 仍明显弱于 `rule_router_v1`，则停止 RL，直接进入面试交付收尾。
