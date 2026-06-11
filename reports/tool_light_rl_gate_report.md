# Tool 轻量 RL Gate 报告

## 结论

当前 **不进入 tool 轻量 RL**。

## 当前判定对象

- 回答侧：`round4 SFT + DPO`
- tool 策略侧：`tool_router_sft_v2`
- scorecard： [alignment_scorecard_current_system_v2.md](</C:/Users/haolin6/Desktop/new project/reports/alignment_scorecard_current_system_v2.md>)

## 当前 gate 结果

当前系统的 scorecard 结论是：

- `promotion_decision = start_tool_training`

直接原因：

- `clarification_accuracy = 0.6667 < 0.85`

## 为什么这意味着不该进 RL

当前项目对 tool 轻量 RL 的进入条件是：

1. 先有 supervised router baseline
2. `action_accuracy >= 0.93`
3. `clarification_accuracy >= 0.85`
4. challenge 仍主要暴露边界问题
5. judge / 人工复核一致性足够稳定

现在实际情况是：

- `action_accuracy = 0.9583`
  - 这一项已经过线
- `clarification_accuracy = 0.6667`
  - 这一项明显不过线
- challenge 上还有副作用：
  - `unnecessary_tool_call_rate = 0.2222`

所以当前问题还不是“监督学习已经做完，只差策略微调再抠边界”，而是：

**clarification 这条主能力本身还没学稳。**

在这种情况下直接做 RL，风险是：

- 奖励会把已有的局部倾向继续放大
- 模型可能进一步压低错 tool，但不一定真正提升 clarification
- 最后得到的是一个更难解释、也更难复现的结果

## 这轮实验的价值

虽然没有进入 RL，但这不是无效工作。

这轮的正面价值是：

- 给出了进入 RL 前的明确量化门槛
- 证明了 v2 boosters 对 action / wrong-tool 的确有帮助
- 同时也明确暴露出：
  - clarification 才是当前真正的主瓶颈
  - 现在继续进 RL 不划算

所以这轮可以被表述为：

**一个可讲清楚的负结果：我们没有为了“做 RL 而做 RL”，而是用 gate 明确证明当前还不该进入 RL。**

## 当前推荐动作

按当前项目目标，下一步不再继续深挖 tool 训练，而是转去完成 Day 9 / Day 10 的求职交付：

- 30 秒版项目介绍
- 90 秒版项目介绍
- 3 分钟版项目讲稿
- 面试 Q&A
- 简历项目最终版
- 两张图

如果后面还有额外时间，再回来看 clarification 专项样本是否值得补一轮。
