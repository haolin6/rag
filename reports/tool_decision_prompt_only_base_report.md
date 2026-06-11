# Tool / No-Tool Prompt-Only Baseline 报告

## 1. 实验目的

这次实验的目标是补上 Day 7 设计文档里的 `prompt_only_baseline`：

- 不使用规则路由
- 不使用专门的 tool router 训练
- 只用 `base model + prompt`

判断当前基础模型在 `tool_decision_eval_v1` 上，是否已经具备可用的隐式路由能力。

## 2. 实验设置

- 模型：`Qwen3-4B-Instruct-2507` base
- 输入：
  - `query`
  - `dialog_history`
  - `available_tools`
- 输出：
  - `predicted_need_tool`
  - `predicted_need_clarification`
  - `predicted_tool`
- 推理方式：
  - chat template
  - `do_sample = false`
  - 严格 JSON 输出
- 评测集：
  - `data/eval/tool_decision_eval_v1.jsonl`
  - `24` 条 case

实现文件：

- `src/eval/run_tool_decision_prompt_baseline.py`

输出文件：

- `reports/tool_decision_prompt_only_base_predictions.jsonl`
- `reports/tool_decision_prompt_only_base_eval.csv`
- `reports/tool_decision_prompt_only_base_details.jsonl`

## 3. 核心结果

本轮指标如下：

- `tool_decision_accuracy = 0.9583`
- `tool_selection_accuracy = 0.9375`
- `clarification_accuracy = 0.7917`
- `action_accuracy = 0.9167`
- `need_tool_precision = 0.9412`
- `need_tool_recall = 1.0000`
- `unnecessary_tool_call_rate = 0.1250`
- `missed_tool_call_rate = 0.0000`
- `wrong_tool_rate = 0.0625`

## 4. 结果解读

### 4.1 正向点

这轮 `prompt_only_base` 比较强的地方有 3 个：

1. **几乎不会漏掉需要工具的 case**
   - `need_tool_recall = 1.0000`
   - 说明模型对“这是不是工具问题”整体是敏感的

2. **大部分工具选型是对的**
   - `tool_selection_accuracy = 0.9375`
   - 在没有任何显式规则的情况下，这个水平已经说明 base model 有较强的路由先验

3. **整体动作正确率已经接近可用**
   - `action_accuracy = 0.9167`
   - 说明它不是完全靠运气，而是已经学到了一些稳定路由模式

### 4.2 明显短板

当前主要短板不是“完全不会判断工具”，而是：

1. **澄清意识偏弱**
   - `clarification_accuracy = 0.7917`
   - 对于“该查状态，但缺编号/账号”的 case，模型容易直接决定调用工具，却忘了先澄清

2. **会把“解释已有内容”误当成政策检索**
   - `tool_eval_v1_016`
   - 用户只是问“这段规则是什么意思”，历史里已经给了规则片段
   - 模型却走成 `retrieve_policy`

3. **会把个人化还款调整问题误当成一般政策问题**
   - `tool_eval_v1_017`
   - 用户问“我这个月能不能把还款额降到200美元”
   - 正确应该先走 `query_loan_servicer_status` 并澄清上下文
   - 模型却走成 `retrieve_policy`

## 5. 典型错误

### 5.1 忘记先澄清

- `tool_eval_v1_003`
  - 申请进度查询缺申请编号
  - 模型识别对了 `query_application_status`
  - 但没打 `need_clarification = true`

- `tool_eval_v1_007`
  - 贷款服务机构状态查询缺账号上下文
  - 模型识别对了 `query_loan_servicer_status`
  - 但同样没先要求澄清

这类错误很关键，因为它不是“工具不会选”，而是**执行边界不稳**。

### 5.2 把 no-tool explanation 错当成 retrieve_policy

- `tool_eval_v1_016`
  - 这是目前最典型的一类误判
  - 说明模型还不够稳地理解：
    - “解释已有内容”
    - 与
    - “重新查政策”
    - 之间的区别

### 5.3 个性化问题被泛化成政策问题

- `tool_eval_v1_017`
  - 模型把“把还款额降到200美元”当成一般政策问题
  - 而不是一个需要账户/计划上下文的个人状态决策问题

这说明模型在**个性化查询 vs 一般政策查询**的边界上还不够稳。

## 6. 与 rule_router_v1 的对比

相对 `rule_router_v1`，这轮 `prompt_only_base` 的位置可以概括为：

- 规则路由：`1.0000 / 1.0000 / 1.0000 / 1.0000`
- prompt-only base：`0.9583 / 0.9375 / 0.7917 / 0.9167`

这说明：

1. 当前规则路由在 v1 题集上仍然更强
2. 但 base model 的纯提示词路由已经不是“完全不行”
3. 真正的差距主要集中在：
   - `clarification`
   - `no_tool vs retrieve_policy`
   - `personal status vs generic policy`

## 7. 当前判断

这轮实验已经足够说明两件事：

1. `tool/no-tool` 这条线值得继续做
   - 因为模型不是完全不会，而是已经进入“边界不稳”的状态

2. 如果后面做 router 训练或轻量 RL，重点不该放在“教模型认识所有工具名”
   - 而应该重点修：
     - 何时先澄清
     - 何时不该调用工具
     - 何时是用户特定状态而不是一般政策

## 8. 下一步建议

当前最顺的下一步不是立刻做重型 RL，而是：

1. 跑 `round4 SFT` 的 prompt router
2. 跑 `round4 + DPO` 的 prompt router
3. 看回答侧训练是否顺带提升了隐式路由能力
4. 只有当模型版 router 仍明显弱于规则路由时，再补：
   - `tool_decision_train_v1`
   - 轻量 LoRA router
   - 再往后考虑轻量 GRPO / RLOO

一句话总结：

**`prompt_only_base` 已经证明模型路由不是从零开始，但它当前更像“接近可用、边界不稳”，还没超过规则基线。**
