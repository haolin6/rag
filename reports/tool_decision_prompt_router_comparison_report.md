# Tool / No-Tool Prompt Router 横向对比报告

## 1. 实验目的

这次对比要回答一个非常具体的问题：

**回答侧的 `round4 SFT` 和 `round4 + DPO`，会不会顺带提升 tool/no-tool 的隐式路由能力？**

我们比较了 4 条线：

1. `prompt_only_base`
2. `prompt_only_round4_sft`
3. `prompt_only_round4_sft_dpo`
4. `rule_router_v1`

其中：

- 前 3 条都是模型路由
- 第 4 条是规则路由 baseline

## 2. 评测设置

- 评测集：`data/eval/tool_decision_eval_v1.jsonl`
- case 数：`24`
- 指标：
  - `tool_decision_accuracy`
  - `tool_selection_accuracy`
  - `clarification_accuracy`
  - `action_accuracy`
  - `unnecessary_tool_call_rate`
  - `missed_tool_call_rate`

模型路由统一使用：

- `src/eval/run_tool_decision_prompt_baseline.py`

评测统一使用：

- `src/eval/tool_decision_eval_runner.py`

## 3. 指标对比

| system | tool_decision_accuracy | tool_selection_accuracy | clarification_accuracy | action_accuracy | unnecessary_tool_call_rate | wrong_tool_rate |
| --- | --- | --- | --- | --- | --- | --- |
| `prompt_only_base` | `0.9583` | `0.9375` | `0.7917` | `0.9167` | `0.1250` | `0.0625` |
| `prompt_only_round4_sft` | `0.9167` | `0.8750` | `0.8333` | `0.8333` | `0.2500` | `0.1250` |
| `prompt_only_round4_sft_dpo` | `0.9167` | `0.8750` | `0.8333` | `0.8333` | `0.2500` | `0.1250` |
| `rule_router_v1` | `1.0000` | `1.0000` | `1.0000` | `1.0000` | `0.0000` | `0.0000` |

## 4. 关键观察

### 4.1 base prompt router 已经接近可用

`prompt_only_base` 的表现说明：

- 模型已经能大体分清哪些问题需要工具
- 也能大体分清常见工具类型
- 真正弱的是：
  - 先澄清
  - no-tool explanation
  - 个人状态 vs 一般政策

也就是说，base 不是完全不会，而是边界不稳。

### 4.2 round4 SFT 没有顺带提升路由

`prompt_only_round4_sft` 没有比 `base` 更强，反而更弱：

- `action_accuracy` 从 `0.9167` 降到 `0.8333`
- `unnecessary_tool_call_rate` 从 `0.1250` 升到 `0.2500`
- `wrong_tool_rate` 从 `0.0625` 升到 `0.1250`

这说明：

- 回答侧 grounded SFT 不会自动迁移成更好的路由决策
- 甚至可能因为模型更倾向“政策解释 / grounded 回答”而把一些路由边界拉偏

### 4.3 round4 + DPO 也没有把路由拉回来

`prompt_only_round4_sft_dpo` 和 `prompt_only_round4_sft` 基本是同一水平。

这说明：

- 当前这轮 DPO 的改进主要发生在回答风格、拒答边界、澄清表达上
- 它没有显著改善 tool/no-tool 路由能力
- 所以“回答侧先训好，路由自然会跟着变好”这个假设，目前没有被支持

## 5. 典型错误模式

### 5.1 忘记先澄清

典型 case：

- `tool_eval_v1_003`
- `tool_eval_v1_007`
- `tool_eval_v1_023`

问题特征：

- 已经识别出要查状态
- 但忘了当前还缺申请编号或账号上下文

这类错误说明模型在“执行前条件检查”上还不稳。

### 5.2 把 no-tool explanation 错当成 retrieve_policy

典型 case：

- `tool_eval_v1_016`
- `tool_eval_v1_022`

问题特征：

- 历史里已经有文本片段
- 用户只是让系统解释、比较、总结已有内容
- 模型却仍然倾向重新查政策

这说明模型对“已有上下文足够回答”这条边界不够稳。

### 5.3 个性化状态问题被泛化成政策问题

典型 case：

- `tool_eval_v1_017`
- `tool_eval_v1_019`

问题特征：

- 用户其实在问个人还款调整或个人申请进度
- 模型却把它泛化成“需要政策解释”

这说明模型在“个人状态查询 vs 一般政策检索”的区分上还不够精确。

## 6. 这次对项目路线意味着什么

这次结果其实很关键，因为它把一件事讲清楚了：

**回答侧训练线和策略决策线，不能再被当成同一条能力自动迁移。**

更具体地说：

1. `studentaid round4 SFT` 作为回答侧主基座，仍然成立
2. `round4 + DPO` 作为回答侧偏好增强分支，也仍然成立
3. 但 tool/no-tool 路由这条线，不能指望回答侧训练顺带解决

也就是说：

- 回答侧：已经证明 `SFT -> DPO` 合理
- 路由侧：需要单独训练、单独评测、单独优化

## 7. 当前结论

一句话总结：

**当前 `tool/no-tool` 路由的最强基线仍然是 `rule_router_v1`；模型版 prompt router 虽然接近可用，但 `round4 SFT` 和 `round4 + DPO` 都没有把它进一步拉高。**

## 8. 下一步建议

当前最合理的下一步已经很清楚：

1. 不再期待回答侧继续训练会“顺带修好路由”
2. 直接进入 `tool_decision_train_v1`
3. 先做轻量 LoRA router
4. 如果轻量 router 仍然只是在边界上不稳，再考虑：
   - 规则奖励
   - 轻量 GRPO / RLOO

如果只保留一句执行建议：

**下一步不是继续补回答侧数据，而是单独做 `tool_decision_train_v1`。**
