# Tool / No-Tool Rule Router v1 报告

## 1. 实验目的

这次实验不是训练一个新模型，而是先把 Day 7 的策略决策模块落成一个最小可跑 baseline：

- 输入：`query + dialog_history + available_tools`
- 输出：`need_tool / need_clarification / predicted_tool`

目标是先回答两个问题：

1. 当前定义的动作空间和评测集是否自洽。
2. 一个不依赖模型参数训练的最小规则路由器，能否在 `tool_decision_eval_v1` 上跑通并给出有意义的基线结果。

## 2. Baseline 实现

实现文件：

- `src/eval/run_tool_decision_rule_router_v1.py`

这版规则路由器只使用：

- `query`
- `dialog_history`

它不会读取 `task_type`、`need_tool`、`expected_tool` 这些标签字段来做预测，避免把评测标签直接泄露进 baseline。

核心规则分 5 类：

1. `no_tool`
   - 用户明确说“不用再查 / 不用查系统”
   - 或只要求总结、改写、比较、解释已有内容
   - 或只要求先安抚，不做系统查询

2. `handoff_human_support`
   - 用户明确提出转人工、投诉、找人工专员

3. `query_application_status`
   - 询问 `TPD` 等申请进度
   - 如果缺申请编号，则 `need_clarification = true`

4. `query_loan_servicer_status`
   - 询问还款失败、付款状态、贷款服务机构状态
   - 如果缺账号标识，则 `need_clarification = true`

5. `retrieve_policy`
   - 默认兜底的一般政策/规则/资格/流程问题

## 3. 运行结果

预测文件：

- `reports/tool_decision_rule_router_v1_predictions.jsonl`

评测输出：

- `reports/tool_decision_rule_router_v1_eval.csv`
- `reports/tool_decision_rule_router_v1_details.jsonl`

核心指标如下：

- `tool_decision_accuracy = 1.0000`
- `tool_selection_accuracy = 1.0000`
- `clarification_accuracy = 1.0000`
- `action_accuracy = 1.0000`
- `need_tool_precision = 1.0000`
- `need_tool_recall = 1.0000`
- `unnecessary_tool_call_rate = 0.0000`
- `missed_tool_call_rate = 0.0000`
- `wrong_tool_rate = 0.0000`

## 4. 结果解读

这个结果说明：

1. 当前 `tool_decision_eval_v1` 的动作定义是清晰的。
   - `retrieve_policy`
   - `query_application_status`
   - `query_loan_servicer_status`
   - `handoff_human_support`
   - `no_tool`

2. 当前 v1 评测集里的 case 边界比较规整。
   - 规则足够把 24 题完全区分开。

3. `need_clarification` 的设计是可落地的。
   - 尤其是“查申请进度缺编号”“查付款状态缺账号上下文”这两类，规则层已经能稳定识别。

## 5. 这个 baseline 的价值

虽然是规则路由器，但它的价值不小：

1. 它证明了这套评测集不是“定义含糊到谁都跑不出来”。
2. 它提供了一条清晰的性能上界参考。
   - 如果后面 `prompt_only_baseline` 还不如它，就说明模型路由尚未超过规则路由。
3. 它让后面做 LoRA / RL 路由时有明确对照物，而不是直接在空地上谈优化。

## 6. 局限

这个结果不能直接解读成“tool/no-tool 问题已经解决”。

原因有 3 个：

1. 数据规模小
   - 当前只有 `24` 题

2. 题型规整
   - 很多 case 的表达方式相对标准化

3. 规则天然贴近 v1 题集
   - 对真实开放输入的鲁棒性还没有验证

所以更准确的说法是：

**`rule_router_v1` 已经把 Day 7 的策略决策模块从“设计草图”推进成了“有评测、有 baseline、有可复现实验结果”的工程模块。**

## 7. 下一步建议

下一步最值得做的是：

1. 做 `prompt_only_baseline`
   - 用模型直接做路由决策
   - 与 `rule_router_v1` 横向比较

2. 如果 prompt baseline 明显弱于规则路由
   - 再考虑做 `tool_decision_train_v1`
   - 后续才值得谈 LoRA / GRPO router

3. 如果 prompt baseline 接近规则路由
   - 可以继续补更难的开放式 case
   - 避免现在的 v1 评测集太容易
