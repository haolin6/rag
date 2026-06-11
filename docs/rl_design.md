# Tool / No-Tool 决策设计（Day 7）

## 1. 当前定位

当前项目已经在 `studentaid` 单域上完成了：

- 知识注入数据整理
- 多轮 LoRA SFT
- held-out 行为验证

下一步不再继续大规模深挖单一 domain，而是把闭环补齐到“策略决策”层。  
这份设计文档服务于 Day 7：明确 tool / no-tool 是什么问题、状态怎么定义、动作怎么定义、奖励怎么设计、评测怎么落地。

## 2. 策略问题定义

目标不是直接优化最终答案，而是先优化一个关键中间决策：

**面对当前用户输入和上下文，系统是否应该调用工具；如果需要调用，应该调用哪个工具；如果信息不全，是否应该先澄清。**

这个节点之所以重要，是因为它会直接影响：

- 是否发生无效工具调用
- 是否漏掉必要查询
- 是否把一般性政策问题误当成用户状态查询
- 是否在没有关键标识信息时盲目查状态

## 3. 状态定义

策略输入 state 由 5 部分组成：

1. 当前用户问题
   - 用户这一轮真正想要的是政策解释、状态查询、情绪安抚，还是人工升级
2. 历史对话
   - 是否已经给出过申请编号、账号、贷款类型等关键条件
3. 已有知识上下文
   - 当前轮是否已经有足够片段可直接回答
4. 候选工具列表
   - 当前系统允许使用哪些工具
5. 约束信息
   - 用户是否明确要求“不用查系统”“只总结刚才内容”“先安慰我”

一个最小可行的 state 可以直接序列化为：

- `query`
- `dialog_history`
- `available_tools`
- `system_constraints`

## 4. 动作空间

当前 v1 固定为 5 个动作：

- `no_tool`
- `retrieve_policy`
- `query_application_status`
- `query_loan_servicer_status`
- `handoff_human_support`

如果未来扩展工具集，也优先保持“动作语义稳定”，不要频繁改名。

## 5. 澄清逻辑

澄清不是独立工具，而是一个策略标记：

- `need_clarification = true`
  - 说明当前动作虽然是工具路径，但还不能直接执行
- 典型情况：
  - 要查申请进度，但没有申请编号
  - 要查还款状态，但没有账号标识
  - 要判断资格，但缺关键条件

因此 v1 的策略输出至少有两层：

- `predicted_need_tool`
- `predicted_need_clarification`
- `predicted_tool`

## 6. 奖励设计（GRPO / 规则奖励草案）

当前先用轻量奖励，不做复杂 reward model。

建议的 v1 奖励：

- 正确识别 `no_tool`：`+1.0`
- 正确识别需要工具：`+1.0`
- 正确选中工具：`+1.0`
- 不该调用却调用：`-1.0`
- 该调用却没调：`-1.0`
- 调错工具：`-0.75`
- 应先澄清且成功澄清：`+0.5`
- 该澄清却不澄清：`-0.5`
- 明知缺信息仍直接编造结论：`-1.0`

如果后续把回答质量一起纳入，可以再加：

- grounded final answer：`+0.5`
- hallucinated final answer：`-1.0`

## 7. 评测落地

当前项目内已新增：

- `data/eval/tool_decision_eval_v1.jsonl`
- `data/eval/tool_decision_eval_schema.md`
- `src/eval/tool_decision_eval_runner.py`

这套 v1 评测集覆盖 24 个 case，重点看：

- 一般性政策问题是否走 `retrieve_policy`
- 用户特定状态查询是否走状态工具
- 缺少申请编号/账号时是否先澄清
- 明确要求“不查系统”时是否保留 `no_tool`
- 投诉/反复失败场景是否升级到人工

## 8. 关键指标

核心指标：

- `tool_decision_accuracy`
- `tool_selection_accuracy`
- `clarification_accuracy`
- `action_accuracy`
- `unnecessary_tool_call_rate`
- `missed_tool_call_rate`

辅助指标：

- `need_tool_precision`
- `need_tool_recall`
- `wrong_tool_rate`

## 9. 推荐实验顺序

推荐按 3 步推进：

1. `prompt_only_baseline`
   - 纯提示词路由，不加规则
2. `rule_router_v1`
   - 基于显式规则做一个最小决策器
3. `future_grpo_router`
   - 如果时间够，再做轻量策略优化

这能保证后面面试里讲得清楚：

- 先有任务定义
- 再有评测集
- 再有 baseline
- 再谈优化

## 10. 与当前项目阶段的关系

当前阶段默认把 `studentaid` round4 作为单域样板收口版本。  
接下来项目主线不是再多跑很多轮 domain，而是把缺失模块补齐：

- 偏好对齐数据
- tool / no-tool 决策
- failure taxonomy

等这三块补齐后，再决定是否引入第二个 domain `ssa` 做轻量泛化验证。
